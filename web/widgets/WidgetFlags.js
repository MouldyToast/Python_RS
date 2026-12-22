export const MAX_WIDGET_OPS = 32;
export const FLAG_DRAG_ON = 1 << 20;
export const getDragDepth = flags => (flags >>> 17) & 7;

export function shouldTransmitAction(flags, index, opMask = 0) {
    if (index < 0 || index >= MAX_WIDGET_OPS) return false;
    return Boolean(((opMask | ((flags >>> 1) & 0x3ff)) >>> index) & 1);
}
