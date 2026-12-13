// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { ArchiveTypeLoader } from "../TypeLoader.js";
import { WorldEntityType } from "./WorldEntityType.js";

export class ArchiveWorldEntityTypeLoader extends ArchiveTypeLoader {
    constructor(archive) {
        super(WorldEntityType, archive);
    }
}
