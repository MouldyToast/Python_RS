import { parseScriptFromBytes } from "../../rs/cs2/Script.js";
import { Opcodes } from "../../rs/cs2/Opcodes.js";

const CHAT_INPUT_SCRIPT_ID = 73;

// TSPS resolves IF component lookups synchronously. With asynchronous JS5,
// resolve constant component operands (including those stored in locals)
// alongside INVOKEs, without mounting groups or running their onLoad.
function scriptDependencies({instructions, intOperands}) {
    const invokes = new Set(), groups = new Set(), locals = new Map();
    for (let pc = 0; pc < instructions.length; pc++) {
        const opcode = instructions[pc], previous = instructions[pc - 1];
        const operand = intOperands[pc - 1];
        if (opcode === Opcodes.INVOKE) invokes.add(intOperands[pc]);
        if (opcode === Opcodes.ISTORE) {
            locals.set(intOperands[pc], previous === Opcodes.ICONST ? operand : undefined);
        }
        if (opcode !== Opcodes.IF_FIND && opcode !== Opcodes.CC_DELETEALL && (opcode < 2000 || opcode >= 3000)) continue;
        const uid = previous === Opcodes.ICONST ? operand : previous === Opcodes.ILOAD ? locals.get(operand) : undefined;
        if (uid >= 65536) groups.add(uid >>> 16);
    }
    return {invokes, widgetGroups: groups};
}

export class ClientScriptLoader {
    // TSPS keeps a gameframe redraw and its timers resident together.
    static CACHE_CAPACITY = 1024;

    constructor(scriptIndex, widgetManager) {
        this.scriptIndex = scriptIndex;
        this.widgetManager = widgetManager;
        this.cache = new Map();
        this.pendingLoads = new Map();
        this.prepared = new WeakMap();
    }

    load(id) {
        const script = this.cache.get(id);
        if (script) {
            this.cache.delete(id);
            this.cache.set(id, script);
        }
        return script;
    }

    loadWithRetry(id) {
        const cached = this.load(id);
        if (cached) return Promise.resolve(cached);
        const pending = this.pendingLoads.get(id);
        if (pending) return pending;
        // CacheIndex owns JS5 retries. Share the read and allow a new attempt after failure.
        const loading = this.scriptIndex.getArchive(id).then(archive => {
            const file = archive?.get(0);
            if (!file) throw new Error(`Client script ${id} is missing from cache`);
            const script = this.parse(id, file);
            this.cacheClientScript(id, script);
            return script;
        }).finally(() => this.pendingLoads.delete(id));
        this.pendingLoads.set(id, loading);
        return loading;
    }

    parse(id, file) {
        const script = parseScriptFromBytes(id, file);
        if (id === CHAT_INPUT_SCRIPT_ID) {
            const bankCheck = script.stringOperands.indexOf("::bank");
            // Keep ::bank on the DOCHEAT path instead of broadcasting the cache joke.
            if (bankCheck >= 0 && script.instructions[bankCheck + 4] === Opcodes.IF_ICMPEQ) {
                script.intOperands[bankCheck + 4] = 0;
            }
        }
        return script;
    }

    cacheClientScript(id, script) {
        Object.assign(script, scriptDependencies(script));
        this.cache.set(id, script);
        if (this.cache.size > ClientScriptLoader.CACHE_CAPACITY) {
            this.cache.delete(this.cache.keys().next().value);
        }
    }

    isPrepared(id) {
        const ready = this.prepared.get(this.cache.get(id));
        if (!ready) return false;
        for (const dependency of ready.ids) if (!this.cache.has(dependency)) return false;
        const manager = this.widgetManager;
        for (const group of ready.groups) {
            if (!manager.loadedGroups.has(group) && !manager.lookupGroups.has(group)) return false;
        }
        return true;
    }

    // A cold JS5 INVOKE cannot suspend and replay a partially executed script.
    // Pin this run's callees even if loading the graph evicts its first script.
    async prepareScripts(ids, openingGroup) {
        const manager = this.widgetManager;
        const request = manager?.rootRequest;
        const mounted = manager?.groups;
        const groups = new Set();
        const scripts = new Map();
        let pending = new Set(ids);
        while (pending.size) {
            const batch = [...pending];
            pending = new Set();
            const loaded = await Promise.all(batch.map(id => this.loadWithRetry(id)));
            for (const script of loaded) scripts.set(script.id, script);
            for (const script of loaded) {
                for (const id of script.invokes) if (!scripts.has(id)) pending.add(id);
                for (const group of script.widgetGroups) groups.add(group);
            }
        }
        if (manager && request === manager.rootRequest && mounted === manager.groups) {
            groups.delete(openingGroup);
            await Promise.all([...groups].map(id => manager.loadGroupForCs2Lookup(id)));
        }
        if (ids.length === 1 && openingGroup === undefined) {
            this.prepared.set(scripts.get(ids[0]), {ids: [...scripts.keys()], groups: manager ? groups : []});
        }
        return scripts;
    }
}
