const WIDTH = 128;
const HEIGHT = 256;
const TICK_MS = 20;

export function startTitleFlames(root, art, runes) {
    if (!runes.length || matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const canvas = document.createElement("canvas");
    canvas.className = art.className;
    canvas.width = art.width;
    canvas.height = art.height;
    const context = canvas.getContext("2d");
    if (!context) return;

    const flame = document.createElement("canvas");
    flame.width = WIDTH;
    flame.height = HEIGHT;
    const flameContext = flame.getContext("2d");
    if (!flameContext) return;
    const image = flameContext.createImageData(WIDTH, HEIGHT);
    const left = Math.floor((art.width - 765) / 2) - 22;
    const right = art.width - left - WIDTH;
    let heat = new Uint8Array(WIDTH * HEIGHT);
    let next = new Uint8Array(heat.length);
    let lastFrame;
    let frame;
    let elapsed = 0;
    let tick = 0;
    let runeIndex = 0;

    function advance() {
        const bottom = (HEIGHT - 1) * WIDTH;
        for (let x = 10; x < WIDTH - 10; x++) {
            heat[bottom + x] = Math.random() < 0.52 ? 255 : 0;
        }
        for (let y = HEIGHT - 17; y < HEIGHT - 2; y++) {
            heat[y * WIDTH + 8 + Math.floor(Math.random() * (WIDTH - 16))] = 220;
        }
        for (let y = 0; y < HEIGHT - 1; y++) {
            const row = y * WIDTH;
            const below = row + WIDTH;
            const drift = Math.round(Math.sin(y / 21 + tick / 18));
            for (let x = 2; x < WIDTH - 2; x++) {
                const source = below + x + drift;
                const average = (heat[source - 1] + heat[source] * 2 + heat[source + 1]) / 4;
                next[row + x] = Math.max(0, average - Math.random() * 2.4);
            }
        }
        [heat, next] = [next, heat];
        if (++tick % HEIGHT === 0) {
            const rune = runes[runeIndex++ % runes.length];
            const xOffset = Math.floor((WIDTH - rune.width) / 2) + rune.x;
            const yOffset = HEIGHT - rune.height - 20 + rune.y;
            for (let y = 0; y < rune.frameHeight; y++) {
                for (let x = 0; x < rune.frameWidth; x++) {
                    const targetX = xOffset + x;
                    const targetY = yOffset + y;
                    if (targetX >= 0 && targetX < WIDTH && targetY >= 0 && targetY < HEIGHT &&
                        rune.pixels[(y * rune.frameWidth + x) * 4 + 3]) {
                        heat[targetY * WIDTH + targetX] = 0;
                    }
                }
            }
        }
    }

    function render(now) {
        elapsed += Math.min(now - (lastFrame ?? now), 80);
        if (elapsed >= TICK_MS) {
            while (elapsed >= TICK_MS) {
                advance();
                elapsed -= TICK_MS;
            }
            for (let i = 0; i < heat.length; i++) {
                const value = heat[i];
                const pixel = i * 4;
                image.data[pixel] = Math.min(255, value * 4);
                image.data[pixel + 1] = Math.min(255, Math.max(0, value - 64) * 4);
                image.data[pixel + 2] = Math.min(255, Math.max(0, value - 128) * 4);
                image.data[pixel + 3] = value;
            }
            flameContext.putImageData(image, 0, 0);
            context.clearRect(0, 0, canvas.width, HEIGHT + 8);
            context.drawImage(flame, left, 8);
            context.drawImage(flame, right, 8);
        }
        lastFrame = now;
        frame = requestAnimationFrame(render);
    }

    function syncVisibility() {
        if (root.hidden) {
            cancelAnimationFrame(frame);
            frame = undefined;
            lastFrame = undefined;
        } else if (frame === undefined) {
            frame = requestAnimationFrame(render);
        }
    }

    art.after(canvas);
    new MutationObserver(syncVisibility).observe(root, {
        attributes: true,
        attributeFilter: ["hidden"],
    });
    syncVisibility();
}
