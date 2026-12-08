// The flash marker follows TSPS's two concentric circles.
const flashes = new WeakMap();

export function getWorldMapFlashTexture(renderer) {
    if (flashes.has(renderer)) return flashes.get(renderer);
    const canvas = new OffscreenCanvas(30, 30);
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    for (const [radius, color] of [[15, "rgba(255,255,0,0.5)"], [7, "#fff"]]) {
        ctx.beginPath();
        ctx.arc(15, 15, radius, 0, Math.PI * 2);
        ctx.fillStyle = color;
        ctx.fill();
    }
    const texture = renderer.texture(canvas);
    flashes.set(renderer, texture);
    return texture;
}
