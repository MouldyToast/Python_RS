import { GroupCache } from "../../rs/cache/CacheIndex.js";
import { parseScriptFromBytes } from "../../rs/cs2/Script.js";
import { Opcodes } from "../../rs/cs2/Opcodes.js";

const CHAT_INPUT_SCRIPT_ID = 73;

// TSPS resolves IF component lookups synchronously. With asynchronous JS5,
// resolve constant component operands (including those stored in locals)
// alongside INVOKEs, without mounting groups or running their onLoad.
function widgetDependencies({instructions, intOperands}) {
    const groups = new Set(), locals = new Map();
    for (let pc = 1; pc < instructions.length; pc++) {
        const opcode = instructions[pc], previous = instructions[pc - 1];
        const operand = intOperands[pc - 1];
        if (opcode === Opcodes.ISTORE) {
            locals.set(intOperands[pc], previous === Opcodes.ICONST ? operand : undefined);
        }
        if (opcode !== Opcodes.IF_FIND && opcode !== Opcodes.CC_DELETEALL && (opcode < 2000 || opcode >= 3000)) continue;
        const uid = previous === Opcodes.ICONST ? operand : previous === Opcodes.ILOAD ? locals.get(operand) : undefined;
        if (uid >= 65536) groups.add(uid >>> 16);
    }
    return groups;
}

export class ClientScriptLoader {
    // TSPS keeps a gameframe redraw and its timers resident together.
    static CACHE_CAPACITY = 1024;

    constructor(scriptIndex, widgetManager) {
        this.widgetManager = widgetManager;
        this.scripts = new GroupCache(async id => {
            const file = (await scriptIndex.getArchive(id))?.get(0);
            if (!file) return null;
            const script = parseScriptFromBytes(id, file);
            if (id === CHAT_INPUT_SCRIPT_ID) {
                const bankCheck = script.stringOperands.indexOf("::bank");
                // Like TSPS, keep ::bank on the DOCHEAT path instead of broadcasting the cache joke.
                if (bankCheck >= 0 && script.instructions[bankCheck + 4] === Opcodes.IF_ICMPEQ) {
                    script.intOperands[bankCheck + 4] = 0;
                }
            }
            script.widgetGroups = widgetDependencies(script);
            return script;
        }, ClientScriptLoader.CACHE_CAPACITY);
    }

    load(id) {
        return this.scripts.get(id);
    }

    // Resolve direct INVOKEs before the synchronous VM starts. Keep the closure in
    // a per-run map so LRU eviction cannot remove a callee partway through execution.
    async loadScriptTree(ids, openingGroup) {
        const request = this.widgetManager?.rootRequest;
        const groups = new Set();
        const scripts = new Map();
        let pending = new Set(ids);
        while (pending.size) {
            const batch = [...pending];
            pending = new Set();
            const loaded = await Promise.all(batch.map(id => this.load(id)));
            for (let index = 0; index < batch.length; index++) {
                const id = batch[index];
                const script = loaded[index];
                if (!script) throw new Error(`Client script ${id} is missing from cache`);
                scripts.set(id, script);
                for (const group of script.widgetGroups) groups.add(group);
                script.instructions.forEach((opcode, pc) => {
                    if (opcode === Opcodes.INVOKE && !scripts.has(script.intOperands[pc])) {
                        pending.add(script.intOperands[pc]);
                    }
                });
            }
            for (const id of batch) pending.delete(id);
        }
        const manager = this.widgetManager;
        if (manager && request === manager.rootRequest) {
            groups.delete(openingGroup);
            await Promise.all([...groups].map(id => manager.loadGroupForCs2Lookup(id)));
        }
        return scripts;
    }
}
