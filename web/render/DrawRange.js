export function newDrawRange(offset, elements, instances = 1) {
    return [offset, elements, instances];
}

export const NULL_DRAW_RANGE = newDrawRange(0, 0, 0);
