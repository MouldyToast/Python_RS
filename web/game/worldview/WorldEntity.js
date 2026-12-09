function copyPosition(src, dst) {
    dst.x = src.x;
    dst.y = src.y;
    dst.z = src.z;
    dst.orientation = src.orientation;
}

function createPosition() {
    return { x: 0, y: 0, z: 0, orientation: 0 };
}

function createPathStep() {
    return { position: createPosition(), cycle: 0 };
}

/** OSRS: worldEntityInterpolationDurationMs=600 / clientTickDurationMs=20 = 30, + 3 = 33. */
const INTERPOLATION_DURATION_TICKS = 33;

export class WorldEntity {
    worldViewId;
    ownerWorldViewId = -1;

    position = createPosition();
    pathSteps;
    pendingPathStepCount = 0;
    interpolationInitialized = false;
    hasInterpolated = false;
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
        this.pathSteps = new Array(10);
        for (let i = 0; i < 10; i++) {
            this.pathSteps[i] = createPathStep();
        }
    }

    setPosition(pos) {
        this.hasPosition = true;
        this.hasInterpolated = false;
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
        if (this.pendingPathStepCount < 9) {
            this.pendingPathStepCount++;
        }

        for (let i = this.pendingPathStepCount; i > 0; i--) {
            const tmp = this.pathSteps[i];
            this.pathSteps[i] = this.pathSteps[i - 1];
            this.pathSteps[i - 1] = tmp;
        }

        copyPosition(pos, this.pathSteps[0].position);
    }

    interpolatePath(cycle, cycleFraction) {
        if (!this.hasPosition) return;
        if (this.pendingPathStepCount === 0) {
            this.setPosition(this.pathSteps[0].position);
            return;
        }

        if (!this.interpolationInitialized) {
            if (this.hasInterpolated) {
                this.interpolateAtCycleFloat(cycle - 1);
            }
            this.beginPathStepInterpolation(cycle);
            this.interpolationInitialized = true;
        }

        if (this.interpolateAtCycleFloat(cycle + cycleFraction)) {
            this.pendingPathStepCount--;
            this.interpolationInitialized = false;
        }

        this.hasInterpolated = true;
    }

    beginPathStepInterpolation(cycle) {
        copyPosition(this.position, this.interpStart);
        copyPosition(this.pathSteps[0].position, this.interpTarget);
        this.interpStartCycle = cycle - 1;
        this.interpEndCycle = cycle + INTERPOLATION_DURATION_TICKS;
    }

    interpolateAtCycleFloat(cycle) {
        if (this.interpStartCycle >= this.interpEndCycle) {
            copyPosition(this.interpTarget, this.position);
            return true;
        }

        const progress =
            (cycle - this.interpStartCycle) / (this.interpEndCycle - this.interpStartCycle);
        interpolatePosition(this.interpStart, this.interpTarget, progress, this.position);
        return progress >= 1.0;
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
