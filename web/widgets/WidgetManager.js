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
    }

    async setRootInterface(groupId) {
        const rootRequest = Symbol();
        this.rootRequest = rootRequest;
        this.rootInterface = groupId;
        this.root = undefined;
        const decoded = await this.loader.loadWidgetGroup(groupId);
        if (this.rootRequest !== rootRequest || !decoded) return;

        const { widgets } = structuredClone(decoded);
        const childrenByParent = new Map();
        for (const widget of widgets.values()) {
            let children = childrenByParent.get(widget.parentUid);
            if (!children) childrenByParent.set(widget.parentUid, children = []);
            children.push(widget);
        }
        this.root = { groupId, widgets, childrenByParent, initialized: false };
        this.resize(this.canvasWidth, this.canvasHeight);
        return this.root;
    }

    getWidgetByUid(uid) {
        return this.root?.widgets.get(uid);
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
    }

    layoutRoot() {
        const getStaticChildren = uid => this.getStaticChildrenByParentUid(uid);
        for (const widget of this.getAllGroupRoots(this.rootInterface)) {
            layoutWidgets(widget, this.canvasWidth, this.canvasHeight, getStaticChildren);
        }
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
