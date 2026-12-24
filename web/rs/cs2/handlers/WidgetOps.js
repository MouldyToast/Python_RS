// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { SCRIPT_LAYOUT } from "../../../widgets/WidgetManager.js";
import { MAX_WIDGET_OPS } from "../../../widgets/WidgetFlags.js";
import { Opcodes } from "../Opcodes.js";
import { initializeWidgetItemModel } from "../../../widgets/WidgetItemModel.js";

const getTargetWidget = (ctx, intOp) => intOp === 1 ? ctx.dotWidget : ctx.activeWidget;

function setTargetWidget(ctx, intOp, widget) {
    if (intOp === 1) ctx.dotWidget = widget;
    else ctx.activeWidget = widget;
}

const getWidgetFromStack = ctx => ctx.widgetManager.getWidgetByUid(ctx.popInt());

function popValueByScriptVarType(ctx, type) {
    if (type === -1) return null;
    if (type === 0) return ctx.popInt();
    if (type === 2) return ctx.popString();
    throw new Error("Invalid component parameter type");
}

function getWidgetParamValue(ctx, widget, paramId) {
    const param = ctx.paramTypeLoader?.load(paramId);
    return widget.params?.get(paramId) ?? (param?.isString() ? param.defaultString ?? "" : param?.defaultInt ?? 0);
}

function allDynamicChildren(widget, children = []) {
    for (const child of widget?.children ?? []) {
        if (!child) continue;
        children.push(child);
        allDynamicChildren(child, children);
    }
    return children;
}

function setPosition(ctx, widget) {
    const [rawX, rawY, xPositionMode, yPositionMode] = ctx.takeInts(4);
    if (widget && (widget.rawX !== rawX || widget.rawY !== rawY ||
        widget.xPositionMode !== xPositionMode || widget.yPositionMode !== yPositionMode)) {
        ctx.widgetManager.beforeScriptLayoutChange(widget);
        Object.assign(widget, {rawX, rawY, xPositionMode, yPositionMode});
        if (xPositionMode === 0) widget.x = rawX;
        if (yPositionMode === 0) widget.y = rawY;
        ctx.widgetManager.invalidateWidget(widget, SCRIPT_LAYOUT);
    }
}

function setSize(ctx, widget) {
    const [rawWidth, rawHeight, widthMode, heightMode] = ctx.takeInts(4);
    if (widget && (widget.rawWidth !== rawWidth || widget.rawHeight !== rawHeight ||
        widget.widthMode !== widthMode || widget.heightMode !== heightMode)) {
        ctx.widgetManager.beforeScriptLayoutChange(widget);
        Object.assign(widget, {rawWidth, rawHeight, widthMode, heightMode});
        ctx.widgetManager.invalidateWidget(widget, SCRIPT_LAYOUT);
    }
}

function setProperty(ctx, widget, name, value) {
    if (widget && widget[name] !== value) {
        widget[name] = value;
        if (name === "scrollX" || name === "scrollY" || name === "noClickThrough" || name === "clickMask")
            ctx.widgetManager.invalidateWidgetRender(widget);
        else ctx.widgetManager.invalidateWidgetContent(widget);
    }
}

function setScrollPosition(ctx, widget) {
    const [x, y] = ctx.takeInts(2);
    if (!widget) return;
    ctx.widgetManager.ensureLayout(widget);
    setProperty(ctx, widget, "scrollX", Math.max(0, Math.min(x, (widget.scrollWidth ?? 0) - (widget.width ?? 0))));
    setProperty(ctx, widget, "scrollY", Math.max(0, Math.min(y, (widget.scrollHeight ?? 0) - (widget.height ?? 0))));
}

function setScrollSize(ctx, widget) {
    const [width, height] = ctx.takeInts(2);
    if (!widget || (widget.scrollWidth === width && widget.scrollHeight === height)) return;
    Object.assign(widget, {scrollWidth: width, scrollHeight: height});
    ctx.widgetManager.invalidateWidget(widget);
}

function setTextAlignment(ctx, widget) {
    const [xTextAlignment, yTextAlignment, lineHeight] = ctx.takeInts(3);
    if (!widget || (widget.xTextAlignment === xTextAlignment && widget.yTextAlignment === yTextAlignment &&
        widget.lineHeight === lineHeight)) return;
    Object.assign(widget, {xTextAlignment, yTextAlignment, lineHeight});
    ctx.widgetManager.invalidateWidgetRender(widget);
}

function getLayout(ctx, widget, property) {
    ctx.widgetManager.ensureLayout(widget);
    return widget?.[property] ?? 0;
}

function setHidden(ctx, widget) {
    const hidden = ctx.popInt() === 1;
    ctx.widgetManager.setHidden(widget, hidden);
}

function setOp(ctx, widget) {
    const index = ctx.popInt(), text = ctx.popString();
    if (widget && index >= 1 && index <= MAX_WIDGET_OPS && widget.actions?.[index - 1] !== text) {
        (widget.actions ??= [])[index - 1] = text;
        ctx.widgetManager.invalidateWidgetRender(widget);
    }
}

function setOpSubmenu(ctx, widget) {
    const [op, sub] = ctx.takeInts(2);
    const text = ctx.popString();
    if (!widget || op < 1 || op > 10 || sub < 1 || sub > 20) return;
    if (!text && !widget.submenuActions?.[op - 1]) return;
    const entries = (widget.submenuActions ??= [])[op - 1] ??= [];
    entries[sub - 1] = text || undefined;
}

function clearOps(ctx, widget) {
    if (!widget) return;
    widget.actions = [];
    widget.submenuActions = null;
    ctx.widgetManager.invalidateWidgetRender(widget);
}

function findNestedDynamicChild(widget, childIndex) {
    for (const child of widget?.children ?? []) {
        if (!child) continue;
        if (child.childIndex === childIndex) return child;
        const nested = findNestedDynamicChild(child, childIndex);
        if (nested) return nested;
    }
}

export function registerWidgetOps(handlers) {
    handlers.set(Opcodes.CC_CALLONRESIZE, (ctx, intOp) => ctx.queueResize(getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_CALLONRESIZE, ctx => ctx.queueResize(getWidgetFromStack(ctx)));
    handlers.set(Opcodes.CC_SETPARAM, (ctx, intOp) => {
        const value = popValueByScriptVarType(ctx, ctx.popInt());
        const id = ctx.popInt();
        const widget = getTargetWidget(ctx, intOp);
        if (!widget) throw new Error("Invalid component");
        (widget.params ??= new Map()).set(id, value);
    });
    handlers.set(Opcodes.CC_RESUME_PAUSEBUTTON, (ctx, intOp) => {
        const widget = getTargetWidget(ctx, intOp);
        if (widget) ctx.context.sendResumePauseButton?.(widget.id ?? widget.uid, widget.childIndex ?? -1);
    });
    handlers.set(Opcodes.IF_RESUME_PAUSEBUTTON, ctx => {
        const uid = ctx.popInt();
        ctx.context.sendResumePauseButton?.(uid, -1);
    });
    handlers.set(Opcodes.CC_GETINVOBJECT, (ctx, intOp) => {
        const widget = getTargetWidget(ctx, intOp);
        ctx.pushInt(widget?.itemId ?? -1);
    });
    handlers.set(Opcodes.CC_GETINVCOUNT, (ctx, intOp) => {
        const widget = getTargetWidget(ctx, intOp);
        ctx.pushInt(widget?.itemId >= 0 ? widget.itemQuantity ?? 0 : 0);
    });
    handlers.set(Opcodes.IF_FIND_CHILD, (ctx, intOp) => {
        const value2Type = ctx.popInt(), value1Type = ctx.popInt();
        const value2 = popValueByScriptVarType(ctx, value2Type), param2 = ctx.popInt();
        const value1 = popValueByScriptVarType(ctx, value1Type), param1 = ctx.popInt();
        const parent = getWidgetFromStack(ctx);
        const children = allDynamicChildren(parent).sort((a, b) => a.childIndex - b.childIndex);
        const found = children.find(child => (param1 < 0 || getWidgetParamValue(ctx, child, param1) === value1) &&
            (param2 < 0 || getWidgetParamValue(ctx, child, param2) === value2));
        if (found) setTargetWidget(ctx, intOp, found);
        ctx.pushInt(found ? 1 : 0);
    });
    handlers.set(Opcodes.CC_SETCOLOUR, (ctx, intOp) => setWidgetColor(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.CC_SETFILLCOLOUR, (ctx, intOp) => setFillColor(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_SETFILLCOLOUR, ctx => setFillColor(ctx, getWidgetFromStack(ctx)));
    handlers.set(Opcodes.CC_SETFILL, (ctx, intOp) => {
        setProperty(ctx, getTargetWidget(ctx, intOp), "filled", ctx.popInt() === 1);
    });
    handlers.set(Opcodes.CC_SETTRANS, (ctx, intOp) => {
        setProperty(ctx, getTargetWidget(ctx, intOp), "transparency", ctx.popInt());
    });
    handlers.set(Opcodes.CC_SETGRAPHIC, (ctx, intOp) => {
        setProperty(ctx, getTargetWidget(ctx, intOp), "spriteId", ctx.popInt());
    });
    handlers.set(Opcodes.CC_SETTILING, (ctx, intOp) => {
        setProperty(ctx, getTargetWidget(ctx, intOp), "spriteTiling", ctx.popInt() === 1);
    });
    for (const [ccOpcode, ifOpcode, property] of [
        [Opcodes.CC_SETVFLIP, Opcodes.IF_SETVFLIP, "flippedV"],
        [Opcodes.CC_SETHFLIP, Opcodes.IF_SETHFLIP, "flippedH"],
    ]) {
        handlers.set(ccOpcode, (ctx, intOp) =>
            setProperty(ctx, getTargetWidget(ctx, intOp), property, ctx.popInt() === 1));
        handlers.set(ifOpcode, ctx =>
            setProperty(ctx, getWidgetFromStack(ctx), property, ctx.popInt() === 1));
    }
    handlers.set(Opcodes.CC_SETTEXT, (ctx, intOp) => setProperty(ctx, getTargetWidget(ctx, intOp), "text", ctx.popString()));
    handlers.set(Opcodes.CC_SETTEXTFONT, (ctx, intOp) => setProperty(ctx, getTargetWidget(ctx, intOp), "fontId", ctx.popInt()));
    handlers.set(Opcodes.CC_SETTEXTSHADOW, (ctx, intOp) => {
        setProperty(ctx, getTargetWidget(ctx, intOp), "textShadowed", ctx.popInt() === 1);
    });
    handlers.set(Opcodes.CC_SETTEXTALIGN, (ctx, intOp) => setTextAlignment(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_SETTEXTALIGN, ctx => setTextAlignment(ctx, getWidgetFromStack(ctx)));
    handlers.set(Opcodes.IF_SETTEXTFONT, ctx => setProperty(ctx, getWidgetFromStack(ctx), "fontId", ctx.popInt()));
    handlers.set(Opcodes.IF_SETTEXTSHADOW, ctx => setProperty(ctx, getWidgetFromStack(ctx), "textShadowed", ctx.popInt() === 1));
    handlers.set(Opcodes.IF_SETTARGETVERB, ctx => setProperty(ctx, getWidgetFromStack(ctx), "targetVerb", ctx.popString()));
    handlers.set(Opcodes.IF_SETGRAPHICSHADOW, ctx => setProperty(ctx, getWidgetFromStack(ctx), "graphicShadow", ctx.popInt()));
    handlers.set(Opcodes.CC_FIND, (ctx, intOp) => {
        const [uid, childIndex] = ctx.takeInts(2);
        const parent = ctx.widgetManager.getWidgetByUid(uid);
        const child = childIndex >= 0 ? parent?.children?.[childIndex] ?? findNestedDynamicChild(parent, childIndex) : undefined;
        if (child) setTargetWidget(ctx, intOp, child);
        ctx.pushInt(child ? 1 : 0);
    });

    handlers.set(Opcodes.IF_FIND, (ctx, intOp) => {
        const widget = getWidgetFromStack(ctx);
        if (widget) setTargetWidget(ctx, intOp, widget);
        ctx.pushInt(widget ? 1 : 0);
    });

    handlers.set(Opcodes.CC_CREATE, (ctx, intOp) => {
        const [uid, type, childIndex] = ctx.takeInts(4);
        const parent = ctx.widgetManager.getWidgetByUid(uid);
        setTargetWidget(ctx, intOp, ctx.widgetManager.createChild(parent, type, childIndex));
    });

    handlers.set(Opcodes.CC_COPY, (ctx, intOp) => {
        const [uid, sourceIndex, destinationIndex] = ctx.takeInts(3);
        const parent = ctx.widgetManager.getWidgetByUid(uid);
        const source = parent?.children?.[sourceIndex];
        if (!source) throw new Error("Invalid source component");
        const copy = ctx.widgetManager.createChild(parent, source.type, destinationIndex);
        const identity = {isLayoutValid: false, uid: copy.uid, childIndex: destinationIndex, children: null};
        for (const [name, value] of Object.entries(source)) {
            if (Object.hasOwn(identity, name)) continue;
            copy[name] = Array.isArray(value) ? value.slice() : value instanceof Map ? new Map(value) : value;
        }
        if (source.submenuActions) copy.submenuActions = source.submenuActions.map(ops => ops?.slice());
        setTargetWidget(ctx, intOp, Object.assign(copy, identity));
    });

    handlers.set(Opcodes.CC_CREATECHILD, (ctx, intOp) => {
        const [type, childIndex] = ctx.takeInts(2);
        const parent = getTargetWidget(ctx, intOp);
        setTargetWidget(ctx, intOp, ctx.widgetManager.createChild(parent, type, childIndex));
    });

    handlers.set(Opcodes.CC_CREATESIBLING, (ctx, intOp) => {
        const [type, childIndex] = ctx.takeInts(2);
        const current = getTargetWidget(ctx, intOp);
        const parent = ctx.widgetManager.getWidgetByUid(current?.parentUid);
        setTargetWidget(ctx, intOp, ctx.widgetManager.createChild(parent, type, childIndex));
    });

    handlers.set(Opcodes.CC_DELETE, (ctx, intOp) => {
        const child = getTargetWidget(ctx, intOp);
        const parent = child && ctx.widgetManager.getWidgetByUid(child.parentUid);
        if (!parent || parent.children?.[child.childIndex] !== child) return;
        parent.children[child.childIndex] = null;
        ctx.widgetManager.unregisterWidgetTree(child);
        ctx.widgetManager.invalidateWidgetRender(parent);
    });

    handlers.set(Opcodes.CC_DELETEALL, ctx => {
        const widget = getWidgetFromStack(ctx);
        if (!widget) return;
        ctx.widgetManager.beginChildRebuild(widget);
        ctx.widgetManager.deleteAllChildren(widget);
    });

    handlers.set(Opcodes.CC_SETPOSITION, (ctx, intOp) => setPosition(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_SETPOSITION, ctx => setPosition(ctx, getWidgetFromStack(ctx)));
    handlers.set(Opcodes.CC_SETSIZE, (ctx, intOp) => setSize(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_SETSIZE, ctx => setSize(ctx, getWidgetFromStack(ctx)));

    handlers.set(Opcodes.CC_SETHIDE, (ctx, intOp) => setHidden(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_SETHIDE, ctx => setHidden(ctx, getWidgetFromStack(ctx)));

    handlers.set(Opcodes.CC_GETHIDE, (ctx, intOp) => ctx.pushInt(getTargetWidget(ctx, intOp)?.hidden ? 1 : 0));
    handlers.set(Opcodes.IF_GETHIDE, ctx => ctx.pushInt(getWidgetFromStack(ctx)?.hidden ? 1 : 0));
    for (const [opcode, property] of [
        [Opcodes.IF_GETSCROLLX, "scrollX"], [Opcodes.IF_GETSCROLLY, "scrollY"],
        [Opcodes.IF_GETSCROLLWIDTH, "scrollWidth"], [Opcodes.IF_GETSCROLLHEIGHT, "scrollHeight"],
    ]) handlers.set(opcode, ctx => ctx.pushInt(getLayout(ctx, getWidgetFromStack(ctx), property)));
    for (const [opcode, property] of [
        [Opcodes.CC_GETSCROLLX, "scrollX"], [Opcodes.CC_GETSCROLLY, "scrollY"],
        [Opcodes.CC_GETSCROLLWIDTH, "scrollWidth"], [Opcodes.CC_GETSCROLLHEIGHT, "scrollHeight"],
    ]) handlers.set(opcode, (ctx, intOp) => ctx.pushInt(getLayout(ctx, getTargetWidget(ctx, intOp), property)));
    handlers.set(Opcodes.CC_GETOPBASE, (ctx, intOp) => ctx.pushString(getTargetWidget(ctx, intOp)?.opBase ?? ""));
    handlers.set(Opcodes.CC_GETCOLOUR, (ctx, intOp) => ctx.pushInt(widgetColor(getTargetWidget(ctx, intOp))));
    handlers.set(Opcodes.IF_GETCOLOUR, ctx => ctx.pushInt(widgetColor(getWidgetFromStack(ctx))));
    handlers.set(Opcodes.CC_GETFILLCOLOUR, (ctx, intOp) => ctx.pushInt(fillColor(getTargetWidget(ctx, intOp))));
    handlers.set(Opcodes.IF_GETFILLCOLOUR, ctx => ctx.pushInt(fillColor(getWidgetFromStack(ctx))));
    handlers.set(Opcodes.IF_GETTEXT, ctx => ctx.pushString(getWidgetFromStack(ctx)?.text ?? ""));
    handlers.set(Opcodes.IF_SETCOLOUR, ctx => setWidgetColor(ctx, getWidgetFromStack(ctx)));
    handlers.set(Opcodes.CC_SETSCROLLSIZE, (ctx, intOp) => setScrollSize(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_SETSCROLLSIZE, ctx => setScrollSize(ctx, getWidgetFromStack(ctx)));
    handlers.set(Opcodes.CC_SETNOSCROLLTHROUGH, (ctx, intOp) =>
        setProperty(ctx, getTargetWidget(ctx, intOp), "noScrollThrough", ctx.popInt() === 1));
    handlers.set(Opcodes.IF_SETNOSCROLLTHROUGH, ctx =>
        setProperty(ctx, getWidgetFromStack(ctx), "noScrollThrough", ctx.popInt() === 1));
    handlers.set(Opcodes.IF_GETX, ctx => ctx.pushInt(getLayout(ctx, getWidgetFromStack(ctx), "x")));
    handlers.set(Opcodes.IF_GETY, ctx => ctx.pushInt(getLayout(ctx, getWidgetFromStack(ctx), "y")));
    handlers.set(Opcodes.IF_GETWIDTH, ctx => ctx.pushInt(getLayout(ctx, getWidgetFromStack(ctx), "width")));
    handlers.set(Opcodes.IF_GETHEIGHT, ctx => ctx.pushInt(getLayout(ctx, getWidgetFromStack(ctx), "height")));
    handlers.set(Opcodes.CC_GETX, (ctx, intOp) => ctx.pushInt(getLayout(ctx, getTargetWidget(ctx, intOp), "x")));
    handlers.set(Opcodes.CC_GETY, (ctx, intOp) => ctx.pushInt(getLayout(ctx, getTargetWidget(ctx, intOp), "y")));
    handlers.set(Opcodes.CC_GETWIDTH, (ctx, intOp) => ctx.pushInt(getLayout(ctx, getTargetWidget(ctx, intOp), "width")));
    handlers.set(Opcodes.CC_GETHEIGHT, (ctx, intOp) => ctx.pushInt(getLayout(ctx, getTargetWidget(ctx, intOp), "height")));
    handlers.set(Opcodes.IF_GETLAYER, ctx => ctx.pushInt(getWidgetFromStack(ctx)?.parentUid ?? -1));
    handlers.set(Opcodes.CC_GETLAYER, (ctx, intOp) => {
        const widget = getTargetWidget(ctx, intOp);
        ctx.pushInt((widget?.fileId === -1 ? widget.id : widget?.parentUid) ?? -1);
    });
    handlers.set(Opcodes.CC_GETID, (ctx, intOp) => ctx.pushInt(getTargetWidget(ctx, intOp)?.childIndex ?? -1));
    handlers.set(Opcodes.CC_GETTEXT, (ctx, intOp) => ctx.pushString(getTargetWidget(ctx, intOp)?.text || ""));
    handlers.set(Opcodes.CC_GETMODELZOOM, (ctx, intOp) => {
        const widget = getTargetWidget(ctx, intOp);
        ctx.pushInt(widget ? widget.modelZoom ?? 100 : 0);
    });
    handlers.set(Opcodes.IF_GETTOP, ctx => ctx.pushInt(ctx.widgetManager.rootInterface));
    handlers.set(Opcodes.IF_PARAM, ctx => {
        const [paramId, uid, childIndex] = ctx.takeInts(3);
        const parent = ctx.widgetManager.getWidgetByUid(uid);
        const widget = childIndex === -1 ? parent : parent?.children?.[childIndex];
        if (!widget) throw new Error(`Missing widget ${uid}:${childIndex} for IF_PARAM`);
        const value = getWidgetParamValue(ctx, widget, paramId);
        if (typeof value === "string") ctx.pushString(value);
        else ctx.pushInt(value);
    });
    handlers.set(Opcodes.IF_SETDRAGGABLE, ctx => {
        const widget = getWidgetFromStack(ctx);
        const [parentUid, childIndex] = ctx.takeInts(2);
        const parent = ctx.widgetManager.getWidgetByUid(parentUid);
        if (widget) {
            widget.isDraggable = true;
            widget.dragRenderArea = parent?.children?.[childIndex] ?? parent;
        }
    });
    handlers.set(Opcodes.IF_SETDRAGDEADTIME, ctx => setProperty(ctx, getWidgetFromStack(ctx), "dragThreshold", ctx.popInt()));
    handlers.set(Opcodes.IF_SETDRAGDEADZONE, ctx => setProperty(ctx, getWidgetFromStack(ctx), "dragZoneSize", ctx.popInt()));
    handlers.set(Opcodes.IF_SETPINCH, ctx => setProperty(ctx, getWidgetFromStack(ctx), "pinch", ctx.popInt() === 1));
    handlers.set(Opcodes.IF_SETCLICKMASK, ctx => setProperty(ctx, getWidgetFromStack(ctx), "clickMask", ctx.popInt()));
    handlers.set(Opcodes.IF_GETTARGETMASK, ctx => ctx.pushInt((ctx.widgetManager.getWidgetFlags(getWidgetFromStack(ctx)) >>> 11) & 63));
    handlers.set(Opcodes.IF_HASSUB, ctx => ctx.pushInt(ctx.widgetManager.interfaceParents.has(ctx.popInt()) ? 1 : 0));

    handlers.set(Opcodes.IF_SETTEXT, ctx => setProperty(ctx, getWidgetFromStack(ctx), "text", ctx.popString()));
    handlers.set(Opcodes.IF_SETGRAPHIC, ctx => setProperty(ctx, getWidgetFromStack(ctx), "spriteId", ctx.popInt()));
    handlers.set(Opcodes.IF_SETOUTLINE, ctx => setProperty(ctx, getWidgetFromStack(ctx), "borderType", ctx.popInt()));
    handlers.set(Opcodes.CC_SETARC, (ctx, intOp) => {
        const [start, end] = ctx.takeInts(2);
        const widget = getTargetWidget(ctx, intOp);
        setProperty(ctx, widget, "arcStart", start);
        setProperty(ctx, widget, "arcEnd", end);
    });
    handlers.set(Opcodes.IF_GETTRANS, ctx => ctx.pushInt(getWidgetFromStack(ctx)?.transparency ?? 0));
    handlers.set(Opcodes.IF_SETTRANSBOT, ctx => setProperty(ctx, getWidgetFromStack(ctx), "transparencyBot", ctx.popInt()));
    handlers.set(Opcodes.IF_SETFILLMODE, ctx => {
        const widget = getWidgetFromStack(ctx), mode = ctx.popInt();
        if (mode >= 0 && mode <= 2) setProperty(ctx, widget, "fillMode", mode);
    });
    handlers.set(Opcodes.IF_SETTRANS, ctx => {
        const widget = getWidgetFromStack(ctx);
        const transparency = ctx.popInt();
        setProperty(ctx, widget, "transparency", transparency);
        if (widget) widget.opacity = transparency;
    });
    handlers.set(Opcodes.IF_SETNOCLICKTHROUGH, ctx => {
        setProperty(ctx, getWidgetFromStack(ctx), "noClickThrough", ctx.popInt() === 1);
    });
    handlers.set(Opcodes.CC_SETNOCLICKTHROUGH, (ctx, intOp) => {
        setProperty(ctx, getTargetWidget(ctx, intOp), "noClickThrough", ctx.popInt() === 1);
    });

    handlers.set(Opcodes.CC_SETLINEWID, (ctx, intOp) => setProperty(ctx, getTargetWidget(ctx, intOp), "lineWidth", ctx.popInt()));

    handlers.set(Opcodes.CC_SET2DANGLE, (ctx, intOp) => setProperty(ctx, getTargetWidget(ctx, intOp), "spriteAngle", ctx.popInt()));
    handlers.set(Opcodes.CC_SETMODEL, (ctx, intOp) => {
        const modelId = ctx.popInt();
        const widget = getTargetWidget(ctx, intOp);
        if (!widget) return;
        Object.assign(widget, {modelId, modelType: 1, npcHeadId: undefined});
        ctx.widgetManager.invalidateWidgetRender(widget);
    });
    handlers.set(Opcodes.IF_SETPARAM, ctx => {
        const [uid, childIndex, type] = ctx.takeInts(3);
        const value = popValueByScriptVarType(ctx, type), id = ctx.popInt();
        const parent = ctx.widgetManager.getWidgetByUid(uid);
        const widget = childIndex === -1 ? parent : parent?.children?.[childIndex];
        if (!widget) throw new Error("Invalid component");
        (widget.params ??= new Map()).set(id, value);
    });

    const setModelAngle = (ctx, widget) => {
        const [modelOffsetX, modelOffsetY, rotationX, rotationY, rotationZ, modelZoom] = ctx.takeInts(6);
        if (widget) {
            Object.assign(widget, {modelOffsetX, modelOffsetY, rotationX, rotationY, rotationZ, modelZoom,
                modelAngleX: rotationX, modelAngleY: rotationY, modelAngleZ: rotationZ});
            ctx.widgetManager.invalidateWidgetRender(widget);
        }
    };
    handlers.set(Opcodes.CC_SETMODELANGLE, (ctx, intOp) => setModelAngle(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_SETMODELANGLE, ctx => setModelAngle(ctx, getWidgetFromStack(ctx)));
    const setModelAnim = (ctx, widget) => {
        const sequenceId = ctx.popInt();
        if (!widget || widget.sequenceId === sequenceId) return;
        Object.assign(widget, {sequenceId, modelFrame: 0, modelFrameCycle: 0});
        ctx.widgetManager.invalidateWidgetRender(widget);
    };
    handlers.set(Opcodes.CC_SETMODELANIM, (ctx, intOp) => setModelAnim(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_SETMODELANIM, ctx => setModelAnim(ctx, getWidgetFromStack(ctx)));
    handlers.set(Opcodes.IF_GETMODELANGLE_Z, ctx => {
        const widget = getWidgetFromStack(ctx);
        ctx.pushInt(widget?.rotationZ ?? widget?.modelAngleZ ?? 0);
    });

    const setObject = (ctx, widget, itemQuantityMode) => {
        const [itemId, amount] = ctx.takeInts(2);
        if (widget) {
            Object.assign(widget, {itemId, itemQuantity: amount, itemAmount: amount, itemQuantityMode});
            const obj = ctx.context.objTypeLoader?.load(itemId);
            if (obj) initializeWidgetItemModel(widget, obj);
            ctx.widgetManager.invalidateWidgetRender(widget);
        }
    };
    handlers.set(Opcodes.CC_SETOBJECT, (ctx, intOp) => setObject(ctx, getTargetWidget(ctx, intOp), 2));
    handlers.set(Opcodes.IF_SETOBJECT, ctx => setObject(ctx, getWidgetFromStack(ctx), 2));
    handlers.set(Opcodes.CC_SETOBJECT_NONUM, (ctx, intOp) => setObject(ctx, getTargetWidget(ctx, intOp), 0));

    for (const [opcode, property] of [
        [Opcodes.CC_SETOUTLINE, "borderType"],
        [Opcodes.CC_SETGRAPHICSHADOW, "graphicShadow"],
        [Opcodes.CC_SETDRAGDEADZONE, "dragZoneSize"],
        [Opcodes.CC_SETDRAGDEADTIME, "dragThreshold"],
    ]) {
        handlers.set(opcode, (ctx, intOp) => setProperty(ctx, getTargetWidget(ctx, intOp), property, ctx.popInt()));
    }
    handlers.set(Opcodes.CC_SETTARGETPRIORITY, (ctx, intOp) => {
        const priority = ctx.popInt();
        if (priority === -1 || (priority >= 1 && priority <= 32)) {
            setProperty(ctx, getTargetWidget(ctx, intOp), "targetPriority", priority === -1 ? 4 : priority - 1);
        }
    });
    handlers.set(Opcodes.CC_SETDRAGGABLE, (ctx, intOp) => {
        const [parentUid, childIndex] = ctx.takeInts(2);
        const widget = getTargetWidget(ctx, intOp);
        const parent = ctx.widgetManager.getWidgetByUid(parentUid);
        if (widget) {
            widget.isDraggable = true;
            widget.dragRenderArea = parent?.children?.[childIndex] ?? parent;
        }
    });
    handlers.set(Opcodes.CC_DRAGPICKUP, (ctx, intOp) => {
        const [x, y] = ctx.takeInts(2);
        const widget = getTargetWidget(ctx, intOp);
        if (widget) ctx.context.setDragSource?.(widget, x, y);
    });
    handlers.set(Opcodes.CC_SETDRAGGABLEBEHAVIOR, (ctx, intOp) => {
        const widget = getTargetWidget(ctx, intOp), behavior = ctx.popInt();
        if (widget) {
            widget.dragRenderBehaviour = behavior;
            widget.isScrollBar = behavior === 1;
        }
    });
    handlers.set(Opcodes.CC_SETSCROLLPOS, (ctx, intOp) => setScrollPosition(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_SETSCROLLPOS, ctx => setScrollPosition(ctx, getWidgetFromStack(ctx)));
    handlers.set(Opcodes.IF_SETOPBASE, ctx => setProperty(ctx, getWidgetFromStack(ctx), "opBase", ctx.popString()));
    handlers.set(Opcodes.CC_SETOPBASE, (ctx, intOp) =>
        setProperty(ctx, getTargetWidget(ctx, intOp), "opBase", ctx.popString()));
    handlers.set(Opcodes.CC_SETTARGETVERB, (ctx, intOp) =>
        setProperty(ctx, getTargetWidget(ctx, intOp), "targetVerb", ctx.popString()));
    handlers.set(Opcodes.IF_GETOP, ctx => {
        const widget = getWidgetFromStack(ctx), opIndex = ctx.popInt();
        ctx.pushString(widget?.actions?.[opIndex - 1] ?? "");
    });
    handlers.set(Opcodes.CC_TRIGGEROP, (ctx, intOp) => {
        ctx.queueTriggerOp(getTargetWidget(ctx, intOp), ctx.popInt());
    });
    handlers.set(Opcodes.IF_TRIGGEROPLOCAL, ctx => ctx.forwardIfTriggerOpLocal());
    handlers.set(Opcodes.IF_TRIGGEROP, ctx => {
        const [uid, slot, op] = ctx.takeInts(3);
        const parent = ctx.widgetManager.getWidgetByUid(uid);
        const widget = slot === -1 ? parent : parent?.children?.[slot] ?? findNestedDynamicChild(parent, slot);
        ctx.queueTriggerOp(widget, op);
    });
    handlers.set(Opcodes.CC_GETOP, (ctx, intOp) => {
        const op = ctx.popInt();
        ctx.pushString(getTargetWidget(ctx, intOp)?.actions?.[op - 1] ?? "");
    });
    handlers.set(Opcodes.CC_SETOP, (ctx, intOp) => setOp(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_SETOP, ctx => setOp(ctx, getWidgetFromStack(ctx)));

    handlers.set(Opcodes.CC_SETOPSUBMENU, (ctx, intOp) => setOpSubmenu(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_SETOPSUBMENU, ctx => setOpSubmenu(ctx, getWidgetFromStack(ctx)));
    handlers.set(Opcodes.CC_CLEAROPS, (ctx, intOp) => clearOps(ctx, getTargetWidget(ctx, intOp)));
    handlers.set(Opcodes.IF_CLEAROPS, ctx => clearOps(ctx, getWidgetFromStack(ctx)));

    handlers.set(Opcodes.IF_SETOPKEY, ctx => {
        const widget = getWidgetFromStack(ctx);
        const [op, keyChar, keyCode] = ctx.takeInts(3);
        if (widget && op >= 1 && op <= 10) {
            const keys = widget.opKeys ??= [];
            keys[op - 1] = keyChar >= 0 ? {keyChars: [keyChar], keyCodes: [keyCode], opIndex: op} : null;
            widget.hasKeyBindings = keys.some(Boolean);
        }
    });
}

function widgetColor(widget) {
    return widget?.color ?? widget?.textColor ?? 0;
}

function fillColor(widget) {
    return widget?.color2 ?? widget?.fillColor ?? 0;
}

function setFillColor(ctx, widget) {
    const color = ctx.popInt();
    setProperty(ctx, widget, "color2", color);
    if (widget) widget.fillColor = color;
}

function setWidgetColor(ctx, widget) {
    const color = ctx.popInt();
    setProperty(ctx, widget, "textColor", color);
    if (widget) widget.color = color;
}
