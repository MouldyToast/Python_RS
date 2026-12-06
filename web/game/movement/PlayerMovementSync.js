// TSPS keeps route turns when presenting a compact run endpoint. The browser
// bridge already has the validated middle tile, so it can supply that waypoint.
export function runCornerWaypoint(previous, next) {
    const corner = next.runCorner;
    if (corner && previous && corner[0] === previous.x && corner[1] === previous.z) {
        return { x: corner[2], z: corner[3] };
    }
}

export function buildRunPath(previous, movement, waypoint, now) {
    const previousPath = now < previous.ends ? previous.runPath : undefined;
    if (!waypoint && !previousPath) return;

    const points = [];
    if (previousPath) {
        const travelled = pathDistance(previous, now);
        for (const leg of previousPath.legs) {
            if (leg.end > travelled) points.push(leg.to);
        }
    } else if (now < previous.ends) {
        points.push({ x: previous.x, z: previous.z });
    }
    if (waypoint) points.push(waypoint);
    points.push({ x: movement.x, z: movement.z });

    // Once the last turn is behind the player, return to ordinary interpolation.
    if (!waypoint && points.length === 2) {
        const [origin, destination] = points;
        const dx = origin.x - movement.from.x, dz = origin.z - movement.from.z;
        const nextX = destination.x - origin.x, nextZ = destination.z - origin.z;
        if (Math.abs(dx * nextZ - dz * nextX) < 1e-9 && dx * nextX + dz * nextZ >= 0) return;
    }

    let from = movement.from;
    let length = 0;
    const legs = [];
    for (const to of points) {
        const distance = Math.max(Math.abs(to.x - from.x), Math.abs(to.z - from.z));
        if (!distance) continue;
        length += distance;
        legs.push({ from, to, distance, end: length });
        from = to;
    }
    if (legs.length > 1 || waypoint) return { legs, length };
}

function pathDistance(actor, now) {
    const progress = Math.max(0, (now - actor.started) / (actor.ends - actor.started));
    return progress * actor.runPath.length;
}

export function runPathPosition(actor, now) {
    const distance = pathDistance(actor, now);
    const leg = actor.runPath.legs.find(part => distance < part.end);
    if (!leg) return actor;
    const progress = 1 - (leg.end - distance) / leg.distance;
    return {
        x: leg.from.x + (leg.to.x - leg.from.x) * progress,
        z: leg.from.z + (leg.to.z - leg.from.z) * progress,
    };
}

export function runPathHeading(actor, now) {
    const distance = pathDistance(actor, now);
    const leg = actor.runPath.legs.find(part => distance < part.end);
    if (leg) return Math.atan2(leg.to.x - leg.from.x, leg.from.z - leg.to.z);
}
