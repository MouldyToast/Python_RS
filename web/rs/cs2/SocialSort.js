// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
const NAME_MAX_LENGTH = 12;
const isNameSeparator = (ch) => ch === " " || ch === "_" || ch === "-" || ch === " ";

const NAME_LETTERS = new Map();
function fold(letters, plain) {
    for (const letter of letters) NAME_LETTERS.set(letter, plain);
}
fold("ÀÁÂÃÄàáâãä", "a");
fold("Çç", "c");
fold("ÈÉÊËèéêë", "e");
fold("ÍÎÏíîï", "i");
fold("Ññ", "n");
fold("ÒÓÔÕÖòóôõö", "o");
fold("ÙÚÛÜùúûü", "u");
fold("ß", "b");
fold("ÿŸ", "y");
fold(" _- ", "_");

/**
 * A player name in the form OSRS compares names in: outer spaces removed, lower case, accents
 * dropped, and space, hyphen and underscore all read as underscore. Null when it cannot be a
 * name (empty or longer than 12 characters).
 */
export function cleanPlayerName(name) {
    if (typeof name !== "string") return null;
    let start = 0;
    let end = name.length;
    while (start < end && isNameSeparator(name[start])) start++;
    while (end > start && isNameSeparator(name[end - 1])) end--;
    const length = end - start;
    if (length < 1 || length > NAME_MAX_LENGTH) return null;
    let out = "";
    for (let i = start; i < end; i++) {
        const ch = name[i];
        const mapped = NAME_LETTERS.get(ch);
        if (mapped !== undefined) out += mapped;
        else if (/[0-9A-Za-z#\[\]]/.test(ch)) out += ch.toLowerCase();
        // Any other character is not part of a name and is dropped.
    }
    return out.length === 0 ? null : out;
}

/** Removes a leading rank icon tag (`<img=N>`) from a name as chat shows it. */
export function stripNameIcon(name) {
    const match = /^<img=(?:[0123]|10|22|4[1-9]|52|55|56)>/.exec(name);
    return match ? name.substring(match[0].length) : name;
}

export function listHasPlayer(list, name) {
    if (!list?.length || !name) return false;
    const clean = cleanPlayerName(stripNameIcon(name));
    return clean !== null && list.some(entry => cleanPlayerName(entry.name) === clean || cleanPlayerName(entry.previousName) === clean);
}
