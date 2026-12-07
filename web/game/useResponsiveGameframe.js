import { prefersMobileGameframe } from "../common/utils/DeviceUtil.js";

export function useResponsiveGameframe(onChange) {
    let mobile = prefersMobileGameframe();
    const onResize = () => {
        const next = prefersMobileGameframe();
        if (next === mobile) return;
        mobile = next;
        onChange(mobile);
    };
    window.addEventListener("resize", onResize);
    onChange(mobile);
    return () => window.removeEventListener("resize", onResize);
}
