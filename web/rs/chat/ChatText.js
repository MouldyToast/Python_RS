// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export function escapeBracketsOsrs(input) {
    return input.replace(/[<>]/g, ch => ch === "<" ? "<lt>" : "<gt>");
}

function isLetterOsrs(ch) {
    // Close enough to Java Character.isLetter for CP-1252 chat input.
    return ch.toLowerCase() !== ch.toUpperCase();
}

function isUpperCaseOsrs(ch) {
    return isLetterOsrs(ch) && ch === ch.toUpperCase() && ch !== ch.toLowerCase();
}

function isSpaceCharOsrs(ch) {
    const code = ch.charCodeAt(0);
    // Java Character.isSpaceChar: Unicode space separators (not tabs/newlines).
    return (
        code === 0x20 ||
        code === 0x00a0 ||
        code === 0x1680 ||
        (code >= 0x2000 && code <= 0x200a) ||
        code === 0x202f ||
        code === 0x205f ||
        code === 0x3000
    );
}

function toTitleCaseOsrs(ch) {
    const code = ch.charCodeAt(0);
    // Preserve the special cases for title casing.
    if (code === 181 /* µ */ || code === 402 /* ƒ */) return ch;
    const upper = ch.toUpperCase();
    return upper.length === 1 ? upper : ch;
}

// Apply the client sentence-case transform.
export function sentenceCaseOsrs(input) {
    const len = input.length;
    if (len === 0) return input;
    const out = new Array(len);
    let state = 2;
    for (let i = 0; i < len; i++) {
        let ch = input[i];
        if (state === 0) {
            ch = ch.toLowerCase();
        } else if (state === 2 || isUpperCaseOsrs(ch)) {
            ch = toTitleCaseOsrs(ch);
        }

        if (isLetterOsrs(ch)) {
            state = 0;
        } else if (ch !== "." && ch !== "?" && ch !== "!") {
            if (isSpaceCharOsrs(ch)) {
                if (state !== 2) state = 1;
            } else {
                state = 1;
            }
        } else {
            state = 2;
        }

        out[i] = ch;
    }
    return out.join("");
}

export function normalizePublicChatTextOsrs(input) {
    return escapeBracketsOsrs(sentenceCaseOsrs(input)).trim();
}
