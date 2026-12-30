import { pitchAngle, pitchRadians } from "./game/CameraViewport.js";

const NEAR = 0.25;
const FAR = 160;
export const PROJECTION_DEPTH_SCALE = (FAR + NEAR) / (FAR - NEAR);
export const PROJECTION_DEPTH_OFFSET = -2 * FAR * NEAR / (FAR - NEAR);

function dot(a, b) {
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

export function cameraView(orbit, target, viewport) {
    const { yaw, pitch, distance } = orbit;
    const sx = Math.sin(yaw), cz = Math.cos(yaw);
    const sp = Math.sin(pitch), cp = Math.cos(pitch);
    const forward = [-sx * cp, -sp, -cz * cp];
    // Map +X is east and +Z is north; facing east puts south on screen-right.
    const right = [-cz, 0, sx];
    const up = [-sx * sp, cp, -cz * sp];
    const eye = target.map((value, i) => value - forward[i] * distance);
    // GPU Mat4.projection scales both axes by the same logical pixel zoom.
    const fx = 2 * viewport.scale / viewport.width, fy = 2 * viewport.scale / viewport.height;
    const depthScale = PROJECTION_DEPTH_SCALE;
    const matrix = new Float32Array([
        right[0] * fx, up[0] * fy, forward[0] * depthScale, forward[0],
        right[1] * fx, up[1] * fy, forward[1] * depthScale, forward[1],
        right[2] * fx, up[2] * fy, forward[2] * depthScale, forward[2],
        -dot(right, eye) * fx, -dot(up, eye) * fy,
        PROJECTION_DEPTH_OFFSET - dot(forward, eye) * depthScale, -dot(forward, eye),
    ]);
    return {
        matrix,
        viewMatrix: new Float32Array([
            right[0], up[0], forward[0], 0, right[1], up[1], forward[1], 0,
            right[2], up[2], forward[2], 0, -dot(right, eye), -dot(up, eye), -dot(forward, eye), 1,
        ]),
        projectionMatrix: new Float32Array([
            fx,0,0,0, 0,fy,0,0, 0,0,depthScale,1, 0,0,PROJECTION_DEPTH_OFFSET,0,
        ]),
        viewport, distance, pitch,
        ray(x, y) {
            // The forward component is one, so distances are view-space depths.
            const direction = forward.map((value, i) => value + right[i] * x / fx + up[i] * y / fy);
            return { eye, direction, near: NEAR, far: FAR };
        },
    };
}

const savedOrbits = new WeakMap();

// client.uk clamps the floating control angle. Terrain only affects the view.
function clampPitch(pitch, relaxed) {
    return Math.max(pitchRadians(relaxed ? 1 : 1024), Math.min(pitchRadians(relaxed ? 4160 : 3064), pitch));
}

export function installOrbit(canvas, redraw, relaxed = false) {
    const orbit = savedOrbits.get(canvas) ?? { yaw: -Math.PI * 0.75, pitch: 0.75 };
    savedOrbits.set(canvas, orbit);
    orbit.relaxed = relaxed;
    orbit.pitch = clampPitch(orbit.pitch, relaxed);
    const controller = new AbortController();
    const { signal } = controller;
    let drag;
    canvas.addEventListener("pointerdown", event => {
        if (event.button !== 1 || drag) return;
        event.preventDefault();
        drag = { id: event.pointerId, x: event.clientX, y: event.clientY };
        canvas.setPointerCapture(event.pointerId);
    }, { signal });
    canvas.addEventListener("pointermove", event => {
        if (event.pointerId !== drag?.id) return;
        orbit.yaw += (event.clientX - drag.x) * 0.008;
        // cx doubles the vertical delta and uk halves it at default speed.
        // Pointer events already carry displacements, independent of frame rate.
        orbit.pitch = clampPitch(Math.fround(orbit.pitch + pitchRadians((event.clientY - drag.y) * 8)), orbit.relaxed);
        drag.x = event.clientX;
        drag.y = event.clientY;
        redraw();
    }, { signal });
    canvas.addEventListener("lostpointercapture", () => { drag = undefined; }, { signal });
    canvas.addEventListener("auxclick", event => {
        if (event.button === 1) event.preventDefault();
    }, { signal });
    return {
        orbit,
        getCameraAngles() {
            return {pitch: pitchAngle(orbit.pitch),
                yaw: Math.round((orbit.yaw - Math.PI) * 1024 / Math.PI) & 2047};
        },
        setCameraAngles(pitch, yaw) {
            orbit.pitch = clampPitch(pitchRadians(pitch * 8), orbit.relaxed);
            orbit.yaw = Math.PI + (yaw & 2047) * Math.PI / 1024;
            redraw();
        },
        setPitchRelaxed(enabled) {
            orbit.relaxed = enabled;
            orbit.pitch = clampPitch(orbit.pitch, enabled);
            redraw();
        },
        dispose() {
            if (drag && canvas.hasPointerCapture(drag.id)) canvas.releasePointerCapture(drag.id);
            controller.abort();
        },
    };
}
