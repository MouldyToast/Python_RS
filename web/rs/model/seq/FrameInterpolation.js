// TSPS Model.transformInterpolated: interpolate skeleton groups, with origin
// resets at their own groups, shortest-path rotations and discrete face alpha.
function angleDelta(from, to) {
    return ((to - from + 128) & 255) - 128;
}

export function animateFrame(model, frame, next, alpha, selected, match = false) {
    const { types, labels } = frame;
    const applies = group => !selected || types[group] === 0 || selected.has(group) === match;
    if (next?.baseId !== frame.baseId) next = undefined;
    if (!next || alpha <= 0 || alpha >= 1) {
        for (const [group, delta] of (next && alpha >= 1 ? next : frame).transforms) {
            if (applies(group)) model.transform(types[group], labels[group], ...delta);
        }
        return;
    }

    // A reset can occur after an alpha transform of a higher group.
    const from = frame.transforms.slice().sort(([a], [b]) => a - b);
    const to = next.transforms.slice().sort(([a], [b]) => a - b);
    let a = 0, b = 0;
    while (a < from.length || b < to.length) {
        const group = Math.min(from[a]?.[0] ?? Infinity, to[b]?.[0] ?? Infinity);
        const type = types[group];
        const neutral = type === 3 || type === 10 ? [128, 128, 128] : [0, 0, 0];
        const start = from[a]?.[0] === group ? from[a++][1] : neutral;
        const end = to[b]?.[0] === group ? to[b++][1] : neutral;
        let delta;
        if (type === 2) {
            const steps = start.map((value, axis) => angleDelta(value, end[axis]));
            delta = steps.includes(-128) ? start : start.map((value, axis) => value + steps[axis] * alpha);
        } else {
            delta = type === 5 ? start : start.map((value, axis) => value + (end[axis] - value) * alpha);
        }
        if (applies(group)) model.transform(type, labels[group], ...delta);
    }
}

export function animateInterleavedFrames(model, { frame, next, blend, overlay, masks }) {
    if (!overlay) {
        animateFrame(model, frame, next, blend);
        return;
    }
    const selected = new Set(masks);
    animateFrame(model, frame, next, blend, selected, false);
    model.resetAnimateOrigin();
    animateFrame(model, overlay.frame, overlay.next, overlay.blend, selected, true);
}
