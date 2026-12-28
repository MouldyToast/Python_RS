import { ModelData } from "./ModelData.js";

export class IndexModelLoader {
    constructor(modelIndex) {
        this.modelIndex = modelIndex;
    }

    async getModel(id) {
        const file = (await this.modelIndex.getArchive(id))?.get(0);
        if (file) {
            const end = globalThis.sceneProbe?.span("modelDecode");
            const model = ModelData.decode(new Int8Array(file.buffer, file.byteOffset, file.byteLength));
            end?.();
            return model;
        }
        globalThis.sceneProbe?.count("model.missing");
    }
}
