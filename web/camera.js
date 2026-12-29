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
        viewport, distance,
        ray(x, y) {
            // The forward component is one, so distances are view-space depths.
            const direction = forward.map((value, i) => value + right[i] * x / fx + up[i] * y / fy);
            return { eye, direction, near: NEAR, far: FAR };
        },
    };
}

const savedOrbits = new WeakMap();

export function installOrbit(canvas, redraw) {
    const orbit = savedOrbits.get(canvas) ?? { yaw: -Math.PI * 0.75, pitch: 0.75 };
    savedOrbits.set(canvas, orbit);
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
        orbit.pitch = Math.max(0.20, Math.min(1.42, orbit.pitch + (event.clientY - drag.y) * 0.008));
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
            return {pitch: Math.floor(128 + orbit.pitch * 510 / Math.PI),
                yaw: Math.round((orbit.yaw - Math.PI) * 1024 / Math.PI) & 2047};
        },
        setCameraAngles(pitch, yaw) {
            const angle = Math.max(128, Math.min(383, pitch));
            if (angle !== this.getCameraAngles().pitch) orbit.pitch = (angle - 128) * Math.PI / 510;
            orbit.yaw = Math.PI + (yaw & 2047) * Math.PI / 1024;
            redraw();
        },
        dispose() {
            if (drag && canvas.hasPointerCapture(drag.id)) canvas.releasePointerCapture(drag.id);
            controller.abort();
        },
    };
}
