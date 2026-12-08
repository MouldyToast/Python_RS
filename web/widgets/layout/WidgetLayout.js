// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export function alignSize(w, parentW, parentH) {
    const widthMode = (w.widthMode ?? 0) | 0;
    const heightMode = (w.heightMode ?? 0) | 0;
    // Absolute, minus-parent and proportional sizes first, for both axes.
    if (widthMode === 1) {
        // setsize_minus -> parent - raw
        w.width = (parentW | 0) - (w.rawWidth | 0);
    } else if (widthMode === 2) {
        w.width = ((w.rawWidth | 0) * (parentW | 0)) >> 14;
    } else if (widthMode !== 4) {
        w.width = w.rawWidth | 0;
    }
    if (heightMode === 1) {
        // setsize_minus -> parent - raw
        w.height = (parentH | 0) - (w.rawHeight | 0);
    } else if (heightMode === 2) {
        w.height = ((w.rawHeight | 0) * (parentH | 0)) >> 14;
    } else if (heightMode !== 4) {
        w.height = w.rawHeight | 0;
    }
    // Then the aspect mode, from the other axis as just computed. The ratio is the component's
    // aspect (1:1 unless set), not its raw size.
    const aspectW = ((w.aspectWidth ?? 1) | 0) || 1;
    const aspectH = ((w.aspectHeight ?? 1) | 0) || 1;
    if (widthMode === 4) w.width = (((w.height | 0) * aspectW) / aspectH) | 0;
    if (heightMode === 4) w.height = (((w.width | 0) * aspectH) / aspectW) | 0;
    if (w.maxWidth !== undefined) w.width = Math.min(w.width ?? 0, Math.max(1, w.maxWidth));
    if (w.maxHeight !== undefined) w.height = Math.min(w.height ?? 0, Math.max(1, w.maxHeight));
}

export function alignPosition(w, parentW, parentH) {
    // PARITY: Preserve the widget's original position modes from cache.
    // Interfaces like level up dialog (233) use xPosMode=1, yPosMode=1 to center
    // themselves within their container (e.g., chatbox MES_LAYER).
    const effectiveXMode = (w.xPositionMode ?? 0) | 0;
    const effectiveYMode = (w.yPositionMode ?? 0) | 0;

    // x
    if (effectiveXMode === 0) {
        w.x = w.rawX | 0;
    } else if (effectiveXMode === 1) {
        w.x = (((parentW - (w.width | 0)) / 2) | 0) + (w.rawX | 0);
    } else if (effectiveXMode === 2) {
        w.x = (parentW - (w.width | 0) - (w.rawX | 0)) | 0;
    } else if (effectiveXMode === 3) {
        w.x = ((w.rawX | 0) * (parentW | 0)) >> 14;
    } else if (effectiveXMode === 4) {
        w.x =
            (((parentW - (w.width | 0)) / 2) | 0) +
            (((w.rawX | 0) * (parentW | 0)) >> 14);
    } else {
        // 5
        w.x =
            (parentW -
                (w.width | 0) -
                (((w.rawX | 0) * (parentW | 0)) >> 14)) |
            0;
    }
    // y
    if (effectiveYMode === 0) {
        w.y = w.rawY | 0;
    } else if (effectiveYMode === 1) {
        w.y = ((((parentH - (w.height | 0)) / 2) | 0) + (w.rawY | 0)) | 0;
    } else if (effectiveYMode === 2) {
        w.y = (parentH - (w.height | 0) - (w.rawY | 0)) | 0;
    } else if (effectiveYMode === 3) {
        w.y = ((w.rawY | 0) * (parentH | 0)) >> 14;
    } else if (effectiveYMode === 4) {
        w.y =
            (((parentH - (w.height | 0)) / 2) | 0) +
            (((w.rawY | 0) * (parentH | 0)) >> 14);
    } else {
        w.y =
            (parentH -
                (w.height | 0) -
                (((w.rawY | 0) * (parentH | 0)) >> 14)) |
            0;
    }
}

/**
 * PARITY: Perform layout on a SINGLE widget without recursing into children.
 * Used by ensureLayout() for JIT (lazy) layout validation.
 * Calculates size and position based on raw values and parent dimensions.
 */
export function layoutSingleWidget(w, parentW, parentH) {
    if (w == null) return;
    alignSize(w, parentW, parentH);
    // IF1 inventory grid: rawWidth/rawHeight are slot counts; override physical size
    if (!w.isIf3 && ((w.type ?? 0) | 0) === 2) {
        const cols = (w.gridColumns ?? w.rawWidth | 0) | 0;
        const rows = (w.gridRows ?? w.rawHeight | 0) | 0;
        const sw = 32 | 0;
        const sh = 32 | 0;
        const px =
            (w.gridXPitch && w.gridXPitch > 0
                ? w.gridXPitch
                : sw) | 0;
        const py =
            (w.gridYPitch && w.gridYPitch > 0
                ? w.gridYPitch
                : sh) | 0;
        w.width = Math.max(1, cols * px);
        w.height = Math.max(1, rows * py);
    }
    alignPosition(w, parentW, parentH);
    clampScroll(w);
}

/** OSRS keeps a component's scroll inside its scroll area whenever it is laid out. */
function clampScroll(w) {
    if (typeof w.scrollX === "number") {
        const maxX = ((w.scrollWidth ?? 0) | 0) - (w.width | 0);
        if (w.scrollX > maxX) w.scrollX = maxX;
        if (w.scrollX < 0) w.scrollX = 0;
    }
    if (typeof w.scrollY === "number") {
        const maxY = ((w.scrollHeight ?? 0) | 0) - (w.height | 0);
        if (w.scrollY > maxY) w.scrollY = maxY;
        if (w.scrollY < 0) w.scrollY = 0;
    }
}

/**
 * Align the full tree given a host size, with IF1 special-case for inventory grids.
 * @param root The root widget to layout
 * @param hostW Host/parent width
 * @param hostH Host/parent height
 * @param getStaticChildren Optional callback to get static children by parent UID
 */
export function layoutWidgets(
    root,
    hostW,
    hostH,
    getStaticChildren,
) {
    if (root == null) return;
    function visit(w, pw, ph) {
        if (w == null) return;
        layoutSingleWidget(w, pw, ph);
        // Mark as valid after layout
        w.isLayoutValid = true;

        const baseChildW = w.width | 0;
        const baseChildH = w.height | 0;
        // Children of scroll containers are aligned relative to the scroll area,
        // not just the visible viewport.
        const sw = (w.scrollWidth ?? 0) | 0;
        const sh = (w.scrollHeight ?? 0) | 0;
        const childW = sw !== 0 ? sw : baseChildW;
        const childH = sh !== 0 ? sh : baseChildH;

        // Layout static children (by parent UID)
        if (getStaticChildren && typeof w.uid === "number") {
            const staticChildren = getStaticChildren(w.uid);
            for (const c of staticChildren) {
                if (c != null) visit(c, childW, childH);
            }
        }

        // Layout dynamic children (from CC_CREATE)
        if (Array.isArray(w.children)) {
            for (const c of w.children) {
                if (c != null) visit(c, childW, childH);
            }
        }
    }
    visit(root, hostW | 0, hostH | 0);
}
