import palettes from "./PlayerDesignColors.json" with {type: "json"};

// PlayerComposition recolours the merged kit and equipment model before lighting.
export function applyBodyColors(mesh, colors) {
    function recolor(from, to) {
        const source = from & 0xffff;
        const target = to & 0xffff;
        if (source === target) return;
        for (let i = 3; i < mesh.faces.length; i += 4) {
            if (mesh.faces[i] === source) mesh.faces[i] = target;
        }
    }
    for (let part = 0; part < 5; part++) {
        const index = colors[part] ?? 0;
        const primary = palettes.PLAYER_BODY_RECOLOR_TO_1[part][index];
        const secondary = palettes.PLAYER_BODY_RECOLOR_TO_2[part][index];
        if (primary !== undefined) recolor(palettes.PLAYER_BODY_RECOLOR_FROM_1[part], primary);
        if (secondary !== undefined) recolor(palettes.PLAYER_BODY_RECOLOR_FROM_2[part], secondary);
    }
}
