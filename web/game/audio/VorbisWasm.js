// The OSRS cache path from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { BuildSteps } from "../../common/utils/BuildSteps.js";
import { VorbisSample, initVorbisSetup, isSetupInitialized } from "../../rs/audio/vorbis/VorbisSample.js";

export async function loadVorbisSample(index, groupId, fileId) {
    if (groupId === 0 && fileId === 0) return null;
    if (!isSetupInitialized()) {
        const setup = await index.getFile(0, 0);
        if (!setup) return null;
        if (!isSetupInitialized()) initVorbisSetup(setup);
    }
    const bytes = await index.getFile(groupId, fileId);
    if (!bytes) return null;
    return new BuildSteps().run(new VorbisSample(bytes).toRawSoundSteps());
}
