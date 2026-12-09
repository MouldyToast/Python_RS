const usernameStorageKey = "python-rs:login-username";

export function loadRememberedUsername() {
    try {
        return localStorage.getItem(usernameStorageKey) ?? "";
    } catch {
        return "";
    }
}

export function saveRememberedUsername(username, remember) {
    try {
        if (remember) localStorage.setItem(usernameStorageKey, username);
        else localStorage.removeItem(usernameStorageKey);
    } catch {
        // Sign-in still works when browser storage is unavailable.
    }
}


const titleMusicStorageKey = "osrs.titleMusicDisabled";

export function loadTitleMusicSetting() {
    try {
        return localStorage.getItem(titleMusicStorageKey) === "true";
    } catch {
        return false;
    }
}

export function saveTitleMusicSetting(disabled) {
    try {
        localStorage.setItem(titleMusicStorageKey, String(disabled));
    } catch {}
}
