// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export function initializeWidgetItemModel(widget, obj) {
    widget.modelAngleX = widget.rotationX = obj.xan2d | 0;
    widget.modelAngleY = widget.rotationY = obj.yan2d | 0;
    widget.modelAngleZ = widget.rotationZ = obj.zan2d | 0;
    widget.modelOffsetX = obj.offsetX2d | 0;
    widget.modelOffsetY = obj.offsetY2d | 0;
    const widthUnits = (widget.modelZoomWidthUnits ?? 0) | 0;
    const width = widthUnits > 0 ? widthUnits : widget.rawWidth | 0;
    const zoom = Math.max(1, obj.zoom2d | 0);
    widget.modelZoom = width > 0 ? Math.max(1, Math.floor(zoom * 32 / width)) : zoom;
}
