// Static opaque scenery shares a vertex layout and uniforms within each square.
export function renderGeometryPass(gl, drawBackend, layout, drawRanges) {
    if (!layout || !drawRanges.length) return;
    gl.bindVertexArray(layout);
    drawBackend.draw(drawRanges);
}
