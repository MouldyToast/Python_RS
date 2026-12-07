const userAgent = typeof navigator !== "undefined" ? navigator.userAgent : "";
const touchPoints = typeof navigator !== "undefined" ? navigator.maxTouchPoints : 0;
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
export const isMobileMode = /Android/i.test(userAgent) || isIos || mobile === "1" || mobile === "true";

const hasCoarsePointer = touchPoints > 0 && typeof matchMedia === "function" &&
    matchMedia("(pointer: coarse)").matches;
export const isHandheldDevice = isMobileMode || isIos || hasCoarsePointer;

export function getCanvasCssSize(canvas) {
    const rect = canvas.getBoundingClientRect();
    return {
        width: rect.width || canvas.clientWidth || canvas.offsetWidth,
        height: rect.height || canvas.clientHeight || canvas.offsetHeight,
    };
}

export function prefersMobileGameframe() {
    return isMobileMode || /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) ||
        (navigator.userAgent.includes("Macintosh") && navigator.maxTouchPoints > 1);
}
