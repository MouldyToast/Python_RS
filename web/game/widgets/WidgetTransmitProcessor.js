// Adapted from TSPS game/widgets/WidgetTransmitProcessor. See web/LICENSE-cache-model-reader.
import { createScriptEvent } from "../../rs/cs2/Cs2Vm.js";
import { isTransmitProcessingNeeded, resetTransmitDirtyFlags } from "../TransmitCycles.js";

export const FADE_OVERLAY_GROUP = 174;
const FADE_LAYER_UID = (FADE_OVERLAY_GROUP << 16) | 2;
const MOUSE_FOLLOWING_TIMERS = new Set([4725]);

function createTimerEvent(widget) {
    const args = widget.onTimer;
    if (args?.[0] > 0) return createScriptEvent({widget, args, eventType: "onTimer", timerArgsSnapshot: args});
}

// Hidden components retain their cursor. Beyond 32 writes the ring no longer
// contains the whole interval and every listener must catch up.
function consume(widget, cursor, count, ids, triggers) {
    const last = widget[cursor] ?? 0;
    if (last >= count) return false;
    widget[cursor] = count;
    if (!triggers?.length || count - last > 32) return true;
    for (let i = last; i < count; i++) {
        if (triggers.includes(ids[i & 31])) return true;
    }
    return false;
}

export class WidgetTransmitProcessor {
    constructor(deps) {
        this.deps = deps;
        this.visitedNodes = new Set();
        this.visibleNodes = [];
        this.queuedTransmitKeys = new Set();
        this.invRefreshGroups = new Set();
        this.transmitStack = [];
        this.mouseFollowingTimers = new Set();
        this.clear();
    }

    clear() {
        this.fadeDelayed = false;
        this.heldFadeClose = undefined;
        this.mouseFollowingInput = undefined;
        this.mouseFollowingTimers.clear();
        this.visibleNodes.length = 0;
        for (const group of this.deps.getWidgetManager().loadedGroups?.values() ?? []) {
            for (const widget of group.widgets.values()) {
                widget.lastChangedVarpCount = widget.lastChangedInvCount = widget.lastChangedStatCount = 0;
                widget.lastTransmitCycle = -1;
            }
        }
    }

    *walkWidgets(stack, visited, visibleOnly) {
        const manager = this.deps.getWidgetManager();
        while (stack.length) {
            const widget = stack.pop();
            if (!widget?.uid || visited.has(widget.uid)) continue;
            visited.add(widget.uid);
            if (visibleOnly && (widget.hidden || widget.isHidden)) continue;
            yield widget;
            const children = manager.getStaticChildrenByParentUid(widget.uid);
            for (let i = children.length - 1; i >= 0; i--) stack.push(children[i]);
            for (let i = (widget.children?.length ?? 0) - 1; i >= 0; i--) stack.push(widget.children[i]);
        }
    }

    async triggerInitialVarTransmitForGroup(groupId) {
        const manager = this.deps.getWidgetManager();
        const group = manager.groups.get(groupId);
        if (!group) return;
        const mount = group.mountId;
        const request = manager.rootRequest;
        const count = this.deps.getTransmitCycles().changedVarpCount;
        for (const widget of this.walkWidgets([...manager.getAllGroupRoots(groupId)], new Set(), false)) {
            if (manager.rootRequest !== request || manager.groups.get(groupId) !== group || group.mountId !== mount) return;
            if (!widget.varTransmitTriggers?.length || manager.getWidgetByUid(widget.uid) !== widget) continue;
            if (widget.onVarTransmit?.[0] > 0) {
                const args = widget.onVarTransmit;
                const result = this.deps.executeScriptListener(widget, args, undefined, undefined, "onVarTransmit");
                if (result instanceof Promise) await result;
                if (manager.rootRequest !== request || manager.groups.get(groupId) !== group || group.mountId !== mount) return;
                if (manager.getWidgetByUid(widget.uid) !== widget || widget.onVarTransmit !== args) continue;
            }
            widget.lastChangedVarpCount = count;
        }
    }

    processWidgetTransmits() {
        const manager = this.deps.getWidgetManager();
        const cycles = this.deps.getTransmitCycles();
        if (!manager.root?.initialized || !isTransmitProcessingNeeded(cycles)) return;
        // An inventory flush can also run between ticks. Advance once per collection.
        if (cycles.lastTransmitProcessCycle === cycles.cycleCntr) cycles.cycleCntr++;
        const {visitedNodes, visibleNodes, queuedTransmitKeys, invRefreshGroups, transmitStack} = this;
        visitedNodes.clear();
        visibleNodes.length = 0;
        queuedTransmitKeys.clear();
        invRefreshGroups.clear();
        transmitStack.length = 0;
        transmitStack.push(...manager.getAllGroupRoots(manager.rootInterface));
        for (const [uid, parent] of manager.interfaceParents) {
            if (parent.group === manager.rootInterface || manager.isEffectivelyHidden(uid)) continue;
            transmitStack.push(...manager.getAllGroupRoots(parent.group));
        }
        const queueTransmit = (widget, eventType) => {
            const key = `${widget.uid}:${eventType}`;
            if (queuedTransmitKeys.has(key)) return;
            queuedTransmitKeys.add(key);
            this.deps.queueScriptEvent(createScriptEvent({widget, args: widget[eventType], eventType}), 0);
        };
        for (const widget of this.walkWidgets(transmitStack, visitedNodes, true)) {
            visibleNodes.push(widget);
            const last = widget.lastTransmitCycle ?? -1;
            if (widget.onChatTransmit && cycles.chatCycle > last) queueTransmit(widget, "onChatTransmit");
            if (widget.onStatTransmit && consume(widget, "lastChangedStatCount",
                cycles.changedStatCount, cycles.changedStatsBuffer, widget.statTransmitTriggers)) {
                queueTransmit(widget, "onStatTransmit");
            }
            if (widget.onVarTransmit && consume(widget, "lastChangedVarpCount",
                cycles.changedVarpCount, cycles.changedVarps, widget.varTransmitTriggers)) {
                queueTransmit(widget, "onVarTransmit");
                invRefreshGroups.add(widget.groupId);
            }
            if (widget.onInvTransmit && consume(widget, "lastChangedInvCount",
                cycles.changedInvCount, cycles.changedInvsBuffer, widget.invTransmitTriggers)) {
                queueTransmit(widget, "onInvTransmit");
            }
            if (widget.onMiscTransmit && cycles.miscCycle > last) queueTransmit(widget, "onMiscTransmit");
            widget.lastTransmitCycle = cycles.cycleCntr;
        }
        if (invRefreshGroups.size) {
            for (const widget of visibleNodes) {
                if (widget.onInvTransmit && invRefreshGroups.has(widget.groupId)) queueTransmit(widget, "onInvTransmit");
            }
        }
        cycles.lastTransmitProcessCycle = cycles.cycleCntr;
        resetTransmitDirtyFlags(cycles);
    }

    updateMouseFollowingInput(pointer, menuSignature, menu, shiftDown) {
        const last = this.mouseFollowingInput;
        const root = this.deps.getWidgetManager().root;
        if (last?.pointer === pointer && last?.menuSignature === menuSignature &&
            last?.menu === menu && last?.root === root && last?.shiftDown === shiftDown) return false;
        this.mouseFollowingInput = {pointer, menuSignature, menu, root, shiftDown};
        return true;
    }

    async runMouseFollowingTimers(mouseover) {
        // A pointer pass can precede the first timer collection after a mount.
        if (MOUSE_FOLLOWING_TIMERS.has(mouseover.onTimer?.[0])) this.mouseFollowingTimers.add(mouseover);
        const manager = this.deps.getWidgetManager();
        for (const widget of this.mouseFollowingTimers) {
            const args = widget.onTimer;
            if (MOUSE_FOLLOWING_TIMERS.has(args?.[0]) && manager.isTimerWidgetActive(widget)) {
                await this.deps.executeScriptListener(widget, args, undefined, undefined, "onTimer");
            }
        }
    }

    onServerOpen(targetUid, groupId) {
        if (groupId === FADE_OVERLAY_GROUP) this.fadeDelayed = false;
        if (this.heldFadeClose?.targetUid === targetUid) this.heldFadeClose = undefined;
    }

    holdServerClose(targetUid, close) {
        if (this.deps.getWidgetManager().interfaceParents?.get(targetUid)?.group !== FADE_OVERLAY_GROUP ||
            !this.isFadeWaiting()) return false;
        this.heldFadeClose = {targetUid, close};
        return true;
    }

    isFadeWaiting() {
        if (this.deps.isSceneHeld?.()) return true;
        if (!this.fadeDelayed) return false;
        return this.deps.getWidgetManager().getActiveTimerWidgets().some(widget => widget.uid === FADE_LAYER_UID);
    }

    runHeldFadeClose() {
        const held = this.heldFadeClose;
        if (!held || this.isFadeWaiting()) return;
        this.heldFadeClose = undefined;
        if (this.deps.getWidgetManager().interfaceParents.get(held.targetUid)?.group === FADE_OVERLAY_GROUP) return held.close();
    }

    async processWidgetTimers() {
        this.mouseFollowingTimers.clear();
        const manager = this.deps.getWidgetManager();
        const root = manager.root;
        const closing = this.runHeldFadeClose();
        if (closing instanceof Promise) await closing;
        if (!root?.initialized || manager.root !== root) return;
        const sceneHeld = this.deps.isSceneHeld?.();
        for (const widget of manager.getActiveTimerWidgets()) {
            if (sceneHeld && widget.uid === FADE_LAYER_UID) {
                this.fadeDelayed = true;
                continue;
            }
            const event = createTimerEvent(widget);
            if (!event) continue;
            this.deps.queueScriptEvent(event, 1);
            if (MOUSE_FOLLOWING_TIMERS.has(event.args[0])) this.mouseFollowingTimers.add(widget);
        }
    }
}
