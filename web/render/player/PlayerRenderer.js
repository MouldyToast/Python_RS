import { actorGeometry } from "../../scene_geometry.js";

export function createPlayerRenderer({
    worker, signal, textureSize, defaultPlayer, createBuffer, uploadActor, releaseBuffer,
    releaseAnimation, assignMaterial, uploadMaterials, nextUpload, loadSequence, forgetActor, scheduleDraw,
}) {
    const wornPlayers = new Map();
    let nextPlayerAppearance = 0;

    function releaseWornPlayer(entry) {
        entry.controller.abort();
        if (entry.buffer) releaseBuffer(entry.buffer);
        for (const animation of entry.animations.values()) releaseAnimation(animation);
        entry.animations.clear();
    }

    async function loadWornPlayer(equipment, entry) {
        const current = () => !signal.aborted && wornPlayers.get(equipment) === entry;
        try {
            const { meshes, textures, textureScrolls } = await worker.request("worn-player",
                { equipment, textureSize }, entry.controller.signal);
            if (!current()) return;
            const materialLayers = new Map();
            for (const [id] of textures) {
                const layer = assignMaterial(id);
                if (layer !== undefined) materialLayers.set(id, layer);
            }
            await uploadMaterials(textures, textureScrolls, current);
            await nextUpload();
            if (!current()) return;
            const geometry = actorGeometry(meshes, undefined, undefined, { layers: materialLayers });
            entry.buffer = createBuffer();
            try {
                uploadActor(entry.buffer, geometry);
            } catch (error) {
                releaseBuffer(entry.buffer);
                entry.buffer = undefined;
                throw error;
            }
            entry.count = geometry.length;
            scheduleDraw();

            const sequences = await worker.request("worn-player-animations",
                { actor: entry.actor, equipment, meshes, layers: materialLayers });
            if (!sequences || !current()) return;
            for (const { name, durations, loopStart, maxLoops } of sequences) {
                await loadSequence(entry.actor, entry.animations, name, durations, loopStart, maxLoops, current);
                if (!current()) return;
            }
        } catch (error) {
            if (!current()) return;
            if (!entry.buffer) {
                entry.retryAt = performance.now() + 3000;
            }
            console.warn("Could not prepare player equipment", error);
        } finally {
            forgetActor(entry.actor);
        }
    }

    function update(local, players) {
        const visible = new Set([local.equipment, ...Array.from(players.values(), player => player.equipment)]);
        for (const [equipment, entry] of wornPlayers) {
            if (visible.has(equipment)) continue;
            wornPlayers.delete(equipment);
            releaseWornPlayer(entry);
        }
        for (const equipment of visible) {
            if (!equipment) continue;
            const previous = wornPlayers.get(equipment);
            if (previous && !(performance.now() >= previous.retryAt)) continue;
            const entry = { actor: `player-${++nextPlayerAppearance}`, animations: new Map(),
                controller: new AbortController() };
            wornPlayers.set(equipment, entry);
            void loadWornPlayer(equipment, entry);
        }
    }

    function modelFor(player) {
        const worn = wornPlayers.get(player.equipment);
        return worn?.buffer ? worn : defaultPlayer;
    }

    return {
        update, modelFor,
        hasAnimations() {
            return [...wornPlayers.values()].some(entry => entry.animations.size);
        },
        dispose() {
            for (const entry of wornPlayers.values()) releaseWornPlayer(entry);
            wornPlayers.clear();
        },
    };
}
