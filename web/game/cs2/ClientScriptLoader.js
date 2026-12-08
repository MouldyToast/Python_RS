import { GroupCache } from "../../rs/cache/CacheIndex.js";
import { parseScriptFromBytes } from "../../rs/cs2/Script.js";
import { Opcodes } from "../../rs/cs2/Opcodes.js";

export class ClientScriptLoader {
    constructor(scriptIndex) {
        this.scripts = new GroupCache(async id => {
            const file = (await scriptIndex.getArchive(id))?.get(0);
            return file ? parseScriptFromBytes(id, file) : null;
        }, 128);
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
