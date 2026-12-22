const userAgent = typeof navigator !== "undefined" ? navigator.userAgent : "";
const touchPoints = typeof navigator !== "undefined" ? navigator.maxTouchPoints : 0;
export const isTouchDevice = !!(touchPoints || (globalThis.document?.documentElement &&
    "ontouchstart" in document.documentElement));
export const checkIphone = () => /iPhone/i.test(userAgent);
export const checkAndroid = () => /Android/i.test(userAgent);
export const checkMobile = () => checkAndroid() || checkIphone();

export function checkIos() {
    // iPad on iOS 13 detection
    const isIpad = userAgent.includes("Macintosh") && touchPoints >= 1;
    return /iPad|iPhone|iPod/.test(userAgent) || isIpad;
}

export const isIos = checkIos();

export function checkSafari() {
    if (!userAgent) return false;
    // Safari UA token appears in most iOS browsers; exclude known non-Safari wrappers.
    return (
        /Safari/i.test(userAgent) &&
        !/Chrome|Chromium|CriOS|FxiOS|EdgiOS|OPiOS|OPR|SamsungBrowser|DuckDuckGo|YaBrowser/i.test(
            userAgent,
        )
    );
}

export const isSafari = checkSafari();

const mobile = typeof location !== "undefined" ? new URLSearchParams(location.search).get("mobile") : null;
export const forceMobileMode = mobile === "1" || mobile === "true";
export const isMobileMode = checkAndroid() || isIos || forceMobileMode;

export const hasCoarsePointer = touchPoints > 0 && typeof matchMedia === "function" &&
    matchMedia("(pointer: coarse)").matches;
export const isHandheldDevice = isMobileMode || isIos || hasCoarsePointer;

export const isWebGL2Supported = (() => {
    if (typeof document === "undefined") return false;
    try {
        return !!document.createElement("canvas").getContext("webgl2");
    } catch {
        return false;
    }
})();

export function getCanvasCssSize(canvas) {
    const rect = canvas.getBoundingClientRect();
    return {
        width: rect.width || canvas.clientWidth || canvas.offsetWidth,
        height: rect.height || canvas.clientHeight || canvas.offsetHeight,
    };
}

export function prefersMobileGameframe() {
    const agent = typeof navigator !== "undefined" ? navigator.userAgent : "";
    const mobileBrowser = /Android|iPhone|iPad|iPod/i.test(agent) ||
        (agent.includes("Macintosh") && navigator.maxTouchPoints > 1);
    return forceMobileMode || mobileBrowser;
}
