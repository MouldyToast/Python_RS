// Head-icon placement from TSPS 50f1ef12f OverheadPrayerOverlay.
export class OverheadPrayerOverlay {
    constructor(defaults) {
        this.prayerArchiveId = defaults?.headIconsPrayer ?? -1;
    }

    draw(draw, entries) {
        for (const {type, headIconPrayer, point: [x, y], stack} of entries) {
            const archives = type?.headIconSpriteIds ?? [this.prayerArchiveId];
            const frames = type?.headIconSpriteIndices ?? [headIconPrayer];
            let offset = stack ?? 5;
            for (const [index, archive] of archives.entries()) {
                const frame = frames[index];
                if (archive < 0 || !(frame >= 0)) continue;
                const sprite = draw.sprite(archive, frame);
                if (!sprite) continue;
                offset += 25;
                draw.image(sprite, Math.round(x) - 12, Math.round(y) - offset, 1, 1);
            }
        }
    }
}
