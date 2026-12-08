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
