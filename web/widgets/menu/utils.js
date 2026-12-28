import { shouldTransmitAction } from "../WidgetFlags.js";

export function isPauseButtonWidget(manager, widget) {
    return !!widget && (manager.getWidgetFlags(widget) & 1) !== 0;
}

export function getWidgetTargetLabel(widget) {
    return (widget.opBase || widget.dataText || "").replace(/<[^>]*>/g, "").trim();
}

const INVENTORY_OBJ_OP_WIDGET_OPS = [2, 3, 4, 6, 7];

function applyShiftClickDrop(entries, objType) {
    const op = INVENTORY_OBJ_OP_WIDGET_OPS[objType?.getShiftClickIndex()];
    const at = entries.findIndex(entry => entry.op === op);
    if (at < 0) return entries;
    return [{...entries[at], lowPriority: false}, ...entries.slice(0, at), ...entries.slice(at + 1)];
}

function getWidgetSubOptions(widget, index) {
    const options = widget.submenuActions?.[index]?.map(option => option?.trim() ?? "");
    return options?.some(Boolean) ? options : undefined;
}

export function deriveMenuEntriesForWidget(manager, widget, selection, shiftClickObjType) {
    if (isPauseButtonWidget(manager, widget)) return [{option: "Continue", target: "", op: 0}];
    if (selection) {
        const target = getWidgetTargetLabel(widget);
        return target ? [{option: "Use", op: 0, target: `${selection.name} -> ${target}`}] : [];
    }
    const flags = manager.getWidgetFlags(widget);
    const mask = manager.getWidgetOpMask(widget);
    const priority = widget.targetPriority ?? 4;
    const entries = (widget.actions ?? []).flatMap((option, index) => option && (widget.onOp || shouldTransmitAction(flags, index, mask))
        ? [{option, op: index + 1, lowPriority: index > priority, subOptions: getWidgetSubOptions(widget, index)}]
        : []);
    const verb = widget.targetVerb?.trim();
    if (verb && ((flags >>> 11) & 0x3f) &&
        !entries.some(({option}) => option.toLowerCase() === verb.toLowerCase())) {
        const after = entries.findIndex(entry => entry.lowPriority);
        entries.splice(after < 0 ? entries.length : after, 0, {option: verb, op: 0});
    }
    return shiftClickObjType ? applyShiftClickDrop(entries, shiftClickObjType) : entries;
}
