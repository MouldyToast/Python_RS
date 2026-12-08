import { buildNpcGeometry } from "../buffer/SceneBuffer.js";

export class ProjectileRenderer {
    constructor(worker, signal, textureSize, transparentTextures, materials, upload, release, scheduleDraw) {
        this.worker = worker;
        this.signal = signal;
        this.textureSize = textureSize;
        this.transparentTextures = transparentTextures;
        this.materials = materials;
        this.upload = upload;
        this.release = release;
        this.scheduleDraw = scheduleDraw;
        this.models = new Map();
    }

    async load(id, entry) {
        const current = () => !this.signal.aborted && this.models.get(id) === entry;
        try {
            const model = await this.worker.queueLoad("spot-animation", { id, textureSize: this.textureSize }, this.signal);
            if (!model || !current()) return;
            for (const [texture] of model.textures) this.materials.assign(texture);
            await this.materials.upload(model.textures, model.textureScrolls, current);
            if (!current()) return;
            entry.model = model;
            entry.duration = model.durations.reduce((sum, cycles) => sum + cycles, 0);
            this.scheduleDraw();
        } catch (error) {
            if (current()) {
                entry.retryAt = performance.now() + 3000;
                console.warn("Could not prepare projectile model", error);
            }
        }
    }

    prepare(id, age) {
        let entry = this.models.get(id);
        if (!entry || entry.retryAt <= performance.now()) {
            entry = { frames: new Map() };
            this.models.set(id, entry);
            void this.load(id, entry);
        }
        this.models.delete(id);
        this.models.set(id, entry);
        if (age < 0 || !entry.model) return;
        const { durations, poses, rest, ambient, contrast } = entry.model;
        let remaining = Math.max(0, Math.floor(age)) % entry.duration;
        let frame = 0;
        while (remaining >= durations[frame]) remaining -= durations[frame++];
        if (!entry.frames.has(frame)) {
            const options = { restMeshes: [rest], ambient, contrast, layers: this.materials.layers };
            const { geometry, opaqueEnd } = buildNpcGeometry([poses[frame]], undefined, options, this.transparentTextures);
            entry.frames.set(frame, {
                buffer: this.upload(geometry), count: geometry.length, opaqueEnd,
            });
        }
        return entry.frames.get(frame);
    }

    drawFrame(manager, now, { resolve, level, baseX, baseZ, matrix, translucentDraws, drawPass }) {
        for (const { projectile, pose, age } of manager.update(now, resolve)) {
            if (projectile.launch.source.plane !== level && projectile.launch.target.plane !== level) continue;
            const model = this.prepare(projectile.launch.projectileId, age);
            if (!model || !pose) continue;
            const offset = [pose.x / 128 - baseX - 32, -pose.z / 128, pose.y / 128 - baseZ - 32];
            if (model.opaqueEnd) drawPass(projectile, model, pose, offset, 0, model.opaqueEnd, 0);
            if (model.opaqueEnd < model.count) {
                const depth = matrix[3] * offset[0] + matrix[7] * offset[1] + matrix[11] * offset[2];
                translucentDraws.push({
                    depth, draw: () => drawPass(projectile, model, pose, offset, model.opaqueEnd, model.count, 3),
                });
            }
        }
    }

    endFrame() {
        while (this.models.size > 32) {
            const [oldId, old] = this.models.entries().next().value;
            this.models.delete(oldId);
            for (const frame of old.frames.values()) this.release(frame.buffer);
        }
    }

    dispose() {
        for (const entry of this.models.values()) {
            for (const frame of entry.frames.values()) this.release(frame.buffer);
        }
        this.models.clear();
    }
}
