// Adapted from TSPS 88c79235cd. See web/runelite/LICENSE-TSPS.
import { drawWrappedTextGL, measureParagraphWidth } from "../../../widgets/components/TextRenderer.js";
function argbToRgba(color) {
    return [
        (color >>> 16 & 255) / 255,
        (color >>> 8 & 255) / 255,
        (color & 255) / 255,
        (color >>> 24) / 255
    ];
}
const MAX_DRAW_DISTANCE = 32;
function tileColor(plugin, marker) {
    return marker.color ?? Number(plugin.config.markerColor()) >>> 0;
}
function markersOnPlane(plugin) {
    if (!plugin.isStarted() || !plugin.isLoggedIn() || plugin.points.length === 0) return [];
    const plane = plugin.playerPlane();
    return plugin.points.filter((m)=>m.worldPoint.plane === plane);
}
function frameSignature(frame) {
    if (frame.shapes.length + frame.texts.length === 0) return "";
    return JSON.stringify([
        frame.shapes.map((s)=>[
                s.points.map(([x, y])=>[
                        Math.round(x),
                        Math.round(y)
                    ]),
                s.stroke,
                s.fill,
                s.width
            ]),
        frame.texts.map((t)=>[
                t.text,
                Math.round(t.x),
                Math.round(t.y),
                t.color
            ])
    ]);
}
function drawFrame(context, frame) {
    const glr = context.renderer;
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    const grow = (x, y, pad)=>{
        minX = Math.min(minX, x - pad);
        minY = Math.min(minY, y - pad);
        maxX = Math.max(maxX, x + pad);
        maxY = Math.max(maxY, y + pad);
    };
    for (const shape of frame.shapes){
        glr.drawPolyline?.(shape.points, shape.width, shape.stroke, true);
        if (shape.fill) glr.drawPolygon?.(shape.points, shape.fill);
        for (const [x, y] of shape.points)grow(x, y, shape.width);
    }
    const font = frame.texts.length && context.textures.getFont(494);
    if (font) for (const t of frame.texts){
        const label = t.text.replace(/[<>]/g, (char)=>char === "<" ? "<lt>" : "<gt>");
        const width = Math.max(1, measureParagraphWidth(label, font, Infinity));
        const x = t.x - width / 2, y = t.y - font.maxAscent;
        drawWrappedTextGL(glr, font, {
            text: label,
            textColor: t.color & 0xffffff,
            textShadowed: true
        }, x, y, width, font.ascent);
        grow(x, y, 1);
        grow(x + width, t.y, 1);
    }
    return Number.isFinite(minX) ? [
        {
            x: minX,
            y: minY,
            w: maxX - minX,
            h: maxY - minY
        }
    ] : [];
}
export class GroundMarkerOverlay {
    plugin;
    drawBelowWidgets = true;
    frame;
    constructor(plugin){
        this.plugin = plugin;
    }
    signature() {
        this.frame = this.build();
        return this.frame.signature;
    }
    draw(context) {
        const frame = this.frame ?? this.build();
        this.frame = undefined;
        return drawFrame(context, frame);
    }
    build() {
        const frame = {
            shapes: [],
            texts: [],
            signature: ""
        };
        const plugin = this.plugin;
        const scene = plugin.getClient().sceneGeometry;
        const markers = markersOnPlane(plugin);
        const player = plugin.playerTile();
        if (!scene || markers.length === 0 || !player) return frame;
        const width = Math.max(0, Number(plugin.config.borderWidth()) || 0);
        const opacity = Math.max(0, Math.min(255, Number(plugin.config.fillOpacity()) | 0));
        const fill = [
            0,
            0,
            0,
            opacity / 255
        ];
        for (const marker of markers){
            const { x, y, plane } = marker.worldPoint;
            if (Math.max(Math.abs(x - player.x), Math.abs(y - player.y)) >= MAX_DRAW_DISTANCE) continue;
            const color = tileColor(plugin, marker);
            const corners = [
                [
                    x,
                    y
                ],
                [
                    x + 1,
                    y
                ],
                [
                    x + 1,
                    y + 1
                ],
                [
                    x,
                    y + 1
                ]
            ];
            const poly = [];
            for (const [cx, cy] of corners){
                const p = scene.worldToScreen(cx, scene.tileHeight(cx, cy, plane, x + 0.5, y + 0.5), cy);
                if (!p) break;
                poly.push([
                    p[0],
                    p[1]
                ]);
            }
            if (poly.length === 4) frame.shapes.push({
                points: poly,
                stroke: argbToRgba(color),
                fill,
                width
            });
            if (marker.label) {
                const cx = x + 0.5, cy = y + 0.5;
                const p = scene.worldToScreen(cx, scene.tileHeight(cx, cy, plane), cy);
                if (p) frame.texts.push({
                    text: marker.label,
                    x: p[0],
                    y: p[1],
                    color
                });
            }
        }
        frame.signature = frameSignature(frame);
        return frame;
    }
}
export class GroundMarkerMinimapOverlay {
    plugin;
    frame;
    geometry;
    constructor(plugin){
        this.plugin = plugin;
    }
    signature() {
        this.geometry = this.plugin.getClient().minimapGeometry;
        this.frame = this.build();
        return this.frame.signature;
    }
    draw(context) {
        const frame = this.geometry === this.plugin.getClient().minimapGeometry
            ? this.frame ?? this.build() : this.build();
        this.frame = undefined;
        return drawFrame(context, frame);
    }
    build() {
        const frame = {
            shapes: [],
            texts: [],
            signature: ""
        };
        const plugin = this.plugin;
        if (!plugin.config.drawTileOnMinimmap()) return frame;
        const minimap = plugin.getClient().minimapGeometry;
        const markers = markersOnPlane(plugin);
        if (!minimap || markers.length === 0) return frame;
        if (performance.now() - minimap.drawnAt >= 500 || minimap.plane !== plugin.playerPlane()) return frame;
        const width = Math.max(1, minimap.scale);
        for (const marker of markers){
            const { x, y } = marker.worldPoint;
            const corners = [
                [
                    x,
                    y
                ],
                [
                    x,
                    y + 1
                ],
                [
                    x + 1,
                    y + 1
                ],
                [
                    x + 1,
                    y
                ]
            ];
            const poly = [];
            for (const [cx, cy] of corners){
                const p = minimap.worldToMinimap(cx, cy);
                if (!p) break;
                poly.push([
                    p[0],
                    p[1]
                ]);
            }
            if (poly.length === 4) frame.shapes.push({
                points: poly,
                stroke: argbToRgba(tileColor(plugin, marker)),
                width
            });
        }
        frame.signature = frameSignature(frame);
        return frame;
    }
}
