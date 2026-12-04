import assert from "node:assert/strict";
import { test } from "node:test";
import { actorGeometry } from "../web/scene_geometry.js";

test("actor lighting honors NPC ambient and contrast and remains stable across poses", () => {
    const rest = { vertices: [0, 0, 0, 128, 0, 0, 0, 0, 128], faces: [0, 1, 2, 740] };
    const pose = { ...rest, vertices: [0, 0, 0, 128, 0, 0, 0, 128, 0] };
    const rgb = geometry => Array.from(geometry.slice(3, 6));
    const base = actorGeometry([rest]);
    const posed = actorGeometry([pose], undefined, undefined, { restMeshes: [rest] });
    assert.deepEqual(rgb(posed), rgb(base));
    assert.notDeepEqual([...posed], [...base]);
    assert.ok(rgb(actorGeometry([rest], undefined, undefined, { ambient: 16 }))[0] > rgb(base)[0]);
    assert.ok(rgb(actorGeometry([rest], undefined, undefined, { contrast: 500 }))[0] < rgb(base)[0]);
});
