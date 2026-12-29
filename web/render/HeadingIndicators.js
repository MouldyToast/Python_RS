import { INTERACTION_WORLD_ROOT, TileInteractionMode } from "../game/InteractionModes.js";
import { COSINE, SINE, RS_TO_RADIANS } from "../rs/MathConstants.js";
import { MenuOpcode } from "../ui/menu/MenuState.js";
import { getModelFaces } from "./buffer/SceneBuffer.js";

// rev243 gm -> uu.cp and mp.ck. The confirmation is independent of hover.
export function activeHeadings(client, now) {
    const state = client.clientState;
    const boat = state.cameraTarget;
    const id = client.worldRenderer.getControlledPlayerWorldViewId();
    if (!boat?.hasPosition || boat.worldViewId !== id || client.worldViewManager.getWorldEntity(id) !== boat ||
        client.interactionModes.tileMode(INTERACTION_WORLD_ROOT) !== TileInteractionMode.Heading) return;
    const sent = state.helmHeading;
    const confirmation = sent?.entity === boat && sent.id === id && now < sent.until ? sent.heading : undefined;
    const top = client.menuActiveSimpleEntries[0];
    const preview = top?.opcode === MenuOpcode.SetHeading && top.entity === boat &&
        !state.selectedItem && !state.selectedSpell && !client.getOpenMenu?.() && !client.getComponentMenu?.()
        ? top.heading : undefined;
    return {confirmation, preview: preview === confirmation ? undefined : preview};
}

// fy is the projection zoom in pixels, fx the viewport height in the same units.
export function headingPlacement(position, heading, height, zoom, baseX, baseZ, ground) {
    const angle = heading * 128;
    const scale = Math.fround(height / 334);
    const radius = Math.max(512, Math.trunc(Math.fround(1400 - Math.fround(zoom * 4 / scale))));
    const x = position.x - Math.trunc(SINE[angle] * radius / 65536);
    const z = position.z - Math.trunc(COSINE[angle] * radius / 65536);
    return {yaw: angle * RS_TO_RADIANS, pitch: 0, offset: [x / 128 - baseX - 32, ground, z / 128 - baseZ - 32]};
}

// eb.bl lights the two untextured models. Preserve their original HSL and
// opacity in the scene's nine-float vertex format, including the opaque rim.
export function headingGeometry(data) {
    const model = data.light(128, 43690, 0, -1, 0);
    const faces = getModelFaces(model);
    const geometry = new Float32Array(faces.length * 27);
    const indices = [model.indices1, model.indices2, model.indices3];
    const colors = [model.faceColors1, model.faceColors2, model.faceColors3];
    let at = 0, opaqueEnd = 0;
    for (const transparent of [false, true]) {
        for (const {index, alpha} of faces) {
            if ((alpha < 255) !== transparent) continue;
            for (let corner = 0; corner < 3; corner++) {
                const vertex = indices[corner][index];
                const hsl = colors[model.faceColors3[index] === -1 ? 0 : corner][index] & 65535;
                geometry.set([model.verticesX[vertex] / 128, -model.verticesY[vertex] / 128,
                    model.verticesZ[vertex] / 128, -1 - hsl, 0, 0, 0, 0, -1 + (255 - alpha) / 2048], at);
                at += 9;
            }
        }
        if (!transparent) opaqueEnd = at;
    }
    return {geometry, opaqueEnd};
}

export class HeadingIndicators {
    constructor(client, uploads) {
        this.client = client;
        this.uploads = uploads;
        this.models = new Map();
    }

    async load(id, entry) {
        try {
            const data = await this.client.modelLoader.getModel(id);
            if (this.models.get(id) !== entry) return;
            if (!data) throw Error("Missing heading model " + id);
            const {geometry, opaqueEnd} = headingGeometry(data);
            entry.buffer = this.uploads.createBuffer(geometry);
            entry.opaqueEnd = opaqueEnd;
            entry.count = geometry.length;
            this.uploads.scheduleDraw();
        } catch (error) {
            if (this.models.get(id) !== entry) return;
            entry.retryAt = performance.now() + 3000;
            console.warn("Could not load sailing indicator", error);
        }
    }

    draw(now, position, ground, baseX, baseZ, view, height, translucentDraws, drawPass) {
        const active = activeHeadings(this.client, now);
        const ids = this.client.graphicsDefaults?.headingIndicatorModels;
        if (!active || !ids || !this.client.modelLoader) return;
        // Warm both as soon as steering starts, before the first short-lived click.
        for (const id of ids) {
            if (id < 0) continue;
            const previous = this.models.get(id);
            if (previous && !(previous.retryAt <= now)) continue;
            const entry = {};
            this.models.set(id, entry);
            void this.load(id, entry);
        }
        const indicator = (index, heading) => {
            const model = this.models.get(ids[index]);
            if (heading === undefined || !model?.buffer) return;
            const pose = headingPlacement(position, heading, height, Math.trunc(view.focal * height / 2), baseX, baseZ, ground);
            const {offset} = pose;
            if (model.opaqueEnd) drawPass(null, model, pose, offset, 0, model.opaqueEnd, 0);
            if (model.opaqueEnd < model.count) {
                const m = view.matrix;
                const depth = m[3] * offset[0] + m[7] * offset[1] + m[11] * offset[2];
                translucentDraws.push({depth, draw: () => drawPass(null, model, pose, offset, model.opaqueEnd, model.count, 3)});
            }
        };
        indicator(1, active.confirmation);
        indicator(0, active.preview);
    }

    dispose() {
        for (const model of this.models.values()) if (model.buffer) this.uploads.releaseBuffer(model.buffer);
        this.models.clear();
    }
}
