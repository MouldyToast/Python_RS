// Adapted from TSPS 88c79235cd. See web/runelite/LICENSE-TSPS.
export const REGION_PREFIX = "region_";
export function samePoint(a, b) {
    return a.regionId === b.regionId && a.regionX === b.regionX && a.regionY === b.regionY && a.z === b.z;
}
export function readColor(value) {
    if (typeof value === "string") {
        const hex = value.replace(/^#/, "");
        if (/^[0-9a-f]{8}$/i.test(hex)) return parseInt(hex, 16) >>> 0;
        if (/^[0-9a-f]{6}$/i.test(hex)) return (0xff000000 | parseInt(hex, 16)) >>> 0;
        return undefined;
    }
    if (value && typeof value === "object" && typeof value.value === "number") {
        return value.value >>> 0;
    }
    return undefined;
}
export function writeColor(argb) {
    return `#${(argb >>> 0).toString(16).toUpperCase().padStart(8, "0")}`;
}
export function parsePoints(json) {
    if (json === undefined || json === null || json === "") return [];
    const parsed = JSON.parse(json);
    if (parsed === null) return [];
    if (!Array.isArray(parsed)) throw new SyntaxError("ground markers are not a list");
    return parsed.map((entry)=>{
        if (!entry || typeof entry !== "object" || Array.isArray(entry)) throw new SyntaxError("ground marker is not an object");
        const e = entry;
        const point = {
            regionId: Number(e.regionId) | 0,
            regionX: Number(e.regionX) | 0,
            regionY: Number(e.regionY) | 0,
            z: Number(e.z) | 0
        };
        const color = readColor(e.color);
        if (color !== undefined) point.color = color;
        if (typeof e.label === "string") point.label = e.label;
        return point;
    });
}
export function serializePoints(points) {
    return JSON.stringify(points.map((p)=>({
            regionId: p.regionId,
            regionX: p.regionX,
            regionY: p.regionY,
            z: p.z,
            color: p.color === undefined ? undefined : writeColor(p.color),
            label: p.label ?? undefined
        })));
}
export function mergeImported(existing, imported) {
    const merged = [
        ...existing
    ];
    for (const point of imported)if (!merged.some((p)=>samePoint(p, point))) merged.push(point);
    return merged;
}
export function byRegion(points) {
    const groups = new Map();
    for (const point of points){
        const list = groups.get(point.regionId);
        if (list) list.push(point);
        else groups.set(point.regionId, [
            point
        ]);
    }
    return groups;
}
