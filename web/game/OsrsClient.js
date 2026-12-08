import { GameStateMachine } from "./state/GameStateMachine.js";
import { SidebarStore } from "./sidebar/SidebarStore.js";
import { createBrowserSidebarPersistence } from "./sidebar/BrowserSidebarPersistence.js";
import { RuneLite } from "../runelite/client/RuneLite.js";
import { GraphicsDefaults } from "../rs/config/defaults/GraphicsDefaults.js";
import { Dat2MapIndex } from "../rs/map/MapFileIndex.js";
import { SpriteTextureLoader } from "../rs/texture/SpriteTextureLoader.js";
import { Dat2CacheLoaderFactory } from "../rs/cache/loader/Dat2CacheLoaderFactory.js";
import { Archive } from "../rs/cache/Archive.js";
import { CacheIndex } from "../rs/cache/CacheIndex.js";
import { canUseSharedArrayBuffer } from "./Caches.js";
import { npcTypeHasModel } from "../rs/config/npctype/NpcType.js";
import { registerHitsplat, registerNpcHealthBarUpdate } from "../render/render/overlays4.js";
import { ClientState } from "./ClientState.js";
import { decodeServerPacket } from "../network/packet/ServerBinaryDecoder.js";
import { NpcEcs, npcActorId } from "./ecs/NpcEcs.js";
import { applyNpcUpdate, applyNpcReadd } from "./movement/NpcMovementSync.js";
import { applyNpcExactMove } from "./sync/NpcExactMove.js";
import { applyNpcFaceTile } from "./sync/NpcFaceTile.js";
import { NpcUpdateDecoder } from "./sync/NpcUpdateDecoder.js";
import { moveNpc } from "./movement/NpcClientTick.js";
import { applyNpcSpecificEffect } from "./sync/NpcSpecificEffects.js";
import { SoundEffectLoader } from "../rs/audio/SoundEffectLoader.js";
import { SoundEffectSystem } from "./audio/SoundEffectSystem.js";
import { ClientScriptLoader } from "./cs2/ClientScriptLoader.js";
import { WidgetLoader } from "../widgets/WidgetLoader.js";
import { WidgetManager } from "../widgets/WidgetManager.js";

const spawnDirection = [6, 5, 3, 0, 1, 2, 4, 7];

async function loadGroup(index, id) {
    const bytes = await CacheIndex.fetchGroup(index, id);
    if (!canUseSharedArrayBuffer()) return bytes;
    const shared = new Uint8Array(new SharedArrayBuffer(bytes.byteLength));
    shared.set(bytes);
    return shared;
}

export class OsrsClient {
    constructor(npcEcs = new NpcEcs(), { startRuneLite = false } = {}) {
        this.stateMachine = new GameStateMachine();
        this.resetSession(npcEcs);
        if (startRuneLite) {
            this.sidebar = new SidebarStore(createBrowserSidebarPersistence("osrs.sidebar.v1"));
            this.runeLite = RuneLite.start(this);
        }
    }

    resetSession(npcEcs = new NpcEcs()) {
        this.soundEffectSystem?.clear();
        this.widgetManager?.clear();
        this.clientState = new ClientState();
        this.npcEcs = npcEcs;
        this.npcDecoders = new Map();
        this.npcTypes = new Map();
    }

    getSpriteCache(manifest) {
        if (this.spriteCacheManifest === manifest) return this.spriteCache;
        this.spriteCacheManifest = manifest;
        this.spriteCache = manifest?.spriteNames && manifest.indices?.[8] && manifest.indices[13] && {
            sprites: new CacheIndex(8, manifest.indices[8], undefined, manifest.spriteNames),
            fonts: new CacheIndex(13, manifest.indices[13]),
        };
        return this.spriteCache;
    }

    async runPhasedLoading(manifest, loginRenderer) {
        const cache = this.getSpriteCache(manifest);
        if (!cache) throw new Error("Cache 2777's sprite and font indices are required for the title screen.");
        await loginRenderer.loadTitleBackground(manifest);
        await loginRenderer.loadLogoImage(cache);
        try {
            if (manifest.indices[17]) {
                this.graphicsDefaults = await GraphicsDefaults.load(new CacheIndex(17, manifest.indices[17]));
            }
        } catch (error) {
            console.warn("Failed to load GraphicsDefaults", error);
        }
        await loginRenderer.loadTitleSprites(cache, this.graphicsDefaults?.flamePalettes);
        await loginRenderer.loadFonts(cache);
    }

    async initCache(manifest, worker) {
        const indices = manifest.indices;
        if (indices?.[4]) this.soundEffectSystem = new SoundEffectSystem(new SoundEffectLoader(new CacheIndex(4, indices[4])));
        const [sequenceBytes, npcBytes, textureBytes] = indices ? await Promise.all([
            loadGroup(2, 12), loadGroup(2, 9), loadGroup(9, 0),
        ]) : [];
        const groups = indices && {9: npcBytes, 12: sequenceBytes, textureBytes};
        if (indices) {
            const definitions = Archive.decode(indices[9][0], textureBytes);
            manifest.transparentTextureIds = SpriteTextureLoader.getTransparentTextureIds(definitions);
        }
        const factory = indices && new Dat2CacheLoaderFactory(indices, groups);
        if (indices?.[3]) this.widgetManager = new WidgetManager(new WidgetLoader(factory.createIndex(3)));
        if (indices?.[12]) this.clientScripts = new ClientScriptLoader(factory.createIndex(12));
        const [sequences, npcTypeLoader] = factory ? await Promise.all([
            factory.getSeqTypeLoader().init(), factory.getNpcTypeLoader().init(),
        ]) : [];
        const hasNpcModel = npcTypeLoader && (id => npcTypeHasModel(npcTypeLoader.load(id)));
        await worker.initCache(indices, [], manifest.transparentTextureIds, groups);
        const rendererAssets = manifest.source === "cache" && indices ? {
            textureIds: indices[9][0], textureSize: 128,
            avatar: await worker.queueLoad("default-avatar", {}),
        } : undefined;
        return {rendererAssets, spriteCache: this.getSpriteCache(manifest), configGroups: groups, animationIndices: indices, seqTypeLoader: sequences,
            mapFileIndex: manifest.source === "cache" && indices ? new Dat2MapIndex(indices[5]) : undefined,
            cacheAnimationLoaders: factory && {
                seqFrameLoader: factory.getSeqFrameLoader(), skeletalSeqLoader: factory.getSkeletalSeqLoader(),
            }, hasNpcModel, npcTypeLoader};
    }

    setRenderer(renderer) {
        this.renderer?.setNpcOwnerClient?.(undefined);
        this.renderer = renderer;
        renderer?.setNpcOwnerClient?.(this);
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

    applyServerPacket(packet, receivedAt, tick) {
        if (!packet.type) return this.applyNpcInfo(packet, receivedAt, tick);
        const bytes = Uint8Array.from(atob(packet.bytes), ch => ch.charCodeAt(0));
        const { type, payload } = decodeServerPacket(packet.type, bytes);
        if (type === "projectile") {
            this.clientState.projectileManager.launch(payload, receivedAt);
            this.renderer?.requestProjectileDraw?.();
            return;
        }
        if (type === "npc_spot") {
            applyNpcSpecificEffect(this.npcEcs, this.clientState.gfxManager, payload, Math.floor(receivedAt / 20));
            this.renderer?.requestEffectDraw?.();
            return;
        }
        if (type === "sound") {
            void this.soundEffectSystem?.playSoundEffect(payload.soundId, payload, receivedAt);
            return;
        }
        const wasInInstance = this.clientState.inInstance;
        this.clientState.regionX = payload.regionX;
        this.clientState.regionY = payload.regionY;
        this.clientState.inInstance = type === "rebuild_region";
        this.clientState.instanceTemplateChunks = payload.templateChunks ?? null;
        if (this.clientState.inInstance) this.loadInstanceScene();
        else if (wasInInstance || this.renderer?.instanceActive === true) this.renderer?.clearInstance();
    }

    applyNpcInfo(packet, receivedAt, tick) {
        if (packet.resetWorldView !== undefined) {
            const view = packet.resetWorldView;
            for (const slot of this.npcDecoders.get(view)?.npcIndices ?? []) {
                this.despawnNpcBinary(npcActorId(slot, view));
            }
            this.npcDecoders.delete(view);
            return;
        }
        const view = packet.worldViewId ?? -1;
        if (!this.npcDecoders.has(view)) this.npcDecoders.set(view, new NpcUpdateDecoder());
        const bytes = Uint8Array.from(atob(packet.bytes), ch => ch.charCodeAt(0));
        const frame = this.npcDecoders.get(view).decode(bytes, { ...packet, clientCycle: Math.floor(receivedAt / 20) });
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
