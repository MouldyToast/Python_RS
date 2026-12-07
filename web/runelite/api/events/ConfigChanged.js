// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export class ConfigChanged {
    group;
    key;
    oldValue;
    newValue;
    constructor(group, key, oldValue, newValue) {
        this.group = group;
        this.key = key;
        this.oldValue = oldValue;
        this.newValue = newValue;
    }
    getGroup() {
        return this.group;
    }
    getKey() {
        return this.key;
    }
    getOldValue() {
        return this.oldValue;
    }
    getNewValue() {
        return this.newValue;
    }
}
