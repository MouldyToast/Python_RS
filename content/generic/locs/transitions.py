"""Cross-area loc travel from the revision 243 transition catalog."""

import logging

from api.player_output.dialogs import choice_dialog

from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.entity.util.pathing_entity_common import telejump
from api.locs import transport_connections as tc
from content.generic.locs.ladders import CLIMB_OPTIONS
from api.locs.loc_pairs import (
    get_pairs, find_partner_pos, TRANSITION_ONLY_OPS,
)
from content.skills.agility.agility import ALL_OBSTACLES

logger = logging.getLogger("rsprox.content.transitions")
_AGILITY_LOCS = frozenset(loc for obstacle in ALL_OBSTACLES for loc in obstacle.locs)


class TransitionScript(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        catalog = tc.load_transitions()
        loc_defs = server.entity_defs.locs
        map_loader = server.map_loader
        pairs = get_pairs(server).transition_pairs

        candidates = set(catalog.placed_options) | set(pairs)
        candidates.update(loc_id for loc_id, _ in catalog.recorded)
        registered = set()
        for loc_id in sorted(candidates - _AGILITY_LOCS):
            definition = loc_defs.get(loc_id)
            if definition is None:
                continue
            placed_slots = {slot for slot, _ in catalog.placed_options.get(loc_id, ())}
            for slot in sorted(placed_slots | definition.ops.keys()):
                option = definition.ops.get(slot) or f"op{slot}"
                action = option.lower()
                placed = slot in placed_slots
                recorded = (loc_id, action) in catalog.recorded and action not in CLIMB_OPTIONS
                partner = pairs.get(loc_id) if slot <= 3 and option in TRANSITION_ONLY_OPS else None
                if not (placed or recorded or partner is not None):
                    continue
                if bus.subscribe_if_absent(f"loc_transition_op{slot}", loc_id, self._handler(
                    bus, catalog, slot, action, partner, map_loader, server,
                )):
                    registered.add((loc_id, slot))

        def route(session, target, route):
            slot = target["op"]
            if ((target["id"], slot) not in registered
                    or bus.keyed.contains(f"loc_op{slot}", target["id"])):
                return
            entry = catalog.entry_for(target, slot, session.cur_level)
            if entry is not None and "approach" in entry:
                x, z, plane = entry["approach"]
                if plane == session.cur_level and route.destination is None:
                    route.destination = x, z

        bus.subscribe_unbound("loc_route", route)
        logger.info("TransitionScript: %d loc options registered", len(registered))

    @staticmethod
    def _handler(bus, catalog, slot, action, partner, map_loader, server):
        def operate(session, dispatcher, info, **kwargs):
            position = session.cur_x, session.cur_z, session.cur_level
            entry = catalog.entry_for(info, slot, position[2])
            if entry is not None and "toggle" in entry:
                _toggle_warning(session, entry["toggle"], server)
                return
            destination = tc.destination_for(entry, position) if entry else None
            if destination is not None and "ask" in entry:
                _ask(session, entry["ask"], position, destination)
                return
            if destination is None:
                destination = catalog.recorded_destination(info, action, position)
            if destination is None and partner is not None:
                destination = find_partner_pos(
                    map_loader.loc_angles, partner, info["x"], info["z"], map_loader,
                )
            if destination is not None:
                telejump(session, *destination)
            else:
                bus.publish(f"loc_op{slot}_text", hash(action), session=session,
                            dispatcher=dispatcher, info=info, **kwargs)

        return operate


def _ask(session, prompt, start, destination):
    def choose(index):
        if (session.cur_x, session.cur_z, session.cur_level) == start:
            if prompt["options"][index - 1].get("go"):
                telejump(session, *destination)

    choice_dialog(session, prompt["prompt"], [row["text"] for row in prompt["options"]], choose)


def _toggle_warning(session, toggle, server):
    varbit = server.dumps_loader.varbit_names.get(toggle["varbit"])
    if varbit is None:
        return
    disabled = session.varps.get_varbit(varbit)

    def choose(index):
        if index == 1:
            session.varps.set_varbit(varbit, int(not disabled))

    choice_dialog(session, toggle["enable"] if disabled else toggle["disable"],
                  ("Yes.", "No."), choose)
