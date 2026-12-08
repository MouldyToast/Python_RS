// Forward a submenu row with its original one-based index, as in TSPS MenuBridge.
export function widgetEntriesToSimple(entries) {
    return entries.map(entry => {
        if (!entry.subOptions) return entry;
        const subEntries = entry.subOptions.flatMap((option, index) =>
            option ? [{option, target: "", op: entry.op, opSubIndex: index + 1}] : []);
        return {...entry, subEntries};
    });
}
