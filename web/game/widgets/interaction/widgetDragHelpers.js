import { getDragDepth } from "../../../widgets/WidgetFlags.js";

export function resolveClickedWidgetParent(manager, widget) {
    const depth = getDragDepth(manager.getWidgetFlags(widget));
    let parent = widget;
    for (let i = 0; i < depth && parent; i++) parent = manager.getWidgetByUid(parent.parentUid);
    return (depth && parent) || widget.dragRenderArea || manager.getWidgetByUid(widget.parentUid);
}
