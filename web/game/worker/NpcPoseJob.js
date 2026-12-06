export class NpcPoseJob {
    constructor(state) {
        this.state = state;
    }

    poseModels = new Map();
    disposed = false;

    async load(payload) {
        await new Promise(resolve => setTimeout(resolve, 0));
        if (this.disposed) return;
        if (this.state.scenePasses) return {busy: true};
        const { actor, type, layers, indices, frameIds, skeletalId } = payload;
        const loader = this.state.npcAnimLoader;
        const frames = await Promise.all(frameIds.map(id => loader.loadSequenceFrame(id, skeletalId)));
        if (this.disposed) return;
        let model = this.state.actors.get(actor) ?? this.poseModels.get(type);
        if (!model) {
            model = await this.state.readNpcModel(type, false);
            if (this.disposed) return;
            if (!model) throw new Error("NPC bind model is unavailable.");
            delete model.textures;
        }
        if (type !== undefined) {
            this.poseModels.delete(type);
            this.poseModels.set(type, model);
            if (this.poseModels.size > 32) this.poseModels.delete(this.poseModels.keys().next().value);
        }
        if (payload.requireUntextured && model.meshes.some(mesh => Object.keys(mesh.materials ?? {}).length)) {
            return {needsMaterials: true};
        }
        if (layers) model.layers = layers;
        const result = await Promise.all(indices.map(async (index, i) => {
            const {geometry, opaqueEnd} = await loader.getFrameGeometry(model, frameIds[i], skeletalId, frames[i]);
            return [index, geometry, opaqueEnd];
        }));
        return this.disposed ? undefined : result;
    }

    dispose() {
        this.disposed = true;
        this.poseModels.clear();
    }
}
