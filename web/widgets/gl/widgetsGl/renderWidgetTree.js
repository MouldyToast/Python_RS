// IF3 draw order, clipping and supported draw types adapted from TSPS.
import { drawWrappedTextGL } from "../../components/TextRenderer.js";

const intersect = (a, b) => ({
    x0: Math.max(a.x0, b.x0), y0: Math.max(a.y0, b.y0),
    x1: Math.min(a.x1, b.x1), y1: Math.min(a.y1, b.y1),
});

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

    function draw(widget, parentX, parentY, parentClip) {
        if (widget.hidden) return;
        const {width, height} = widget;
        const x = parentX + widget.x, y = parentY + widget.y;
        const clip = intersect(parentClip, {x0: x, y0: y, x1: x + width, y1: y + height});
        if (clip.x1 <= clip.x0 || clip.y1 <= clip.y0) return;
        hitRects.push({widget, ...clip});
        renderer.clip(clip);
        const alpha = (255 - (widget.transparency ?? widget.opacity ?? 0)) / 255;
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
                if (font) drawWrappedTextGL(renderer, font, widget, x, y, width, height);
                break;
            }
            case 5:
                drawSprite(renderer, textures, widget, x, y, width, height, alpha);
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
}
