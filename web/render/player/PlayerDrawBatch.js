// TSPS drawPlayerSlots adapted to the scene renderer's per-player placement
// attributes. Each slot retains its own heading and height-map inputs.
const SLOT_FLOATS = 7;
const SLOT_BYTES = SLOT_FLOATS * Float32Array.BYTES_PER_ELEMENT;

export function createPlayerDrawBatch(gl, program) {
    const buffer = gl.createBuffer();
    const instanced = gl.getUniformLocation(program, "playerInstanced");
    const placement = gl.getAttribLocation(program, "playerPlacement");
    const grounding = gl.getAttribLocation(program, "playerGrounding");
    let scratch = new Float32Array(0);

    return {
        drawPlayerSlots(layout, slots, vertexCount) {
            const length = slots.length * SLOT_FLOATS;
            if (scratch.length < length) scratch = new Float32Array(Math.max(length, scratch.length * 2));
            for (const [index, { offset, heading, plane, halfSize, elevation }] of slots.entries()) {
                scratch.set([offset[0], offset[2], Math.cos(heading), Math.sin(heading), plane, halfSize, elevation],
                    index * SLOT_FLOATS);
            }
            gl.bindVertexArray(layout);
            gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
            gl.bufferData(gl.ARRAY_BUFFER, scratch.subarray(0, length), gl.STREAM_DRAW);
            gl.enableVertexAttribArray(placement);
            gl.vertexAttribPointer(placement, 4, gl.FLOAT, false, SLOT_BYTES, 0);
            gl.vertexAttribDivisor(placement, 1);
            gl.enableVertexAttribArray(grounding);
            gl.vertexAttribPointer(grounding, 3, gl.FLOAT, false, SLOT_BYTES, 4 * Float32Array.BYTES_PER_ELEMENT);
            gl.vertexAttribDivisor(grounding, 1);
            gl.uniform1i(instanced, 1);
            gl.drawArraysInstanced(gl.TRIANGLES, 0, vertexCount, slots.length);
            gl.uniform1i(instanced, 0);
        },
        dispose() {
            gl.deleteBuffer(buffer);
        },
    };
}
