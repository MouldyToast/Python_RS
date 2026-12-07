import { SpriteLoader } from "../sprite/SpriteLoader.js";

export class BitmapFont {
    static async tryLoad(cache, fontId) {
        if (fontId < 0) return;
        const [glyphs, archive] = await Promise.all([
            SpriteLoader.loadIntoIndexedSprites(cache.sprites, fontId),
            cache.fonts.getArchive(fontId),
        ]);
        const metrics = archive?.get(0);
        if (glyphs && metrics) return {glyphs, metrics};
    }
}
