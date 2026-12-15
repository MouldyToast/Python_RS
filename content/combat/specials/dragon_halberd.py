"""Resolve the existing Sweep arc for the tile being attacked."""

from api.combat.combat_weapon.special_attack_registry import CombatPlugin, WeaponHooks
from api.parsers.special_attack_definitions import load_special_attack_definitions


def sweep_spotanim(session, npc, weapon_id):
    """Use the nearest occupied tile rather than a large NPC's origin."""
    definitions = load_special_attack_definitions()
    colour = definitions.sweep_colours.get(weapon_id, "red")
    size = getattr(npc, "size", 1)
    nx = min(max(session.cur_x, npc.cur_x), npc.cur_x + size - 1)
    nz = min(max(session.cur_z, npc.cur_z), npc.cur_z + size - 1)
    dx = nx - session.cur_x
    dz = nz - session.cur_z
    if abs(dx) >= abs(dz):
        direction = "east" if dx >= 0 else "west"
    else:
        direction = "north" if dz >= 0 else "south"
    return definitions.sweep_arcs[colour][direction]


class SweepPlugin(CombatPlugin):
    def startup(self, bus, server):
        registry = server.special_attack_registry
        registry.register_hooks(registry.item_ids("Sweep"), WeaponHooks(target_graphic=sweep_spotanim))
