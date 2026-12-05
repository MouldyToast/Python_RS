// TSPS Curve.getValue and CurveInterp, evaluated at the requested local tick.
// The rev 243 renderer's curve values are float32 and zero outside the key range.
const FLOAT_MAX = 3.4028234663852886e38;
const ULP = 1.1920929e-7;

function cubic(a, b, c, d, t) {
    const inverse = 1 - t;
    return a * inverse ** 3 + 3 * b * inverse ** 2 * t + 3 * c * inverse * t ** 2 + d * t ** 3;
}

function clampBezierControlPoints(first, second) {
    let reverse = Math.max(0, 1 - second);
    if (1 + first * (first - 2 + reverse) + (reverse - 2) * reverse + ULP > 0) {
        if (first + ULP < 1.3333334) {
            const root = Math.sqrt((first - 2) ** 2 - 4 * (first - 1) ** 2);
            reverse = Math.min((2 - first + root) / 2 - ULP,
                Math.max((2 - first - root) / 2 + ULP, reverse));
        } else {
            first = 1.3333334 - ULP;
            reverse = 0.33333334 - ULP;
        }
    }
    return [Math.fround(first), Math.fround(1 - reverse)];
}

export function getCurveValue([parametric, keys], tick) {
    if (tick < keys[0][0] || tick > keys.at(-1)[0]) return 0;
    let lo = 0, hi = keys.length - 1;
    while (lo < hi) {
        const middle = Math.ceil((lo + hi) / 2);
        if (keys[middle][0] > tick) hi = middle - 1;
        else lo = middle;
    }
    const [start, y, , , outX, outY] = keys[lo];
    if (tick === start || lo === keys.length - 1 || (outX === 0 && outY === 0)) return y;

    const [end, endY, inX, inY] = keys[lo + 1];
    if (outX === FLOAT_MAX && outY === FLOAT_MAX) return endY;
    const span = end - start;
    const progress = (tick - start) / span;
    if (!parametric) {
        const startTangent = outX ? outY / outX : 0;
        const endTangent = inX ? inY / inX : 0;
        return Math.fround(cubic(y, y + startTangent * span / 3,
            endY - endTangent * span / 3, endY, progress));
    }

    const startControl = Math.fround(outX * 0.33333334 / span);
    const endControl = Math.fround(1 - inX * 0.33333334 / span);
    let first = Math.max(0, startControl), second = Math.min(1, endControl);
    if (first > 1 || second < -1) [first, second] = clampBezierControlPoints(first, second);
    let startY = y + outY * 0.33333334, finishY = endY - inY * 0.33333334;
    if (startControl && first !== startControl) startY = y + (startY - y) * first / startControl;
    if (endControl !== 1 && second !== endControl) {
        finishY = endY - (endY - finishY) * (1 - second) / (1 - endControl);
    }

    let low = 0, high = 1;
    for (let iteration = 0; iteration < 24; iteration++) {
        const middle = (low + high) / 2;
        if (cubic(0, first, second, 1, middle) < progress) low = middle;
        else high = middle;
    }
    return Math.fround(cubic(y, startY, finishY, endY, (low + high) / 2));
}
