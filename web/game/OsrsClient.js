import { markWidgetInteractionDirty } from "../widgets/WidgetInteraction.js";
import { getMapPlaneId } from "../rs/map/MapFileIndex.js";
import { isTouchDevice } from "../common/utils/DeviceUtil.js";
import { setPaletteBrightness } from "../rs/util/ColorUtil.js";
import { DEVICE_OPTION_INTERFACE_SCALING, getOsrsInterfaceScalingPercent, setOsrsInterfaceScalingPercent } from "../ui/UiScale.js";
import { isMobileClient } from "../rs/cs2/ClientType.js";
import {
    DEFAULT_BACKGROUND_FPS, DEFAULT_FOREGROUND_FPS, DEVICE_OPTION_AFK_MINUTES, DEVICE_OPTION_BACKGROUND_FPS,
    DEVICE_OPTION_FOREGROUND_FPS, DEVICE_OPTION_FULLSCREEN, DEVICE_OPTION_VIEW_DISTANCE,
    chooseViewDistance, foregroundFpsCap, fullscreenChange, loadDeviceOption, saveDeviceOption, viewDistanceChosen,
} from "./settings/allSettingsClient.js";
import {
    DEVICE_OPTION_SCREEN_BRIGHTNESS, gammaFromScreenBrightness, loadScreenBrightness, normalizeScreenBrightness,
    saveScreenBrightness, WorkerPaletteSync,
} from "../ui/ScreenBrightness.js";
import { GamemodeContentStore } from "../common/gamemode/GamemodeContentStore.js";
import { CameraViewport } from "./CameraViewport.js";
import { clearHintArrow } from "./HintArrow.js";
import { handleHintArrow } from "../network/serverConnection/handlers/authTick.js";
import { WorldViewManager } from "./worldview/WorldViewManager.js";
import { InteractionModes } from "./InteractionModes.js";
import { GroundItemStore } from "./data/ground/GroundItemStore.js";
import { minMenuSnapshot } from "../rs/cs2/minimenu.js";
import { MenuTargetType } from "../rs/MenuEntry.js";
import { listHasPlayer } from "../rs/cs2/SocialSort.js";
import { applyOverheadChat, suppressPublicChat } from "./ecs/PlayerEcs.js";
import { normalizePublicChatTextOsrs } from "../rs/chat/ChatText.js";
import { handleInboundUi } from "../network/serverConnection/handlers/inboundUi.js";
import { ChatHistoryStore } from "../rs/cs2/ChatHistory.js";
import { handleInboundWorld } from "../network/serverConnection/handlers/inboundWorld.js";
import { sendInventoryUseOn } from "../network/serverConnection/outgoing/inventoryChat.js";
import { VARBIT_COMBATLEVEL_TRANSMIT, VARBIT_ROOF_REMOVAL, VARBIT_ROOF_REMOVAL_OVERRIDE, VARC_COMBAT_LEVEL, VARP_SPECIAL_ENERGY } from "../common/vars.js";
import { GameState } from "./login/GameState.js";
import { createRenderer } from "./GameRenderers.js";
import { VarcPersistence } from "./vars/VarcPersistence.js";
import { toggleDisplayFps } from "./performance/DisplayFps.js";
import { getPerformancePolicy } from "./performance/PerformancePolicy.js";
import { RenderDataWorkerPool } from "./worker/RenderDataWorkerPool.js";
import { GameStateMachine } from "./state/GameStateMachine.js";
import { SidebarStore } from "./sidebar/SidebarStore.js";
import { createBrowserSidebarPersistence } from "./sidebar/BrowserSidebarPersistence.js";
import { ClientPluginManager } from "./plugins/ClientPluginManager.js";
import { RuneLite } from "../runelite/client/RuneLite.js";
import { WorldMapController, WORLD_MAP_GROUP_ID, WORLD_MAP_TARGET_UID } from "./worldMap/WorldMapController.js";
import { ArchiveMapElementTypeLoader } from "../rs/config/meltype/MapElementTypeLoader.js";
import { SpriteLoader } from "../rs/sprite/SpriteLoader.js";
import { GraphicsDefaults } from "../rs/config/defaults/GraphicsDefaults.js";
import { SpriteTextureLoader } from "../rs/texture/SpriteTextureLoader.js";
import { Dat2CacheLoaderFactory } from "../rs/cache/loader/Dat2CacheLoaderFactory.js";
import { Archive } from "../rs/cache/Archive.js";
import { CacheIndex } from "../rs/cache/CacheIndex.js";
import { canUseSharedArrayBuffer, getSparsePersistence, startSparsePrefetch } from "./Caches.js";
import { CacheSystem } from "../rs/cache/CacheSystem.js";
import { Js5RangeClient } from "../rs/cache/js5/Js5RangeClient.js";
import { isJs5CoordinatorMessage } from "../rs/cache/js5/Js5Coordinator.js";
import { PresenceBitset } from "../rs/cache/js5/PresenceBitset.js";
import { npcTypeHasModel } from "../rs/config/npctype/NpcType.js";
import { registerHitsplat, registerNpcHealthBarUpdate } from "../render/render/overlays4.js";
import { ClientState } from "./ClientState.js";
import { decodeServerPacket } from "../network/packet/ServerBinaryDecoder.js";
import { NpcEcs, npcActorId } from "./ecs/NpcEcs.js";
import { applyNpcUpdate, applyNpcReadd } from "./movement/NpcMovementSync.js";
import { stopInventoryTransmit } from "./sync/InventoryStopTransmit.js";
import { applyNpcExactMove } from "./sync/NpcExactMove.js";
import { applyNpcFaceTile } from "./sync/NpcFaceTile.js";
import { NpcUpdateDecoder } from "./sync/NpcUpdateDecoder.js";
import { moveNpc } from "./movement/NpcClientTick.js";
import { updateInteractionRotations } from "./movement/PlayerMovementSync.js";
import { updateClient as updatePlayerClient } from "./ecs/PlayerEcs.js";
import { SoundEffectLoader } from "../rs/audio/SoundEffectLoader.js";
import { AudioVarpController } from "./audio/AudioVarpController.js";
import { MusicSystem } from "./audio/MusicSystem.js";
import { SoundEffectSystem } from "./audio/SoundEffectSystem.js";
import { ClientScriptLoader } from "./cs2/ClientScriptLoader.js";
import { initializeWidgetItemModel } from "../widgets/WidgetItemModel.js";
import { WidgetLoader } from "../widgets/WidgetLoader.js";
import { WidgetManager } from "../widgets/WidgetManager.js";
import { triggeredOpPayload } from "./widgets/widgetActionPayload.js";
import {
    createTransmitCycles, markChatTransmit, markInvTransmit, markStatTransmit, markVarTransmit, markWidgetsLoaded,
} from "./TransmitCycles.js";
import { Cs2Vm, createScriptEvent } from "../rs/cs2/Cs2Vm.js";
import { clearChathead, setNpcHead, setPlayerHeadSelf } from "../rs/cs2/handlers/WidgetOps.js";
import { getAppearance } from "../rs/config/player/PlayerAppearance.js";
import { VarManager } from "../rs/config/vartype/VarManager.js";
import { ChatKeyboard, RESTORE_CHAT_INPUT } from "./widgets/input/ChatKeyboard.js";
import { escapeLeavesSidePanel, prepareWidgetKeyListeners, processWidgetKeyboardInput } from "./widgets/input/widgetKeyboardInput.js";
import { WidgetTransmitProcessor } from "./widgets/WidgetTransmitProcessor.js";
import { BitmapFont, decodeFontMetrics } from "../rs/font/BitmapFont.js";
import { getLevelForXp, SkillId } from "../rs/skill/skills.js";
import { countTextLines, measureParagraphWidth } from "../widgets/components/TextRenderer.js";

const spawnDirection = [6, 5, 3, 0, 1, 2, 4, 7];
export const WELCOME_SCREEN_GROUP_ID = 378;
export const COMBAT_OPTIONS_GROUP_ID = 593;
export const AUTOCAST_GROUP_ID = 201;
export const INVENTORY_GROUP_ID = 149;
export const EQUIPMENT_SIDE_GROUP_ID = 85;
export const BACKPACK_INVENTORY_ID = 93;
export const RESIZABLE_GAMEFRAME_GROUP_ID = 161;
export const MOUSEOVER_COMPONENT = (RESIZABLE_GAMEFRAME_GROUP_ID << 16) | 37;
export const SIDE_MENU_UID = (RESIZABLE_GAMEFRAME_GROUP_ID << 16) | 97;
const MINIMAP_STATE = 6719;
const TOPLEVEL_TEMP = 1021;
const VARP_WILDERNESS_STATISTICS = 1105;
const VARP_COM_MODE = 43;
const VARP_LASTCASTSPELL = 108;
const COM_MODE_AUTOCAST = 4;
export const INVENTORY_PANE = (RESIZABLE_GAMEFRAME_GROUP_ID << 16) | 79;
const DEFAULT_DISPLAY_ENUM = 1130;
const VARBIT_POPOUT_OPEN = 13090;
const VARBIT_POPOUT_PANEL_DESKTOP_DISABLED = 13982;
const TAB_SWITCH_SCRIPT = 914;
const TAB_OPEN_SCRIPT = 71;
const INVENTORY_TAB = 3;
const VARC_TOPLEVEL_PANEL = 171;
const CLIENT_SETUP_ONLOGIN = 876;
const VARBIT_HOTKEY_CANNOT_CLOSE_SIDEPANEL = 4611;
const CLIENT_TICK_MS = 20;
const VARP_CHAT_FILTER_ASSIST = 1055;
const SHIFT_CLICK_SETUP_SCRIPT = 7431;

function inventorySignature(items) {
    return Array.from(items, item => `${item?.itemId ?? -1}:${item?.count ?? 0}`).join(",");
}

async function loadGroup(fetchGroup, index, id) {
    const bytes = await fetchGroup(index, id);
    if (!canUseSharedArrayBuffer()) return bytes;
    const shared = new Uint8Array(new SharedArrayBuffer(bytes.byteLength));
    shared.set(bytes);
    return shared;
}

const DEFAULT_RENDER_DISTANCE = 25;

const GAMEOPTION_REMOVE_ROOF = 1;

export class OsrsClient {
    clientPlugins = new ClientPluginManager();
    roofsHidden = true;

    setRoofsHidden(hidden) {
        if (this.roofsHidden === hidden) return;
        this.roofsHidden = hidden;
        this.worldRenderer?.invalidateRoofState?.();
        this.widgetManager?.invalidateWidgetRender();
    }

    applyRoofSettingVars(vars) {
        if (!vars?.varBitTypeLoader) return;
        const override = vars.getVarbit(VARBIT_ROOF_REMOVAL_OVERRIDE);
        this.setRoofsHidden(override > 0 ? override === 2 : vars.getVarbit(VARBIT_ROOF_REMOVAL) === 1);
    }

    expandedMapLoading = 0;
    renderDistance = DEFAULT_RENDER_DISTANCE;
    lodDistance = DEFAULT_RENDER_DISTANCE - 2;
    constructor(npcEcs = new NpcEcs(), {
        rendererType, startRuneLite = false, getPlayerPosition, getWidgetViewport,
        getOpenMenu, onWidgetRootChanged, onWidgetRender, onMinimapRender,
    } = {}) {
        this.stateMachine = new GameStateMachine();
        this.deviceOptions = new Map([
            [DEVICE_OPTION_FOREGROUND_FPS, loadDeviceOption(DEVICE_OPTION_FOREGROUND_FPS) || DEFAULT_FOREGROUND_FPS],
            [DEVICE_OPTION_BACKGROUND_FPS, loadDeviceOption(DEVICE_OPTION_BACKGROUND_FPS) || DEFAULT_BACKGROUND_FPS],
            [DEVICE_OPTION_FULLSCREEN, loadDeviceOption(DEVICE_OPTION_FULLSCREEN)],
            [DEVICE_OPTION_AFK_MINUTES, loadDeviceOption(DEVICE_OPTION_AFK_MINUTES)],
            [DEVICE_OPTION_SCREEN_BRIGHTNESS, loadScreenBrightness()],
        ]);
        this.targetFps = foregroundFpsCap(this.deviceOptions.get(DEVICE_OPTION_FOREGROUND_FPS)) ?? 0;
        this.backgroundFpsLimit = foregroundFpsCap(this.deviceOptions.get(DEVICE_OPTION_BACKGROUND_FPS)) ?? 30;
        this.brightness = gammaFromScreenBrightness(this.deviceOptions.get(DEVICE_OPTION_SCREEN_BRIGHTNESS));
        setPaletteBrightness(this.brightness);
        this.workerPalette = new WorkerPaletteSync(
            gamma => this.workerPool?.setPaletteBrightness(gamma) ?? Promise.resolve(),
            () => {
                // Keep complete visible floors while the new palette is rasterised.
                this.worldRenderer?.clearMinimapSources();
                this.staleMinimapPalette = new Set(this.minimapFloors.values());
                this.onMinimapRender?.(true);
                this.worldMap?.imageCache?.clearWorldMapImages();
                this.onMapPaletteChanged?.();
            },
        );
        this.getWidgetViewport = getWidgetViewport;
        this.getOpenMenu = getOpenMenu;
        this.getPlayerPosition = getPlayerPosition;
        this.onWidgetRootChanged = onWidgetRootChanged;
        this.onWidgetRender = onWidgetRender;
        this.onMinimapRender = onMinimapRender;
        this.resetSession(npcEcs);
        if (rendererType !== undefined) this.worldRenderer = createRenderer(rendererType, this);
        if (startRuneLite) {
            this.sidebar = new SidebarStore(createBrowserSidebarPersistence("osrs.sidebar.v1"));
            this.runeLite = RuneLite.start(this);
        }
    }

    replacedWorldEntities = new Map();

    resetSession(npcEcs = new NpcEcs()) {
        clearHintArrow();
        this.soundEffectSystem?.clear();
        this.resetWidgetSession();
        this.clientState = new ClientState();
        this.clearLocUpdates();
        this.setSceneryVars({});
        this.npcEcs = npcEcs;
        this.npcDecoders = new Map();
        for (const id of this.activeWorldEntityIds ?? []) this.worldRenderer?.clearWorldEntityLocs(id);
        for (const id of this.replacedWorldEntities.keys()) this.worldRenderer?.clearWorldEntityLocs(id);
        this.replacedWorldEntities.clear();
        this.worldViewManager = new WorldViewManager();
        this.interactionModes = new InteractionModes();
        this.activeWorldEntityIds = [];
        this.npcTypes = new Map();
        this.groundItems = new GroundItemStore();
        this.visiblePlayers = new Map();
        this.chatContacts = undefined;
        this.optionChatVarp = undefined;
        this.localPlayerCombatLevel = 3;
    }

    resetWidgetSession() {
        this.stopClientTickLoop();
        this.varcPersistence?.writeVarcs();
        this.worldMap?.imageCache?.clearWorldMapImages();
        this.widgetManager?.clear();
        this.gamemodeContentStore = new GamemodeContentStore();
        this.serverRootInterface = -1;
        this.cs2Session = Symbol();
        this.cameraViewport = new CameraViewport();
        this.widgetPacketQueue = Promise.resolve();
        this.pendingWidgetPacket = undefined;
        this.chatHistory = new ChatHistoryStore(
            () => this.cs2Vm?.getClientClock() ?? Math.floor(performance.now() / 20),
            () => markChatTransmit(this.transmitCycles),
        );
        this.promptId = undefined;
        this.widgetInventories = new Map();
        this.widgetInventorySizes = new Map();
        this.confirmedBackpack = [];
        this.clientState?.clearItemSelection();
        if (this.clientState) this.clientState.shiftClickDrop = false;
        this.pendingInventoryMovePredictions = [];
        this.widgetStats = new Map();
        this.runEnergyUnits = 10000;
        this.playerWeight = 0;
        this.widgetListenerErrors = new Set();
        this.nativeCombatMode = 0;
        this.minimapZoom = 4;
        this.minimapIconZoomLimit = 2;
        this.minimenuBlockModes = [];
        this.minimapZoomEnabled = false;
        this.widgetPointer = undefined;
        this.menuActiveSimpleEntries = [];
        this.menuHoverSignature = "";
        this.mouseFollowingTimerWork = undefined;
        this.resetTransmitCycles();
        if (this.cs2Vm) {
            // A pending JS5 listener belongs to the old session, including its batch and notifications.
            this.chatKeyboard = new ChatKeyboard(this);
            this.cs2Vm = new Cs2Vm({
                ...this.cs2Vm.context,
                cameraViewport: this.cameraViewport,
                varManager: this.createVarManager(this.cs2Types?.varBitTypeLoader ?? this.varBitTypeLoader),
            });
            this.cs2Vm.onVarpChange = id => markVarTransmit(this.transmitCycles, id);
        }
    }

    getSpriteCache(manifest) {
        if (this.spriteCacheManifest === manifest) return this.spriteCache;
        this.spriteCacheManifest = manifest;
        this.spriteCache = manifest?.spriteNames && manifest.indices?.[8] && manifest.indices[13] && {
            sprites: this.createCacheIndex(manifest, 8, manifest.spriteNames),
            fonts: this.createCacheIndex(manifest, 13),
        };
        return this.spriteCache;
    }

    prepareLoginScreen(loginRenderer) {
        this.loginRenderer = loginRenderer;
        this.stateMachine.subscribe(({to}) => {
            if (to === GameState.LOGIN_SCREEN) {
                this.startClientTickLoop();
                this.scheduleLoginMusicStart(100);
            }
            else if (to !== GameState.LOADING) {
                clearTimeout(this.loginMusicStartTimer);
                this.musicSystem?.stop();
            }
        });
    }

    setTitleMusicDisabled(disabled) {
        if (disabled) this.musicSystem?.stop();
        else this.scheduleLoginMusicStart(0);
    }

    scheduleLoginMusicStart(delay) {
        clearTimeout(this.loginMusicStartTimer);
        this.loginMusicStartTimer = setTimeout(() => {
            if (this.stateMachine.getState() === GameState.LOGIN_SCREEN && !this.loginRenderer.titleMusicDisabled) {
                void this.musicSystem?.playLoginMusic().catch(error => console.warn("Could not start title music", error));
            }
        }, delay);
    }

    // Finish decoding before the first floor can be presented. The atlas
    // lives with the cache and never crosses a worker boundary.
    async loadMapScenes(manifest) {
        this.graphicsDefaults = manifest.indices?.[17]
            ? await GraphicsDefaults.load(this.createCacheIndex(manifest, 17)) : undefined;
        this.mapScenes = manifest.indices?.[8] ? await SpriteLoader.loadMapScenes(
            this.createCacheIndex(manifest, 8), this.graphicsDefaults) : undefined;
    }

    async runPhasedLoading(manifest, showPhase, prepareWidgets) {
        const login = this.loginRenderer;
        const cache = this.getSpriteCache(manifest);
        if (!cache) throw new Error("The cache's sprite and font indices are required for the title screen.");
        await showPhase(5, "Loading title…");
        await login.loadTitleBackground(manifest, this.fetchGroup);
        await showPhase(15, "Loading logo…");
        await login.loadLogoImage(cache);
        await showPhase(25, "Loading sprites…");
        await this.loadMapScenes(manifest);
        await login.loadTitleSprites(cache, this.graphicsDefaults?.flamePalettes);
        await showPhase(35, "Loading fonts…");
        await login.loadFonts(cache);

        const result = await this.prepareCache(manifest, showPhase);
        await showPhase(90, "Preparing interface…");
        this.initWidgetManager(this.loaderFactory);
        this.startClientTickLoop();
        await this.worldRenderer.initCache();
        await this.initCacheDependent(cache);
        prepareWidgets();

        await showPhase(95, "Loading overlays…");
        await this.worldRenderer.initOverlays();
        this.stateMachine.transition(GameState.LOGIN_SCREEN);
        login.show("title");
        return result;
    }

    setSceneryVars(vars) {
        this.varManager = VarManager.fromSceneryVars(vars);
        this.worldMap?.setVars(vars);
    }

    static MAX_MINIMAP_FLOORS = 128;
    static MAX_MINIMAP_FLOORS_MOBILE = 64;
    minimapFloors = new Map();
    staleMinimapPalette = new Set();

    getMinimapFloorKey(mapX, mapY, level = 0) {
        return getMapPlaneId(mapX | 0, mapY | 0, level);
    }

    getMinimapFloor(mapX, mapY, level = 0) {
        if (mapX < 0 || mapX > 255 || mapY < 0 || mapY > 255) return;
        const key = this.getMinimapFloorKey(mapX, mapY, level);
        const floor = this.minimapFloors.get(key);
        if (floor) {
            // Keep access order in the map so the oldest entry is first.
            this.minimapFloors.delete(key);
            this.minimapFloors.set(key, floor);
        }
        if (!floor || this.staleMinimapPalette.has(floor)) {
            void this.worldRenderer?.requestMinimapFloor(mapX, mapY, level);
        }
        return floor;
    }

    updateMinimapLayer(mapX, mapY, level, layer) {
        const floor = this.minimapFloors.get(this.getMinimapFloorKey(mapX, mapY, level));
        if (!floor) return;
        const previous = floor.layer;
        const same = (a, b) => a.length === b.length && a.every((value, i) => value === b[i]);
        if (same(previous.sprites, layer.sprites)) layer.sprites = previous.sprites;
        if (same(previous.walls, layer.walls)) layer.walls = previous.walls;
        floor.layer = layer;
    }

    setMinimapFloor(mapX, mapY, terrain, level, layer) {
        const key = this.getMinimapFloorKey(mapX, mapY, level);
        this.releaseMinimapFloor(key);
        this.minimapFloors.set(key, {terrain, layer});
        const limit = isTouchDevice ? OsrsClient.MAX_MINIMAP_FLOORS_MOBILE : OsrsClient.MAX_MINIMAP_FLOORS;
        globalThis.sceneProbe?.event("minimap", {key: [mapX, mapY].join(","), level, live: this.minimapFloors.size});
        if (this.minimapFloors.size > limit) this.releaseMinimapFloor(this.minimapFloors.keys().next().value);
    }

    releaseMinimapFloor(key) {
        const floor = this.minimapFloors.get(key);
        if (!floor) return;
        this.staleMinimapPalette.delete(floor);
        this.minimapFloors.delete(key);
    }

    releaseMinimapFloors(mapX, mapY) {
        for (let level = 0; level < 4; level++) {
            this.releaseMinimapFloor(this.getMinimapFloorKey(mapX, mapY, level));
        }
    }

    clearMinimapFloors() {
        this.worldRenderer?.clearMinimapSources();
        this.worldRenderer?.widgetsOverlay?.minimap?.clearScenery?.();
        for (const key of this.minimapFloors.keys()) this.releaseMinimapFloor(key);
    }

    setMinimapZoom(zoom) {
        this.minimapZoom = Math.max(2, Math.min(8, zoom));
        this.onMinimapRender?.();
    }

    applyMinimapWheelZoom(notches) {
        this.setMinimapZoom((this.minimapZoom ?? 4) - notches * 0.25);
    }

    async initCache(manifest, worker, {renderer, showPhase, prepareWidgets, loadedCache} = {}) {
        this.manifest = manifest;
        if (renderer) {
            renderer.osrsClient = this;
            this.worldRenderer = renderer;
        }
        if (!worker) worker = RenderDataWorkerPool.create(getPerformancePolicy().workerCount);
        this.workerPool = worker;
        this.stateMachine.transition(GameState.LOADING);
        this.initCacheSystem(loadedCache);
        const workerReady = this.initWorkerCache(manifest);
        void workerReady.catch(() => {}); // Title assets can fail before the config phase awaits this.
        this.workerCacheReady = workerReady;
        try {
            if (showPhase && this.loginRenderer) return await this.runPhasedLoading(manifest, showPhase, prepareWidgets);
            await this.loadMapScenes(manifest);
            const result = await this.prepareCache(manifest);
            if (manifest.indices?.[3] && manifest.indices[12]) {
                this.initWidgetManager(this.loaderFactory);
                this.initCs2(this.loaderFactory, this.getSpriteCache(manifest));
            }
            return result;
        } catch (error) {
            this.js5Coordinator?.close();
            this.unsubscribeDat2Chunks?.();
            this.workerPool.terminate?.();
            this.worldRenderer?.disposeStartup?.();
            this.stopClientTickLoop();
            this.stateMachine.transition(GameState.ERROR);
            throw error;
        }
    }

    initCacheSystem(loadedCache) {
        this.js5Coordinator?.close();
        this.unsubscribeDat2Chunks?.();
        this.js5Coordinator = this.unsubscribeDat2Chunks = undefined;
        this.loadedCache = loadedCache;
        this.js5 = undefined;
        this.fetchGroup = CacheIndex.fetchGroup;
        if (!loadedCache?.files) return;

        const {files, sparse} = loadedCache;
        const presence = sparse && new PresenceBitset(sparse.presenceBits);
        const store = CacheSystem.fromFiles(files, presence, sparse?.dat2).getStore();
        if (sparse) {
            const js5 = new Js5RangeClient(sparse.dat2Url, store, sparse.dat2Version);
            const persistence = getSparsePersistence(loadedCache);
            if (persistence) {
                js5.readStored = (start, length) => persistence.read(start, length);
                js5.onFetched((start, bytes) => persistence.queue(start, bytes.byteLength));
            }
            if (sparse.fetchChannel) {
                const coordinator = this.js5Coordinator = new BroadcastChannel(sparse.fetchChannel);
                coordinator.onmessage = ({data}) => {
                    if (!isJs5CoordinatorMessage(data) || data.type !== "request") return;
                    const {indexId, archiveId} = data;
                    void js5.requestGroup(indexId, archiveId, false).then(() => {
                        const override = store.getOverride(indexId, archiveId);
                        coordinator.postMessage({type: "complete", indexId, archiveId, override});
                    }, error => {
                        coordinator.postMessage({type: "failed", indexId, archiveId, error: error.message});
                    }).catch(() => {}); // A cache replacement may have closed the coordinator.
                };
                this.unsubscribeDat2Chunks = sparse.dat2.onChunk((index, chunk) =>
                    this.workerPool.addCacheChunk(index, chunk));
            }
            this.js5 = js5;
        }
        const js5 = this.js5;
        this.fetchGroup = (index, group) => CacheIndex.read(index, group, store, js5);
    }

    createCacheIndex(manifest, id, names) {
        return new CacheIndex(id, manifest.indices[id], undefined, names, this.fetchGroup);
    }

    startSparsePrefetchWhenSceneReady() {
        if (!this.loadedCache?.sparse) return;
        clearTimeout(this.sparsePrefetchTimer);
        const waitForIdle = () => {
            if (this.stateMachine.getState() !== GameState.LOGGED_IN) return;
            if (this.worldRenderer.worldImageMasked || !this.worldRenderer.mapManager?.isSceneReady()) {
                this.sparsePrefetchTimer = setTimeout(waitForIdle, 100);
                return;
            }
            startSparsePrefetch(this.loadedCache);
        };
        this.sparsePrefetchTimer = setTimeout(waitForIdle, 0);
    }

    async initWorkerCache(manifest) {
        this.workerPalette.seed(this.brightness);
        await this.workerPool.setPaletteBrightness?.(this.brightness);
        const {indices} = manifest;
        if (!indices) {
            await this.workerPool.initCache();
            return;
        }
        const [sequenceBytes, npcBytes, textureBytes] = await Promise.all([
            loadGroup(this.fetchGroup, 2, 12), loadGroup(this.fetchGroup, 2, 9), loadGroup(this.fetchGroup, 9, 0),
        ]);
        const groups = {9: npcBytes, 12: sequenceBytes, textureBytes};
        const definitions = Archive.decode(indices[9][0], textureBytes);
        manifest.transparentTextureIds = SpriteTextureLoader.getTransparentTextureIds(definitions);
        const {files, sparse} = this.loadedCache ?? {};
        await this.workerPool.initCache(indices, [], manifest.transparentTextureIds, groups, files && {files, sparse});
        return groups;
    }

    async prepareCache(manifest, showPhase = () => {}) {
        const {indices} = manifest;
        const worker = this.workerPool;
        await showPhase(45, "Loading config…");
        const groups = await this.workerCacheReady;
        const factory = this.loaderFactory = indices && new Dat2CacheLoaderFactory(indices, groups, this.fetchGroup);
        const [sequences, npcTypeLoader, worldEntityTypeLoader] = factory ? await Promise.all([
            factory.getSeqTypeLoader().init(), factory.getNpcTypeLoader().init(), factory.getWorldEntityTypeLoader(),
        ]) : [];
        if (factory) {
            this.locTypeLoader = factory.getLocTypeLoader();
            await this.locTypeLoader.init();
            this.worldEntityTypeLoader = worldEntityTypeLoader;
            this.npcTypeLoader = npcTypeLoader;
            this.objTypeLoader = factory.getObjTypeLoader();
            this.idkTypeLoader = factory.getIdkTypeLoader();
            this.spotAnimTypeLoader = factory.getSpotAnimTypeLoader();
            this.modelLoader = factory.getModelLoader();
            this.textureLoader = factory.getTextureLoader();
            this.seqTypeLoader = sequences;
            this.seqFrameLoader = factory.getSeqFrameLoader();
            this.skeletalSeqLoader = factory.getSkeletalSeqLoader();
            this.cacheAnimationLoaders = {
                seqFrameLoader: this.seqFrameLoader, skeletalSeqLoader: this.skeletalSeqLoader,
            };
        }
        this.configGroups = groups;
        this.animationIndices = indices;

        await showPhase(55, "Loading sounds…");
        if (indices?.[4]) this.soundEffectSystem = new SoundEffectSystem(new SoundEffectLoader(this.createCacheIndex(manifest, 4)));

        if (this.loginRenderer && indices?.[6] && indices[14] && indices[15]) {
            this.musicSystem = new MusicSystem({
                tracks: this.createCacheIndex(manifest, 6, manifest.musicNames),
                effects: this.createCacheIndex(manifest, 4),
                samples: this.createCacheIndex(manifest, 14),
                patches: this.createCacheIndex(manifest, 15),
            });
        }
        this.audioVarp = new AudioVarpController(this.musicSystem, this.soundEffectSystem);
        this.audioVarp.applyMasterVolume();

        await showPhase(65, "Loading variables…");
        if (this.loginRenderer && factory) {
            [this.varBitTypeLoader, this.varcIntTypeLoader] = await Promise.all([
                factory.getVarBitTypeLoader(), factory.getVarcIntTypeLoader(),
            ]);
            this.varcPersistence ??= new VarcPersistence(() => this.cs2Vm?.varManager);
            this.varcPersistence.bindPageLifecycle();
            this.clientVars = this.createVarManager(this.varBitTypeLoader);
        }

        await showPhase(75, "Loading maps…");
        this.mapFileIndex = manifest.source === "cache" && indices?.[5]
            ? factory.getMapFileLoader().mapFileIndex : undefined;
        this.worldMap = new WorldMapController(indices?.[19] && this.createCacheIndex(manifest, 19),
            () => {
                this.widgetManager?.invalidateWidgetRender(this.widgetManager.getWidgetByUid(WORLD_MAP_TARGET_UID));
                this.onWidgetRender?.();
            });
        if (factory) this.worldMap.mapElementTypeLoader = new ArchiveMapElementTypeLoader(factory.configIndex);
        await this.worldMap.load();
        this.worldMap.initArchiveRenderer(indices?.[18] && indices[19] && indices[20] ? worker : undefined);

        this.rendererAssets = manifest.source === "cache" && indices ? {
            textureIds: indices[9][0], textureSize: 128,
            avatar: await worker.queueLoad("default-avatar", {}),
        } : undefined;
        const hasNpcModel = npcTypeLoader && (id => npcTypeHasModel(npcTypeLoader.load(id)));
        return {seqTypeLoader: sequences, hasNpcModel, npcTypeLoader};
    }

    async initCacheDependent(spriteCache) {
        this.initCs2(this.loaderFactory, spriteCache);
        const [, repository] = await Promise.all([
            this.prepareCs2Types(), this.loaderFactory.getDbRepository(),
        ]);
        this.cs2Vm.context.dbRepository = repository;
    }

    initWidgetManager(factory) {
        const widgetManager = this.widgetManager = new WidgetManager(new WidgetLoader(factory.createIndex(3)));
        widgetManager.compassSpriteId = this.graphicsDefaults?.compass ?? -1;
        widgetManager.scrollbarSpriteArchiveId = this.graphicsDefaults?.scrollBars ?? -1;
        this.clientScripts = new ClientScriptLoader(factory.createIndex(12), widgetManager);
        this.initWidgetTransmitProcessor();
    }

    resetTransmitCycles() {
        this.transmitCycles = createTransmitCycles();
        this.scriptEvents = [];
        this.scriptEvents2 = [];
        this.scriptEvents3 = [];
        this.widgetTransmitProcessor?.clear();
    }

    initWidgetTransmitProcessor() {
        this.widgetManager.onWidgetsLoaded = () => markWidgetsLoaded(this.transmitCycles);
        this.widgetTransmitProcessor = new WidgetTransmitProcessor({
            getWidgetManager: () => this.widgetManager,
            getTransmitCycles: () => this.transmitCycles,
            queueScriptEvent: (event, priority) => this.queueScriptEvent(event, priority),
            executeScriptListener: (...args) => this.runWidgetListener(...args),
            isSceneHeld: () => this.worldRenderer?.sceneFrameHold?.isHolding,
        });
    }

    toggleDisplayFps() {
        if (this.runeLite) toggleDisplayFps(this.runeLite.configManager);
    }

    initCs2(factory, spriteCache) {
        this.chatKeyboard = new ChatKeyboard(this);
        const widgetManager = this.widgetManager;
        const fonts = new Map();
        for (const [id, font] of this.loginRenderer?.fonts ?? []) {
            fonts.set(id, decodeFontMetrics(font.metrics, font.glyphs));
        }
        const loadFonts = async ids => {
            if (!spriteCache) return;
            await Promise.all([...ids].map(async id => {
                if (fonts.has(id)) return;
                const font = await BitmapFont.tryLoad(spriteCache, id);
                if (font) fonts.set(id, decodeFontMetrics(font.metrics, font.glyphs));
            }));
        };
        this.prepareMouseOverFonts = () => loadFonts([494, 495, 496]);
        this.cs2Vm = new Cs2Vm({
            widgetManager,
            loadScript: id => this.clientScripts.load(id),
            onScriptPre: (id, caller) => this.chatKeyboard.scriptStarted(id, caller),
            onScriptFinished: id => this.chatKeyboard.scriptFinished(id),
            getEnumOverride: id => this.gamemodeContentStore.getEnumOverride(id),
            getDeviceOption: id => id === DEVICE_OPTION_INTERFACE_SCALING
                ? getOsrsInterfaceScalingPercent(this.isMobileUiZoom()) : this.deviceOptions.get(id) ?? 0,
            setDeviceOption: (id, value) => this.setDeviceOption(id, value),
            varManager: this.clientVars ?? this.createVarManager(),
            getInventory: id => this.widgetInventories.get(id),
            getInventorySize: id => this.widgetInventorySizes.get(id),
            getStat: id => this.widgetStats.get(id),
            getRunEnergy: () => this.runEnergyUnits,
            getWeight: () => this.playerWeight,
            toggleDisplayFps: () => this.toggleDisplayFps(),
            sendChat: (...args) => this.sendChat?.(...args),
            sendChatFilter: (...args) => this.sendChatFilter?.(...args),
            getChatContacts: () => this.chatContacts,
            sendIfClose: () => this.closeModal?.(),
            executeScriptListener: this.executeScriptListener.bind(this),
            sendWidgetOp: (widget, opIndex) => {
                const payload = triggeredOpPayload(widgetManager, widget, opIndex);
                if (payload) this.sendWidgetAction?.(payload, widgetManager.groups.get(payload.groupId)?.mountId);
            },
            sendResumeCountDialog: amount => {
                this.sendResumeCountDialog?.(amount, this.promptId);
                this.promptId = undefined;
            },
            sendResumeNameDialog: name => this.sendResumeNameDialog?.(name),
            sendResumePauseButton: (uid, slot) => {
                if (this.sendResumePauseButton?.(uid, slot)) {
                    this.resumePauseButtonSequence = (this.resumePauseButtonSequence ?? 0) + 1;
                }
            },
            requestLogout: () => this.requestLogout?.(),
            getChatHistory: () => this.chatHistory,
            isKeyHeld: key => key === 81 ? this.worldRenderer?.inputManager?.isShiftDown() :
                key === 82 && !!this.widgetKeyControlDown,
            onIfTriggerOpLocal: (...args) => this.sendIfTriggerOpLocal?.(...args),
            worldMapState: this.worldMap?.worldMapState,
            mapElementTypeLoader: this.worldMap?.mapElementTypeLoader,
            getPlayerPlane: () => this.getPlayerPosition?.()?.level,
            getPlayerLocalX: () => this.getPlayerPosition?.()?.x,
            getPlayerLocalY: () => this.getPlayerPosition?.()?.z,
            getLocalPlayerName: () => this.localPlayerName,
            getPlayerPosition: this.getPlayerPosition,
            setDragSource: (...args) => this.widgetInteraction?.setDragSource(...args),
            getWidgetPointer: () => this.widgetPointer,
            getMinMenuSnapshot: () => minMenuSnapshot(this),
            isMinMenuOpen: () => !!this.getOpenMenu?.(),
            cameraViewport: this.cameraViewport,
            getCameraAngles: () => this.renderer?.getCameraAngles(),
            setCameraAngles: (pitch, yaw) => this.renderer?.setCameraAngles(pitch, yaw),
            getMinimapZoom: () => this.minimapZoom ?? 4,
            setMinimapZoom: zoom => { if (this.minimapZoomEnabled) this.setMinimapZoom(zoom); },
            setMinimapIconZoomLimit: limit => { this.minimapIconZoomLimit = limit; },
            setMinimenuBlockMode: (block, mode) => { this.minimenuBlockModes[block] = mode; },
            setMinimapZoomable: enabled => {
                this.minimapZoomEnabled = enabled;
                this.setMinimapZoom(4);
            },
            getRoofsHidden: () => this.roofsHidden,
            setRoofsHidden: hidden => this.setRoofsHidden(hidden),
            setGameOption: (id, value) => {
                if (id === GAMEOPTION_REMOVE_ROOF) this.setRoofsHidden(value === 1);
            },
            setShiftClickDrop: enabled => { this.clientState.shiftClickDrop = enabled; },
            countTextLines: (text, fontId, width) => countTextLines(text, fonts.get(fontId), width),
            measureParagraphWidth: (text, fontId, width) => measureParagraphWidth(text, fonts.get(fontId), width),
            getClientClock: () => Math.floor(performance.now() / 20),
            playSoundEffect: (soundId, delay, repeats) =>
                void this.soundEffectSystem?.playSoundEffect(soundId, {delay, loops: repeats + 1}, performance.now()),
        });
        this.cs2Vm.onVarpChange = id => markVarTransmit(this.transmitCycles, id);
        this.cs2Types = undefined;
        this.cs2TypeRequest = undefined;
        this.cs2Factory = factory;
        widgetManager.prepareOnLoad = async widgets => {
            const scriptIds = [...widgets.values()].map(widget => widget.onLoad?.[0]).filter(id => id > 0);
            if (!scriptIds.length) return new Map();
            const groupId = widgets.values().next().value?.groupId;
            const request = widgetManager.rootRequest;
            const [, scripts, repository] = await Promise.all([
                this.prepareCs2Types(), this.clientScripts.prepareScripts(scriptIds, groupId), factory.getDbRepository(),
            ]);
            if (request !== widgetManager.rootRequest) return;
            this.cs2Vm.context.dbRepository = repository;
            if (spriteCache) {
                const ids = new Set([...widgets.values()].map(widget => widget.fontId).filter(id => id >= 0));
                await loadFonts(ids.add(494).add(495).add(496));
            }
            return scripts;
        };
        widgetManager.onLoadListener = (_id, widget) => this.executeWidgetOnLoad(widget);
        widgetManager.onResizeListener = (_, widget) =>
            this.runWidgetListener(widget, widget.onResize, undefined, undefined, "onResize");
        widgetManager.onDialogAbortInvoker = widget =>
            this.runWidgetListener(widget, widget.onDialogAbort, undefined, undefined, "onDialogAbort");
        widgetManager.onSubChangeListener = (_, widget) =>
            this.runWidgetListener(widget, widget.onSubChange, undefined, undefined, "onSubChange");
        widgetManager.onInterfaceClose = groupId => this.chatKeyboard.onInterfaceClosed(groupId);
    }

    isMobileUiZoom() {
        return isMobileClient(this.widgetManager?.rootInterface) || this.cs2Vm?.varManager.getVarbit(6352) === 1;
    }

    setDeviceOption(id, value) {
        this.deviceOptions.set(id, value);
        switch (id) {
            case DEVICE_OPTION_INTERFACE_SCALING: {
                const mobile = this.isMobileUiZoom();
                const previous = getOsrsInterfaceScalingPercent(mobile);
                setOsrsInterfaceScalingPercent(value, mobile);
                if (previous !== getOsrsInterfaceScalingPercent(mobile)) this.onInterfaceScalingChanged?.();
                break;
            }
            case DEVICE_OPTION_FOREGROUND_FPS:
            case DEVICE_OPTION_BACKGROUND_FPS: {
                const cap = foregroundFpsCap(value);
                if (cap === null) return;
                if (id === DEVICE_OPTION_FOREGROUND_FPS) this.targetFps = cap;
                else this.backgroundFpsLimit = cap;
                saveDeviceOption(id, value);
                break;
            }
            case DEVICE_OPTION_VIEW_DISTANCE:
                if (viewDistanceChosen(this.cs2Vm.runningScriptIds())) {
                    chooseViewDistance(this.runeLite?.configManager, value);
                }
                break;
            case DEVICE_OPTION_AFK_MINUTES:
                this.worldRenderer?.inputManager?.setIdleLogoutMinutes(value);
                saveDeviceOption(id, value);
                break;
            case DEVICE_OPTION_FULLSCREEN:
                saveDeviceOption(id, value);
                this.applyFullscreen(value);
                break;
            case DEVICE_OPTION_SCREEN_BRIGHTNESS: {
                const brightness = normalizeScreenBrightness(value);
                this.deviceOptions.set(id, brightness);
                this.brightness = gammaFromScreenBrightness(brightness);
                saveScreenBrightness(brightness);
                if (setPaletteBrightness(this.brightness)) this.onPaletteChanged?.();
                this.workerPalette.request(this.brightness);
                break;
            }
        }
    }

    bindFullscreen() {
        document.addEventListener("fullscreenchange", () => {
            if (document.fullscreenElement || this.deviceOptions.get(DEVICE_OPTION_FULLSCREEN) !== 1) return;
            this.deviceOptions.set(DEVICE_OPTION_FULLSCREEN, 0);
            saveDeviceOption(DEVICE_OPTION_FULLSCREEN, 0);
        });
        if (this.deviceOptions.get(DEVICE_OPTION_FULLSCREEN) === 1) {
            window.addEventListener("pointerdown", () => {
                queueMicrotask(() => this.applyFullscreen(this.deviceOptions.get(DEVICE_OPTION_FULLSCREEN)));
            }, {capture: true, once: true});
        }
    }

    applyFullscreen(value) {
        if (typeof document === "undefined") return;
        const action = fullscreenChange(value, !!document.fullscreenElement);
        if (action === "enter") void document.documentElement.requestFullscreen?.().catch(() => {});
        else if (action === "exit") void document.exitFullscreen?.().catch(() => {});
    }

    configureDesktopGameframe() {
        const vars = this.cs2Vm.varManager;
        vars.setVarbit(VARBIT_POPOUT_PANEL_DESKTOP_DISABLED, 1);
        vars.setVarbit(VARBIT_POPOUT_OPEN, 0);
    }

    createVarManager(loader) {
        const varManager = new VarManager(loader, this.varcIntTypeLoader);
        this.varcPersistence?.restoreFromBrowser(varManager);
        if (this.loginRenderer) varManager.setVarp(VARP_SPECIAL_ENERGY, 1000);
        varManager.onVarcChange = id => {
            if (this.cs2Vm?.isRunning?.()) this.cs2Vm.queueVarcChange(id);
            if (varManager.isPersistentVarc(id)) this.varcPersistence?.markVarcsChanged();
        };
        varManager.onVarpChange = id => {
            if (this.cs2Vm?.isRunning?.()) this.cs2Vm.queueVarpChange(id);
            else markVarTransmit(this.transmitCycles, id);
            this.applyRoofSettingVars(varManager);
            if (id === TOPLEVEL_TEMP) this.widgetManager?.setMinimapState(varManager.getVarbit(MINIMAP_STATE));
        };
        this.applyRoofSettingVars(varManager);
        return varManager;
    }

    async prepareCs2Types() {
        if (this.cs2Types) return;
        this.cs2TypeRequest ??= this.cs2Factory.getCs2TypeLoaders().catch(error => {
            this.cs2TypeRequest = undefined;
            throw error;
        });
        const session = this.cs2Session;
        const types = await this.cs2TypeRequest;
        if (session !== this.cs2Session) return;
        this.cs2Types = types;
        Object.assign(this.cs2Vm.context, this.cs2Types);
        this.cs2Vm.varManager.varBitTypeLoader = this.cs2Types.varBitTypeLoader;
        this.applyRoofSettingVars(this.cs2Vm.varManager);
        this.updateCombatLevel();
    }

    updateCombatLevel() {
        if (!this.cs2Vm || !this.widgetStats.size) return;
        const getBase = id => this.widgetStats.get(id)?.baseLevel ?? 1;
        const base = 0.25 * (getBase(SkillId.Defence) + getBase(SkillId.Hitpoints) +
            Math.floor(getBase(SkillId.Prayer) / 2));
        const melee = 0.325 * (getBase(SkillId.Attack) + getBase(SkillId.Strength));
        const range = 0.325 * Math.floor(getBase(SkillId.Ranged) * 1.5);
        const mage = 0.325 * Math.floor(getBase(SkillId.Magic) * 1.5);
        const level = Math.min(126, Math.max(3, Math.floor(base + Math.max(melee, range, mage))));
        this.localPlayerCombatLevel = level;
        this.cs2Vm.varManager.setVarcInt(VARC_COMBAT_LEVEL, level);
        this.cs2Vm.varManager.setVarbit(VARBIT_COMBATLEVEL_TRANSMIT, level);
    }

    queueScriptEvent(event, priority = 0) {
        const group = this.widgetManager.groups.get(event.widget.groupId);
        if (!group) return;
        event.group = group;
        event.mount = group.mountId;
        event.request = this.widgetManager.rootRequest;
        if (priority === 1) this.scriptEvents2.push(event);
        else if (priority === 2) this.scriptEvents3.push(event);
        else this.scriptEvents.push(event);
    }

    isWidgetValid(widget) {
        return widget && !widget.hidden && !widget.isHidden && this.widgetManager.getWidgetByUid(widget.uid) === widget;
    }

    async processScriptEvents() {
        const cycles = this.transmitCycles;
        for (const name of ["scriptEvents2", "scriptEvents3", "scriptEvents"]) {
            const events = this[name];
            if (!events?.length) continue;
            this[name] = [];
            for (const event of events) {
                const {widget, args, group, mount, request, eventType, timerArgsSnapshot} = event;
                if (request !== this.widgetManager.rootRequest || group !== this.widgetManager.groups.get(widget.groupId) ||
                    mount !== group.mountId || !this.isWidgetValid(widget) ||
                    (timerArgsSnapshot && widget.onTimer !== timerArgsSnapshot) ||
                    (eventType && widget[eventType] !== args)) continue;
                const result = this.runWidgetListener(widget, args, event, undefined, eventType);
                if (result instanceof Promise) await result;
                if (cycles !== this.transmitCycles) return;
            }
        }
    }

    executeWidgetOnLoad(widget) {
        return this.runWidgetListener(widget, widget.onLoad, undefined,
            this.widgetManager.groups.get(widget.groupId)?.scripts, "onLoad");
    }

    runWidgetListener(widget, args, eventContext, scripts, eventType) {
        const report = error => {
            const message = `${widget.groupId}:${widget.fileId} listener ${args?.[0]}: ${error.message}`;
            if (!this.widgetListenerErrors.has(message)) {
                this.widgetListenerErrors.add(message);
                console.warn(message);
            }
            return false;
        };
        try {
            const result = this.executeScriptListener(widget, args, eventContext, scripts, eventType);
            return result instanceof Promise ? result.catch(report) : result;
        } catch (error) {
            return report(error);
        }
    }

    executeScriptListener(widget, args, eventContext, scripts, eventType) {
        if (!(args?.[0] > 0) || (eventType && widget[eventType] !== args) ||
            this.widgetManager.getWidgetByUid(widget.uid) !== widget) return false;
        const event = eventContext?.widget === widget && eventContext.args === args
            ? eventContext : createScriptEvent({...eventContext, widget, args, eventType});
        if (scripts?.has(args[0])) return this.cs2Vm.runScriptEvent(event, id => scripts.get(id));
        if (this.clientScripts.isPrepared(args[0])) {
            return this.cs2Vm.runScriptEvent(event, this.cs2Vm.context.loadScript);
        }
        const session = this.cs2Session;
        const cycles = this.transmitCycles;
        const manager = this.widgetManager;
        const request = manager.rootRequest;
        const group = manager.groups?.get(widget.groupId);
        const mount = group?.mountId;
        return this.clientScripts.prepareScripts([args[0]]).then(loaded => {
            if (session !== this.cs2Session || request !== manager.rootRequest ||
                manager.groups?.get(widget.groupId) !== group || group?.mountId !== mount ||
                manager.getWidgetByUid(widget.uid) !== widget || (eventType && widget[eventType] !== args)) return false;
            if (event.group && (cycles !== this.transmitCycles || !this.isWidgetValid(widget))) return false;
            if (eventType === "onTimer" && !manager.isTimerWidgetActive(widget)) return false;
            return this.cs2Vm.runScriptEvent(event, id => loaded.get(id));
        });
    }

    runWidgetScopedClientScript(widgetUid, scriptId, args, scripts) {
        const widget = this.widgetManager.getWidgetByUid(widgetUid);
        if (widget) return this.executeScriptListener(widget, [scriptId, ...args], undefined, scripts);
    }

    async runClientScript(scriptId, args) {
        const session = this.cs2Session;
        const root = this.widgetManager.rootRequest;
        if (!this.cs2Types) await this.prepareCs2Types();
        if (session !== this.cs2Session || root !== this.widgetManager.rootRequest) return false;
        const scripts = this.clientScripts.isPrepared(scriptId)
            ? undefined : await this.clientScripts.prepareScripts([scriptId]);
        if (session !== this.cs2Session || root !== this.widgetManager.rootRequest) return false;
        const ints = [], objects = [], longs = [];
        for (const arg of args) {
            if (typeof arg === "number") ints.push(arg);
            else if (typeof arg === "bigint") longs.push(arg);
            else objects.push(arg);
        }
        const loadScript = scripts ? id => scripts.get(id) : this.cs2Vm.context.loadScript;
        await this.cs2Vm.run(loadScript(scriptId), ints, objects, Cs2Vm.MAX_OPCOUNT, longs, loadScript);
        return true;
    }

    switchToTab(tab, closesOpenTab = true) {
        return closesOpenTab
            ? this.runClientScript(TAB_SWITCH_SCRIPT, [1, DEFAULT_DISPLAY_ENUM, tab])
            : this.runClientScript(TAB_OPEN_SCRIPT, [DEFAULT_DISPLAY_ENUM, tab, 0, 0]);
    }

    handleSidePanelHotkey(event) {
        if (event.key !== "Escape" || event.repeat || this.widgetManager.rootInterface !== RESIZABLE_GAMEFRAME_GROUP_ID ||
            escapeLeavesSidePanel(this)) return;
        const keepsPanelOpen = this.cs2Vm.varManager.getVarbit(VARBIT_HOTKEY_CANNOT_CLOSE_SIDEPANEL) === 1;
        event.preventDefault();
        void this.enqueueWidgetWork(() => this.switchToTab(INVENTORY_TAB, !keepsPanelOpen)).catch(() => {});
    }

    enqueueWidgetWork(work) {
        const session = this.cs2Session;
        const pending = this.widgetPacketQueue.then(async () => {
            if (session !== this.cs2Session) return;
            const root = this.widgetManager?.root;
            const result = await work();
            const manager = this.widgetManager;
            if (session === this.cs2Session && manager?.root && (root !== manager.root ||
                manager.isAnyRootDirty() || manager.preciseDirtyWidgets.size || manager.childRebuilds.size)) {
                this.onWidgetRender?.();
            } else if (session === this.cs2Session && manager?.root) {
                this.worldRenderer?.widgetsOverlay?.updateInteractionRegions();
            }
            return result;
        });
        this.widgetPacketQueue = pending.catch(error => {
            if (session === this.cs2Session) console.warn("Widget update failed", error);
        });
        return pending;
    }

    async handleWidgetPayload(payload) {
        if (payload.action === "inventory_stop_transmit") {
            stopInventoryTransmit(this.widgetInventories, payload.inventoryId, this.transmitCycles);
            if (payload.inventoryId === BACKPACK_INVENTORY_ID) {
                this.pendingInventoryMovePredictions.length = 0;
                this.confirmedBackpack = this.widgetInventories.get(payload.inventoryId) ?? [];
                this.clearItemSelection();
            }
            return;
        }
        const manager = this.widgetManager;
        if (!manager) return;
        if (payload.action === "set_root") {
            this.clearItemSelection();
            this.stopClientTickLoop();
            this.serverRootInterface = payload.groupId;
            const size = this.getWidgetViewport?.();
            if (size) {
                const request = manager.rootRequest;
                const loading = manager.resize(size.width, size.height);
                if (loading instanceof Promise) await loading;
                if (manager.rootRequest !== request) return;
            }
            if (payload.groupId !== WELCOME_SCREEN_GROUP_ID) {
                const session = this.cs2Session;
                await this.prepareCs2Types();
                if (session !== this.cs2Session) return;
                const vars = this.cs2Vm.varManager;
                vars.setVarcInt(170, payload.groupId === 164 ? 1 : payload.groupId === 601 ? 3 : 0);
                if (vars.getVarcInt(VARC_TOPLEVEL_PANEL) <= 0) vars.setVarcInt(VARC_TOPLEVEL_PANEL, INVENTORY_TAB);
                if (payload.groupId !== 601) this.configureDesktopGameframe();
            }
            const root = await manager.setRootInterface(payload.groupId, true, payload.transfers);
            if (!root) return;
            const request = manager.rootRequest;
            root.initializing = true;
            try {
                for (const widget of manager.getAllGroupRoots(root.groupId)) {
                    await manager.triggerOnResize(widget);
                    if (request !== manager.rootRequest) return;
                }
                if (payload.groupId === RESIZABLE_GAMEFRAME_GROUP_ID) await this.runClientScript(SHIFT_CLICK_SETUP_SCRIPT, []);
                if (request !== manager.rootRequest) return;
                await this.widgetTransmitProcessor.triggerInitialVarTransmitForGroup(payload.groupId);
                if (request !== manager.rootRequest) return;
                const inputScripts = [prepareWidgetKeyListeners(root, this.clientScripts)];
                if (root.groupId === RESIZABLE_GAMEFRAME_GROUP_ID) {
                    // toplevel_init installs the stock side-button onOp. TSPS reads it
                    // from its eager script index. Prepare the same scripts for JS5 group reads.
                    inputScripts.push(this.clientScripts.prepareScripts([TAB_SWITCH_SCRIPT, TAB_OPEN_SCRIPT]));
                }
                await Promise.allSettled(inputScripts);
            } finally {
                root.initializing = false;
            }
            if (request === manager.rootRequest) {
                this.onWidgetRootChanged?.(payload.groupId);
                // A fresh gameframe starts ticking with its first mount. A moved
                // frame already has live children and may receive no more opens.
                if (payload.groupId === WELCOME_SCREEN_GROUP_ID || manager.interfaceParents.size) {
                    this.startClientTickLoop();
                }
            }
            return;
        }
        if (payload.action === "open_sub") {
            await this.mountSubInterface(payload);
            return;
        }
        if (payload.action === "close_sub") {
            if (payload.targetUid === WORLD_MAP_TARGET_UID) {
                this.worldMap?.cancelInput();
                this.worldMap?.imageCache?.cancelLoads();
            }
            if (payload.targetUid === INVENTORY_PANE) this.clearItemSelection();
            const close = () => manager.closeSubInterface(payload.targetUid);
            if (!this.widgetTransmitProcessor?.holdServerClose(payload.targetUid, close)) await close();
            return;
        }
        if (payload.action === "trigger_ondialogabort") {
            this.promptId = undefined;
            return manager.triggerOnDialogAbort();
        }
        if (payload.action === "run_script") {
            if (payload.promptId != null) this.promptId = payload.promptId;
            if (payload.scriptId === RESTORE_CHAT_INPUT) return this.chatKeyboard.serverRestore();
            if (manager.rootInterface === RESIZABLE_GAMEFRAME_GROUP_ID && payload.scriptId === CLIENT_SETUP_ONLOGIN) {
                // Login and saved-setting resync run after toplevel_init (901).
                // 876 resets the panel varc without changing the mounted tab.
                const vars = this.cs2Vm.varManager;
                const panel = vars.getVarcInt(VARC_TOPLEVEL_PANEL);
                try {
                    await this.runClientScript(payload.scriptId, payload.args);
                } finally {
                    if (vars.getVarcInt(VARC_TOPLEVEL_PANEL) === -1) {
                        vars.setVarcInt(VARC_TOPLEVEL_PANEL, panel < 0 ? INVENTORY_TAB : panel);
                    }
                }
            } else if (payload.scriptId > 0) {
                await this.runClientScript(payload.scriptId, payload.args);
            }
            return;
        }
        if (payload.action === "set_text" || payload.action === "set_hidden") {
            const request = manager.rootRequest;
            await manager.loadGroupForCs2Lookup(payload.uid >>> 16);
            if (request !== manager.rootRequest) return;
        }
        const widget = manager.getWidgetByUid(payload.uid);
        if (payload.action === "set_text" && widget) {
            if (widget.text === payload.text) return;
            widget.text = payload.text;
            markWidgetInteractionDirty(widget);
            manager.invalidateWidgetContent(widget);
        } else if (payload.action === "set_hidden" && widget) {
            manager.setHidden(widget, payload.hidden);
        } else if (payload.action === "set_animation" && widget) {
            if (widget.sequenceId === payload.animationId && widget.animationId === payload.animationId) return;
            if (widget.sequenceId !== payload.animationId) widget.modelFrame = widget.modelFrameCycle = 0;
            widget.animationId = widget.sequenceId = payload.animationId;
            manager.invalidateWidgetRender(widget);
        } else if (widget && (payload.action === "set_npc_head" || payload.action === "set_player_head")) {
            widget.type = 6;
            if (payload.action === "set_npc_head") setNpcHead(widget, payload.npcId);
            else setPlayerHeadSelf(widget, getAppearance(this.renderer?.localPlayer));
            manager.invalidateWidgetRender(widget);
        } else if (payload.action === "set_item" && widget) {
            if (widget.isNpcChathead || widget.isPlayerChathead) clearChathead(widget);
            markWidgetInteractionDirty(widget);
            widget.itemId = payload.itemId;
            widget.itemQuantity = payload.itemId < 0 ? 0 : Math.max(1, payload.quantity);
            if (widget.type === 5) widget.itemQuantityMode ??= 2;
            else if (payload.itemId < 0) widget.modelId = -1;
            else {
                const loader = this.cs2Types?.objTypeLoader;
                const obj = loader?.load(payload.itemId)?.getCountObj(loader, widget.itemQuantity);
                if (obj) {
                    Object.assign(widget, {type: 6, modelId: obj.model, modelOrthog: true});
                    initializeWidgetItemModel(widget, obj);
                }
            }
            manager.invalidateWidgetRender(widget);
        } else if (payload.action === "set_flags_range") {
            for (let child = payload.fromSlot; child <= payload.toSlot; child++) {
                manager.setWidgetFlagsByKey(payload.uid, child, payload.flags, payload.opMask);
                const target = child < 0 ? widget : widget?.children?.[child];
                if (target) {
                    markWidgetInteractionDirty(target);
                    manager.invalidateWidgetContent(target);
                }
            }
            if (widget) {
                markWidgetInteractionDirty(widget);
                manager.invalidateWidgetContent(widget);
            }
        }
    }

    setWorldMenuEntries(entries) {
        if (!entries.length && !this.menuActiveSimpleEntries.length) return;
        this.menuActiveSimpleEntries = entries;
        const signature = JSON.stringify(entries.map(({option, target, targetType}) => [option, target, targetType]));
        if (this.menuHoverSignature === signature) return;
        this.menuHoverSignature = signature;
        this.runMouseFollowingTimers();
    }

    onShiftChanged() {
        const manager = this.widgetManager;
        // Release the cache's held-key actions before the mouseover script reads them.
        // InputManager also clears Shift on focus loss.
        if (manager?.root && !this.worldRenderer.inputManager.isShiftDown()) {
            void this.enqueueWidgetWork(() => processWidgetKeyboardInput(this, [{keyTyped: 81, keyUp: true}])).catch(() => {});
        }
        const inventory = manager?.getAllGroupRoots(INVENTORY_GROUP_ID)[0];
        if (!inventory) return;
        manager.invalidateWidgetRender(inventory);
        this.runMouseFollowingTimers();
        this.worldRenderer?.scheduleInteractionFrame?.();
    }

    runMouseFollowingTimers() {
        const root = this.widgetManager?.root;
        if (this.mouseFollowingTimerWork || !root?.initialized || root.groupId !== RESIZABLE_GAMEFRAME_GROUP_ID) return;
        const processor = this.widgetTransmitProcessor;
        const shiftDown = this.worldRenderer?.inputManager?.isShiftDown();
        if (!processor.updateMouseFollowingInput(this.widgetPointer, this.menuHoverSignature, this.getOpenMenu?.(), shiftDown)) return;
        const pending = this.enqueueWidgetWork(async () => {
            if (this.widgetManager.root !== root) return;
            const widget = this.widgetManager.getWidgetByUid(MOUSEOVER_COMPONENT);
            if (!this.widgetPointer || !widget) {
                this.onWidgetRender?.();
                return;
            }
            if (!widget.onTimer?.length) {
                // The stock toplevel redraw invokes mouseover_ops. Initialise its
                // timer on the first pointer pass for the currently mounted frame.
                await this.prepareMouseOverFonts();
                if (this.widgetManager.root === root && this.widgetPointer &&
                    this.widgetManager.getWidgetByUid(MOUSEOVER_COMPONENT) === widget) {
                    await this.runClientScript(4725, []);
                }
                return;
            }
            await processor.runMouseFollowingTimers(widget);
        }).catch(() => {}).finally(() => {
            if (this.mouseFollowingTimerWork !== pending) return;
            this.mouseFollowingTimerWork = undefined;
            if (shiftDown !== this.worldRenderer?.inputManager?.isShiftDown()) this.runMouseFollowingTimers();
        });
        this.mouseFollowingTimerWork = pending;
    }

    async mountSubInterface(payload) {
        const manager = this.widgetManager;
        const target = manager.getWidgetByUid(payload.targetUid);
        if (!target || !manager.groups.has(target.groupId)) return;
        const root = manager.root;
        const request = manager.rootRequest;
        const owner = manager.groups.get(target.groupId);
        const mount = owner.mountId;
        const current = () => request === manager.rootRequest && root === manager.root &&
            manager.groups.get(target.groupId) === owner && owner.mountId === mount &&
            manager.getWidgetByUid(target.uid) === target;
        if (target.uid === WORLD_MAP_TARGET_UID && payload.groupId === WORLD_MAP_GROUP_ID) this.worldMap?.cancelInput();
        if (target.uid === INVENTORY_PANE && payload.groupId !== INVENTORY_GROUP_ID) this.clearItemSelection();
        this.widgetTransmitProcessor.onServerOpen(target.uid, payload.groupId);
        const {preScripts = [], postScripts = []} = payload;
        const ids = [...preScripts, ...postScripts].map(script => script.scriptId);
        let scripts;
        if (ids.length || payload.varbits) {
            [, scripts] = await Promise.all([this.prepareCs2Types(), this.clientScripts.prepareScripts(ids)]);
            if (!current()) return;
        }
        // JS5 can suspend any listener. Present only the completed mount, including
        // initial transmits and visibility, as in TSPS's synchronous packet handler.
        root.mountingSubInterface = true;
        try {
            for (const [id, value] of Object.entries(payload.varps ?? {})) this.cs2Vm.varManager.setVarp(+id, value);
            for (const [id, value] of Object.entries(payload.varbits ?? {})) this.cs2Vm.varManager.setVarbit(+id, value);
            for (const {scriptId, args = []} of preScripts) {
                const result = this.runWidgetScopedClientScript(target.uid, scriptId, args, scripts);
                if (result instanceof Promise) await result;
                if (!current()) return;
            }
            const group = await manager.openSubInterface(target.uid, payload.groupId, payload.mode);
            if (!group || !current()) return;
            group.mountId = payload.mountId;
            const mounted = () => current() && manager.groups.get(group.groupId) === group && group.mountId === payload.mountId;
            for (const {scriptId, args = []} of postScripts) {
                const result = this.runWidgetScopedClientScript(target.uid, scriptId, args, scripts);
                if (result instanceof Promise) await result;
                if (!mounted()) return;
            }
            await this.widgetTransmitProcessor.triggerInitialVarTransmitForGroup(group.groupId);
            if (!mounted()) return;
            for (const uid of payload.hiddenUids ?? []) manager.setHidden(manager.getWidgetByUid(uid), true);
            await prepareWidgetKeyListeners(group, this.clientScripts);
            if (mounted()) {
                // Modal layout can depend on inventory transmits and a cache size-check
                // timer. Keep the first frame and its hit regions together until both run.
                if (payload.mode === 0) root.pendingModalLayout = true;
                this.startClientTickLoop();
            }
        } finally {
            root.mountingSubInterface = false;
        }
    }

    startClientTickLoop() {
        if (this.widgetTickLoop) return;
        const loop = this.widgetTickLoop = {};
        const step = async () => {
            try {
                await this.enqueueWidgetWork(async () => {
                    if (this.widgetTickLoop !== loop) return;
                    if (this.widgetManager?.interfaceParents.has(WORLD_MAP_TARGET_UID)) this.worldMap?.cycle();
                    const size = this.getWidgetViewport?.();
                    const manager = this.widgetManager;
                    if (size && (size.width !== manager.canvasWidth || size.height !== manager.canvasHeight)) {
                        const loading = manager.resize(size.width, size.height);
                        if (loading instanceof Promise) await loading;
                        if (this.widgetTickLoop !== loop) return;
                        await manager.triggerResize();
                    }
                    this.varcPersistence?.tryWriteVarcs();
                    await this.flushWidgetEvents(loop);
                    if (this.widgetTickLoop === loop) manager.tickModelAnimations(1, this.seqTypeLoader);
                });
            } catch {
                // enqueueWidgetWork reports script errors and leaves the queue usable.
            }
            if (this.widgetTickLoop === loop) loop.timeout = setTimeout(step, CLIENT_TICK_MS);
        };
        loop.timeout = setTimeout(step, CLIENT_TICK_MS);
    }

    async flushWidgetEvents(loop) {
        const root = this.widgetManager.root;
        try {
            const session = this.cs2Session;
            this.widgetTransmitProcessor.processWidgetTransmits();
            await this.widgetTransmitProcessor.processWidgetTimers();
            if (session === this.cs2Session && this.widgetTickLoop === loop && this.widgetManager.root === root) {
                await this.processScriptEvents();
            }
        } finally {
            if (root?.pendingModalLayout) root.pendingModalLayout = false;
        }
    }

    stopClientTickLoop() {
        clearTimeout(this.widgetTickLoop?.timeout);
        this.widgetTickLoop = undefined;
    }

    runClientTicks(now) {
        this.worldRenderer?.inputManager?.pollIdleLogout(now);
        // TSPS caps catch-up work when a suspended tab resumes.
        this.playerClientTickAt = Math.max(this.playerClientTickAt, now - 2000);
        for (let ticks = 0; ticks < 50 && now - this.playerClientTickAt >= CLIENT_TICK_MS; ticks++) {
            this.playerClientTickAt += CLIENT_TICK_MS;
            const cycleAt = this.playerClientTickAt;
            const {playerActors, playerAnimController, playerInteractionTargets} = this.renderer;
            for (const player of playerActors) updateInteractionRotations(player, playerInteractionTargets, cycleAt);
            for (const player of playerActors) {
                updatePlayerClient(player, cycleAt, playerAnimController.prepareAction(player, cycleAt));
            }
            playerAnimController.tick(playerActors, cycleAt);
        }
    }

    setRenderer(renderer) {
        clearTimeout(this.playerClientTickTimer);
        this.renderer?.setNpcOwnerClient?.(undefined);
        this.renderer = renderer;
        renderer?.setNpcOwnerClient?.(this);
        if (renderer?.playerAnimController) {
            this.playerClientTickAt = Math.floor(performance.now() / CLIENT_TICK_MS) * CLIENT_TICK_MS;
            const step = () => {
                try {
                    this.runClientTicks(performance.now());
                } finally {
                    if (this.renderer === renderer) this.playerClientTickTimer = setTimeout(step, 5);
                }
            };
            this.playerClientTickTimer = setTimeout(step, 0);
        }
        this.rehomeNpcs();
        if (renderer && this.clientState.inInstance) this.loadInstanceScene();
    }

    npcOwnerMapId(actor) {
        if ((actor.worldViewId ?? -1) >= 0) return undefined;
        return this.renderer?.instanceNpcOwner?.(actor.x, actor.z);
    }

    rehomeNpcs() {
        for (const actor of this.npcEcs.actors.values()) {
            if ((actor.worldViewId ?? -1) < 0) actor.ownerMapId = this.npcOwnerMapId(actor);
        }
        this.renderer?.refreshNpcOwners?.();
    }

    storeMovedNpc(id, previous, actor, now) {
        const moved = moveNpc(previous, actor, now);
        moved.ownerMapId = this.npcOwnerMapId(moved);
        this.npcEcs.actors.set(id, moved);
    }

    loadInstanceScene() {
        const state = this.clientState;
        this.renderer?.loadInstanceScene(state.instanceTemplateChunks, state.regionX, state.regionY)
            .catch(error => console.warn("Could not prepare instance terrain", error));
    }

    updateGroundItems(snapshot) {
        const store = this.groundItems;
        store.update(snapshot);
        this.renderer?.refreshGroundItemMeshes?.(store);
        for (const {itemId} of store.getAllStacks()) {
            if (store.types.has(itemId)) continue;
            store.types.set(itemId, undefined);
            void this.cs2Factory?.getObjTypeLoader().load(itemId).then(type => {
                if (this.groundItems !== store) return;
                store.types.set(itemId, type);
                this.renderer?.refreshGroundItemMeshes?.(store);
            }).catch(error => {
                store.types.delete(itemId);
                console.warn("Could not load ground item definition", itemId, error);
            });
        }
    }

    useSelectedItemOnFromMenu(entry, socket) {
        const selection = this.clientState.selectedItem;
        const items = this.widgetInventories.get(BACKPACK_INVENTORY_ID);
        if (entry && selection && items?.[selection.slot]?.itemId === selection.itemId) {
            let target;
            switch (entry.targetType) {
                case MenuTargetType.NPC: target = {kind: "npc", index: entry.npcServerId}; break;
                case MenuTargetType.PLAYER: target = {kind: "player", index: entry.targetId}; break;
                case MenuTargetType.OBJ: target = {kind: "obj", uid: entry.stackId}; break;
                default: target = {kind: "loc", id: entry.targetId, tile: {x: entry.tile.x, y: entry.tile.y}};
            }
            sendInventoryUseOn(socket, {
                slot: selection.slot, itemId: selection.itemId, target: {...target, ctrl: entry.ctrl},
            });
        }
        this.clearItemSelection();
    }

    clearItemSelection() {
        if (!this.clientState.selectedItem) return;
        this.clientState.clearItemSelection();
        this.widgetManager?.invalidateWidgetRender();
        this.onWidgetRender?.();
    }

    async refreshInventoryWidgets() {
        const root = this.widgetManager.rootRequest;
        markInvTransmit(this.transmitCycles, BACKPACK_INVENTORY_ID);
        this.widgetTransmitProcessor.processWidgetTransmits();
        await this.processScriptEvents();
        if (root !== this.widgetManager.rootRequest) return;
        // A native drag-complete listener also runs when there is no inventory delta.
        this.widgetManager.invalidateWidgetRender();
    }

    async handleInventorySlotMove(from, to) {
        const items = this.widgetInventories.get(BACKPACK_INVENTORY_ID).slice();
        const source = items[from], target = items[to];
        items[to] = {...source, slot: to};
        items[from] = target ? {...target, slot: from} : undefined;
        this.widgetInventories.set(BACKPACK_INVENTORY_ID, items);
        const selected = this.clientState.selectedItem;
        if (selected && (selected.slot === from || selected.slot === to)) this.clearItemSelection();
        this.pendingInventoryMovePredictions.push(inventorySignature(items));
        await this.refreshInventoryWidgets();
    }

    applyInventoryUpdate(payload) {
        const full = payload.size !== undefined;
        const backpack = payload.id === BACKPACK_INVENTORY_ID;
        const previous = backpack ? this.confirmedBackpack : this.widgetInventories.get(payload.id);
        const items = full ? new Array(payload.size) : (previous ?? []).slice();
        for (const entry of payload.entries) items[entry.slot] = entry;
        if (full) this.widgetInventorySizes.set(payload.id, payload.size);
        if (backpack) this.confirmedBackpack = items;
        if (backpack && this.pendingInventoryMovePredictions.length) {
            const pending = this.pendingInventoryMovePredictions;
            const matched = full ? pending.indexOf(inventorySignature(items)) : -1;
            if (matched >= 0) {
                pending.splice(0, matched + 1);
                return;
            }
            // A server-side change or rejected move takes precedence over predictions.
            pending.length = 0;
        }
        this.widgetInventories.set(payload.id, items);
        const selected = this.clientState.selectedItem;
        if (backpack && selected && items[selected.slot]?.itemId !== selected.itemId) this.clearItemSelection();
        markInvTransmit(this.transmitCycles, payload.id & 0x7fff);
    }

    clearLocUpdates() {
        this.locZone = undefined;
        this.locOpFlags = new Map();
        this.worldRenderer?.clearLocUpdates();
    }

    onLocAddChange(locId, tile, level, shape, rotation, opFlags) {
        this.clearLocOpFlags(tile);
        this.locOpFlags.set(`${tile.x}|${tile.y}|${locId}`, opFlags);
        this.worldRenderer?.onLocAddChange(locId, tile, level, shape, rotation);
    }

    onLocDel(tile, level, shape, rotation) {
        this.clearLocOpFlags(tile);
        this.worldRenderer?.onLocDel(tile, level, shape, rotation);
    }

    onLocAnim(tile, level, shape, rotation, animId) {
        this.worldRenderer?.onLocAnim(tile, level, shape, rotation, animId);
    }

    clearLocOpFlags(tile) {
        const prefix = `${tile.x}|${tile.y}|`;
        for (const key of this.locOpFlags.keys()) {
            if (key.startsWith(prefix)) this.locOpFlags.delete(key);
        }
    }

    onZoneFullFollows(zone) {
        for (const key of this.locOpFlags.keys()) {
            const [x, y] = key.split("|").map(Number);
            if ((x >> 3) === (zone.x >> 3) && (y >> 3) === (zone.y >> 3)) this.locOpFlags.delete(key);
        }
        this.worldRenderer?.clearLocUpdates(zone);
    }

    setChatContacts({friends, ignores}) {
        this.chatContacts = {
            friendList: friends.map(name => ({name})),
            ignoreList: ignores.map(name => ({name})),
        };
    }

    applyChatFilter(modes) {
        if (!this.cs2Vm) return;
        Object.assign(this.cs2Vm, modes);
        markChatTransmit(this.transmitCycles);
    }

    addGameMessage(text, type = 0, from = "") {
        this.chatHistory.addMessage(type, text, from);
    }

    applyServerPacket(packet, receivedAt, tick) {
        if (packet.type === "content_data") {
            return this.enqueueWidgetWork(() => this.gamemodeContentStore.loadFromPayload(packet.payload));
        }
        if (packet.type === "player_public_chat") {
            // Movement copies the snapshots before queued widget work gets to run.
            const local = this.getPlayerPosition?.();
            if (suppressPublicChat(local)) return;
            const lines = [];
            for (const message of packet.messages) {
                if (listHasPlayer(this.chatContacts?.ignoreList, message.name)) continue;
                const text = normalizePublicChatTextOsrs(message.text);
                if (!text) continue;
                if (Number.isInteger(message.serverId)) {
                    const player = local?.serverId === message.serverId ? local : this.visiblePlayers.get(message.serverId);
                    if (player?.isHidden) continue;
                    const filter = player === local ? "" : this.cs2Vm?.messageFilter;
                    applyOverheadChat(player, message, text, receivedAt, filter);
                }
                lines.push([text, message.name]);
            }
            return this.enqueueWidgetWork(() => {
                for (const [text, name] of lines) this.addGameMessage(text, 2, name);
            });
        }
        if (!packet.type) return this.applyNpcInfo(packet, receivedAt, tick);
        const bytes = Uint8Array.from(atob(packet.bytes), ch => ch.charCodeAt(0));
        const worldView = this.worldViewManager.getWorldView(packet.worldViewId);
        if (packet.type === "npc_spot" && packet.worldViewId !== undefined && !worldView) return;
        const { type, payload } = decodeServerPacket(packet.type, bytes, {
            promptId: packet.promptId, mountId: packet.mountId,
            preScripts: packet.preScripts, postScripts: packet.postScripts, transfers: packet.transfers,
            varps: packet.varps, varbits: packet.varbits, hiddenUids: packet.hiddenUids, buildBase: packet.buildBase,
            zone: packet.worldViewId === undefined ? this.locZone : worldView?.locZone,
            worldViewId: packet.worldViewId, level: packet.level,
            configId: packet.configId, sizeX: packet.sizeX, sizeZ: packet.sizeZ,
        });
        if (type === "hint_arrow") return handleHintArrow(this, payload);
        if (handleInboundWorld(this, type, payload, worldView, receivedAt)) return;
        const uiWork = handleInboundUi(this, type, payload);
        if (uiWork) return uiWork;
        if (type === "stat") return this.enqueueWidgetWork(() => {
            this.widgetStats.set(payload.id, {...payload, baseLevel: getLevelForXp(payload.xp)});
            markStatTransmit(this.transmitCycles, payload.id);
            if (payload.id <= SkillId.Magic) this.updateCombatLevel();
        });
        if (type === "varp") {
            return this.enqueueWidgetWork(async () => {
                const vars = this.cs2Vm?.varManager;
                if (!vars) return;
                if (payload.varpId === VARP_COM_MODE) this.nativeCombatMode = payload.value;
                else vars.setVarp(payload.varpId, payload.value);
                this.audioVarp?.applyAudioVarpChange(payload.varpId, payload.value);
                if (payload.varpId === VARP_COM_MODE || payload.varpId === VARP_LASTCASTSPELL) {
                    // Python_RS retains the melee stance in varp 43 while casting.
                    const autocasting = (vars.getVarp(VARP_LASTCASTSPELL) & 1) !== 0;
                    vars.setVarp(VARP_COM_MODE, autocasting ? COM_MODE_AUTOCAST : this.nativeCombatMode);
                }
                if (payload.varpId === VARP_CHAT_FILTER_ASSIST &&
                    this.widgetManager.rootInterface === RESIZABLE_GAMEFRAME_GROUP_ID) {
                    await this.runClientScript(SHIFT_CLICK_SETUP_SCRIPT, []);
                }
                if (payload.varpId === VARP_WILDERNESS_STATISTICS) this.updateCombatLevel();
            });
        }
        if (type === "varp_reset") {
            return this.enqueueWidgetWork(() => {
                this.nativeCombatMode = 0;
                this.widgetManager?.setMinimapState(0);
                this.clientState.shiftClickDrop = false;
                this.cs2Vm?.varManager.resetVarps();
                this.applyRoofSettingVars(this.cs2Vm?.varManager);
                if (this.cs2Vm && this.widgetManager.rootInterface === RESIZABLE_GAMEFRAME_GROUP_ID) {
                    this.configureDesktopGameframe();
                }
                this.resetTransmitCycles();
            });
        }
        if (type === "sound") {
            void this.soundEffectSystem?.playSoundEffect(payload.soundId, payload, receivedAt);
            return;
        }
        this.clearLocUpdates();
        const wasInInstance = this.clientState.inInstance;
        this.clientState.regionX = payload.regionX;
        this.clientState.regionY = payload.regionY;
        this.clientState.inInstance = type === "rebuild_region";
        this.clientState.instanceTemplateChunks = payload.templateChunks ?? null;
        if (this.clientState.inInstance) this.loadInstanceScene();
        else if (wasInInstance || this.renderer?.instanceActive === true) this.renderer?.clearInstance();
    }

    handleWorldEntityInfo({oldCount, oldUpdates, newSpawns, buildBase}) {
        const previous = this.activeWorldEntityIds;
        if (oldCount > previous.length) throw new RangeError("Invalid WORLDENTITY_INFO old count");
        if (buildBase) this.worldViewManager.rootBase = buildBase;
        // The relay has already rebuilt returning decks. Protect their new
        // views before a ready replacement or timeout can retire the old ID.
        for (const spawn of newSpawns) this.replacedWorldEntities.delete(spawn.entityIndex);
        this.finishReplacedWorldEntities();
        const despawn = id => {
            if (this.clientState.cameraTarget?.worldViewId === id) this.clientState.cameraTarget = undefined;
            if (this.clientState.helmHeading?.id === id) this.clientState.helmHeading = undefined;
            // A slot can also be removed and reused in this same update.
            if (newSpawns.some(spawn => spawn.entityIndex === id)) {
                this.despawnWorldEntity(id, {keepView: true});
                return;
            }
            const replacements = this.replacementsFor(id, newSpawns);
            if (replacements.length) this.replacedWorldEntities.set(id, {replacements, until: Date.now() + 5000});
            else this.despawnWorldEntity(id);
        };
        for (const id of previous.slice(oldCount)) despawn(id);

        const next = [];
        for (const [index, {updateType, positionDelta}] of oldUpdates.entries()) {
            const id = previous[index];
            if (updateType === 0) {
                despawn(id);
                continue;
            }
            next.push(id);
            const entity = this.worldViewManager.getWorldEntity(id);
            if (entity && positionDelta) {
                const target = entity.pendingPathStepCount ? entity.pathSteps[0].position : entity.position;
                const position = {
                    x: target.x + positionDelta.x,
                    y: target.y + positionDelta.y,
                    z: target.z + positionDelta.z,
                    orientation: (target.orientation + positionDelta.orientation) & 2047,
                };
                if (updateType === 2) entity.queuePosition(position);
                else entity.setPosition(position);
            }
        }

        for (const spawn of newSpawns) {
            const entity = this.worldViewManager.getWorldEntity(spawn.entityIndex);
            if (entity) {
                entity.drawMode = spawn.drawMode;
                entity.setPosition(spawn.position);
            }
            next.push(spawn.entityIndex);
        }
        this.activeWorldEntityIds = next;
    }

    handleRebuildWorldEntity(payload) {
        this.worldViewManager.createWorldView(payload);
        void this.worldRenderer?.loadWorldEntityScene?.(payload.entityIndex);
        this.clearWorldViewNpcs(payload.entityIndex);
    }

    replacementsFor(entityIndex, newSpawns) {
        const entity = this.worldViewManager.getWorldEntity(entityIndex);
        if (!entity) return [];
        const near = 8 * 128;
        return newSpawns.filter(spawn => spawn.entityIndex !== entityIndex && spawn.position &&
            Math.abs(spawn.position.x - entity.position.x) <= near &&
            Math.abs(spawn.position.z - entity.position.z) <= near).map(spawn => spawn.entityIndex);
    }

    finishReplacedWorldEntities() {
        for (const [id, {replacements, until}] of this.replacedWorldEntities) {
            const drawn = replacements.some(next => this.worldRenderer?.getOverlayMapForEntity?.(next) !== undefined);
            if (drawn || Date.now() > until) {
                this.replacedWorldEntities.delete(id);
                this.despawnWorldEntity(id);
            }
        }
    }

    despawnWorldEntity(entityIndex, {keepView = false} = {}) {
        this.interactionModes.reset(entityIndex);
        this.clearWorldViewNpcs(entityIndex);
        this.clientState.gfxManager.clearWorldView(entityIndex);
        this.worldRenderer?.clearWorldEntityLocs(entityIndex, {keepView});
        if (!keepView) this.worldViewManager.removeWorldView(entityIndex);
    }

    clearWorldViewNpcs(view) {
        for (const slot of this.npcDecoders.get(view)?.npcIndices ?? []) {
            this.despawnNpcBinary(npcActorId(slot, view));
        }
        this.npcDecoders.delete(view);
    }

    applyNpcInfo(packet, receivedAt, tick) {
        const view = packet.worldViewId ?? -1;
        if (!this.npcDecoders.has(view)) this.npcDecoders.set(view, new NpcUpdateDecoder());
        const bytes = Uint8Array.from(atob(packet.bytes), ch => ch.charCodeAt(0));
        const frame = this.npcDecoders.get(view).decode(bytes, { ...packet, clientCycle: Math.floor(receivedAt / 20) });
        const deck = this.worldViewManager.getWorldView(view);
        if (view === -1) this.worldViewManager.rootLevel = packet.level;
        else if (deck) deck.level = packet.level;
        this.applyNpcInfoFrame(frame, receivedAt, tick, view);
    }

    applyNpcInfoFrame(frame, receivedAt, tick, view = -1) {
        this.npcEcs.removeForNpcInfo(frame, slot => this.despawnNpcBinary(npcActorId(slot, view)));
        for (const spawn of frame.spawns) this.spawnNpcBinary(npcActorId(spawn.npcId, view), spawn, receivedAt);
        for (const move of frame.movements) this.applyNpcMovementBinary(npcActorId(move.npcId, view), move, receivedAt);
        for (const [slot, block] of frame.updateBlocks) {
            this.applyNpcBlocksBinary(npcActorId(slot, view), block, receivedAt, tick);
        }
    }

    despawnNpcBinary(id) {
        this.clientState.gfxManager.clearNpc(id);
        const overlays = this.npcEcs.actors.get(id)?.combatOverlays;
        if (overlays) {
            overlays.hits.length = 0;
            overlays.bars.clear();
        }
        this.npcEcs.actors.delete(id);
    }

    spawnNpcBinary(id, spawn, now) {
        const previous = this.npcEcs.actors.get(id);
        if (previous) {
            const actor = { ...previous, steps: previous.steps.slice(), worldViewId: spawn.worldViewId ?? -1 };
            applyNpcReadd(actor, spawn);
            this.storeMovedNpc(id, previous, actor, now);
            return;
        }
        const type = this.npcTypes.get(spawn.typeId);
        const turnSpeed = type?.turnSpeed ?? 32;
        const actor = { id, baseType: spawn.typeId, size: type?.size ?? 1, turnSpeed, spawn: {},
            worldViewId: spawn.worldViewId ?? -1, level: spawn.level, x: spawn.tileX, z: spawn.tileY,
            steps: [], stepId: 0, interactionIndex: -1, direction: spawnDirection[spawn.rot >> 8],
            rotation: spawn.rot };
        this.storeMovedNpc(id, undefined, actor, now);
    }

    applyNpcMovementBinary(id, move, now) {
        const previous = this.npcEcs.actors.get(id);
        const actor = { ...previous, steps: previous.steps.slice(), started: now };
        applyNpcUpdate(actor, move.directions, move.traversals);
        actor.direction = spawnDirection[actor.rotation >> 8];
        this.storeMovedNpc(id, previous, actor, now);
    }

    applyNpcBlocksBinary(id, block, receivedAt, tick) {
        const previous = this.npcEcs.actors.get(id);
        if (!previous) return;
        const actor = { ...previous };
        this.npcEcs.actors.set(id, actor);
        const cycle = Math.floor(receivedAt / 20);
        if (block.visibleOps !== undefined) actor.visibleOps = block.visibleOps;
        if (block.say !== undefined) this.npcEcs.setOverheadText(id, block.say, cycle);
        for (const hit of block.hitsplats ?? []) registerHitsplat(actor, hit, cycle);
        for (const bar of block.healthBars ?? []) registerNpcHealthBarUpdate(actor, bar, cycle);
        if (block.exactMove) applyNpcExactMove(this.npcEcs, id, block.exactMove);
        if (block.faceTile) applyNpcFaceTile(this.npcEcs, id, block.faceTile);
        if (block.faceAngle) {
            this.npcEcs.setTargetRot(id, block.faceAngle.angle);
            if (block.faceAngle.instant) this.npcEcs.setRotation(id, block.faceAngle.angle);
        }
        if (block.faceEntity !== undefined) this.npcEcs.setInteractionIndex(id, block.faceEntity);
        if (block.seq) {
            actor.action = { stamp: tick, seqId: block.seq.id, delay: block.seq.delay, receivedAt };
            if (block.seq.id < 0) this.npcEcs.clearSeq(id);
            else this.npcEcs.handleServerSequence(id, block.seq.id, block.seq.delay, Math.floor(receivedAt / 20));
        }
    }
}
