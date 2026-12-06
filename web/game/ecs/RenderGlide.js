export function glideOffset(from, to, fraction) {
    if (fraction >= 1) return 0;
    const back = from - to;
    if (Math.abs(back) > 64) return 0;
    return Math.trunc(back * (1 - Math.max(0, fraction)));
}
