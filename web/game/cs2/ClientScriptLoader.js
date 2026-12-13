import { GroupCache } from "../../rs/cache/CacheIndex.js";
import { parseScriptFromBytes } from "../../rs/cs2/Script.js";
import { Opcodes } from "../../rs/cs2/Opcodes.js";

const CHAT_INPUT_SCRIPT_ID = 73;

export class ClientScriptLoader {
    // TSPS keeps a gameframe redraw and its timers resident together.
    static CACHE_CAPACITY = 1024;

    constructor(scriptIndex) {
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
            return script;
        }, ClientScriptLoader.CACHE_CAPACITY);
    }

    load(id) {
        return this.scripts.get(id);
    }

    // Resolve direct INVOKEs before the synchronous VM starts. Keep the closure in
    // a per-run map so LRU eviction cannot remove a callee partway through execution.
    async loadScriptTree(ids) {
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
                script.instructions.forEach((opcode, pc) => {
                    if (opcode === Opcodes.INVOKE && !scripts.has(script.intOperands[pc])) {
                        pending.add(script.intOperands[pc]);
                    }
                });
            }
            for (const id of batch) pending.delete(id);
        }
        return scripts;
    }
}
