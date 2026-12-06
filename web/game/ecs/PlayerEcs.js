// Forced-movement offsets are relative to the synced tile and timed in 20 ms cycles.
const CLIENT_CYCLE_MS = 20;

export function startForcedMovement(previousPosition, snapshot, now) {
    const move = snapshot.forcedMovement;
    const decodedAt = move.receivedAt ?? now;
    const start = decodedAt + move.startCycle * CLIENT_CYCLE_MS;
    const end = decodedAt + move.endCycle * CLIENT_CYCLE_MS;
    if (now > end) return undefined;
    const from = { x: snapshot.x + move.startDeltaX, z: snapshot.z + move.startDeltaZ };
    return {
        id: move.id, start, end, from,
        approachFrom: previousPosition ?? from, decodedAt: now,
        target: { x: snapshot.x + move.endDeltaX, z: snapshot.z + move.endDeltaZ },
        heading: -(move.direction & 2047) * Math.PI / 1024,
    };
}

export function isForcedMovementActive(actor, now) {
    return actor.forcedMove !== undefined && now <= actor.forcedMove.end;
}

export function forcedMovementPosition(move, now) {
    const approaching = now < move.start;
    const from = approaching ? move.approachFrom : move.from;
    const to = approaching ? move.from : move.target;
    const start = approaching ? move.decodedAt : move.start;
    const end = approaching ? move.start : move.end;
    if (now >= end) return to;
    const t = Math.max(0, (now - start) / (end - start));
    return { x: from.x + (to.x - from.x) * t, z: from.z + (to.z - from.z) * t };
}

// The visual position uses 128 fine units per tile. The bridge's x/z remain
// the latest confirmed tile for scene streaming and for the next path origin.
const TILE_SIZE = 128;
const TURN_RATE = Math.PI * 2 / (2048 * CLIENT_CYCLE_MS);
const MAX_INTERP_QUEUE = 32;

export function playerHeading(player, now) {
    if (isForcedMovementActive(player, now)) return player.forcedMove.heading;
    if (!player.turn || now >= player.turnEnds) return player.heading;
    const progress = Math.max(0, (now - player.turnStarted) / (player.turnEnds - player.turnStarted));
    return player.turnFrom + player.turn * progress;
}

export function turnPlayer(player, heading, now) {
    if (heading === player.heading) return;
    const from = playerHeading(player, now);
    const turn = Math.atan2(Math.sin(heading - from), Math.cos(heading - from));
    Object.assign(player, { heading, turn, turnFrom: from, turnStarted: now,
        turnEnds: now + Math.abs(turn) / (TURN_RATE * 32) });
}

export function queuePlayerSteps(player, origin, steps, now) {
    const x = origin.x * TILE_SIZE, z = origin.z * TILE_SIZE;
    let path = origin.playerPath;
    if (path) {
        const originIndex = path.queue.findIndex(step => step.x === x && step.z === z);
        if (originIndex >= 0) path.queue.length = originIndex + 1;
        else if (path.x === x && path.z === z) path.queue.length = 0;
        else path = undefined;
    }
    const cycle = Math.floor(now / CLIENT_CYCLE_MS);
    path ??= { x, z, fromX: x, fromZ: z, cycle, queue: [] };
    if (!path.queue.length) path.cycle = cycle;
    if (path.queue.length + steps.length > MAX_INTERP_QUEUE) {
        player.ends = now;
        player.gait = "idle";
        return;
    }
    for (const step of steps) {
        path.queue.push({ x: step.x * TILE_SIZE, z: step.z * TILE_SIZE, traversal: step.traversal });
    }
    player.playerPath = path;
    player.ends = Infinity;
}

export function advancePlayerMovement(player, now) {
    const path = player.playerPath;
    if (!path) return;
    const cycle = Math.floor(now / CLIENT_CYCLE_MS);
    while (path.cycle < cycle && path.queue.length) {
        const step = path.queue[0];
        const stepTime = ++path.cycle * CLIENT_CYCLE_MS;
        const dx = step.x - path.x, dz = step.z - path.z;
        // TSPS selects the movement pose from the rotation before this cycle's turn.
        const heading = Math.atan2(Math.sign(dx), -Math.sign(dz));
        const interacting = player.faceNpc != null && player.faceNpc >= 0;
        const delta = playerHeading(player, stepTime) - heading;
        let yaw = Math.round(delta * 1024 / Math.PI) & 2047;
        if (yaw > 1024) yaw -= 2048;
        if (!interacting) turnPlayer(player, heading, stepTime);
        let speed = yaw !== 0 && !interacting ? 2 : 4;
        if (path.queue.length > 3) speed = 8;
        else if (path.queue.length > 2) speed = 6;
        if (step.traversal === 2) speed *= 2;

        player.moveHeading = heading;
        player.movementYaw = yaw;
        player.gait = speed >= 8 ? "run" : "walk";
        path.fromX = path.x;
        path.fromZ = path.z;
        path.x += Math.sign(dx) * Math.min(Math.abs(dx), speed);
        path.z += Math.sign(dz) * Math.min(Math.abs(dz), speed);
        if (path.x === step.x && path.z === step.z) {
            path.queue.shift();
            if (!path.queue.length) player.ends = stepTime + CLIENT_CYCLE_MS;
        }
    }
}

export function playerMovementPosition(player, now) {
    advancePlayerMovement(player, now);
    const path = player.playerPath;
    const fraction = Math.max(0, Math.min(1, now / CLIENT_CYCLE_MS - path.cycle));
    return {
        x: (path.fromX + (path.x - path.fromX) * fraction) / TILE_SIZE,
        z: (path.fromZ + (path.z - path.fromZ) * fraction) / TILE_SIZE,
    };
}
