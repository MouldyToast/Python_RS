// Adapted from TSPS 336722dc. See web/LICENSE-cache-model-reader.
export function createGL(canvas) {
    // Keep the undamaged part of the HUD across partial redraws. Multisampling
    // would blend the outer row of a moving sprite with neighbouring pixels.
    return canvas.getContext("webgl2", {
        alpha: true, antialias: false, premultipliedAlpha: true, preserveDrawingBuffer: true,
    });
}

export function createProgram(gl, vertex, fragment) {
    const program = gl.createProgram();
    for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
        const shader = gl.createShader(type);
        gl.shaderSource(shader, source);
        gl.compileShader(shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
        gl.attachShader(program, shader);
        gl.deleteShader(shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
    return program;
}
