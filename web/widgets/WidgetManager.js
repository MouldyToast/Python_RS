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
        this.groups = new Map();
        this.lookupGroups = new Map();
        this.textMacros = new Map();
        this.widgetFlagsOverrides = new Map();
        this.nextDynamicId = 0xffff;
        this.layoutDirty = false;
    }

    async setRootInterface(groupId, runOnLoad = true) {
        const rootRequest = Symbol();
        this.rootRequest = rootRequest;
        this.rootInterface = groupId;
        this.root = undefined;
        this.interfaceParents.clear();
        this.groups.clear();
        this.lookupGroups.clear();
        this.widgetFlagsOverrides.clear();
        this.nextDynamicId = 0xffff;
        const instance = await this.loadGroupInstance(groupId, runOnLoad);
        if (this.rootRequest !== rootRequest || !instance) return;
        this.root = instance;
        this.groups.set(groupId, instance);
        this.resize(this.canvasWidth, this.canvasHeight);
        return instance;
    }

    async loadGroupInstance(groupId, runOnLoad = true) {
        const decoded = await this.loader.loadWidgetGroup(groupId);
        if (!decoded) return;
        const { widgets } = structuredClone(decoded);
        const childrenByParent = new Map();
        for (const widget of widgets.values()) {
            let children = childrenByParent.get(widget.parentUid);
            if (!children) childrenByParent.set(widget.parentUid, children = []);
            children.push(widget);
        }
        const onLoad = runOnLoad && this.prepareOnLoad?.(widgets);
        const scripts = onLoad && await onLoad;
        return { groupId, widgets, childrenByParent, scripts, runOnLoad, initialized: false, renderVersion: 0 };
    }

    async openSubInterface(targetUid, groupId, type, runOnLoad = true) {
        const rootRequest = this.rootRequest;
        const target = this.getWidgetByUid(targetUid);
        if (!target) return;
        // An IF_ lookup and the eventual open use the same decoded widgets, as in TSPS.
        const existing = this.interfaceParents.get(targetUid);
        const retained = existing?.group === groupId && this.groups.get(groupId);
        const lookup = retained || this.lookupGroups.get(groupId);
        const instance = lookup ?? await this.loadGroupInstance(groupId, runOnLoad);
        const scripts = lookup && runOnLoad ? await this.prepareOnLoad?.(lookup.widgets) : instance?.scripts;
        if (this.rootRequest !== rootRequest || !instance) return;
        await this.closeSubInterface(targetUid, !retained);
        if (this.rootRequest !== rootRequest) return;
        this.lookupGroups.delete(groupId);
        instance.scripts = scripts;
        this.groups.set(groupId, instance);
        this.interfaceParents.set(targetUid, {group: groupId, type});
        this.layoutRoot();
        instance.initialized = true;
        if (runOnLoad) {
            for (const widget of this.getAllGroupRoots(groupId)) this.triggerOnLoad(widget);
        }
        this.layoutRoot();
        await this.triggerOnResize(instance);
        if (this.rootRequest !== rootRequest) return;
        await this.triggerOnSubChange();
        if (this.rootRequest !== rootRequest) return;
        this.invalidateWidgetRender();
        return instance;
    }

    async closeSubInterface(uid, unload = true) {
        const parent = this.interfaceParents.get(uid);
        if (!parent) return;
        const request = this.rootRequest;
        for (const target of [...this.interfaceParents.keys()]) {
            if (target >>> 16 === parent.group) await this.closeSubInterface(target);
            if (request !== this.rootRequest) return;
        }
        if (unload) this.groups.delete(parent.group);
        this.interfaceParents.delete(uid);
        for (const key of this.widgetFlagsOverrides.keys()) {
            if (Number(key.split(":", 1)[0]) >>> 16 === parent.group) this.widgetFlagsOverrides.delete(key);
        }
        this.invalidateWidgetRender();
        await this.triggerOnSubChange();
    }

    async triggerOnSubChange() {
        const root = this.root;
        for (const group of this.groups.values()) {
            if (this.root !== root) return;
            await this.onSubChangeListener?.(group);
        }
        this.ensureLayout();
    }

    async triggerOnResize(group) {
        if (!group) return;
        await this.onResizeListener?.(group);
        this.ensureLayout();
    }

    isDescendantOf(widget, ancestorUid) {
        for (let node = widget; node; node = this.getWidgetByUid(node.parentUid)) {
            if (node.uid === ancestorUid) return true;
        }
        return false;
    }

    getWidgetByUid(uid) {
        const groupId = uid >>> 16;
        return (this.groups.get(groupId) ?? this.lookupGroups.get(groupId))?.widgets.get(uid);
    }

    async loadGroupForCs2Lookup(groupId) {
        if (this.groups.has(groupId) || this.lookupGroups.has(groupId)) return;
        const request = this.rootRequest;
        const group = await this.loadGroupInstance(groupId, false);
        if (request === this.rootRequest && group) this.lookupGroups.set(groupId, group);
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
        return this.groups.get(uid >>> 16)?.childrenByParent.get(uid) ?? [];
    }

    getAllGroupRoots(groupId) {
        return this.groups.get(groupId)?.childrenByParent.get(-1) ?? [];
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
        for (const [uid, {group}] of this.interfaceParents) {
            const target = this.getWidgetByUid(uid);
            for (const widget of this.getAllGroupRoots(group)) {
                layoutWidgets(widget, target.scrollWidth || target.width, target.scrollHeight || target.height, getStaticChildren);
            }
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
        const widgets = (this.groups.get(parent.groupId) ?? this.lookupGroups.get(parent.groupId)).widgets;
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
        (this.groups.get(widget.groupId) ?? this.lookupGroups.get(widget.groupId)).widgets.delete(widget.uid);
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
            if (widget.parentUid === -1) {
                for (const [targetUid, parent] of this.interfaceParents) {
                    if (parent.group === widget.groupId) return this.isEffectivelyHidden(targetUid);
                }
            }
        }
        return false;
    }

    getWidgetOffset(widget) {
        let x = 0, y = 0;
        for (let parent = this.getWidgetByUid(widget.parentUid); parent; parent = this.getWidgetByUid(parent.parentUid)) {
            x += parent.x - (parent.scrollX ?? 0);
            y += parent.y - (parent.scrollY ?? 0);
        }
        return {x, y};
    }

    initializeRoot() {
        this.root.initialized = true;
        this.layoutRoot();
        if (this.root.runOnLoad) {
            for (const widget of this.getAllGroupRoots(this.rootInterface)) this.triggerOnLoad(widget);
        }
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
