import { makeFrameProgram } from "./shaders.js";

const FRAME_TEXTURE_UNIT = 6;
function getSupportedMsaaSamples(gl, requestedSamples) {
    if (!requestedSamples) return 0;
    const color = gl.getInternalformatParameter(gl.RENDERBUFFER, gl.RGBA8, gl.SAMPLES);
    const depth = gl.getInternalformatParameter(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, gl.SAMPLES);
    return color.find(samples => samples <= requestedSamples && depth.includes(samples)) ?? 0;
}

function createRenderbuffer(gl, target, format, width, height, samples) {
    gl.bindRenderbuffer(gl.RENDERBUFFER, target);
    if (samples > 0) {
        gl.renderbufferStorageMultisample(gl.RENDERBUFFER, samples, format, width, height);
    } else {
        gl.renderbufferStorage(gl.RENDERBUFFER, format, width, height);
    }
}

function deleteTargets(gl, frame) {
    gl.deleteFramebuffer(frame.textureFramebuffer);
    gl.deleteFramebuffer(frame.sceneFramebuffer);
    gl.deleteTexture(frame.colorTexture);
    gl.deleteRenderbuffer(frame.colorTarget);
    gl.deleteRenderbuffer(frame.depthTarget);
}

export function initTextureFramebuffer(gl, previous, width, height, requestedSamples) {
    const samples = previous?.requestedSamples === requestedSamples
        ? previous.samples
        : getSupportedMsaaSamples(gl, requestedSamples);
    if (previous?.width === width && previous.height === height && previous.samples === samples) {
        previous.requestedSamples = requestedSamples;
        return previous;
    }
    if (previous?.ready) deleteTargets(gl, previous);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    const program = previous?.program ?? makeFrameProgram(gl);
    const frame = { width, height, program, samples, requestedSamples, heldFrameValid: false };
    frame.sceneFramebuffer = samples ? gl.createFramebuffer() : null;
    frame.textureFramebuffer = gl.createFramebuffer();
    frame.colorTexture = gl.createTexture();
    frame.colorTarget = samples ? gl.createRenderbuffer() : null;
    frame.depthTarget = gl.createRenderbuffer();

    gl.activeTexture(gl.TEXTURE0 + FRAME_TEXTURE_UNIT);
    gl.bindTexture(gl.TEXTURE_2D, frame.colorTexture);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, width, height);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, frame.textureFramebuffer);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, frame.colorTexture, 0);
    const colorReady = gl.checkFramebufferStatus(gl.FRAMEBUFFER) === gl.FRAMEBUFFER_COMPLETE;
    if (samples) {
        gl.bindFramebuffer(gl.FRAMEBUFFER, frame.sceneFramebuffer);
        createRenderbuffer(gl, frame.colorTarget, gl.RGBA8, width, height, samples);
        gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, frame.colorTarget);
    }

    createRenderbuffer(gl, frame.depthTarget, gl.DEPTH_COMPONENT24, width, height, samples);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, frame.depthTarget);
    frame.ready = colorReady && gl.checkFramebufferStatus(gl.FRAMEBUFFER) === gl.FRAMEBUFFER_COMPLETE;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    if (!frame.ready) {
        deleteTargets(gl, frame);
        return { width, height, program, samples, requestedSamples, ready: false, heldFrameValid: false };
    }

    gl.useProgram(program);
    gl.uniform1i(gl.getUniformLocation(program, "u_frame"), FRAME_TEXTURE_UNIT);
    return frame;
}

export function resolveSceneFramebuffer(gl, frame) {
    if (!frame.sceneFramebuffer) return;
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, frame.sceneFramebuffer);
    gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, frame.textureFramebuffer);
    gl.blitFramebuffer(0, 0, frame.width, frame.height, 0, 0, frame.width, frame.height,
        gl.COLOR_BUFFER_BIT, gl.NEAREST);
}

export function presentSceneFramebuffer(gl, frame) {
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight);
    gl.disable(gl.BLEND);
    gl.disable(gl.DEPTH_TEST);
    gl.disable(gl.CULL_FACE);
    gl.disable(gl.SCISSOR_TEST);
    gl.useProgram(frame.program);
    gl.bindVertexArray(null);
    gl.activeTexture(gl.TEXTURE0 + FRAME_TEXTURE_UNIT);
    gl.bindTexture(gl.TEXTURE_2D, frame.colorTexture);
    gl.activeTexture(gl.TEXTURE0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
}

export function disposeFramebuffers(gl, frame) {
    if (frame.ready) deleteTargets(gl, frame);
    gl.deleteProgram(frame.program);
}
