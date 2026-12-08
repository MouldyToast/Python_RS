import { GroupCache } from "../../rs/cache/CacheIndex.js";
import { parseScriptFromBytes } from "../../rs/cs2/Script.js";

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
}
