export function Canvas(host, renderer) {
    host.appendChild(renderer.canvas);
    renderer.attachResizeObserver();
    requestAnimationFrame(renderer.forceResize);
}
