package net.runelite.client.plugins.gpu;

import com.google.inject.Injector;
import java.awt.Canvas;
import java.awt.Point;
import java.io.IOException;
import java.io.InputStream;
import java.nio.IntBuffer;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.runelite.api.BufferProvider;
import net.runelite.api.Client;
import net.runelite.api.GameObject;
import net.runelite.api.GameState;
import net.runelite.api.Model;
import net.runelite.api.Projection;
import net.runelite.api.Renderable;
import net.runelite.api.Scene;
import net.runelite.api.Texture;
import net.runelite.api.TextureProvider;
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
    // Increasing this limit trades a longer first frame for fewer partially populated frames.
    private static final int ZONE_UPLOADS_PER_FRAME = 12;

    private final Client client;
    private final DrawManager drawManager;
    private final RenderCallbackManager renderCallbacks;
    private final SceneUploader uploader;
    private final AssetTimings timings;
    private final Map<Integer, Zone> zones = new HashMap<>();
    private final Set<Integer> uploadedZones = new HashSet<>();
    private final List<AlphaDraw> alphaDraws = new ArrayList<>();
    private final int[] frameInfo = new int[14];
    private final float[] view = new float[20];
    private final int[] texturePixels = new int[128 * 128];
    private IntBuffer commands = IntBuffer.allocate(8192);
    private IntBuffer models = IntBuffer.allocate(32768);
    private Scene scene;
    private int sceneId;
    private int zoneBudget;
    private int minLevel;
    private int level;
    private int maxLevel;
    private Set<Integer> hiddenRoofs = Set.of();
    private float cameraX;
    private float cameraY;
    private float cameraZ;
    private boolean hasView;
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
            renderer.client.resizeCanvas();
            return true;
        });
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
        scene = next;
        sceneId++;
        zones.clear();
        uploadedZones.clear();
    }

    @Override
    public void invalidateZone(Scene target, int x, int z) {
        if (target == scene) zones.remove(zoneId(x, z));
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
        zoneBudget = ZONE_UPLOADS_PER_FRAME;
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
        if (zone != null || zoneBudget == 0) return zone;
        if (x < 0 || z < 0 || (x + 1) * 8 > scene.getExtendedTiles()[0].length
            || (z + 1) * 8 > scene.getExtendedTiles()[0][0].length) return null;

        long started = timings == null ? 0 : System.nanoTime();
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
            zoneBudget--;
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
            alphaDraws.add(new AlphaDraw(zoneId(x, z), baseX, baseZ, model.startpos, model.endpos,
                distance(baseX + model.x, model.y, baseZ + model.z)));
        }
    }

    @Override
    public void drawDynamic(Projection projection, Scene target, TileObject tile, Renderable renderable,
        Model model, int orientation, int x, int y, int z) {
        if (target == scene && hasView && renderCallbacks.drawObject(target, tile)) {
            model(model, orientation, x, y, z);
        }
    }

    @Override
    public void drawTemp(Projection projection, Scene target, GameObject object,
        Model model, int orientation, int x, int y, int z) {
        if (target == scene && hasView && renderCallbacks.drawObject(target, object)) {
            model(model, orientation, x, y, z);
        }
    }

    private void model(Model model, int orientation, int x, int y, int z) {
        long started = timings == null ? 0 : System.nanoTime();
        models = reserve(models, model.getFaceCount() * 3 * MODEL_WORDS);
        int start = models.position();
        uploader.uploadTempModel(model, orientation & 2047, x, y, z, models);
        int end = models.position();
        int stride = 3 * MODEL_WORDS;
        int run = start;
        while (run < end) {
            boolean alpha = models.get(run + 3) >>> 24 != 0;
            int next = run + stride;
            while (next < end && (models.get(next + 3) >>> 24 != 0) == alpha) next += stride;
            if (alpha) {
                alphaDraws.add(new AlphaDraw(DYNAMIC, 0, 0, run, next, distance(x, y, z)));
            } else {
                command(DYNAMIC, false, 0, 0, run / MODEL_WORDS, (next - run) / MODEL_WORDS);
            }
            run = next;
        }
        if (timings != null) {
            timings.modelsPacked++;
            timings.modelPacking += System.nanoTime() - started;
        }
    }

    private float distance(float x, float y, float z) {
        float dx = x - cameraX;
        float dy = y - cameraY;
        float dz = z - cameraZ;
        return dx * dx + dy * dy + dz * dz;
    }

    private void zoneCommand(int id, boolean alpha, int x, int z, int start, int end) {
        if (end > start) command(id, alpha, x, z, start / ZONE_WORDS, (end - start) / ZONE_WORDS);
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
            alphaDraws.sort(Comparator.comparingDouble(draw -> -draw.distance));
            for (AlphaDraw alpha : alphaDraws) {
                if (alpha.id == DYNAMIC) {
                    command(DYNAMIC, true, 0, 0, alpha.start / MODEL_WORDS, (alpha.end - alpha.start) / MODEL_WORDS);
                } else {
                    zoneCommand(alpha.id, true, alpha.x, alpha.z, alpha.start, alpha.end);
                }
            }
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
            boolean shown = timings == null
                ? present(frameInfo, view, commands.array(), commands.position(),
                    models.array(), models.position(), buffer.getPixels())
                : presentProfiled(frameInfo, view, commands.array(), commands.position(),
                    models.array(), models.position(), buffer.getPixels(), timings.snapshot());
            if (shown) {
                drawManager.processDrawComplete(() -> null);
            } else {
                client.setGpuFlags(0);
                client.setDrawCallbacks(null);
                client.resizeCanvas();
            }
        } finally {
            hasView = false;
            commands.clear();
            models.clear();
            alphaDraws.clear();
            if (timings != null) timings.clear();
        }
    }

    private static final class AssetTimings {
        private static final double NS_PER_MS = 1_000_000.0;
        private final double[] values = new double[9];
        long sceneStart, zonePacking, modelPacking, textureLoad, alphaCommands;
        int zonesPacked, modelsPacked, textureAttempts, textureMisses;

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
            return values;
        }

        void clear() {
            sceneStart = zonePacking = modelPacking = textureLoad = alphaCommands = 0;
            zonesPacked = modelsPacked = textureAttempts = textureMisses = 0;
        }
    }

    private static final class AlphaDraw {
        final int id;
        final int x;
        final int z;
        final int start;
        final int end;
        final float distance;

        AlphaDraw(int id, int x, int z, int start, int end, float distance) {
            this.id = id;
            this.x = x;
            this.z = z;
            this.start = start;
            this.end = end;
            this.distance = distance;
        }
    }
}
