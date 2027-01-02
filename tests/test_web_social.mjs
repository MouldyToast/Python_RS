import test from 'node:test';
import assert from 'node:assert/strict';
import {cleanPlayerName, listHasPlayer, stripNameIcon} from '../web/rs/cs2/SocialSort.js';

test("injected clean name and icon rules", () => {
    for (const [name, expected] of [[" À-B_ß ", "a_b_b"], ["A#[]", "a#[]"], ["îìíï", "iii"],
        ["Bob\u00a0Jones", "bob_jones"], ["!", null], ["a".repeat(12), "a".repeat(12)],
        ["a".repeat(13), null], ["a".repeat(20), null], ["a".repeat(11) + "😀", null]]) {
        assert.equal(cleanPlayerName(name), expected);
    }
    assert.equal(stripNameIcon("<img=1>Alice"), "Alice");
    assert.equal(stripNameIcon("<img=50>Alice"), "<img=50>Alice");
    assert.ok(listHasPlayer([{name: "Alice", previousName: "Bób"}], "<img=0>Bob"));
});
