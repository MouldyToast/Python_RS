import { GroupCache } from "../cache/CacheIndex.js";
import { decodeIndexedSprites } from "../sprite/SpriteLoader.js";

const scrollDirections = [[0,0], [0,-1], [-1,0], [0,1], [1,0]];
const size = 128;

// Worker-local rev 243 simplified definitions, archive 9 group 0.
export class SpriteTextureLoader {
    constructor(textureIndex, spriteIndex) {
        this.textures = new GroupCache(async id => {
            const definitions = await textureIndex.getArchive(0);
            const definition = definitions.get(id);
            if (!definition) return;
            if (definition.length !== 7) throw Error("Invalid revision 243 texture " + id);
            const spriteId = definition[0] * 256 + definition[1];
            const file = (await spriteIndex.getArchive(spriteId))?.get(0);
            if (!file) throw Error("Missing sprite " + spriteId + " for texture " + id);
            const [sprite] = decodeIndexedSprites(file, Boolean(definition[4]));
            const {width, height, frameWidth, frameHeight, pixels, x, y} = sprite;
            if (width > size || height > size) throw Error("Unsupported texture dimensions for " + id);
            const rgba = new Uint8Array(size * size * 4);
            const src = new Uint32Array(pixels.buffer);
            const dst = new Uint32Array(rgba.buffer);
            for (let row = 0; row < size; row++) {
                const sy = Math.floor(row * height / size) - y;
                if (sy < 0 || sy >= frameHeight) continue;
                for (let col = 0; col < size; col++) {
                    const sx = Math.floor(col * width / size) - x;
                    if (sx >= 0 && sx < frameWidth) dst[row * size + col] = src[sy * frameWidth + sx];
                }
            }
            const [u,v] = scrollDirections[definition[5]] ?? scrollDirections[0];
            return {id, rgba, scroll:[u * definition[6], v * definition[6]]};
        }, 64);
    }

    getTexture(id) { return this.textures.get(id); }
}
