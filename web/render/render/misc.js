import { getPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { isWebGL2Supported } from "../../common/utils/DeviceUtil.js";

export function isSupported() {
    return isWebGL2Supported;
}

export function resolveEffectiveLodThresholdTiles(host, renderDistance) {
    const detail = host.osrsClient.clientPlugins?.scenerySettings?.()?.detailDistance;
    if (Number.isFinite(detail)) return Math.min(renderDistance, detail);
    const policy = getPerformancePolicy();
    if (policy.explicitDrawDistance !== null) {
        return Math.max(0, Math.min(renderDistance, policy.explicitDrawDistance - 2)) | 0;
    }
    return Math.max(0, Math.min(renderDistance, host.osrsClient.lodDistance | 0, policy.lodThresholdCap));
}
