// Pose rows from TSPS PlayerRenderer.preparePoses. A row holds three RGBA
// texels per label, in the model's cache coordinate space.
const WIDTH = 255 * 3;
const ROWS = 128;
const UNIT = 3;

export function createPlayerPoseTexture(gl, sampler) {
    const texture = gl.createTexture();
    const resident = new Map();
    const uploaded = [];
    gl.uniform1i(sampler, UNIT);

    function bind() {
        gl.activeTexture(gl.TEXTURE0 + UNIT);
        gl.bindTexture(gl.TEXTURE_2D, texture);
        gl.activeTexture(gl.TEXTURE0);
    }

    bind();
    gl.activeTexture(gl.TEXTURE0 + UNIT);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, WIDTH, ROWS);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    gl.activeTexture(gl.TEXTURE0);

    return {
        preparePoses(poses) {
            const selected = new Map();
            for (const [key, matrices] of poses) {
                if (selected.size === ROWS) break;
                selected.set(key, matrices);
            }
            const rows = new Map();
            if (!selected.size) return rows;
            bind();
            gl.activeTexture(gl.TEXTURE0 + UNIT);
            try {
                for (const [key, matrices] of selected) {
                    let row = resident.get(key);
                    if (row === undefined) {
                        row = resident.size;
                        if (row === ROWS) {
                            for (const [previous, previousRow] of resident) {
                                if (selected.has(previous)) continue;
                                resident.delete(previous);
                                row = previousRow;
                                break;
                            }
                        }
                    }
                    resident.delete(key);
                    resident.set(key, row);
                    if (uploaded[row] !== matrices) {
                        gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, row, matrices.length / 4, 1,
                            gl.RGBA, gl.FLOAT, matrices);
                        uploaded[row] = matrices;
                    }
                    rows.set(key, row);
                }
            } finally {
                gl.activeTexture(gl.TEXTURE0);
            }
            return rows;
        },
        dispose() {
            gl.deleteTexture(texture);
        },
    };
}
