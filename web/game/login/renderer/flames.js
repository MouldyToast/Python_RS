/*
 * Adapted from TSPS client/game/login/LoginScreenAnimation.ts at ff104f9.
 * https://github.com/RSPSApp/tsps
 *
 * BSD 2-Clause License
 *
 * Copyright (c) 2022-2026, dennisdev, xrsps
 * All rights reserved.
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions are met:
 *
 * * Redistributions of source code must retain the above copyright notice, this
 *   list of conditions and the following disclaimer.
 *
 * * Redistributions in binary form must reproduce the above copyright notice,
 *   this list of conditions and the following disclaimer in the documentation
 *   and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
 * DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
 * FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
 * DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
 * SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
 * CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
 * OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
 * OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
 */
const WIDTH = 128;
const HEIGHT = 264;
const TICK_MS = 20;

const CLASSIC_FLAME_PALETTES = [
    [0x000000, 0xff0000, 0xffff00, 0xffffff, 0xffffff],
    [0x000000, 0x00ff00, 0x00ffff, 0xffffff, 0xffffff],
    [0x000000, 0x0000ff, 0xff00ff, 0xffffff, 0xffffff],
];

/**
 * A 256-entry flame palette running through five colours, 64 entries from each to the next. A
 * channel steps by (to - from + sign) / 64, which gives the classic palettes exactly (4 a step for
 * a full 0-255 run).
 */
function buildFlamePalette(colours) {
    const palette = new Int32Array(256);
    for (let segment = 0; segment < 4; segment++) {
        const from = colours[segment] ?? 0;
        const to = colours[segment + 1] ?? from;
        for (let i = 0; i < 64; i++) {
            let colour = 0;
            for (const shift of [16, 8, 0]) {
                const a = (from >> shift) & 0xff;
                const delta = ((to >> shift) & 0xff) - a;
                colour |= (a + Math.trunc((i * (delta + Math.sign(delta))) / 64)) << shift;
            }
            palette[segment * 64 + i] = colour;
        }
    }
    return palette;
}

export class LoginScreenAnimation {
    constructor(sprites, palettes = CLASSIC_FLAME_PALETTES) {
        this.sprites = sprites;
        [this.colorPaletteRed, this.colorPaletteGreen, this.colorPaletteBlue] =
            palettes.map(buildFlamePalette);
        this.currentPalette = new Int32Array(256);
        this.sineOffsets = new Int32Array(256);
        this.noiseMap = new Int32Array(32768);
        this.tempNoiseMap = new Int32Array(32768);
        this.fireBuffer = new Int32Array(32768);
        this.tempFireBuffer = new Int32Array(32768);
        this.sinePhase = 0;
        this.redFlashTimer = 0;
        this.greenFlashTimer = 0;
        this.noiseOffset = 0;
        this.sparkCycle = 0;
        this.resetNoiseMap(null);
    }

    resetNoiseMap(sprite) {
        for (let i = 0; i < this.noiseMap.length; i++) {
            this.noiseMap[i] = 0;
        }

        for (let i = 0; i < 5000; i++) {
            const index = Math.floor(Math.random() * 128 * 256);
            this.noiseMap[index] = Math.floor(Math.random() * 256);
        }

        for (let iter = 0; iter < 20; iter++) {
            for (let y = 1; y < 255; y++) {
                for (let x = 1; x < 127; x++) {
                    const idx = x + (y << 7);
                    this.tempNoiseMap[idx] = Math.floor(
                        (this.noiseMap[idx + 1] +
                            this.noiseMap[idx + 128] +
                            this.noiseMap[idx - 128] +
                            this.noiseMap[idx - 1]) /
                            4,
                    );
                }
            }
            const temp = this.noiseMap;
            this.noiseMap = this.tempNoiseMap;
            this.tempNoiseMap = temp;
        }

        if (sprite !== null) {
            const runeX = sprite.x + 16;
            const runeY = sprite.y + 16;

            let pixelIndex = 0;
            for (let y = 0; y < sprite.frameHeight; y++) {
                for (let x = 0; x < sprite.frameWidth; x++) {
                    if (sprite.pixels[pixelIndex++ * 4 + 3] !== 0) {
                        const mapX = x + runeX;
                        const mapY = y + runeY;
                        const mapIndex = mapX + (mapY << 7);
                        if (mapIndex >= 0 && mapIndex < this.noiseMap.length) {
                            this.noiseMap[mapIndex] = 0;
                        }
                    }
                }
            }
        }
    }

    updateFire(delta, cycle) {
        this.noiseOffset += delta * 128;
        if (this.noiseOffset > this.noiseMap.length) {
            this.noiseOffset -= this.noiseMap.length;
            if (this.sprites.length > 0) {
                const runeCount = Math.min(12, this.sprites.length);
                const runeIndex = (Math.random() * runeCount) | 0;
                this.resetNoiseMap(this.sprites[runeIndex]);
            }
        }

        let bufferIndex = 0;
        const rowsToMove = delta * 128;
        const rowsToKeep = (256 - delta) * 128;

        for (let i = 0; i < rowsToKeep; i++) {
            const noiseIdx = (bufferIndex + this.noiseOffset) & (this.noiseMap.length - 1);
            let value =
                (this.fireBuffer[rowsToMove + bufferIndex] -
                    (this.noiseMap[noiseIdx] * delta) / 6) |
                0;
            if (value < 0) value = 0;
            this.fireBuffer[bufferIndex++] = value;
        }

        const edgeMargin = 10;
        const innerRight = 128 - edgeMargin;

        for (let row = 256 - delta; row < 256; row++) {
            const rowOffset = row * 128;
            for (let col = 0; col < 128; col++) {
                const randomPct = (Math.random() * 100) | 0;
                if (randomPct < 50 && col > edgeMargin && col < innerRight) {
                    this.fireBuffer[col + rowOffset] = 255;
                } else {
                    this.fireBuffer[col + rowOffset] = 0;
                }
            }
        }

        if (this.redFlashTimer > 0) {
            this.redFlashTimer -= delta * 4;
            if (this.redFlashTimer < 0) {
                this.redFlashTimer = 0;
            }
        }
        if (this.greenFlashTimer > 0) {
            this.greenFlashTimer -= delta * 4;
            if (this.greenFlashTimer < 0) {
                this.greenFlashTimer = 0;
            }
        }

        if (this.redFlashTimer === 0 && this.greenFlashTimer === 0) {
            const flashChance = (Math.random() * (2000 / delta)) | 0;
            if (flashChance === 0) {
                this.redFlashTimer = 1024;
            }
            if (flashChance === 1) {
                this.greenFlashTimer = 1024;
            }
        }

        for (let i = 0; i < 256 - delta; i++) {
            this.sineOffsets[i] = this.sineOffsets[i + delta];
        }
        for (let i = 256 - delta; i < 256; i++) {
            this.sineOffsets[i] = Math.floor(
                Math.sin(this.sinePhase / 14) * 16 +
                    Math.sin(this.sinePhase / 15) * 14 +
                    Math.sin(this.sinePhase / 16) * 12,
            );
            this.sinePhase++;
        }

        this.sparkCycle += delta;
        const blurRadius = (((cycle & 1) + delta) / 2) | 0;

        if (blurRadius > 0) {
            const sparkMargin = 2;
            const sparkWidth = 128 - sparkMargin - sparkMargin;
            for (let i = 0; i < this.sparkCycle * 100; i++) {
                const sparkX = ((Math.random() * sparkWidth) | 0) + sparkMargin;
                const sparkY = ((Math.random() * 128) | 0) + 128;
                this.fireBuffer[sparkX + (sparkY << 7)] = 192;
            }
            this.sparkCycle = 0;

            for (let y = 0; y < 256; y++) {
                let sum = 0;
                const rowOffset = y * 128;
                for (let x = -blurRadius; x < 128; x++) {
                    if (x + blurRadius < 128) {
                        sum += this.fireBuffer[x + blurRadius + rowOffset];
                    }
                    if (x - (blurRadius + 1) >= 0) {
                        sum -= this.fireBuffer[x - (blurRadius + 1) + rowOffset];
                    }
                    if (x >= 0) {
                        this.tempFireBuffer[rowOffset + x] = (sum / (blurRadius * 2 + 1)) | 0;
                    }
                }
            }

            for (let x = 0; x < 128; x++) {
                let sum = 0;
                for (let y = -blurRadius; y < 256; y++) {
                    const colOffset = y * 128;
                    if (y + blurRadius < 256) {
                        sum += this.tempFireBuffer[blurRadius * 128 + colOffset + x];
                    }
                    if (y - (blurRadius + 1) >= 0) {
                        sum -= this.tempFireBuffer[x + colOffset - (blurRadius + 1) * 128];
                    }
                    if (y >= 0) {
                        this.fireBuffer[colOffset + x] = (sum / (blurRadius * 2 + 1)) | 0;
                    }
                }
            }
        }
    }

    updatePalette() {
        if (this.redFlashTimer > 0) {
            this.blendPalette(this.redFlashTimer, this.colorPaletteGreen);
        } else if (this.greenFlashTimer > 0) {
            this.blendPalette(this.greenFlashTimer, this.colorPaletteBlue);
        } else {
            for (let i = 0; i < 256; i++) {
                this.currentPalette[i] = this.colorPaletteRed[i];
            }
        }
    }

    blendPalette(fade, targetPalette) {
        for (let i = 0; i < this.currentPalette.length; i++) {
            if (fade > 768) {
                this.currentPalette[i] = this.blendColor(
                    this.colorPaletteRed[i],
                    targetPalette[i],
                    1024 - fade,
                );
            } else if (fade > 256) {
                this.currentPalette[i] = targetPalette[i];
            } else {
                this.currentPalette[i] = this.blendColor(
                    targetPalette[i],
                    this.colorPaletteRed[i],
                    256 - fade,
                );
            }
        }
    }

    blendColor(colorA, colorB, amount) {
        const inv = 256 - amount;
        const high = ((amount * (colorB & 0xff00) + inv * (colorA & 0xff00)) & 0xff0000) >>> 0;
        const low = ((amount * (colorB & 0xff00ff) + inv * (colorA & 0xff00ff)) & 0xff00ff00) >>> 0;
        return ((high + low) >>> 8) | 0;
    }

    paint(data) {
        this.updatePalette();
        data.fill(0);
        const width = WIDTH;
        let bufferIndex = 0;
        for (let y = 1; y < 255; y++) {
            const sineOffset = ((256 - y) * this.sineOffsets[y]) >> 8;
            const startX = Math.max(0, -sineOffset);
            const endX = Math.min(
                WIDTH,
                WIDTH - sineOffset,
            );

            bufferIndex += startX;

            for (let col = startX; col < endX; col++) {
                const fireValue = this.fireBuffer[bufferIndex++];
                if (fireValue > 0) {
                    const color = this.currentPalette[Math.min(255, fireValue)];
                    const imgIdx =
                        ((y + 8) * width + col + sineOffset) * 4;
                    if (imgIdx >= 0 && imgIdx < data.length - 3) {
                        const r = (color >> 16) & 0xff;
                        const g = (color >> 8) & 0xff;
                        const b = color & 0xff;

                        data[imgIdx] = r;
                        data[imgIdx + 1] = g;
                        data[imgIdx + 2] = b;
                        data[imgIdx + 3] = Math.min(255, fireValue);
                    }
                }
            }

            bufferIndex += WIDTH - endX;
        }

    }
}

export function startTitleFlames(root, art, runes, palettes) {
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
    const loading = root.querySelector("#client-loading");
    const canvas = document.createElement("canvas");
    canvas.className = art.className;
    canvas.width = art.width;
    canvas.height = art.height;
    const context = canvas.getContext("2d");
    const flame = document.createElement("canvas");
    flame.width = WIDTH;
    flame.height = HEIGHT;
    const flameContext = flame.getContext("2d");
    if (!context || !flameContext) return;

    const image = flameContext.createImageData(WIDTH, HEIGHT);
    const left = Math.floor((art.width - 765) / 2) - 22;
    const right = left + 765 - WIDTH + 44;
    let animation;
    let frame;
    let lastFrame;
    let elapsed = 0;
    let cycle = 0;

    function render(now) {
        animation ??= new LoginScreenAnimation(runes, palettes);
        elapsed = Math.min(500, elapsed + now - (lastFrame ?? now));
        lastFrame = now;
        if (elapsed >= TICK_MS) {
            while (elapsed >= TICK_MS) {
                elapsed -= TICK_MS;
                animation.updateFire(1, ++cycle);
            }
            animation.paint(image.data);
            flameContext.putImageData(image, 0, 0);
            context.clearRect(0, 0, art.width, HEIGHT);
            context.drawImage(flame, left, 0);
            context.drawImage(flame, right, 0);
        }
        frame = requestAnimationFrame(render);
    }

    function syncVisibility() {
        if (root.hidden || reducedMotion.matches || !loading.hidden) {
            cancelAnimationFrame(frame);
            frame = undefined;
            lastFrame = undefined;
            canvas.hidden = true;
        } else if (frame === undefined) {
            canvas.hidden = false;
            frame = requestAnimationFrame(render);
        }
    }

    art.after(canvas);
    const visibility = new MutationObserver(syncVisibility);
    visibility.observe(root, { attributeFilter: ["hidden"] });
    visibility.observe(loading, { attributeFilter: ["hidden"] });
    reducedMotion.addEventListener("change", syncVisibility);
    syncVisibility();
}
