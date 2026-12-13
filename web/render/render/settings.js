import { requestedMsaaSamples } from "../../game/performance/PerformancePolicy.js";

export function getRequestedMsaaSamples(host) {
    return requestedMsaaSamples(undefined, host.msaaEnabled, host.performanceMsaaSamples);
}
