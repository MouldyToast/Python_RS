// Rev243 er.bb stores signed shorts. Script FOV values are logarithmic.
function positiveShort(value, fallback) {
    const n = value << 16 >> 16;
    return n > 0 ? n : fallback;
}

function fov(value) {
    return positiveShort(Math.min(2147483647, 2 ** (value / 256 + 7)), 256);
}

function interpolate(low, high, height) {
    return low + Math.trunc((high - low) * Math.max(0, Math.min(100, height - 334)) / 100);
}

export class CameraViewport {
    followHeight = 50;
    fovLow = 256;
    fovHigh = 205;
    zoomLow = 256;
    zoomHigh = 320;
    minFov = 1;
    maxFov = 32767;
    minRatio = 1;
    maxRatio = 32767;

    setFov(low, high) {
        this.fovLow = fov(low);
        this.fovHigh = fov(high);
    }

    getFov() {
        return [this.fovLow, this.fovHigh].map(n => Math.trunc((Math.log(n) / Math.LN2 - 7) * 256));
    }

    setZoom(low, high) {
        this.zoomLow = positiveShort(low, 256);
        this.zoomHigh = positiveShort(high, 320);
    }

    setClamp(minFov, maxFov, minRatio, maxRatio) {
        this.minFov = positiveShort(minFov, 1);
        this.maxFov = Math.max(this.minFov, positiveShort(maxFov, 32767));
        this.minRatio = positiveShort(minRatio, 1);
        this.maxRatio = Math.max(this.minRatio, positiveShort(maxRatio, 32767));
    }

    // ng.ci interpolates the FOV before applying bars. The projection scale
    // and client.sy distance zoom both use the resulting viewport height.
    shape(width, height) {
        width = Math.max(1, width);
        height = Math.max(1, height);
        const canvasWidth = width, canvasHeight = height;
        let x = 0, y = 0;
        let factor = interpolate(this.fovLow, this.fovHigh, height);
        const ratio = height * factor * 512 / (width * 334);
        if (ratio < this.minRatio) {
            factor = this.minRatio * width * 334 / (height * 512);
            if (factor > this.maxFov) {
                factor = this.maxFov;
                x = Math.trunc((width - height * factor * 512 / (this.minRatio * 334)) / 2);
                width -= x * 2;
            }
        } else if (ratio > this.maxRatio) {
            factor = this.maxRatio * width * 334 / (height * 512);
            if (factor < this.minFov) {
                factor = this.minFov;
                y = Math.trunc((height - this.maxRatio * width * 334 / (factor * 512)) / 2);
                height -= y * 2;
            }
        }
        return {x, y, width, height, canvasWidth, canvasHeight, scale: Math.trunc(height * factor / 334),
            zoom: interpolate(this.zoomLow, this.zoomHigh, height)};
    }

    scene(manager, canvas) {
        const widget = manager?.viewportWidget;
        if (!widget) return this.shape(manager?.canvasWidth || canvas.clientWidth, manager?.canvasHeight || canvas.clientHeight);
        const viewport = this.shape(widget.width, widget.height);
        const offset = manager.getWidgetOffset(widget);
        viewport.x += offset.x + widget.x;
        viewport.y += offset.y + widget.y;
        viewport.canvasWidth = manager.canvasWidth;
        viewport.canvasHeight = manager.canvasHeight;
        return viewport;
    }
}

// Map both edges to the same pixel grid when the UI, scene and output
// buffers use different scales.
export function viewportRect(v, width, height) {
    const sx = width / v.canvasWidth, sy = height / v.canvasHeight;
    const x = Math.round(v.x * sx), y = Math.round(v.y * sy);
    return {x, y, width: Math.round((v.x + v.width) * sx) - x, height: Math.round((v.y + v.height) * sy) - y};
}

// client.oe/zu and vg.ae. Distance rounds independently in client.et.
export function pitchRadians(units) {
    return Math.fround(units * Math.fround(Math.PI / 8192));
}

export function pitchAngle(radians) {
    return (Math.round(Math.fround(Math.fround(radians) * Math.fround(2607.5945))) & 16383) >> 3;
}

export function cameraDistance(pitch, zoom) {
    // client.et reads the rendered pitch here, independently of CAM_GETANGLE_XA.
    const angle = Math.round(Math.fround(Math.fround(pitch) * Math.fround(325.9493))) & 2047;
    return Math.trunc(zoom * (600 + 3 * angle) / 256) / 128;
}
