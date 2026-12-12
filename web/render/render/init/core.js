import { isSafari } from "../../../common/utils/DeviceUtil.js";
import { createDrawBackend } from "../../DrawBackend.js";

export function initCore(gl) {
    // Match TSPS's Safari guard for the Metal ANGLE multi-draw path.
    const extension = isSafari ? null : gl.getExtension("WEBGL_multi_draw");
    return createDrawBackend(gl, extension);
}
