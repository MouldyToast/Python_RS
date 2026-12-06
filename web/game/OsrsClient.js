import { ClientState } from "./ClientState.js";
import { decodeServerPacket } from "../network/packet/ServerBinaryDecoder.js";
import { NpcEcs, npcActorId } from "./ecs/NpcEcs.js";
import { applyNpcUpdate, applyNpcReadd } from "./movement/NpcMovementSync.js";
import { applyNpcExactMove } from "./sync/NpcExactMove.js";
import { applyNpcFaceTile } from "./sync/NpcFaceTile.js";
import { NpcUpdateDecoder } from "./sync/NpcUpdateDecoder.js";
import { moveNpc } from "./movement/NpcClientTick.js";

const spawnDirection = [6, 5, 3, 0, 1, 2, 4, 7];

export class OsrsClient {
    constructor(npcEcs = new NpcEcs()) {
        this.clientState = new ClientState();
        this.npcEcs = npcEcs;
        this.npcDecoders = new Map();
        this.npcTypes = new Map();
    }

    setRenderer(renderer) {
        this.renderer = renderer;
        if (renderer && this.clientState.inInstance) this.loadInstanceScene();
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
        const wasInInstance = this.clientState.inInstance;
        this.clientState.regionX = payload.regionX;
        this.clientState.regionY = payload.regionY;
        this.clientState.inInstance = type === "rebuild_region";
        this.clientState.instanceTemplateChunks = payload.templateChunks ?? null;
        if (this.clientState.inInstance) this.loadInstanceScene();
        else if (wasInInstance) this.renderer?.clearInstance();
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
        this.npcEcs.actors.delete(id);
    }

    spawnNpcBinary(id, spawn, now) {
        const previous = this.npcEcs.actors.get(id);
        if (previous) {
            const actor = { ...previous, steps: previous.steps.slice(), worldViewId: spawn.worldViewId ?? -1 };
            applyNpcReadd(actor, spawn);
            this.npcEcs.actors.set(id, moveNpc(previous, actor, now));
            return;
        }
        const type = this.npcTypes.get(spawn.typeId);
        const turnSpeed = type?.turnSpeed ?? 32;
        const actor = { id, baseType: spawn.typeId, size: type?.size ?? 1, turnSpeed, spawn: {},
            worldViewId: spawn.worldViewId ?? -1, level: spawn.level, x: spawn.tileX, z: spawn.tileY,
            steps: [], stepId: 0, interactionIndex: -1, direction: spawnDirection[spawn.rot >> 8],
            rotation: spawn.rot };
        this.npcEcs.actors.set(id, moveNpc(undefined, actor, now));
    }

    applyNpcMovementBinary(id, move, now) {
        const previous = this.npcEcs.actors.get(id);
        const actor = { ...previous, steps: previous.steps.slice(), started: now };
        applyNpcUpdate(actor, move.directions, move.traversals);
        actor.direction = spawnDirection[actor.rotation >> 8];
        this.npcEcs.actors.set(id, moveNpc(previous, actor, now));
    }

    applyNpcBlocksBinary(id, block, receivedAt, tick) {
        const previous = this.npcEcs.actors.get(id);
        if (!previous) return;
        const actor = { ...previous };
        this.npcEcs.actors.set(id, actor);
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
