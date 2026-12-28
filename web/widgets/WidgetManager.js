// Root initialization order adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { layoutSingleWidget, layoutWidgets } from "./layout/WidgetLayout.js";

// Layout batching and rebuild comparison adapted from TSPS 2d2da5abf.
export const SCRIPT_LAYOUT = "script-layout";
const layoutInputs = w => [w.rawX, w.rawY, w.rawWidth, w.rawHeight, w.xPositionMode,
    w.yPositionMode, w.widthMode, w.heightMode, w.isHidden, w.x, w.y, w.scrollX, w.scrollY].join(",");

const REBUILD_SIGNATURE_SKIP = new Set(["uid", "x", "y", "width", "height", "isLayoutValid",
    "modelFrame", "modelFrameCycle", "children", "rootIndex"]);

function rebuildSignature(w, withChildren = true) {
    const parts = [];
    function visit(node) {
        if (!node) return parts.push(null);
        for (const key of Object.keys(node)) {
            if (key.startsWith("_") || REBUILD_SIGNATURE_SKIP.has(key)) continue;
            const value = node[key];
            if (typeof value !== "object" || Array.isArray(value)) parts.push(key, value);
        }
        parts.push("[");
        if (withChildren) for (const child of node.children ?? []) visit(child);
        parts.push("]");
    }
    visit(w);
    return JSON.stringify(parts);
}

// The GL renderer clips these primitives to their hit box. Models can draw
// outside it, so an unbounded rebuild must damage the owning root instead.
export function rebuiltChildrenRects(parent, before, hits) {
    const layer = hits.get(parent);
    if (!layer || parent.type !== 0) return;
    const rects = [];
    const simple = w => !w || (!w.children?.length && !w.contentType &&
        (w.type === 3 || w.type === 4 || (w.type === 5 && !w.spriteAngle)));
    const count = Math.max(before?.length ?? 0, parent.children?.length ?? 0);
    for (let i = 0; i < count; i++) {
        const old = before?.[i], next = parent.children?.[i];
        if (!simple(old) || !simple(next)) return;
        const was = hits.get(old);
        if (was) rects.push(was);
        if (!next || next.hidden) continue;
        if (!next.isLayoutValid) return;
        const x = layer.x - (parent.scrollX ?? 0) + next.x;
        const y = layer.y - (parent.scrollY ?? 0) + next.y;
        const x0 = Math.max(layer.x0, x), y0 = Math.max(layer.y0, y);
        const x1 = Math.min(layer.x1, x + next.width), y1 = Math.min(layer.y1, y + next.height);
        if (x1 > x0 && y1 > y0) rects.push({x0, y0, x1, y1});
    }
    return rects;
}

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
        this.widgetByUid = new Map();
        this.modelWidgets = new Set();
        this.timerWidgets = new Map();
        this.activeTimerWidgetUids = new Set();
        this.timerWidgetPaths = undefined;
        this.staticChildrenByParent = new Map();
        this.rootsByGroup = new Map();
        this.ccByComponent = new Map();
        this.loadedGroups = new Map();
        this.lookupGroups = new Map();
        this.textMacros = new Map();
        this.widgetFlagsOverrides = new Map();
        this.widgetFlagsVersion = 1;
        this.dynamicUidNextByGroup = new Map();
        this.groupToContainerUid = new Map();
        this.batchDepth = 0;
        this.pendingInvalidations = new Set();
        this.batchLayoutBefore = new Map();
        this.batchForced = new Set();
        this.batchLayoutRead = false;
        this.dirtyLayoutWidgets = new Set();
        this.childRebuilds = new Map();
        this.rootWidgets = [];
        this.preciseDirtyRects = [];
        this.dirtyRoots = new Set();
        this.globalDirty = true;
        this.minimapState = 0;
        this.minimapWidget = this.compassWidget = undefined;
        this.preciseDirtyWidgets = new Set();
        this.lastMinimapWidget = undefined;
    }

    setHidden(widget, hidden) {
        if (!widget || (widget.hidden === hidden && widget.isHidden === hidden)) return;
        widget.hidden = widget.isHidden = hidden;
        if (!hidden) this.onWidgetsLoaded?.();
        if (hidden) this.invalidateWidgetRender(widget);
        else this.invalidateWidget(widget);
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
            for (const root of this.getAllGroupRoots(parent.group)) {
                this.ensureLayout(root);
                dimensions.set(root, [root.width, root.height]);
            }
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
        this.timerWidgetPaths = undefined;
        this.root = undefined;
        this.minimapWidget = this.compassWidget = undefined;
        this.preciseDirtyWidgets.clear();
        this.pendingInterfaceOpens.clear();
        this.interfaceParents.clear();
        this.groupToContainerUid.clear();
        this.dirtyLayoutWidgets.clear();
        this.childRebuilds.clear();
        this.dirtyRoots.clear();
        this.beginFrame();
        this.preciseDirtyRects = [];
        // TSPS keeps decoded groups across root changes. Only the active
        // root and mounts take part in widget timers, transmits and input.
        for (const group of this.groups.values()) {
            for (const widget of group.widgets.values()) widget.rootIndex = -1;
        }
        this.groups.clear();
        const retainedGroups = new Set([...retained.values()].map(parent => parent.group));
        this.widgetFlagsVersion++;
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
            this.groupToContainerUid.set(parent.group, target);
            this.activateGroup(this.loadedGroups.get(parent.group));
        }
        const pending = this.resize(this.canvasWidth, this.canvasHeight);
        if (pending instanceof Promise) await pending;
        for (const id of retainedGroups) {
            if (this.rootRequest !== rootRequest) return;
            for (const root of this.getAllGroupRoots(id)) {
                const [width, height] = dimensions.get(root);
                if (root.width !== width || root.height !== height) await this.triggerOnResize(root);
                if (this.rootRequest !== rootRequest) return;
            }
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
        const onLoad = runOnLoad && this.prepareOnLoad?.(widgets);
        const scripts = onLoad && await onLoad;
        return { groupId, widgets, scripts, runOnLoad, initialized: false };
    }

    async prepareGroupForOpen(groupId, runOnLoad) {
        const instance = this.loadedGroups.get(groupId) ?? this.lookupGroups.get(groupId);
        if (!instance) return this.loadGroupInstance(groupId, runOnLoad);
        // Retained gameframes replay onLoad without another JS5 preparation.
        if (runOnLoad && !instance.scripts) instance.scripts = await this.prepareOnLoad?.(instance.widgets);
        return instance;
    }

    // Publish only after the async load is accepted. A cancelled open must
    // never replace the live group's UID or child entries.
    buildIndex({groupId, widgets}) {
        const roots = [];
        this.rootsByGroup.set(groupId, roots);
        const byFileId = (a, b) => (a.fileId ?? 0) - (b.fileId ?? 0);
        for (const widget of widgets.values()) {
            this.widgetByUid.set(widget.uid, widget);
            this.updateTimerWidget(widget);
            if (widget.parentUid === -1) roots.push(widget);
            else {
                let siblings = this.staticChildrenByParent.get(widget.parentUid);
                if (!siblings) this.staticChildrenByParent.set(widget.parentUid, siblings = []);
                siblings.push(widget);
            }
        }
        roots.sort(byFileId);
        for (const uid of widgets.keys()) this.staticChildrenByParent.get(uid)?.sort(byFileId);
    }

    clearGroupIndex(groupId) {
        const instance = this.loadedGroups.get(groupId) ?? this.lookupGroups.get(groupId);
        if (!instance) return;
        for (const widget of instance.widgets.values()) {
            this.forgetWidget(widget);
            this.widgetByUid.delete(widget.uid);
            if (this.timerWidgets.delete(widget.uid)) this.timerWidgetPaths = undefined;
            this.staticChildrenByParent.delete(widget.uid);
            this.ccByComponent.delete(widget.uid);
        }
        this.rootsByGroup.delete(groupId);
    }

    activateGroup(instance) {
        const {groupId} = instance;
        const indexed = this.loadedGroups.get(groupId) ?? this.lookupGroups.get(groupId);
        if (indexed !== instance) {
            if (indexed) this.clearGroupIndex(groupId);
            this.buildIndex(instance);
        }
        this.lookupGroups.delete(groupId);
        this.loadedGroups.set(groupId, instance);
        this.groups.set(groupId, instance);
        this.onWidgetsLoaded?.();
        this.timerWidgetPaths = undefined;
    }

    async openSubInterface(targetUid, groupId, type, runOnLoad = true) {
        const rootRequest = this.rootRequest;
        const target = this.getWidgetByUid(targetUid);
        if (!target || !this.groups.has(targetUid >>> 16)) return;
        const pending = {};
        this.pendingInterfaceOpens.set(targetUid, pending);
        const current = () => this.rootRequest === rootRequest && this.pendingInterfaceOpens.get(targetUid) === pending &&
            this.groups.has(targetUid >>> 16) && this.getWidgetByUid(targetUid) === target;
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
            this.groupToContainerUid.set(groupId, targetUid);
            const layoutMounted = () => {
                this.ensureLayout(target);
                for (const root of this.getAllGroupRoots(groupId)) {
                    layoutWidgets(root, target.scrollWidth || target.width, target.scrollHeight || target.height,
                        uid => this.getStaticChildrenByParentUid(uid));
                }
            };
            layoutMounted();
            instance.initialized = true;
            if (runOnLoad) {
                const loading = this.triggerOnLoad(this.getAllGroupRoots(groupId), current);
                if (loading instanceof Promise) await loading;
                if (!current() || this.groups.get(groupId) !== instance) return;
            }
            layoutMounted();
            for (const root of this.getAllGroupRoots(groupId)) {
                await this.triggerOnResize(root);
                if (!current()) return;
            }
            layoutMounted();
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
        this.timerWidgetPaths = undefined;
        this.groupToContainerUid.delete(parent.group);
        for (const [target, mount] of this.interfaceParents) {
            if (mount.group === parent.group) this.groupToContainerUid.set(parent.group, target);
        }
        if (this.meslayerContinueWidget?.groupId === parent.group) this.meslayerContinueWidget = undefined;
        if (parent.group !== this.rootInterface && ![...this.interfaceParents.values()].some(other => other.group === parent.group)) {
            if (unload) {
                this.clearGroupIndex(parent.group);
                this.loadedGroups.delete(parent.group);
                this.dynamicUidNextByGroup.delete(parent.group);
            } else {
                for (const widget of this.groups.get(parent.group).widgets.values()) {
                    widget.rootIndex = -1;
                    this.forgetWidget(widget);
                }
            }
            this.groups.delete(parent.group);
        }
        this.widgetFlagsVersion++;
        for (const key of this.widgetFlagsOverrides.keys()) {
            if (Number(key.split(":", 1)[0]) >>> 16 === parent.group) this.widgetFlagsOverrides.delete(key);
        }
        this.invalidateWidgetRender();
        await this.triggerOnSubChange();
        if (this.rootRequest === request) await this.onInterfaceClose?.(parent.group);
    }

    isValidSubChangeListenerNode(widget) {
        if (!(widget.childIndex >= 0)) return true;
        return this.getWidgetByUid(widget.id ?? widget.parentUid)?.children?.[widget.childIndex] === widget;
    }

    async forEachListenerNode(eventType, visit, groups = this.groups.values(), root) {
        if (!visit) return;
        const request = this.rootRequest;
        for (const group of groups) {
            if (request !== this.rootRequest) return;
            if (!group || this.groups.get(group.groupId) !== group) continue;
            const mount = group.mountId;
            const stack = root ? [root] : [...this.getAllGroupRoots(group.groupId)];
            while (stack.length) {
                const widget = stack.pop();
                if (!widget || this.getWidgetByUid(widget.uid) !== widget) continue;
                if (eventType !== "onResize" && !this.isValidSubChangeListenerNode(widget)) continue;
                const args = widget[eventType];
                if (args?.[0] > 0) {
                    const result = visit(args[0], widget);
                    if (result instanceof Promise) await result;
                    if (request !== this.rootRequest || group.mountId !== mount ||
                        this.groups.get(group.groupId) !== group) return;
                }
                const children = this.getStaticChildrenByParentUid(widget.uid);
                for (let i = children.length - 1; i >= 0; i--) stack.push(children[i]);
                for (let i = (widget.children?.length ?? 0) - 1; i >= 0; i--) stack.push(widget.children[i]);
            }
        }
    }

    triggerOnDialogAbort() {
        if (this.onDialogAbortInvoker) {
            return this.forEachListenerNode("onDialogAbort", (_, widget) => this.onDialogAbortInvoker(widget));
        }
    }

    async triggerOnSubChange() {
        await this.forEachListenerNode("onSubChange", this.onSubChangeListener);
        this.validateAllLayouts();
    }

    async triggerResize() {
        if (!this.root || !this.onResizeListener) return;
        const groups = [this.root];
        for (const parent of this.interfaceParents.values()) groups.push(this.groups.get(parent.group));
        await this.forEachListenerNode("onResize", this.onResizeListener, groups);
        this.validateAllLayouts();
    }

    async triggerOnResize(root) {
        const group = this.groups.get(root.groupId ?? root.uid >>> 16);
        await this.forEachListenerNode("onResize", this.onResizeListener, [group], root);
        this.validateAllLayouts();
    }

    isDescendantOf(widget, ancestorUid) {
        for (let node = widget; node; node = this.getWidgetByUid(node.parentUid)) {
            if (node.uid === ancestorUid) return true;
        }
        return false;
    }

    getWidgetByUid(uid) {
        return this.widgetByUid.get(uid);
    }

    async loadGroupForCs2Lookup(groupId) {
        if (this.loadedGroups.has(groupId) || this.lookupGroups.has(groupId)) return;
        const request = this.rootRequest;
        const group = await this.loadGroupInstance(groupId, false);
        if (request === this.rootRequest && group && !this.loadedGroups.has(groupId) && !this.lookupGroups.has(groupId)) {
            this.buildIndex(group);
            this.lookupGroups.set(groupId, group);
        }
    }

    getWidgetFlagsVersion() { return this.widgetFlagsVersion; }

    setWidgetFlagsByKey(id, childIndex, flags, opMask) {
        this.widgetFlagsVersion++;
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
        return this.staticChildrenByParent.get(uid) ?? [];
    }

    getAllGroupRoots(groupId) {
        return this.rootsByGroup.get(groupId) ?? [];
    }

    resize(width, height) {
        this.canvasWidth = width;
        this.canvasHeight = height;
        if (!this.root || width <= 0 || height <= 0) return;
        const pending = this.root.initialized ? this.layoutRoot() : this.initializeRoot();
        this.invalidateWidgetRender();
        return pending;
    }

    layoutRoot() {
        this.dirtyLayoutWidgets.clear();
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

    layoutParent(w) {
        const uid = w.parentUid === -1 ? this.groupToContainerUid.get(w.groupId) : w.parentUid;
        return uid == null ? undefined : this.getWidgetByUid(uid);
    }

    beginBatch() {
        this.batchDepth++;
    }

    beforeScriptLayoutChange(w) {
        if (this.batchDepth && !this.batchLayoutBefore.has(w)) this.batchLayoutBefore.set(w, layoutInputs(w));
    }

    endBatch() {
        if (!this.batchDepth || --this.batchDepth) return;
        const unseen = [];
        for (const w of this.pendingInvalidations) {
            const same = !this.batchForced.has(w) && this.batchLayoutBefore.get(w) === layoutInputs(w);
            if (!same || this.batchLayoutRead) this.invalidateWidgetDirect(w, same ? unseen : undefined);
        }
        this.pendingInvalidations.clear();
        this.batchLayoutBefore.clear();
        this.batchForced.clear();
        this.batchLayoutRead = false;
        // Restore intermediate reads even when the final inputs need no repaint.
        for (const w of unseen) this.ensureLayout(w);
    }

    invalidateWidget(w, source) {
        if (this.batchDepth && w.isLayoutValid !== false) {
            this.pendingInvalidations.add(w);
            if (source !== SCRIPT_LAYOUT) this.batchForced.add(w);
        } else this.invalidateWidgetDirect(w);
    }

    invalidateWidgetDirect(w, unseen) {
        if (!unseen) this.invalidateWidgetRender(w);
        if (w.isLayoutValid === false) return;
        w.isLayoutValid = false;
        this.dirtyLayoutWidgets.add(w);
        unseen?.push(w);
        for (const child of w.children ?? []) if (child) this.invalidateWidgetDirect(child, unseen);
        for (const child of this.getStaticChildrenByParentUid(w.uid)) this.invalidateWidgetDirect(child, unseen);
        const mount = this.interfaceParents.get(w.uid);
        if (mount) for (const root of this.getAllGroupRoots(mount.group)) this.invalidateWidgetDirect(root, unseen);
    }

    ensureLayout(w) {
        if (!w) return;
        if (w.isLayoutValid) {
            if (!this.pendingInvalidations.size) return;
            let node = w;
            while (node && !this.pendingInvalidations.has(node)) node = this.layoutParent(node);
            if (!node) return;
        }
        if (this.batchDepth) this.batchLayoutRead = true;
        const parent = this.layoutParent(w);
        if (parent) this.ensureLayout(parent);
        layoutSingleWidget(w, parent ? parent.scrollWidth || parent.width : this.canvasWidth,
            parent ? parent.scrollHeight || parent.height : this.canvasHeight);
        w.isLayoutValid = true;
        this.dirtyLayoutWidgets.delete(w);
    }

    validateAllLayouts() {
        for (const w of this.dirtyLayoutWidgets) {
            if (!w.isLayoutValid) this.ensureLayout(w);
        }
        this.dirtyLayoutWidgets.clear();
    }

    beginFrame() {
        for (const root of this.rootWidgets) root.rootIndex = -1;
        this.rootWidgets.length = 0;
    }

    registerRootWidget(w) {
        if (this.rootWidgets.length >= 100) return -1;
        w.rootIndex = this.rootWidgets.length;
        this.rootWidgets.push(w);
        return w.rootIndex;
    }

    resolveRootIndex(w) {
        for (let hops = 0; w && hops <= 50; hops++) {
            const index = w.rootIndex;
            if (index >= 0 && index < this.rootWidgets.length) return index;
            const uid = w.parentUid === -1 ? this.groupToContainerUid.get(w.groupId) : w.parentUid;
            w = this.widgetByUid.get(uid);
        }
    }

    markRootDirty(w) {
        const index = this.resolveRootIndex(w);
        if (index !== undefined) this.dirtyRoots.add(index);
    }

    // TSPS widget sequences run on the client clock. Index only the portrait
    // widgets we animate, so a closed dialogue never schedules another draw.
    tickModelAnimations(graphicsCycle, seqTypeLoader) {
        if (!this.modelWidgets.size || !seqTypeLoader || graphicsCycle <= 0) return;
        for (const w of this.modelWidgets) {
            if (!(w.sequenceId >= 0) || !this.groups.has(w.groupId) || this.isEffectivelyHidden(w.uid)) continue;
            const seq = seqTypeLoader.load(w.sequenceId);
            if (!seq) continue;
            const count = seq.skeletalDuration || seq.frameIds?.length;
            if (!count) continue;
            let frame = w.modelFrame ?? 0;
            const advance = delta => {
                frame += delta;
                if (frame >= count) {
                    frame -= seq.frameStep ?? -1;
                    if (frame < 0 || frame >= count) frame = 0;
                }
            };
            if (seq.skeletalId >= 0) advance(graphicsCycle);
            else {
                let cycle = (w.modelFrameCycle ?? 0) + graphicsCycle;
                while (cycle > Math.max(1, seq.frameLengths[frame])) {
                    cycle -= Math.max(1, seq.frameLengths[frame]);
                    advance(1);
                }
                w.modelFrameCycle = cycle;
            }
            if (frame !== w.modelFrame) {
                w.modelFrame = frame;
                this.invalidateWidgetRender(w);
            }
        }
    }

    invalidateWidgetRender(w) {
        if (w?.type === 6) {
            if (w.isNpcChathead || w.isPlayerChathead) this.modelWidgets.add(w);
            else this.modelWidgets.delete(w);
        }
        if (!this.root) return;
        if (w && this.childRebuilds.size) {
            for (let node = w; node; node = this.layoutParent(node)) if (this.childRebuilds.has(node)) return;
        }
        if (!w) this.invalidateAll();
        else this.markRootDirty(w);
    }

    isAnyRootDirty() {
        return this.globalDirty || this.dirtyRoots.size > 0;
    }

    invalidateAll() {
        this.globalDirty = true;
    }

    invalidateWidgetContent(w) {
        if (w.rootIndex >= 0 && !this.childRebuilds.size && (w.type === 3 || w.type === 4 ||
            (w.type === 5 && !w.spriteAngle && w.itemId < 0))) {
            this.invalidateWidgetRect(w);
        } else this.invalidateWidgetRender(w);
    }

    consumeAllRootDirty() {
        this.globalDirty = false;
        this.dirtyRoots.clear();
        this.preciseDirtyRects.length = 0;
        this.preciseDirtyWidgets.clear();
    }

    beginChildRebuild(parent) {
        if (this.childRebuilds.has(parent)) return;
        this.childRebuilds.set(parent, {
            before: rebuildSignature(parent), beforeOwn: rebuildSignature(parent, false), children: parent.children,
        });
    }

    layoutPendingRebuilds() {
        const visit = w => {
            this.ensureLayout(w);
            for (const child of w.children ?? []) if (child) visit(child);
        };
        for (const parent of this.childRebuilds.keys()) visit(parent);
    }

    flushChildRebuilds(hits) {
        if (!this.childRebuilds.size) return;
        const rebuilds = [...this.childRebuilds];
        this.childRebuilds.clear();
        for (const [parent, {before, beforeOwn, children}] of rebuilds) {
            if (before !== rebuildSignature(parent)) {
                const rects = hits && beforeOwn === rebuildSignature(parent, false)
                    ? rebuiltChildrenRects(parent, children, hits) : undefined;
                if (rects) {
                    for (const rect of rects) this.preciseDirtyRects.push(rect);
                } else this.invalidateWidgetRender(parent);
            } else {
                const keep = (old, next) => {
                    if (!old || !next) return;
                    if (old.rootIndex >= 0) next.rootIndex = old.rootIndex;
                    const hit = hits?.get(old);
                    if (hit) hit.widget = next;
                    old.children?.forEach((child, i) => keep(child, next.children?.[i]));
                };
                children?.forEach((child, i) => keep(child, parent.children?.[i]));
            }
        }
    }

    allocateDynamicUid(groupId) {
        let next = this.dynamicUidNextByGroup.get(groupId) ?? 0x8000;
        for (let i = 0; i < 0x8000; i++) {
            const uid = (groupId << 16) | next;
            next = next === 0xffff ? 0x8000 : next + 1;
            if (!this.widgetByUid.has(uid)) {
                this.dynamicUidNextByGroup.set(groupId, next);
                return uid;
            }
        }
        throw new Error("Dynamic widget IDs exhausted");
    }

    indexComponentChild(widget) {
        if (!(widget.childIndex >= 0) || widget.id == null || widget.id === -1) return;
        let byIndex = this.ccByComponent.get(widget.id);
        if (!byIndex) this.ccByComponent.set(widget.id, byIndex = new Map());
        byIndex.set(widget.childIndex, widget);
    }

    unindexComponentChild(widget) {
        const byIndex = this.ccByComponent.get(widget.id);
        if (byIndex?.get(widget.childIndex) !== widget) return;
        byIndex.delete(widget.childIndex);
        if (!byIndex.size) this.ccByComponent.delete(widget.id);
    }

    findComponentChild(component, childIndex) {
        if ((component.childIndex ?? -1) !== -1) return;
        const found = this.ccByComponent.get(component.uid)?.get(childIndex);
        if (!found || this.widgetByUid.get(found.uid) !== found) return;
        let child = found;
        for (let depth = 0; depth < 64; depth++) {
            const parent = this.widgetByUid.get(child.parentUid);
            if (!parent || parent.children?.[child.childIndex] !== child) return;
            if (parent === component) return found;
            child = parent;
        }
    }

    updateTimerWidget(widget) {
        if (this.widgetByUid.get(widget.uid) !== widget) return;
        if (widget.onTimer?.length) {
            if (this.timerWidgets.get(widget.uid) === widget) return;
            this.timerWidgets.set(widget.uid, widget);
        } else if (!this.timerWidgets.delete(widget.uid)) return;
        this.timerWidgetPaths = undefined;
    }

    getTimerWidgetPaths() {
        if (this.timerWidgetPaths) return this.timerWidgetPaths;
        const paths = [];
        const roots = this.rootInterface === -1 ? [] : this.getAllGroupRoots(this.rootInterface);
        const stack = roots.map(widget => ({widget}));
        if (roots.length) {
            for (const [containerUid, parent] of this.interfaceParents) {
                if (parent.group === this.rootInterface) continue;
                for (const widget of this.getAllGroupRoots(parent.group)) stack.push({widget, containerUid});
            }
        }
        // Keep alternate mounts and hidden ancestors. Visibility can change without a remount.
        const visitedByMount = new Map();
        while (stack.length) {
            const path = stack.pop();
            const {widget, containerUid} = path;
            let visited = visitedByMount.get(containerUid);
            if (!visited) visitedByMount.set(containerUid, visited = new Set());
            if (!widget.uid || visited.has(widget.uid)) continue;
            visited.add(widget.uid);
            if (this.timerWidgets.get(widget.uid) === widget) paths.push(path);
            const children = this.getStaticChildrenByParentUid(widget.uid);
            for (let i = children.length - 1; i >= 0; i--) stack.push({widget: children[i], parent: path, containerUid});
            for (let i = (widget.children?.length ?? 0) - 1; i >= 0; i--) {
                const child = widget.children[i];
                if (child) stack.push({widget: child, parent: path, containerUid});
            }
        }
        return this.timerWidgetPaths = paths;
    }

    isTimerPathVisible(path) {
        if (path.containerUid !== undefined && this.isEffectivelyHidden(path.containerUid)) return false;
        for (let current = path; current; current = current.parent) {
            if (current.widget.hidden || current.widget.isHidden) return false;
        }
        return true;
    }

    getActiveTimerWidgets() {
        const active = [];
        const visited = this.activeTimerWidgetUids;
        visited.clear();
        for (const path of this.getTimerWidgetPaths()) {
            if (!visited.has(path.widget.uid) && this.isTimerPathVisible(path)) {
                visited.add(path.widget.uid);
                active.push(path.widget);
            }
        }
        return active;
    }

    isTimerWidgetActive(widget) {
        return this.getTimerWidgetPaths().some(path => path.widget === widget && this.isTimerPathVisible(path));
    }

    registerWidget(widget) {
        this.widgetByUid.set(widget.uid, widget);
        this.updateTimerWidget(widget);
        this.indexComponentChild(widget);
        (this.loadedGroups.get(widget.groupId) ?? this.lookupGroups.get(widget.groupId)).widgets.set(widget.uid, widget);
        widget.isLayoutValid = false;
        this.dirtyLayoutWidgets.add(widget);
    }

    forgetWidget(widget) {
        this.modelWidgets.delete(widget);
        this.pendingInvalidations.delete(widget);
        this.batchLayoutBefore.delete(widget);
        this.batchForced.delete(widget);
        this.dirtyLayoutWidgets.delete(widget);
        this.preciseDirtyWidgets.delete(widget);
        this.childRebuilds.delete(widget);
    }

    unregisterWidgetTree(widget) {
        if (this.widgetByUid.get(widget.uid) !== widget) return;
        this.forgetWidget(widget);
        this.unindexComponentChild(widget);
        this.widgetByUid.delete(widget.uid);
        if (this.timerWidgets.delete(widget.uid)) this.timerWidgetPaths = undefined;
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
        this.invalidateWidgetRender(widget);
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

    async initializeRoot() {
        const root = this.root, request = this.rootRequest;
        const current = () => this.root === root && this.rootRequest === request;
        root.initialized = true;
        this.layoutRoot();
        if (root.runOnLoad) {
            const loading = this.triggerOnLoad(this.getAllGroupRoots(this.rootInterface), current);
            if (loading instanceof Promise) await loading;
            if (!current()) return;
        }
        this.layoutRoot();
    }

    *onLoadWidgets(roots) {
        for (const widget of roots) {
            if (!widget) continue;
            if (widget.onLoad?.[0] > 0) yield widget;
            if (widget.children) yield* this.onLoadWidgets(widget.children);
            yield* this.onLoadWidgets(this.getStaticChildrenByParentUid(widget.uid));
        }
    }

    triggerOnLoad(roots, current) {
        const widgets = this.onLoadWidgets(roots);
        const resume = () => {
            while (current()) {
                const {value: widget, done} = widgets.next();
                if (done) return;
                const result = this.onLoadListener?.(widget.onLoad[0], widget);
                if (result instanceof Promise) return result.then(resume);
            }
        };
        return resume();
    }
}
