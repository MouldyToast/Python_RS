// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export class SpritePixels {
    pixels;
    subWidth;
    subHeight;
    xOffset;
    yOffset;
    width;
    height;
    static fromPixels(pixels, width, height) {
        const sprite = new SpritePixels();
        sprite.pixels = pixels;
        sprite.subWidth = sprite.width = width;
        sprite.subHeight = sprite.height = height;
        sprite.yOffset = 0;
        sprite.xOffset = 0;
        return sprite;
    }
    copyNormalized() {
        const pixels = new Int32Array(this.width * this.height);
        for (let y = 0; y < this.subHeight; y++) {
            const start = y * this.subWidth;
            pixels.set(this.pixels.subarray(start, start + this.subWidth),
                (y + this.yOffset) * this.width + this.xOffset);
        }
        return SpritePixels.fromPixels(pixels, this.width, this.height);
    }

    pad(padding) {
        if (this.subWidth === this.width && this.subHeight === this.height) return;
        const left = Math.min(padding, this.xOffset);
        const right = Math.min(padding, this.width - this.xOffset - this.subWidth);
        const top = Math.min(padding, this.yOffset);
        const bottom = Math.min(padding, this.height - this.yOffset - this.subHeight);
        const width = this.subWidth + left + right;
        const height = this.subHeight + top + bottom;
        const pixels = new Int32Array(width * height);
        for (let y = 0; y < this.subHeight; y++) {
            const start = y * this.subWidth;
            pixels.set(this.pixels.subarray(start, start + this.subWidth), (y + top) * width + left);
        }
        this.pixels = pixels;
        this.subWidth = width;
        this.subHeight = height;
        this.xOffset -= left;
        this.yOffset -= top;
    }

    flipHorizontally() {
        const pixels = new Int32Array(this.pixels.length);
        let offset = 0;
        for (let y = 0; y < this.subHeight; y++) {
            for (let x = this.subWidth - 1; x >= 0; x--) {
                pixels[offset++] = this.pixels[y * this.subWidth + x];
            }
        }
        this.pixels = pixels;
        this.xOffset = this.width - this.subWidth - this.xOffset;
    }

    flipVertically() {
        const pixels = new Int32Array(this.pixels.length);
        for (let y = 0; y < this.subHeight; y++) {
            const start = y * this.subWidth;
            pixels.set(this.pixels.subarray(start, start + this.subWidth), (this.subHeight - y - 1) * this.subWidth);
        }
        this.pixels = pixels;
        this.yOffset = this.height - this.subHeight - this.yOffset;
    }

    outline(rgb) {
        const pixels = new Int32Array(this.subWidth * this.subHeight);
        let index = 0;
        for (let y = 0; y < this.subHeight; y++) {
            for (let x = 0; x < this.subWidth; x++) {
                let newRgb = this.pixels[index];
                if (newRgb === 0) {
                    if (x > 0 && this.pixels[index - 1] !== 0) {
                        newRgb = rgb;
                    } else if (y > 0 && this.pixels[index - this.subWidth] !== 0) {
                        newRgb = rgb;
                    } else if (x < this.subWidth - 1 && this.pixels[index + 1] !== 0) {
                        newRgb = rgb;
                    } else if (y < this.subHeight - 1 && this.pixels[index + this.subWidth] !== 0) {
                        newRgb = rgb;
                    }
                }
                pixels[index++] = newRgb;
            }
        }
        this.pixels = pixels;
    }
    shadow(rgb) {
        for (let y = this.subHeight - 1; y > 0; y--) {
            const yOffset = y * this.subWidth;
            for (let x = this.subWidth - 1; x > 0; x--) {
                if (this.pixels[x + yOffset] === 0 && this.pixels[x + yOffset - 1 - this.subWidth] !== 0) {
                    this.pixels[x + yOffset] = rgb;
                }
            }
        }
    }
}
