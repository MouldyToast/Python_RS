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
        this.meslayerContinueWidget = undefined;
        this.rootInterface = -1;
        this.rootRequest = undefined;
        this.root = undefined;
        this.pendingInterfaceOpens = new Map();
        this.interfaceParents = new Map();
        this.groups = new Map();
        this.loadedGroups = new Map();
        this.lookupGroups = new Map();
        this.textMacros = new Map();
        this.widgetFlagsOverrides = new Map();
        this.dynamicUidNextByGroup = new Map();
        this.layoutDirty = false;
        this.minimapState = 0;
        this.minimapWidget = this.compassWidget = undefined;
        this.preciseDirtyWidgets = new Set();
        this.lastMinimapWidget = undefined;
    }

    setHidden(widget, hidden) {
        if (!widget || (widget.hidden === hidden && widget.isHidden === hidden)) return;
        widget.hidden = widget.isHidden = hidden;
        if (hidden) this.invalidateWidgetRender(widget);
        else this.invalidateWidgetLayout(widget);
    }

    setMinimapState(state) {
        const next = Math.max(0, Math.min(7, state | 0));
        if (next === this.minimapState) return;
        this.minimapState = next;
        this.invalidateWidgetRender();
    }

    isMinimapMapVisible() { return this.minimapState !== 2 && this.minimapState !== 5; }
    isMinimapCompassVisible() { return this.minimapState < 3; }
    isMinimapClickable() { return this.minimapState === 0 || this.minimapState === 3; }

    invalidateWidgetRect(widget) {
        if (widget) this.preciseDirtyWidgets.add(widget);
    }

    updateCompassAngle(cameraYaw) {
        const widget = this.compassWidget;
        if (!widget || !this.isMinimapCompassVisible()) return;
        const spriteAngle = ((-cameraYaw | 0) * 32) & 0xffff;
        if (spriteAngle === (widget.spriteAngle ?? 0)) return;
        widget.spriteAngle = spriteAngle;
        this.invalidateWidgetRect(widget);
    }

    updateMinimap(signature, nowMs, refreshMs, dots, dotsMs) {
        const widget = this.minimapWidget;
        if (!widget || !this.isMinimapMapVisible() || this.isEffectivelyHidden(widget.uid)) {
            this.lastMinimapWidget = undefined;
            return Infinity;
        }
        if (widget === this.lastMinimapWidget && signature === this.lastMinimapSignature) {
            const deadline = this.lastMinimapRedrawMs + (dots === this.lastMinimapDots ? refreshMs : dotsMs);
            if (nowMs < deadline) return deadline;
        }
        this.lastMinimapSignature = signature;
        this.lastMinimapDots = dots;
        this.lastMinimapWidget = widget;
        this.lastMinimapRedrawMs = nowMs;
        this.invalidateWidgetRect(widget);
        return nowMs + refreshMs;
    }

    async setRootInterface(groupId, runOnLoad = true, transfers) {
        const retained = new Map();
        const dimensions = new Map();
        const keep = (target, parent) => {
            retained.set(target, parent);
            for (const root of this.getAllGroupRoots(parent.group)) dimensions.set(root, [root.width, root.height]);
            // Nested mounts stay at their original address only if their host moved.
            for (const [uid, child] of this.interfaceParents) {
                if ((uid >>> 16) === parent.group && !retained.has(uid)) keep(uid, child);
            }
        };
        for (const [source, target] of transfers ?? []) {
            const parent = this.interfaceParents.get(source);
            if (parent && (target >>> 16) === groupId) keep(target, parent);
        }
        this.meslayerContinueWidget = undefined;
        const rootRequest = Symbol();
        this.rootRequest = rootRequest;
        this.rootInterface = groupId;
        this.root = undefined;
        this.minimapWidget = this.compassWidget = undefined;
        this.preciseDirtyWidgets.clear();
        this.pendingInterfaceOpens.clear();
        this.interfaceParents.clear();
        // TSPS keeps decoded groups across root changes. Only the active
        // root and mounts take part in widget timers, transmits and input.
        this.groups.clear();
        const retainedGroups = new Set([...retained.values()].map(parent => parent.group));
        for (const key of this.widgetFlagsOverrides.keys()) {
            if (!retainedGroups.has(Number(key.split(":", 1)[0]) >>> 16)) this.widgetFlagsOverrides.delete(key);
        }
        const instance = await this.prepareGroupForOpen(groupId, runOnLoad);
        if (this.rootRequest !== rootRequest || !instance) return;
        this.root = instance;
        for (const widget of instance.widgets.values()) {
            if (widget.contentType === 1338) this.minimapWidget = widget;
            else if (widget.contentType === 1339) this.compassWidget = widget;
        }
        instance.runOnLoad = runOnLoad;
        instance.initialized = false;
        this.activateGroup(instance);
        for (const [target, parent] of retained) {
            if (!this.groups.get(target >>> 16)?.widgets.has(target)) continue;
            this.interfaceParents.set(target, parent);
            this.activateGroup(this.loadedGroups.get(parent.group));
        }
        this.resize(this.canvasWidth, this.canvasHeight);
        for (const id of retainedGroups) {
            if (this.rootRequest !== rootRequest) return;
            if (this.getAllGroupRoots(id).some(root => {
                const [width, height] = dimensions.get(root);
                return width !== root.width || height !== root.height;
            })) await this.triggerOnResize(this.groups.get(id));
        }
        if (this.rootRequest !== rootRequest) return;
        if (retained.size) await this.triggerOnSubChange();
        if (this.rootRequest !== rootRequest) return;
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

    async prepareGroupForOpen(groupId, runOnLoad) {
        const instance = this.loadedGroups.get(groupId) ?? this.lookupGroups.get(groupId);
        if (!instance) return this.loadGroupInstance(groupId, runOnLoad);
        if (runOnLoad && !instance.scripts) instance.scripts = await this.prepareOnLoad?.(instance.widgets);
        return instance;
    }

    activateGroup(instance) {
        const {groupId} = instance;
        this.lookupGroups.delete(groupId);
        this.loadedGroups.set(groupId, instance);
        this.groups.set(groupId, instance);
    }

    async openSubInterface(targetUid, groupId, type, runOnLoad = true) {
        const rootRequest = this.rootRequest;
        const target = this.getWidgetByUid(targetUid);
        if (!target || !this.groups.has(targetUid >>> 16)) return;
        const pending = {};
        this.pendingInterfaceOpens.set(targetUid, pending);
        const current = () => this.rootRequest === rootRequest && this.pendingInterfaceOpens.get(targetUid) === pending &&
            this.groups.get(targetUid >>> 16)?.widgets.get(targetUid) === target;
        try {
            const existing = this.interfaceParents.get(targetUid);
            const instance = await this.prepareGroupForOpen(groupId, runOnLoad);
            if (!current() || !instance) return;
            this.meslayerContinueWidget = undefined;
            await this.closeSubInterface(targetUid, existing?.group !== groupId, pending);
            if (!current()) return;
            instance.runOnLoad = runOnLoad;
            this.activateGroup(instance);
            this.interfaceParents.set(targetUid, {group: groupId, type});
            this.layoutRoot();
            instance.initialized = true;
            if (runOnLoad) {
                for (const widget of this.getAllGroupRoots(groupId)) this.triggerOnLoad(widget);
            }
            this.layoutRoot();
            await this.triggerOnResize(instance);
            if (!current()) return;
            await this.triggerOnSubChange();
            if (!current()) return;
            this.invalidateWidgetRender();
            return instance;
        } finally {
            if (this.pendingInterfaceOpens.get(targetUid) === pending) this.pendingInterfaceOpens.delete(targetUid);
        }
    }

    async closeSubInterface(uid, unload = true, opening) {
        if (!opening) this.pendingInterfaceOpens.delete(uid);
        const parent = this.interfaceParents.get(uid);
        if (!parent) return;
        const request = this.rootRequest;
        for (const target of [...this.interfaceParents.keys()]) {
            if (target >>> 16 === parent.group) await this.closeSubInterface(target);
            if (request !== this.rootRequest) return;
        }
        if (this.interfaceParents.get(uid) !== parent) return;
        this.interfaceParents.delete(uid);
        if (this.meslayerContinueWidget?.groupId === parent.group) this.meslayerContinueWidget = undefined;
        if (parent.group !== this.rootInterface && ![...this.interfaceParents.values()].some(other => other.group === parent.group)) {
            this.groups.delete(parent.group);
            if (unload) {
                this.loadedGroups.delete(parent.group);
                this.dynamicUidNextByGroup.delete(parent.group);
            }
        }
        for (const key of this.widgetFlagsOverrides.keys()) {
            if (Number(key.split(":", 1)[0]) >>> 16 === parent.group) this.widgetFlagsOverrides.delete(key);
        }
        this.invalidateWidgetRender();
        await this.triggerOnSubChange();
        if (this.rootRequest === request) await this.onInterfaceClose?.(parent.group);
    }

    async triggerOnDialogAbort() {
        const request = this.rootRequest;
        for (const group of this.groups.values()) {
            if (request !== this.rootRequest) return;
            await this.onDialogAbortInvoker?.(group);
        }
    }

    async triggerOnSubChange() {
        const root = this.root;
        for (const group of this.groups.values()) {
            if (this.root !== root) return;
            await this.onSubChangeListener?.(group);
        }
        this.ensureLayout();
    }

    async triggerResize() {
        const request = this.rootRequest;
        for (const group of this.groups.values()) {
            if (request !== this.rootRequest) return;
            await this.triggerOnResize(group);
        }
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
        return (this.loadedGroups.get(groupId) ?? this.lookupGroups.get(groupId))?.widgets.get(uid);
    }

    async loadGroupForCs2Lookup(groupId) {
        if (this.loadedGroups.has(groupId) || this.lookupGroups.has(groupId)) return;
        const request = this.rootRequest;
        const group = await this.loadGroupInstance(groupId, false);
        if (request === this.rootRequest && group && !this.loadedGroups.has(groupId) && !this.lookupGroups.has(groupId)) {
            this.lookupGroups.set(groupId, group);
        }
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

    allocateDynamicUid(groupId, widgets) {
        let next = this.dynamicUidNextByGroup.get(groupId) ?? 0x8000;
        for (let i = 0; i < 0x8000; i++) {
            const uid = (groupId << 16) | next;
            next = next === 0xffff ? 0x8000 : next + 1;
            if (!widgets.has(uid)) {
                this.dynamicUidNextByGroup.set(groupId, next);
                return uid;
            }
        }
        throw new Error("Dynamic widget IDs exhausted");
    }

    createChild(parent, type, childIndex) {
        if (!parent || childIndex < 0 || childIndex > 0xffff) {
            throw new Error("Invalid dynamic widget");
        }
        const widgets = (this.loadedGroups.get(parent.groupId) ?? this.lookupGroups.get(parent.groupId)).widgets;
        const uid = this.allocateDynamicUid(parent.groupId, widgets);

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
        (this.loadedGroups.get(widget.groupId) ?? this.lookupGroups.get(widget.groupId)).widgets.delete(widget.uid);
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
        for (const child of widget.children ?? []) {
            if (child) this.triggerOnLoad(child);
        }
        for (const child of this.getStaticChildrenByParentUid(widget.uid)) this.triggerOnLoad(child);
    }
}
