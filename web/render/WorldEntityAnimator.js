// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
function multiply(out, left, right) {
    for (let column = 0; column < 16; column += 4) {
        for (let row = 0; row < 4; row++) {
            out[column + row] = left[row] * right[column] + left[4 + row] * right[column + 1] +
                left[8 + row] * right[column + 2] + left[12 + row] * right[column + 3];
        }
    }
    return out;
}

export class WorldEntityAnimator {
    movement = new Map();
    entities = new Map();
    composed = new Map();
    scratch = new Float32Array(16);

    addEntity(id, type, clientCycle, client) {
        this.entities.delete(id);
        const sequence = client.seqTypeLoader?.load(type.idleAnimationId);
        if (!(sequence?.skeletalDuration > 0) || !client.skeletalSeqLoader) return;
        const entry = {sequence, startCycle: clientCycle, rootTransform: new Float32Array(16)};
        this.entities.set(id, entry);
        void client.skeletalSeqLoader.load(sequence.skeletalId).then(skeletal => {
            if (this.entities.get(id) === entry) entry.skeletal = skeletal;
        }).catch(error => console.warn("Could not prepare world entity animation", error));
    }

    removeEntity(id) {
        this.entities.delete(id);
        this.movement.delete(id);
        this.composed.delete(id);
    }

    getMovement(id) {
        return this.movement.get(id);
    }

    setMovement(id, movement) {
        if (movement) {
            this.movement.set(id, movement);
        } else {
            this.movement.delete(id);
            this.composed.delete(id);
        }
    }

    tick(cycle) {
        for (const entry of this.entities.values()) {
            if (!entry.skeletal || entry.cycle === cycle) continue;
            entry.cycle = cycle;
            const {skeletalStart, skeletalDuration} = entry.sequence;
            const elapsed = ((cycle - entry.startCycle) % skeletalDuration + skeletalDuration) % skeletalDuration;
            const root = entry.skeletal.localAt(skeletalStart + elapsed)[0];
            if (!root) continue;
            // CameraView uses positive view depth. TSPS's view transform uses negative Z.
            entry.rootTransform.set([
                root[0], root[1], -root[2], 0,
                root[3], root[4], -root[5], 0,
                -root[6], -root[7], root[8], 0,
                root[9] / 128, -root[10] / 128, -root[11] / 128, 1,
            ]);
            entry.ready = true;
        }
    }

    compose(view, eye, originX, originZ, groundY, placements) {
        for (const [id, m] of this.movement) {
            const {cos, sin, x, z, centreX, centreZ} = m;
            const dx = originX - centreX, dz = originZ - centreZ;
            const tx = x - originX + cos * dx + sin * dz;
            const tz = z - originZ - sin * dx + cos * dz;
            let result = this.composed.get(id);
            if (!result) {
                result = {matrix: new Float32Array(16), eye: new Float32Array(3), placement: new Float32Array(16),
                    modelView: new Float32Array(16)};
                this.composed.set(id, result);
            }
            // sd.at -> eu: translate by -1200 in positive-down fine units,
            // scale child Y, then animate. WebGL Y is positive up about groundY.
            const deck = placements?.get(id);
            // Keep the last appearance of a retiring mesh during replacement.
            // It no longer participates in active placement or picking.
            if (deck || !placements) {
                result.hidden = !!deck?.hidden;
                result.sceneTintHsl = result.hidden ? deck.type.sceneTintHsl : undefined;
            }
            const scale = result.hidden ? 0.01 : 1;
            const lift = result.hidden ? groundY * (1 - scale) + scale * 1200 / 128 : 0;
            result.placement.set([cos,0,-sin,0, 0,scale,0,0, sin,0,cos,0, tx,lift,tz,1]);
            result.eye.set([cos * (eye[0] - tx) - sin * (eye[2] - tz), eye[1],
                sin * (eye[0] - tx) + cos * (eye[2] - tz)]);
            const bob = this.entities.get(id);
            multiply(this.scratch, view.viewMatrix, result.placement);
            if (bob?.ready) {
                const root = bob.rootTransform;
                multiply(result.modelView, root, this.scratch);
                // Keep the idle rotation in view space and pivot it around the hull centre.
                // Rotating around the camera moves the entire hull by an amount that grows with depth.
                const v = view.viewMatrix;
                const worldX = x - originX, worldZ = z - originZ;
                const px = v[0] * worldX + v[4] * groundY + v[8] * worldZ + v[12];
                const py = v[1] * worldX + v[5] * groundY + v[9] * worldZ + v[13];
                const pz = v[2] * worldX + v[6] * groundY + v[10] * worldZ + v[14];
                result.modelView[12] += px - (root[0] * px + root[4] * py + root[8] * pz);
                result.modelView[13] += py - (root[1] * px + root[5] * py + root[9] * pz);
                result.modelView[14] += pz - (root[2] * px + root[6] * py + root[10] * pz);
            } else {
                result.modelView.set(this.scratch);
            }
            multiply(result.matrix, view.projectionMatrix, result.modelView);
        }
    }

    getTransform(id) {
        return this.composed.get(id);
    }
}
