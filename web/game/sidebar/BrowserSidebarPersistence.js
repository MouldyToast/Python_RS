// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export function createBrowserSidebarPersistence(storageKey) {
    try {
        if (typeof window === "undefined") return undefined;
        if (typeof window.localStorage === "undefined") return undefined;
    } catch  {
        return undefined;
    }
    return {
        load: () => {
            try {
                const raw = window.localStorage.getItem(storageKey);
                if (!raw) return undefined;
                const parsed = JSON.parse(raw);
                return {
                    open: parsed.open === true,
                    selectedId: typeof parsed.selectedId === "string" ? parsed.selectedId : null,
                    collapsed: parsed.collapsed === true
                };
            } catch  {
                return undefined;
            }
        },
        save: (state) => {
            try {
                window.localStorage.setItem(storageKey, JSON.stringify(state));
            } catch  {}
        }
    };
}
