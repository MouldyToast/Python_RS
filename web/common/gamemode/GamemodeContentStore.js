// Enum overrides follow TSPS GamemodeContentStore. The cache remains the fallback.
export class GamemodeContentStore {
    enumOverridesBySender = new Map();

    loadFromPayload(payload) {
        for (const {key, rows} of payload.datasets) {
            if (key !== "enumOverrides") continue;
            const overrides = new Map();
            for (const {enumId, valueType, defaultValue, entries} of rows) {
                const strings = valueType === "s";
                const keys = entries.map(([id]) => id);
                const values = entries.map(([, value]) => value);
                overrides.set(enumId, {
                    keys, outputCount: keys.length,
                    intValues: strings ? undefined : values,
                    stringValues: strings ? values : undefined,
                    defaultInt: typeof defaultValue === "number" ? defaultValue : -1,
                    defaultString: typeof defaultValue === "string" ? defaultValue : "null",
                });
            }
            this.enumOverridesBySender.delete(payload.gamemodeId);
            this.enumOverridesBySender.set(payload.gamemodeId, overrides);
        }
    }

    getEnumOverride(enumId) {
        for (const overrides of [...this.enumOverridesBySender.values()].reverse()) {
            const override = overrides.get(enumId);
            if (override) return override;
        }
    }
}
