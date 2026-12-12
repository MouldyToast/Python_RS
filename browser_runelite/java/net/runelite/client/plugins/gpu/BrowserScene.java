package net.runelite.client.plugins.gpu;

import com.google.inject.Injector;
import java.awt.Canvas;
import java.awt.Point;
import java.io.IOException;
import java.io.InputStream;
import java.nio.IntBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import net.runelite.api.BufferProvider;
import net.runelite.api.Client;
import net.runelite.api.DynamicObject;
import net.runelite.api.GameObject;
import net.runelite.api.GameState;
import net.runelite.api.Model;
import net.runelite.api.NPC;
import net.runelite.api.Projection;
import net.runelite.api.Renderable;
import net.runelite.api.Scene;
import net.runelite.api.Texture;
import net.runelite.api.TextureProvider;
import net.runelite.api.Tile;
import net.runelite.api.TileObject;
import net.runelite.api.hooks.DrawCallbacks;
import net.runelite.client.RuneLite;
import net.runelite.client.callback.ClientThread;
import net.runelite.client.callback.RenderCallbackManager;
import net.runelite.client.ui.DrawManager;

public final class BrowserScene implements DrawCallbacks {
    private static final int ZONE_WORDS = 5;
    private static final int MODEL_WORDS = 6;
    private static final int DYNAMIC = -1;
    private static final int TEXTURE_LIMIT = 256;
    private static final int DRAW_DISTANCE = 30;
    private static final int DEFAULT_FPS = 120;
    private static final Comparator<AlphaDraw> BACK_TO_FRONT = Comparator.comparingDouble(draw -> -draw.distance);
    private static final int ZONE_BUILDS_PER_FRAME = 12;
    private static final long ZONE_BUILD_BUDGET_NS = 4_000_000L;

    private final Client client;
    private final DrawManager drawManager;
    private final RenderCallbackManager renderCallbacks;
    private final BrowserSceneUploader uploader;
    private final AssetTimings timings;
    private Map<Integer, Zone> zones = new HashMap<>();
    private final Set<Integer> uploadedZones = new HashSet<>();
    private final Set<Integer> invalidatedZones = new HashSet<>();
    private AlphaDraw[] alphaDraws = new AlphaDraw[128];
    private int alphaDrawCount;
    private final int[] frameInfo = new int[16];
    private final float[] view = new float[20];
    private final double[] clipPlanes = new double[16];
    private final int[] texturePixels = new int[128 * 128];
    private IntBuffer commands = IntBuffer.allocate(8192);
    private IntBuffer models = IntBuffer.allocate(32768);
    private Scene scene;
    private int sceneId;
    private int sceneWorld;
    private int zoneBudget;
    private long zoneWorkStart;
    private int minLevel;
    private int level;
    private int maxLevel;
    private Set<Integer> hiddenRoofs = Set.of();
    private float cameraX;
    private float cameraY;
    private float cameraZ;
    private boolean hasView;
    private boolean zoneBuildDeferred;
    private boolean hasStaticDraws;
    private TextureProvider textureProvider;
    private double textureBrightness;
    private final boolean[] textureUploaded = new boolean[TEXTURE_LIMIT];

    private BrowserScene(Injector injector, boolean profile) {
        client = injector.getInstance(Client.class);
        drawManager = injector.getInstance(DrawManager.class);
        renderCallbacks = injector.getInstance(RenderCallbackManager.class);
        uploader = new BrowserSceneUploader(renderCallbacks);
        timings = profile ? new AssetTimings() : null;
    }

    public static void start(boolean profile) throws IOException {
        Injector injector = RuneLite.getInjector();
        if (injector == null) return;
        if (!configure(shader("vert"), shader("frag"), shader("hsl_to_rgb"))) return;
        BrowserScene renderer = new BrowserScene(injector, profile);
        injector.getInstance(ClientThread.class).invoke(() -> {
            // Leave the title screen on the ordinary AWT path until a world loads.
            if (renderer.client.getGameState().getState() < GameState.LOGGING_IN.getState()) {
                return false;
            }
            renderer.client.setDrawCallbacks(renderer);
            renderer.client.setGpuFlags(GPU | ZBUF);
            renderer.setFrameRate(Integer.getInteger("pythonrs.browser.fps", DEFAULT_FPS));
            renderer.client.resizeCanvas();
            return true;
        });
    }

    private void setFrameRate(int fps) {
        client.setUnlockedFpsTarget(fps);
        client.setUnlockedFps(fps != 50);
    }

    private static String shader(String name) throws IOException {
        try (InputStream input = BrowserScene.class.getResourceAsStream(name + ".glsl")) {
            if (input == null) throw new IOException("Missing RuneLite GPU shader " + name);
            return new String(input.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    private static native boolean configure(String vertex, String fragment, String hsl);

    private static native void resetTextures();

    private static native void texture(int layer, int size, int u, int v, int[] pixels);

    private static native void swapZones(int sceneId, int[] remaps, int words);

    private static native void uploadZone(int sceneId, int id, int[] opaque, int opaqueWords,
        int[] alpha, int alphaWords);

    private static native boolean present(int[] info, float[] view, int[] commands, int commandWords,
        int[] models, int modelWords, int[] uiPixels);

    private static native boolean presentProfiled(int[] info, float[] view, int[] commands, int commandWords,
        int[] models, int modelWords, int[] uiPixels, double[] assetTimings);

    @Override
    public void swapScene(Scene next) {
        if (next.getWorldViewId() == 0) changeScene(next);
    }

    private void changeScene(Scene next) {
        int world = client.getWorld();
        IntBuffer remaps = IntBuffer.allocate(uploadedZones.size() * 2);
        Map<Integer, Zone> retained = new HashMap<>();
        if (scene != null && scene != next && sceneWorld == world && !scene.isInstance() && !next.isInstance()) {
            retainZones(scene, next, retained, remaps);
        }
        scene = next;
        sceneWorld = world;
        sceneId++;
        zones = retained;
        uploadedZones.clear();
        uploadedZones.addAll(retained.keySet());
        invalidatedZones.clear();
        swapZones(sceneId, remaps.array(), remaps.position());
    }

    private void retainZones(Scene previous, Scene next, Map<Integer, Zone> retained, IntBuffer remaps) {
        int shiftX = next.getBaseX() - previous.getBaseX();
        int shiftZ = next.getBaseY() - previous.getBaseY();
        // Same-origin rebuilds can replace the scene without moving its base.
        if ((shiftX == 0 && shiftZ == 0) || (shiftX & 7) != 0 || (shiftZ & 7) != 0) return;
        Tile[][][] newTiles = next.getExtendedTiles();
        for (int id : uploadedZones) {
            int oldX = id >>> 16;
            int oldZ = id & 0xffff;
            int newX = oldX - (shiftX >> 3);
            int newZ = oldZ - (shiftZ >> 3);
            if (newX < 1 || newZ < 1 || (newX + 2) * 8 > newTiles[0].length
                || (newZ + 2) * 8 > newTiles[0][0].length || !hasStableNeighbours(oldX, oldZ)) continue;
            Map<Integer, Integer> roofChanges = matchingRoofs(previous, next, oldX * 8, oldZ * 8, newX * 8, newZ * 8);
            if (roofChanges == null) continue;
            Zone zone = zones.get(id);
            if (!roofChanges.isEmpty()) zone.updateRoofs(roofChanges);
            int newId = zoneId(newX, newZ);
            retained.put(newId, zone);
            remaps.put(id).put(newId);
        }
    }

    private static Map<Integer, Integer> matchingRoofs(Scene previous, Scene next, int oldX, int oldZ, int newX, int newZ) {
        Tile[][][] oldTiles = previous.getExtendedTiles();
        Tile[][][] newTiles = next.getExtendedTiles();
        int[][][] oldRoofs = previous.getRoofs();
        int[][][] newRoofs = next.getRoofs();
        byte[][][] oldSettings = previous.getExtendedTileSettings();
        byte[][][] newSettings = next.getExtendedTileSettings();
        int[][][] oldHeights = previous.getTileHeights();
        int[][][] newHeights = next.getTileHeights();
        Map<Integer, Integer> roofChanges = new HashMap<>();
        Map<Integer, Integer> previousRoofIds = new HashMap<>();
        for (int plane = 0; plane < 4; plane++) {
            for (int dx = 0; dx <= 8; dx++) {
                int ox = oldX + dx;
                int nx = newX + dx;
                if (!Arrays.equals(oldHeights[plane][ox], oldZ, oldZ + 9, newHeights[plane][nx], newZ, newZ + 9)) return null;
                if (dx == 8) break;
                for (int dz = 0; dz < 8; dz++) {
                    int oz = oldZ + dz;
                    int nz = newZ + dz;
                    int oldRoof = oldRoofs[plane][ox][oz];
                    int newRoof = newRoofs[plane][nx][nz];
                    if ((oldTiles[plane][ox][oz] == null) != (newTiles[plane][nx][nz] == null)
                        || oldSettings[plane][ox][oz] != newSettings[plane][nx][nz]
                        || (oldRoof == 0) != (newRoof == 0)) return null;
                    if (oldRoof == 0) continue;
                    Integer mapped = roofChanges.putIfAbsent(oldRoof, newRoof);
                    Integer original = previousRoofIds.putIfAbsent(newRoof, oldRoof);
                    if ((mapped != null && mapped != newRoof) || (original != null && original != oldRoof)) return null;
                }
            }
        }
        return roofChanges;
    }

    private boolean hasStableNeighbours(int x, int z) {
        // Blending and shadows at the old build edge can change when adjacent tiles arrive.
        if (x == 0 || z == 0) return false;
        for (int nx = x - 1; nx <= x + 1; nx++) {
            for (int nz = z - 1; nz <= z + 1; nz++) {
                int id = zoneId(nx, nz);
                if (!uploadedZones.contains(id) || invalidatedZones.contains(id)) return false;
            }
        }
        return true;
    }

    @Override
    public void invalidateZone(Scene target, int x, int z) {
        if (target == scene) {
            int id = zoneId(x, z);
            zones.remove(id);
            invalidatedZones.add(id);
        }
    }

    @Override
    public void preSceneDraw(Scene target, Projection entityProjection, float x, float y, float z,
        float pitch, float yaw, int minPlane, int plane, int maxPlane, Set<Integer> hideRoofIds) {
        if (target.getWorldViewId() != 0) return;
        if (timings != null && timings.sceneStart == 0) timings.sceneStart = System.nanoTime();
        if (scene != target) changeScene(target);
        target.setDrawDistance(DRAW_DISTANCE);
        cameraX = x;
        cameraY = y;
        cameraZ = z;
        minLevel = Math.max(0, minPlane);
        level = plane;
        maxLevel = Math.min(3, maxPlane);
        hiddenRoofs = hideRoofIds == null ? Set.of() : hideRoofIds;
        zoneBudget = ZONE_BUILDS_PER_FRAME;
        zoneWorkStart = 0;
        int width = client.getViewportWidth();
        int height = client.getViewportHeight();
        if (width <= 0 || height <= 0) return;

        float scale = client.getScale();
        float[] projection = Mat4.scale(scale, scale, 1);
        Mat4.mul(projection, Mat4.projection(width, height, 50));
        Mat4.mul(projection, Mat4.rotateX(pitch));
        Mat4.mul(projection, Mat4.rotateY(yaw));
        Mat4.mul(projection, Mat4.translate(-x, -y, -z));
        System.arraycopy(projection, 0, view, 0, 16);
        setClipPlanes(projection, clipPlanes);
        view[16] = x;
        view[17] = y;
        view[18] = z;
        TextureProvider provider = client.getTextureProvider();
        view[19] = provider == null ? 1 : (float) provider.getBrightness();
        hasView = true;
    }

    @Override
    public boolean zoneInFrustum(int zoneX, int zoneZ, int maxY, int minY) {
        return true;
    }

    private static int zoneId(int x, int z) {
        return x << 16 | z;
    }

    private static int zoneBase(int coordinate) {
        // The top-level extended scene has five extra zones on each edge.
        return (coordinate - 5) << 10;
    }

    private Zone zoneAt(int x, int z) {
        int id = zoneId(x, z);
        Zone zone = zones.get(id);
        if (zone != null) return zone;
        if (x < 0 || z < 0 || (x + 1) * 8 > scene.getExtendedTiles()[0].length
            || (z + 1) * 8 > scene.getExtendedTiles()[0][0].length) return null;

        long started = System.nanoTime();
        if (zoneBudget == 0 || (zoneWorkStart != 0 && started - zoneWorkStart >= ZONE_BUILD_BUDGET_NS)) {
            zoneBudget = 0;
            zoneBuildDeferred = true;
            return null;
        }
        if (zoneWorkStart == 0) zoneWorkStart = started;
        zoneBudget--;
        zone = new Zone();
        uploader.zoneSize(scene, zone, x, z);
        zone.vboO = cpuBuffer(zone.sizeO);
        zone.vboA = cpuBuffer(zone.sizeA);
        uploader.uploadZone(scene, zone, x, z);
        IntBuffer opaque = zone.vboO == null ? IntBuffer.allocate(0) : zone.vboO.vb;
        IntBuffer alpha = zone.vboA == null ? IntBuffer.allocate(0) : zone.vboA.vb;
        if (timings != null) {
            timings.zonesPacked++;
            timings.zonePacking += System.nanoTime() - started;
        }
        if (opaque.position() != 0 || alpha.position() != 0) {
            uploadZone(sceneId, id, opaque.array(), opaque.position(), alpha.array(), alpha.position());
            uploadedZones.add(id);
        } else if (uploadedZones.remove(id)) {
            uploadZone(sceneId, id, opaque.array(), 0, alpha.array(), 0);
        }
        zone.vboO = null;
        zone.vboA = null;
        zones.put(id, zone);
        return zone;
    }

    private static VBO cpuBuffer(int faces) {
        if (faces == 0) return null;
        int words = faces * 3 * ZONE_WORDS;
        // SceneUploader writes to VBO.vb. Leave the native OpenGL map/init methods unused.
        VBO buffer = new VBO(words * Integer.BYTES);
        buffer.vb = IntBuffer.allocate(words);
        return buffer;
    }

    @Override
    public void drawZoneOpaque(Projection projection, Scene target, int x, int z) {
        if (target != scene || !hasView) return;
        Zone zone = zoneAt(x, z);
        if (zone == null) return;
        int id = zoneId(x, z);
        int baseX = zoneBase(x);
        int baseZ = zoneBase(z);
        for (int plane = minLevel; plane <= maxLevel; plane++) {
            int start = plane == 0 ? 0 : zone.levelOffsets[plane - 1];
            int end = zone.levelOffsets[plane];
            if (start == end) continue;
            if (plane > level && !hiddenRoofs.isEmpty()) {
                for (int i = 0; i < zone.rids[plane].length; i++) {
                    if (zone.rids[plane][i] <= 0 || !hiddenRoofs.contains(zone.rids[plane][i])) continue;
                    zoneCommand(id, false, baseX, baseZ, start, zone.roofStart[plane][i]);
                    start = zone.roofEnd[plane][i];
                }
            }
            zoneCommand(id, false, baseX, baseZ, start, end);
        }
    }

    @Override
    public void drawZoneAlpha(Projection projection, Scene target, int plane, int x, int z) {
        if (target != scene || !hasView || plane < minLevel || plane > maxLevel) return;
        Zone zone = zoneAt(x, z);
        if (zone == null) return;
        int baseX = zoneBase(x);
        int baseZ = zoneBase(z);
        for (Zone.AlphaModel model : zone.alphaModels) {
            if (model.level != plane || (plane > level && hiddenRoofs.contains((int) model.rid))) continue;
            queueAlpha(zoneId(x, z), baseX, baseZ, model.startpos, model.endpos,
                distance(baseX + model.x, model.y, baseZ + model.z));
        }
    }

    @Override
    public void drawDynamic(Projection projection, Scene target, TileObject tile, Renderable renderable,
        Model model, int orientation, int x, int y, int z) {
        if (target == scene && hasView && renderCallbacks.drawObject(target, tile)) {
            drawModel(model, orientation, x, y, z, renderable);
        }
    }

    @Override
    public void drawTemp(Projection projection, Scene target, GameObject object,
        Model model, int orientation, int x, int y, int z) {
        if (target == scene && hasView && renderCallbacks.drawObject(target, object)) {
            drawModel(model, orientation, x, y, z, timings == null ? null : object.getRenderable());
        }
    }

    private void drawModel(Model model, int orientation, int x, int y, int z, Renderable renderable) {
        long started = timings == null ? 0 : System.nanoTime();
        model(model, orientation, x, y, z);
        if (timings == null) return;
        if (renderable instanceof DynamicObject) {
            timings.sceneryModels++;
            timings.sceneryModelsTime += System.nanoTime() - started;
        } else if (renderable instanceof NPC) {
            timings.npcModels++;
            timings.npcModelsTime += System.nanoTime() - started;
        }
    }

    private void model(Model model, int orientation, int x, int y, int z) {
        long started = timings == null ? 0 : System.nanoTime();
        if (outsideView(model, x, y, z, clipPlanes)) {
            if (timings != null) {
                timings.modelsCulled++;
                timings.modelCulling += System.nanoTime() - started;
            }
            return;
        }
        if (timings != null) {
            long checked = System.nanoTime();
            timings.modelCulling += checked - started;
            started = checked;
        }
        models = reserve(models, model.getFaceCount() * 3 * MODEL_WORDS);
        int start = models.position();
        uploader.uploadTempModel(model, orientation & 2047, x, y, z, models);
        int end = models.position();
        if (end != start && !uploader.hasPackedAlpha()) {
            command(DYNAMIC, false, 0, 0, start / MODEL_WORDS, (end - start) / MODEL_WORDS);
        } else if (end != start) {
            modelRuns(start, end, distance(x, y, z));
        }
        if (timings != null) {
            timings.modelsPacked++;
            timings.modelPacking += System.nanoTime() - started;
        }
    }

    private void modelRuns(int start, int end, float distance) {
        int[] packed = models.array();
        int stride = 3 * MODEL_WORDS;
        int run = start;
        while (run < end) {
            boolean alpha = packed[run + 3] >>> 24 != 0;
            int next = run + stride;
            while (next < end && (packed[next + 3] >>> 24 != 0) == alpha) next += stride;
            if (alpha) {
                queueAlpha(DYNAMIC, 0, 0, run, next, distance);
            } else {
                command(DYNAMIC, false, 0, 0, run / MODEL_WORDS, (next - run) / MODEL_WORDS);
            }
            run = next;
        }
    }

    static void setClipPlanes(float[] projection, double[] planes) {
        for (int axis = 0; axis < 2; axis++) {
            for (int side = 0; side < 2; side++) {
                int sign = side == 0 ? 1 : -1;
                int plane = (axis * 2 + side) * 4;
                for (int column = 0; column < 4; column++) {
                    planes[plane + column] = (double) projection[column * 4 + 3] + sign * projection[column * 4 + axis];
                }
            }
        }
    }

    static boolean outsideView(Model model, int x, int y, int z, double[] planes) {
        int firstOutside = 0;
        for (; firstOutside < planes.length; firstOutside += 4) {
            if (planes[firstOutside] * x + planes[firstOutside + 1] * y
                + planes[firstOutside + 2] * z + planes[firstOutside + 3] < 0) break;
        }
        if (firstOutside == planes.length) return false;

        model.calculateBoundsCylinder();
        // Enclose any orientation, including the client's fixed-point rotation rounding.
        double radius = model.getXYZMag() * 1.0001 + 2;
        double top = (double) y - model.getModelHeight() - 2;
        double bottom = (double) y + model.getBottomY() + 2;
        // The shader biases clip-space Z. Only reject against its unchanged screen edges.
        for (int i = firstOutside; i < planes.length; i += 4) {
            double nx = planes[i], ny = planes[i + 1], nz = planes[i + 2];
            double dx = nx * (x + (nx >= 0 ? radius : -radius));
            double dy = ny * (ny >= 0 ? bottom : top);
            double dz = nz * (z + (nz >= 0 ? radius : -radius));
            double offset = planes[i + 3];
            double margin = 0.00001 * (1 + Math.abs(dx) + Math.abs(dy) + Math.abs(dz) + Math.abs(offset));
            if (dx + dy + dz + offset < -margin) return true;
        }
        return false;
    }

    private float distance(float x, float y, float z) {
        float dx = x - cameraX;
        float dy = y - cameraY;
        float dz = z - cameraZ;
        return dx * dx + dy * dy + dz * dz;
    }

    private void queueAlpha(int id, int x, int z, int start, int end, float distance) {
        if (alphaDrawCount == alphaDraws.length) {
            alphaDraws = Arrays.copyOf(alphaDraws, alphaDraws.length * 2);
        }
        AlphaDraw draw = alphaDraws[alphaDrawCount];
        if (draw == null) {
            draw = new AlphaDraw();
            alphaDraws[alphaDrawCount] = draw;
        }
        alphaDrawCount++;
        draw.id = id;
        draw.x = x;
        draw.z = z;
        draw.start = start;
        draw.end = end;
        draw.distance = distance;
    }

    private void appendAlphaCommands() {
        Arrays.sort(alphaDraws, 0, alphaDrawCount, BACK_TO_FRONT);
        for (int i = 0; i < alphaDrawCount; i++) {
            AlphaDraw alpha = alphaDraws[i];
            if (alpha.id == DYNAMIC) {
                command(DYNAMIC, true, 0, 0, alpha.start / MODEL_WORDS, (alpha.end - alpha.start) / MODEL_WORDS);
            } else {
                zoneCommand(alpha.id, true, alpha.x, alpha.z, alpha.start, alpha.end);
            }
        }
    }

    private void zoneCommand(int id, boolean alpha, int x, int z, int start, int end) {
        if (end > start) {
            hasStaticDraws = true;
            command(id, alpha, x, z, start / ZONE_WORDS, (end - start) / ZONE_WORDS);
        }
    }

    private void command(int id, boolean alpha, int x, int z, int start, int count) {
        int pass = alpha ? 1 : 0;
        int previous = commands.position() - 6;
        if (previous >= 0 && commands.get(previous) == id && commands.get(previous + 1) == pass
            && commands.get(previous + 2) == x && commands.get(previous + 3) == z
            && commands.get(previous + 4) + commands.get(previous + 5) == start) {
            commands.put(previous + 5, commands.get(previous + 5) + count);
            return;
        }
        commands = reserve(commands, 6);
        commands.put(id).put(pass).put(x).put(z).put(start).put(count);
    }

    private static IntBuffer reserve(IntBuffer buffer, int words) {
        if (buffer.remaining() >= words) return buffer;
        IntBuffer grown = IntBuffer.allocate(Math.max(buffer.capacity() * 2, buffer.position() + words));
        buffer.flip();
        grown.put(buffer);
        return grown;
    }

    private void uploadTextures() {
        TextureProvider provider = client.getTextureProvider();
        if (provider == null || provider.getTextures() == null) return;
        double brightness = provider.getBrightness();
        if (textureProvider != provider || textureBrightness != brightness) {
            if (textureProvider != null) resetTextures();
            textureProvider = provider;
            textureBrightness = brightness;
            Arrays.fill(textureUploaded, false);
        }

        Texture[] textures = provider.getTextures();
        int budget = 12;
        for (int i = 0; i < Math.min(textures.length, TEXTURE_LIMIT) && budget > 0; i++) {
            Texture source = textures[i];
            if (source == null || textureUploaded[i]) continue;
            long started = timings == null ? 0 : System.nanoTime();
            int[] pixels = provider.load(i);
            if (timings != null) {
                timings.textureLoad += System.nanoTime() - started;
                timings.textureAttempts++;
                if (pixels == null) timings.textureMisses++;
            }
            if (pixels == null) continue;
            int size = pixels.length == 128 * 128 ? 128 : pixels.length == 64 * 64 ? 64 : 0;
            textureUploaded[i] = true;
            if (size == 0) continue;
            int speed = source.getAnimationSpeed();
            int direction = source.getAnimationDirection();
            int u = direction == 2 ? -speed : direction == 4 ? speed : 0;
            int v = direction == 1 ? -speed : direction == 3 ? speed : 0;
            // Keep the texture's live animation buffer owned by RuneLite.
            System.arraycopy(pixels, 0, texturePixels, 0, pixels.length);
            texture(i, size, u, v, texturePixels);
            budget--;
        }
    }

    @Override
    public void draw(int overlayColor) {
        try {
            Canvas canvas = client.getCanvas();
            BufferProvider buffer = client.getBufferProvider();
            if (!canvas.isShowing() || buffer == null || buffer.getWidth() <= 0 || buffer.getHeight() <= 0) return;
            if (hasView) uploadTextures();

            long alphaStart = timings == null ? 0 : System.nanoTime();
            appendAlphaCommands();
            if (timings != null) timings.alphaCommands += System.nanoTime() - alphaStart;

            Point position = canvas.getLocationOnScreen();
            frameInfo[0] = sceneId;
            frameInfo[1] = buffer.getWidth();
            frameInfo[2] = buffer.getHeight();
            frameInfo[3] = position.x;
            frameInfo[4] = position.y;
            frameInfo[5] = client.getViewportXOffset();
            frameInfo[6] = client.getViewportYOffset();
            frameInfo[7] = client.getViewportWidth();
            frameInfo[8] = client.getViewportHeight();
            frameInfo[9] = client.getSkyboxColor();
            frameInfo[10] = overlayColor;
            frameInfo[11] = client.getGameCycle() & 127;
            frameInfo[12] = hasView ? 1 : 0;
            frameInfo[13] = DRAW_DISTANCE;
            frameInfo[14] = client.getGameState() == GameState.LOADING ? 1 : 0;
            frameInfo[15] = zoneBuildDeferred && !hasStaticDraws ? 1 : 0;
            boolean shown = timings == null
                ? present(frameInfo, view, commands.array(), commands.position(),
                    models.array(), models.position(), buffer.getPixels())
                : presentProfiled(frameInfo, view, commands.array(), commands.position(),
                    models.array(), models.position(), buffer.getPixels(), timings.snapshot());
            if (shown) {
                drawManager.processDrawComplete(() -> null);
            } else {
                setFrameRate(50);
                client.setGpuFlags(0);
                client.setDrawCallbacks(null);
                client.resizeCanvas();
            }
        } finally {
            hasView = false;
            hasStaticDraws = false;
            zoneBuildDeferred = false;
            commands.clear();
            models.clear();
            alphaDrawCount = 0;
            if (timings != null) timings.clear();
        }
    }

    private static final class AssetTimings {
        private static final double NS_PER_MS = 1_000_000.0;
        private final double[] values = new double[15];
        long sceneStart, zonePacking, modelPacking, textureLoad, alphaCommands, modelCulling;
        long sceneryModelsTime, npcModelsTime;
        int zonesPacked, modelsPacked, textureAttempts, textureMisses, modelsCulled;
        int sceneryModels, npcModels;

        double[] snapshot() {
            values[0] = sceneStart == 0 ? 0 : (System.nanoTime() - sceneStart) / NS_PER_MS;
            values[1] = zonePacking / NS_PER_MS;
            values[2] = modelPacking / NS_PER_MS;
            values[3] = textureLoad / NS_PER_MS;
            values[4] = alphaCommands / NS_PER_MS;
            values[5] = zonesPacked;
            values[6] = modelsPacked;
            values[7] = textureAttempts;
            values[8] = textureMisses;
            values[9] = modelCulling / NS_PER_MS;
            values[10] = modelsCulled;
            values[11] = sceneryModelsTime / NS_PER_MS;
            values[12] = npcModelsTime / NS_PER_MS;
            values[13] = sceneryModels;
            values[14] = npcModels;
            return values;
        }

        void clear() {
            sceneStart = zonePacking = modelPacking = textureLoad = alphaCommands = modelCulling = 0;
            zonesPacked = modelsPacked = textureAttempts = textureMisses = modelsCulled = 0;
            sceneryModelsTime = npcModelsTime = 0;
            sceneryModels = npcModels = 0;
        }
    }

    private static final class AlphaDraw {
        int id;
        int x;
        int z;
        int start;
        int end;
        float distance;
    }
}
