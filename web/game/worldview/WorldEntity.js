function copyPosition(src, dst) {
    dst.x = src.x;
    dst.y = src.y;
    dst.z = src.z;
    dst.orientation = src.orientation;
}

function createPosition() {
    return { x: 0, y: 0, z: 0, orientation: 0 };
}

const MOVE_DURATION_CYCLES = 30; // One 600 ms server tick at 20 ms per client cycle.
const START_BUFFER_CYCLES = 3;

export class WorldEntity {
    worldViewId;
    ownerWorldViewId = -1;

    position = createPosition();
    pathSteps;
    pendingPathStepCount = 0;
    interpolationInitialized = false;
    /** False until the first WORLDENTITY_INFO spawn places the entity in the world. */
    hasPosition = false;

    configId = -1;
    actionMask = 31;
    /** 0=mode0 (default), 1=mode1 (overlap ghost), 2=mode2 (pre-scene) */
    drawMode = 0;
    /** Active sequence animation id (-1 = none, overrides config idle anim). */
    sequenceAnimationId = -1;
    /** Current frame within the active sequence animation. */
    sequenceFrame = 0;

    interpStart = createPosition();
    interpTarget = createPosition();
    interpStartCycle = 0;
    interpEndCycle = 0;

    constructor(worldViewId) {
        this.worldViewId = worldViewId;
        this.pathSteps = Array.from({length: 9}, () => ({position: createPosition()}));
    }

    setPosition(pos) {
        this.hasPosition = true;
        copyPosition(pos, this.position);
        copyPosition(pos, this.pathSteps[0].position);
        this.pendingPathStepCount = 0;
        this.interpolationInitialized = false;
    }

    /** Queue a move after the decoder resolves it into absolute fine coordinates. */
    queuePosition(pos) {
        if (!this.hasPosition) {
            this.setPosition(pos);
            return;
        }
        this.enqueuePathStep(pos);
    }

    enqueuePathStep(pos) {
        // If full, drop the oldest waiting step and keep the active segment intact.
        const last = this.pendingPathStepCount < this.pathSteps.length ? this.pendingPathStepCount++ :
            this.pendingPathStepCount - (this.interpolationInitialized ? 2 : 1);
        for (let i = last; i > 0; i--) {
            const tmp = this.pathSteps[i];
            this.pathSteps[i] = this.pathSteps[i - 1];
            this.pathSteps[i - 1] = tmp;
        }

        copyPosition(pos, this.pathSteps[0].position);
    }

    interpolatePath(cycle, cycleFraction) {
        if (this.pendingPathStepCount === 0) return;
        const now = cycle + cycleFraction;
        if (!this.interpolationInitialized) {
            // Buffer the start once. Adding the margin to each step puts playback behind the server.
            this.beginPathStepInterpolation(now + START_BUFFER_CYCLES);
            this.interpolationInitialized = true;
        }

        while (this.interpolateAtCycleFloat(now)) {
            this.pendingPathStepCount--;
            if (this.pendingPathStepCount === 0) {
                this.setPosition(this.interpTarget);
                return;
            }
            this.beginPathStepInterpolation(this.interpEndCycle);
        }
    }

    beginPathStepInterpolation(cycle) {
        copyPosition(this.position, this.interpStart);
        // Packets build their deltas from pathSteps[0], while playback consumes the oldest step.
        copyPosition(this.pathSteps[this.pendingPathStepCount - 1].position, this.interpTarget);
        this.interpStartCycle = cycle;
        this.interpEndCycle = cycle + MOVE_DURATION_CYCLES;
    }

    interpolateAtCycleFloat(cycle) {
        const complete = cycle >= this.interpEndCycle;
        const progress = complete ? 1 : (cycle - this.interpStartCycle) / MOVE_DURATION_CYCLES;
        interpolatePosition(this.interpStart, this.interpTarget, progress, this.position);
        return complete;
    }
}

function interpolatePosition(
    start,
    target,
    progress,
    out,
) {
    const t = Math.max(0, Math.min(1, progress));

    out.x = start.x + (((target.x - start.x) * t) | 0);
    out.z = start.z + (((target.z - start.z) * t) | 0);

    // Orientation wraparound: find shortest path around the 2048-unit circle
    let angleDelta = (target.orientation - start.orientation) & 2047;
    if (angleDelta > 1024) {
        angleDelta = -(2048 - angleDelta);
    }
    out.orientation = (start.orientation + ((angleDelta * t) | 0)) & 2047;
}
