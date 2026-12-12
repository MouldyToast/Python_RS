import { isWebGL2Supported } from "../../common/utils/DeviceUtil.js";

export function isSupported() {
    return isWebGL2Supported;
}
