// Input can arrive after CC_DELETEALL and before the next paint. As in TSPS,
// collect live hits for rebuilt layers without replacing the previous draw's
// bounds, which are still needed to clear the old pixels.
import { renderWidgetTreeGL } from "../../../widgets/gl/widgetsGl/renderWidgetTree.js";

export function getWidgetInputHits(overlay) {
    const manager = overlay.client?.widgetManager;
    const hits = overlay.hitRects;
    if (!manager?.childRebuilds?.size || manager.batchDepth) return hits;
    const roots = new Set();
    for (const parent of manager.childRebuilds.keys()) {
        const root = manager.rootWidgets[parent.rootIndex];
        if (root) roots.add(root);
    }
    if (!roots.size) return hits;
    manager.layoutPendingRebuilds();
    const hitRects = [];
    for (const hit of hits) {
        const root = manager.rootWidgets[hit.widget.rootIndex];
        if (!roots.has(root)) {
            hitRects.push(hit);
        } else if (hit.widget === root && !manager.isEffectivelyHidden(root.uid)) {
            renderWidgetTreeGL(undefined, root, {
                manager, hitRects, hitsOnly: true, origin: manager.getWidgetOffset(root),
                clip: {x0: 0, y0: 0, x1: manager.canvasWidth, y1: manager.canvasHeight},
            });
        }
    }
    return hitRects;
}
