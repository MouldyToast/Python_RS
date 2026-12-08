// IF3 draw order, clipping and supported draw types adapted from TSPS.
import { drawWrappedTextGL } from "../../components/TextRenderer.js";

const intersect = (a, b) => ({
    x0: Math.max(a.x0, b.x0), y0: Math.max(a.y0, b.y0),
    x1: Math.min(a.x1, b.x1), y1: Math.min(a.y1, b.y1),
});

function drawItemIcon(renderer, textures, widget, objTypeLoader, x, y, width, height, alpha, selected) {
    const icon = textures.getItemIconById(widget, objTypeLoader, selected);
    if (!icon) return;
    renderer.drawQuad(icon.texture, x, y, width, height, 0xffffff, alpha);
    const font = icon.showQuantity && textures.getFont(494);
    if (!font) return;
    // TSPS item sprites use a yellow count, white thousands or green millions.
    const count = widget.itemQuantity;
    const [text, color] = count < 100_000 ? [String(count), 0xffff00] :
        count < 10_000_000 ? [`${Math.floor(count / 1000)}K`, 0xffffff] :
        [`${Math.floor(count / 1_000_000)}M`, 0x00ff80];
    let pen = x;
    for (const character of text) {
        const code = character.charCodeAt(0), glyph = font.glyphs[code];
        if (glyph?.texture) {
            const gx = pen + glyph.x, gy = y + 9 - font.ascent + glyph.y;
            renderer.drawQuad(glyph.texture, gx + 1, gy + 1, glyph.frameWidth, glyph.frameHeight, 1, alpha);
            renderer.drawQuad(glyph.texture, gx, gy, glyph.frameWidth, glyph.frameHeight, color, alpha);
        }
        pen += font.advances[code];
    }
}

function drawSprite(renderer, textures, widget, x, y, width, height, alpha) {
    const sprite = textures.getWidgetSpriteById(widget.spriteId ?? -1);
    if (!sprite) return;
    const angle = widget.spriteAngle ? widget.spriteAngle * Math.PI / 32768 : 0;
    if (!widget.spriteTiling) {
        renderer.drawQuad(sprite.texture, x, y, width, height, 0xffffff, alpha, angle, widget.flippedH, widget.flippedV);
        return;
    }
    for (let dy = 0; dy < height; dy += sprite.height) {
        for (let dx = 0; dx < width; dx += sprite.width) {
            renderer.drawQuad(sprite.texture, x + dx, y + dy, sprite.width, sprite.height,
                0xffffff, alpha, angle, widget.flippedH, widget.flippedV);
        }
    }
}

function drawRectangle(renderer, widget, x, y, width, height, alpha) {
    const rgb = widget.color ?? widget.textColor ?? 0;
    if (widget.filled) renderer.drawQuad(null, x, y, width, height, rgb, alpha);
    else {
        renderer.drawQuad(null, x, y, width, 1, rgb, alpha);
        renderer.drawQuad(null, x, y + height - 1, width, 1, rgb, alpha);
        renderer.drawQuad(null, x, y, 1, height, rgb, alpha);
        renderer.drawQuad(null, x + width - 1, y, 1, height, rgb, alpha);
    }
}

export function renderWidgetTreeGL(renderer, root, options) {
    const {manager, textures, models, hitRects} = options;

    function draw(widget, parentX, parentY, parentClip, dragging = false) {
        if (widget.hidden) return;
        const {width, height} = widget;
        const x = parentX + widget.x, y = parentY + widget.y;
        const clip = intersect(parentClip, {x0: x, y0: y, x1: x + width, y1: y + height});
        if (clip.x1 <= clip.x0 || clip.y1 <= clip.y0) return;
        if (!dragging) {
            hitRects.push({widget, x, y, ...clip});
            if (options.drag?.widget === widget) return;
        }
        renderer.clip(clip);
        const alpha = dragging && widget.dragRenderBehaviour !== 1
            ? 0.5 : (255 - (widget.transparency ?? widget.opacity ?? 0)) / 255;
        if (widget.contentType === 1338 || widget.contentType === 1339) {
            options.drawMinimap?.(widget, x, y);
            return;
        }
        switch (widget.type) {
            case 0: {
                const childX = x - (widget.scrollX ?? 0), childY = y - (widget.scrollY ?? 0);
                for (const child of manager.getStaticChildrenByParentUid(widget.uid)) draw(child, childX, childY, clip);
                for (const child of widget.children ?? []) if (child) draw(child, childX, childY, clip);
                const mounted = manager.interfaceParents.get(widget.uid);
                if (mounted) {
                    for (const root of manager.getAllGroupRoots(mounted.group)) draw(root, childX, childY, clip);
                }
                break;
            }
            case 3:
                drawRectangle(renderer, widget, x, y, width, height, alpha);
                break;
            case 4: {
                const font = widget.text && textures.getFont(widget.fontId);
                if (font) {
                    const macros = manager.textMacros;
                    const text = macros?.size ? widget.text.replace(/@([^@]+)@/g, (tag, key) => macros.get(key) ?? tag) : widget.text;
                    drawWrappedTextGL(renderer, font, text === widget.text ? widget : {...widget, text}, x, y, width, height);
                }
                break;
            }
            case 5:
                if (widget.itemId >= 0 && options.objTypeLoader) {
                    const selection = options.selectedItem;
                    const selected = selection?.widget === widget.parentUid &&
                        selection.slot === widget.childIndex && selection.itemId === widget.itemId;
                    drawItemIcon(renderer, textures, widget, options.objTypeLoader, x, y, width, height, alpha, selected);
                } else {
                    drawSprite(renderer, textures, widget, x, y, width, height, alpha);
                }
                break;
            case 6: {
                const itemModel = widget.itemId >= 0 ? options.objTypeLoader?.load(widget.itemId)?.model : undefined;
                const image = models.renderToCanvasExtents(widget, itemModel ?? widget.modelId ?? -1);
                if (image) {
                    renderer.clip(parentClip);
                    renderer.drawQuad(image.texture, x + (width >> 1) + image.x, y + (height >> 1) + image.y,
                        image.width, image.height);
                }
                break;
            }
        }
    }
    draw(root, options.origin?.x ?? 0, options.origin?.y ?? 0, options.clip);
    const drag = options.drag;
    if (drag) draw(drag.widget, drag.x - drag.widget.x, drag.y - drag.widget.y, options.clip, true);
}
