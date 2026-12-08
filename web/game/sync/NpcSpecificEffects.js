// TSPS applies one-shot viewer graphics only to an NPC currently known to the client.
export function applyNpcSpecificEffect(ecs, gfx, effect, clientCycle) {
    const actor = ecs.actors.get(effect.index);
    if (actor) gfx.spawnAttachedToNpc(actor, effect, clientCycle);
}
