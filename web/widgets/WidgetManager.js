// Root initialization order adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { layoutWidgets } from "./layout/WidgetLayout.js";

export class WidgetManager {
    constructor(loader) {
        this.loader = loader;
        this.canvasWidth = 0;
        this.canvasHeight = 0;
        this.clear();
    }

    clear() {
        this.rootInterface = -1;
        this.rootRequest = undefined;
        this.root = undefined;
        this.interfaceParents = new Map();
        this.widgetFlagsOverrides = new Map();
        this.nextDynamicId = 0xffff;
        this.layoutDirty = false;
    }

    async setRootInterface(groupId) {
        const rootRequest = Symbol();
        this.rootRequest = rootRequest;
        this.rootInterface = groupId;
        this.root = undefined;
        this.interfaceParents.clear();
        this.widgetFlagsOverrides.clear();
        this.nextDynamicId = 0xffff;
        const decoded = await this.loader.loadWidgetGroup(groupId);
        if (this.rootRequest !== rootRequest || !decoded) return;

        const { widgets } = structuredClone(decoded);
        const childrenByParent = new Map();
        for (const widget of widgets.values()) {
            let children = childrenByParent.get(widget.parentUid);
            if (!children) childrenByParent.set(widget.parentUid, children = []);
            children.push(widget);
        }
        const onLoad = this.prepareOnLoad?.(widgets);
        const scripts = onLoad && await onLoad;
        if (this.rootRequest !== rootRequest) return;
        this.root = { groupId, widgets, childrenByParent, scripts, initialized: false, renderVersion: 0 };
        this.resize(this.canvasWidth, this.canvasHeight);
        return this.root;
    }

    getWidgetByUid(uid) {
        return this.root?.widgets.get(uid);
    }

    setWidgetFlagsByKey(id, childIndex, flags, opMask) {
        // The revision-243 op mask also supplies the legacy bits for ops 1–10.
        this.widgetFlagsOverrides.set(`${id}:${childIndex}`, {
            flags: (flags & ~0x7fe) | ((opMask & 0x3ff) << 1),
            opMask,
        });
    }

    getWidgetFlags(widget) {
        if (!widget) return 0;
        return this.widgetFlagsOverrides.get(`${widget.id ?? widget.uid}:${widget.childIndex ?? -1}`)?.flags ??
            widget.flags ?? 0;
    }

    getWidgetOpMask(widget) {
        if (!widget) return 0;
        return this.widgetFlagsOverrides.get(`${widget.id ?? widget.uid}:${widget.childIndex ?? -1}`)?.opMask ?? 0;
    }

    getStaticChildrenByParentUid(uid) {
        return this.root?.childrenByParent.get(uid) ?? [];
    }

    getAllGroupRoots(groupId) {
        return this.root?.groupId === groupId ? this.getStaticChildrenByParentUid(-1) : [];
    }

    resize(width, height) {
        this.canvasWidth = width;
        this.canvasHeight = height;
        if (!this.root || width <= 0 || height <= 0) return;
        if (this.root.initialized) this.layoutRoot();
        else this.initializeRoot();
        this.invalidateWidgetRender();
    }

    layoutRoot() {
        this.layoutDirty = false;
        const getStaticChildren = uid => this.getStaticChildrenByParentUid(uid);
        for (const widget of this.getAllGroupRoots(this.rootInterface)) {
            layoutWidgets(widget, this.canvasWidth, this.canvasHeight, getStaticChildren);
        }
    }

    invalidateWidgetLayout(widget) {
        this.layoutDirty = true;
        this.invalidateWidgetRender(widget);
    }

    invalidateWidgetRender() {
        if (this.root) this.root.renderVersion++;
    }

    ensureLayout() {
        if (this.layoutDirty) this.layoutRoot();
    }

    createChild(parent, type, childIndex) {
        if (!parent || childIndex < 0 || childIndex > 0xffff) {
            throw new Error("Invalid dynamic widget");
        }
        const widgets = this.root.widgets;
        let uid;
        do {
            if (this.nextDynamicId < 0) throw new Error("Dynamic widget IDs exhausted");
            uid = (parent.groupId << 16) | this.nextDynamicId--;
        } while (widgets.has(uid));

        const children = parent.children ??= [];
        if (children[childIndex]) this.unregisterWidgetTree(children[childIndex]);
        const widget = {
            uid, id: parent.id ?? parent.uid, parentUid: parent.uid, groupId: parent.groupId,
            childIndex, fileId: -1, type, isIf3: true, hidden: false, isHidden: false,
            rawX: 0, rawY: 0, rawWidth: 0, rawHeight: 0,
            scrollX: 0, scrollY: 0, scrollWidth: 0, scrollHeight: 0,
            itemId: -1, itemQuantity: 0, modelFrame: 0, modelFrameCycle: 0,
            color: 0, textColor: 0, filled: false, transparency: 0, spriteId: -1,
            actions: [],
        };
        children[childIndex] = widget;
        widgets.set(uid, widget);
        this.invalidateWidgetLayout(parent);
        return widget;
    }

    unregisterWidgetTree(widget) {
        for (const child of widget.children ?? []) {
            if (child) this.unregisterWidgetTree(child);
        }
        this.root.widgets.delete(widget.uid);
    }

    deleteAllChildren(widget) {
        for (const child of widget.children ?? []) {
            if (child) this.unregisterWidgetTree(child);
        }
        widget.children = null;
        this.invalidateWidgetLayout(widget);
    }

    isEffectivelyHidden(uid) {
        for (let widget = this.getWidgetByUid(uid); widget; widget = this.getWidgetByUid(widget.parentUid)) {
            if (widget.hidden) return true;
        }
        return false;
    }

    initializeRoot() {
        this.root.initialized = true;
        this.layoutRoot();
        for (const widget of this.getAllGroupRoots(this.rootInterface)) this.triggerOnLoad(widget);
        this.layoutRoot();
    }

    triggerOnLoad(widget) {
        const scriptId = widget.onLoad?.[0];
        if (typeof scriptId === "number" && scriptId > 0) this.onLoadListener?.(scriptId, widget);
        for (const child of this.getStaticChildrenByParentUid(widget.uid)) this.triggerOnLoad(child);
        for (const child of widget.children ?? []) {
            if (child) this.triggerOnLoad(child);
        }
    }
}
