export const TileInteractionMode = {Disabled: 0, Walk: 1, Heading: 2};
export const INTERACTION_WORLD_ROOT = -1;
const WALK_ALL = {tile: TileInteractionMode.Walk, entity: 1};
const DEFAULT_WORLD = -2;

export class InteractionModes {
    defaultMode = WALK_ALL;
    worlds = new Map();

    set(worldId, tile, entity) {
        if (worldId === DEFAULT_WORLD) this.defaultMode = {tile, entity};
        else this.worlds.set(worldId, {tile, entity});
    }

    reset(worldId) {
        if (worldId === DEFAULT_WORLD) this.defaultMode = WALK_ALL;
        else this.worlds.delete(worldId);
    }

    tileMode(worldId) {
        // Revision 243 native sailing sends its explicit root override as world 0.
        const rootOverride = worldId === INTERACTION_WORLD_ROOT ? this.worlds.get(0) : undefined;
        return (this.worlds.get(worldId) ?? rootOverride ?? this.defaultMode).tile;
    }
}
