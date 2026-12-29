const REMAP_TEXTURE_UNIT = 5;
const REMAP_TEXTURE_WIDTH = 16;

class SingleDrawBackend {
    supportsMultiDraw = false;
    constructor(gl) {
        this.gl = gl;
    }

    initIndexed(program) {
        this.drawIdOverride = this.gl.getUniformLocation(program, "u_drawIdOverride");
        this.gl.uniform1i(this.drawIdOverride, -1);
    }

    drawIndexed(commands) {
        const gl = this.gl;
        for (const {drawId, elements, offset, instanceCount} of commands) {
            if (!elements || !instanceCount) continue;
            gl.uniform1i(this.drawIdOverride, drawId);
            gl.drawElementsInstanced(gl.TRIANGLES, elements, gl.UNSIGNED_INT, offset, instanceCount);
        }
        gl.uniform1i(this.drawIdOverride, -1);
    }

    dispose() {}
}

class MultiDrawBackend extends SingleDrawBackend {
    supportsMultiDraw = true;
    constructor(gl, extension) {
        super(gl);
        this.extension = extension;
    }

    initIndexed(program) {
        super.initIndexed(program);
        const gl = this.gl;
        this.useDrawIdRemap = gl.getUniformLocation(program, "u_useDrawIdRemap");
        gl.uniform1i(gl.getUniformLocation(program, "u_drawIdRemap"), REMAP_TEXTURE_UNIT);
        this.drawIdRemapTexture = gl.createTexture();
        if (!this.drawIdRemapTexture) throw new Error("Could not allocate the multi-draw ID texture.");
        gl.activeTexture(gl.TEXTURE0 + REMAP_TEXTURE_UNIT);
        gl.bindTexture(gl.TEXTURE_2D, this.drawIdRemapTexture);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        this.ensureDrawIdRemap(256);
        gl.activeTexture(gl.TEXTURE0);
    }

    ensureDrawIdRemap(count) {
        if (this.drawIdRemapData?.length >= count) return;
        let capacity = this.drawIdRemapData?.length ?? 256;
        while (capacity < count) capacity *= 2;
        this.drawIdRemapData = new Int32Array(capacity);
        this.indexedOffsets = new Int32Array(capacity);
        this.indexedCounts = new Int32Array(capacity);
        this.indexedInstances = new Int32Array(capacity);
        const gl = this.gl;
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.R32I, REMAP_TEXTURE_WIDTH, capacity / REMAP_TEXTURE_WIDTH, 0,
            gl.RED_INTEGER, gl.INT, this.drawIdRemapData);
    }

    drawIndexed(commands) {
        if (commands.length < 2) {
            super.drawIndexed(commands);
            return;
        }
        const gl = this.gl;
        gl.activeTexture(gl.TEXTURE0 + REMAP_TEXTURE_UNIT);
        gl.bindTexture(gl.TEXTURE_2D, this.drawIdRemapTexture);
        this.ensureDrawIdRemap(commands.length);
        let count = 0;
        for (const command of commands) {
            if (!command.elements || !command.instanceCount) continue;
            this.drawIdRemapData[count] = command.drawId;
            this.indexedOffsets[count] = command.offset;
            this.indexedCounts[count] = command.elements;
            this.indexedInstances[count++] = command.instanceCount;
        }
        const rows = Math.ceil(count / REMAP_TEXTURE_WIDTH);
        if (count) {
            gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, REMAP_TEXTURE_WIDTH, rows,
                gl.RED_INTEGER, gl.INT, this.drawIdRemapData);
            gl.uniform1i(this.useDrawIdRemap, 1);
            this.extension.multiDrawElementsInstancedWEBGL(gl.TRIANGLES, this.indexedCounts, 0,
                gl.UNSIGNED_INT, this.indexedOffsets, 0, this.indexedInstances, 0, count);
            gl.uniform1i(this.useDrawIdRemap, 0);
        }
        gl.activeTexture(gl.TEXTURE0);
    }

    dispose() {
        if (this.drawIdRemapTexture) this.gl.deleteTexture(this.drawIdRemapTexture);
        this.drawIdRemapTexture = undefined;
        this.drawIdRemapData = undefined;
    }
}

export function createDrawBackend(gl, extension) {
    return extension ? new MultiDrawBackend(gl, extension) : new SingleDrawBackend(gl);
}

// VAO.draw paints opaque faces in order, then replays the same indices for
// depth only. The deferred alpha pass already owns blending and depth masks.
export function drawSortedActor(gl, count, {player = false, alpha = false} = {}) {
    // RuneLite uses GREATER with reversed depth. Our scene uses forward depth.
    if (player) gl.depthFunc(gl.LESS);
    try {
        if (alpha) {
            gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_INT, 0);
            return;
        }
        gl.enable(gl.BLEND);
        gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        gl.depthMask(false);
        gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_INT, 0);
        gl.depthMask(true);
        gl.colorMask(false, false, false, false);
        gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_INT, 0);
    } finally {
        if (!alpha) {
            gl.colorMask(true, true, true, true);
            gl.depthMask(true);
            gl.disable(gl.BLEND);
        }
        if (player) gl.depthFunc(gl.LEQUAL);
    }
}
