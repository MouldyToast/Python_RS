import { actorHeading } from "../scene_actor.js";
import { DEFAULT_PLAYER_ANIM, isForcedMovementActive, isPlayerMoving } from "./ecs/PlayerEcs.js";

// Movement sequence stepping follows TSPS PlayerAnimController. Frame, cycle
// and loop counter survive appearance and sequence changes.
const CLIENT_CYCLE_MS = 20;

function stepMovementCachedSequence(state, sequence, ticks) {
    const { skeletalDuration, frameStep, maxLoops } = sequence;
    for (let tick = 0; tick < ticks; tick++) {
        state.frame++;
        if (state.frame < skeletalDuration) continue;
        state.frame -= frameStep;
        if (maxLoops !== null) state.loops++;
        if (frameStep <= 0 || state.frame < 0 || state.frame >= skeletalDuration ||
            (maxLoops !== null && state.loops >= maxLoops)) {
            state.frame = state.loops = 0;
        }
    }
    if (ticks > 0) state.cycle = 0;
}

function movementSequence(actor, now, anim) {
    if (now >= actor.ends || (actor.gait !== "walk" && actor.gait !== "run")) {
        if (now < actor.turnEnds && Math.abs(actor.turn) >= Math.PI / 32) {
            return anim[1] >= 0 ? anim[1] : anim[2];
        }
        return anim[0];
    }
    const delta = actorHeading(actor, now) - actor.moveHeading;
    let yaw = Math.round(delta * 1024 / Math.PI) & 2047;
    if (yaw > 1024) yaw -= 2048;
    let slot = 2;
    if (Math.abs(yaw) > 256) slot = yaw >= -768 && yaw < 0 ? 4 : yaw > 0 && yaw < 768 ? 5 : 3;
    const walk = anim[slot] >= 0 ? anim[slot] : anim[2];
    return actor.gait === "run" && walk === anim[2] && anim[6] >= 0 ? anim[6] : walk;
}

export function createPlayerAnimController(seqTypeLoader) {
    const states = new Map();

    function sampleMovement(actor, now, clientTick = false) {
        const anim = actor.anim ?? DEFAULT_PLAYER_ANIM;
        const seqId = clientTick ? actor.path.movementSequence : movementSequence(actor, now, anim);
        const sequence = seqId >= 0 ? seqTypeLoader?.load(seqId) : undefined;
        const previous = states.get(actor.id);
        const clock = Math.floor(now / CLIENT_CYCLE_MS);
        const state = previous && previous.name === actor.name ? previous :
            { name: actor.name, frame: 0, cycle: 0, loops: 0, clock };
        states.set(actor.id, state);
        // Animation stepping resumes from the visible frame after a suspended tab.
        const ticks = clientTick ? 1 : Math.min(50, clock - state.clock);
        state.clock = clock;
        if (!sequence || (!(sequence.skeletalDuration > 0) && !sequence.frameIds?.length)) {
            state.frame = state.cycle = state.loops = 0;
            return;
        }
        if (sequence.skeletalDuration > 0) {
            stepMovementCachedSequence(state, sequence, ticks);
            return { seqId, skeletalId: sequence.skeletalId, frame: state.frame % sequence.skeletalDuration, frameCycle: state.cycle };
        }

        for (let tick = 0; tick < ticks || state.frame >= sequence.frameIds.length; tick++) {
            state.cycle++;
            if (state.frame < sequence.frameIds.length && state.cycle > sequence.frameLengths[state.frame]) {
                state.cycle = 1;
                state.frame++;
            }
            if (state.frame < sequence.frameIds.length) continue;
            state.frame -= sequence.frameStep;
            if (sequence.maxLoops !== null) state.loops++;
            if (sequence.frameStep <= 0 || state.frame < 0 || state.frame >= sequence.frameIds.length ||
                (sequence.maxLoops !== null && state.loops >= sequence.maxLoops)) {
                state.frame = state.cycle = state.loops = 0;
            }
        }
        return { seqId, frame: state.frame, frameCycle: state.cycle, frameId: sequence.frameIds[state.frame] };
    }

    const actions = new Map();

    function sampleAction(actor, now, identity = actor.name) {
        const event = actor.action;
        let state = actions.get(actor.id);
        if (!state || state.name !== identity) {
            state = { name: identity };
            actions.set(actor.id, state);
        }
        const clock = Math.floor(now / CLIENT_CYCLE_MS);
        const moved = actor.started !== state.started;
        state.started = actor.started;
        if (event && state.stamp !== event.stamp) {
            if (event.seqId < 0) {
                state.stamp = event.stamp;
                state.active = undefined;
            } else {
                // Preserve the event clock while its sequence definition streams.
                if (state.pending !== event.stamp) {
                    state.pending = event.stamp;
                    state.pendingPath = actor.actionPath;
                    state.cancelPendingOnMove = moved;
                    state.start = Math.floor((event.receivedAt ?? now) / CLIENT_CYCLE_MS) +
                        event.delay - Math.floor(event.age);
                }
                const sequence = seqTypeLoader?.load(event.seqId);
                if (sequence) {
                    state.stamp = event.stamp;
                    const previous = state.active;
                    if (previous?.seqId === event.seqId && (sequence.replyMode ?? 2) !== 1) {
                        if ((sequence.replyMode ?? 2) === 2) previous.loops = 0;
                    } else if (!previous || (sequence.forcedPriority ?? 5) >= (previous.sequence.forcedPriority ?? 5)) {
                        state.active = { seqId: event.seqId, sequence, clock: state.start,
                            frame: 0, cycle: 0, loops: 0,
                            actionPath: previous?.seqId === event.seqId ? previous.actionPath : state.pendingPath };
                        if (state.cancelPendingOnMove && sequence.priority === 1) state.active = undefined;
                    }
                }
            }
        }
        if (moved && state.active?.sequence.priority === 1) state.active = undefined;
        const action = state.active;
        if (!action || clock < action.clock) return;
        const { sequence, seqId } = action;
        const count = sequence.skeletalDuration ?? sequence.frameIds.length;
        const maxLoops = sequence.maxLoops ?? 99;
        while (action.clock < clock) {
            action.clock++;
            if (sequence.skeletalDuration) {
                action.frame++;
                action.cycle = 0;
            } else if (++action.cycle > sequence.frameLengths[action.frame]) {
                action.frame++;
                action.cycle = 1;
            }
            if (action.frame < count) continue;
            action.frame -= sequence.frameStep;
            if (sequence.frameStep <= 0 || action.frame < 0 || action.frame >= count || ++action.loops >= maxLoops) {
                state.active = undefined;
                return;
            }
        }
        const { frame } = action;
        if (sequence.skeletalDuration) return { seqId, sequence, skeletalId: sequence.skeletalId, frame, frameCycle: action.cycle,
            masks: sequence.masks, skeletalMasks: sequence.skeletalMasks };
        return { seqId, sequence, frame, frameCycle: action.cycle, masks: sequence.masks, skeletalMasks: sequence.skeletalMasks,
            frameId: sequence.frameIds[frame] };
    }

    function hasActionSteps(actor, action) {
        const snapshot = action.actionPath;
        return !!snapshot && actor.path === snapshot.path &&
            snapshot.steps > actor.path.completedSteps - snapshot.completedSteps;
    }

    return {
        sampleAction,
        prepareAction(actor, now) {
            const previousCycle = now - CLIENT_CYCLE_MS;
            sampleAction(actor, previousCycle);
            const state = actions.get(actor.id);
            const action = state.active;
            if (!action) return;
            action.delay = Math.max(0, action.clock - Math.floor(previousCycle / CLIENT_CYCLE_MS));
            const {precedenceAnimating, priority} = action.sequence;
            action.blocksMovement = action.delay === 0 && isPlayerMoving(actor) &&
                (hasActionSteps(actor, action) ? precedenceAnimating : priority) === 0;
            return action;
        },
        tick(actors, now) {
            const clock = Math.floor(now / CLIENT_CYCLE_MS);
            for (const actor of actors) {
                actor.path.movementPose = sampleMovement(actor, now, true);
                const state = actions.get(actor.id);
                const action = state?.active;
                if (action && action.clock <= clock && action.sequence.precedenceAnimating === 1 &&
                    hasActionSteps(actor, action) && !isForcedMovementActive(actor, now)) {
                    // TSPS holds sequenceDelay at one until the captured steps are consumed.
                    action.clock = clock + 1;
                    actor.path.actionPose = undefined;
                } else {
                    actor.path.actionPose = sampleAction(actor, now);
                }
            }
        },
        sample(actor, now, action) {
            if (action === undefined) action = actor.path ? actor.path.actionPose : sampleAction(actor, now);
            const movement = actor.path ? actor.path.movementPose : sampleMovement(actor, now);
            if (!action) return movement;
            const moving = actor.path ? actor.path.stepSpeed > 0 :
                now < actor.ends && (actor.gait === "walk" || actor.gait === "run");
            return moving && movement && (action.skeletalId === undefined ? action.masks?.length :
                movement.skeletalId === undefined || action.skeletalMasks !== undefined)
                ? { ...action, overlay: movement } : action;
        },
        retain(active) {
            for (const id of actions.keys()) {
                if (!active.has(id)) actions.delete(id);
            }
            for (const id of states.keys()) {
                if (!active.has(id)) states.delete(id);
            }
        },
    };
}
