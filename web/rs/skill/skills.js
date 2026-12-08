// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export const SkillId = Object.freeze({
    Attack: 0,
    Defence: 1,
    Strength: 2,
    Hitpoints: 3,
    Ranged: 4,
    Prayer: 5,
    Magic: 6,
});

const MAX_REAL_LEVEL = 99;
const MAX_XP = 200_000_000;
const XP_TABLE = new Array(MAX_REAL_LEVEL + 1).fill(0);

let points = 0;
for (let level = 1; level < MAX_REAL_LEVEL; level++) {
    points += Math.floor(level + 300 * Math.pow(2, level / 7));
    XP_TABLE[level + 1] = Math.floor(points / 4);
}

export function getLevelForXp(xp) {
    const clampedXp = Math.min(Math.max(0, Math.floor(xp)), MAX_XP);
    for (let level = 2; level <= MAX_REAL_LEVEL; level++) {
        if (clampedXp < XP_TABLE[level]) return level - 1;
    }
    return MAX_REAL_LEVEL;
}
