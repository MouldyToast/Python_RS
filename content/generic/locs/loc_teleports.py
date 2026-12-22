from functools import partial
import logging

from api.locs import transport_connections as tc
from api.locs.loc_pairs import TRANSITION_ONLY_OPS, find_partner_pos
from api.player_output.dialogs import choice_dialog
from api.locs.climb_links import CLIMB_OPTIONS, DOWN, UP
from content.skills.agility.agility import ALL_OBSTACLES
from engine.events.event_bus import PluginScript
from engine.game.movement import telejump

logger = logging.getLogger("rsprox.content.transitions")
_AGILITY_LOCS = frozenset(loc for obstacle in ALL_OBSTACLES for loc in obstacle.locs)


def claim_ladder(session, entry, climb):
    """TSPS LocTeleports.claimLadder checks the authored placement before ClimbLinks."""
    if not entry or not entry.get("tsps"):
        return False
    start = session.cur_x, session.cur_z, session.cur_level
    destination = tc.destination_for(entry, start)
    if destination is None:
        return False

    def travel(answer=None):
        # Captured click ticks include the handler tick. Answers are zero based.
        if answer is not None:
            anim_tick = answer["animTick"]
            move_tick = max(anim_tick, answer["tick"])
        else:
            anim_tick = max(0, entry.get("animTick", entry["tick"]) - 1)
            plays_first = any(key in entry for key in ("anim", "sound", "fade", "mesbox"))
            move_tick = max(anim_tick + int(plays_first), entry["tick"] - 1)
        climb(reply=answer is not None,
              captured=(destination, entry.get("anim"), anim_tick, move_tick))

    if "ask" in entry:
        _ask(session, entry["ask"], start, travel, climb)
    else:
        travel()
    return True


class LocTeleports(PluginScript):
    def startup(self, bus, server):
        self.bus = bus
        self.map_loader = server.map_loader
        self.catalog = tc.load_transitions()
        self.warning_varbits = {
            toggle["varbit"]: server.dumps_loader.varbit_names.get(toggle["varbit"])
            for entry in self.catalog.placed.values()
            if (toggle := entry.get("toggle"))
        }
        loc_defs = server.entity_defs.locs
        pairs = server.entity_defs.loc_pairs.transition_pairs

        candidates = set(self.catalog.placed_options) | set(pairs)
        candidates.update(loc_id for loc_id, _ in self.catalog.recorded)
        registered = set()
        for loc_id in sorted(candidates - _AGILITY_LOCS):
            definition = loc_defs.get(loc_id)
            if definition is None:
                continue
            placed_slots = {slot for slot, _ in self.catalog.placed_options.get(loc_id, ())}
            for slot in sorted(placed_slots | definition.ops.keys()):
                option = definition.ops.get(slot) or f"op{slot}"
                action = option.lower()
                placed = slot in placed_slots
                recorded = (loc_id, action) in self.catalog.recorded and action not in CLIMB_OPTIONS
                partner = pairs.get(loc_id) if slot <= 3 and option in TRANSITION_ONLY_OPS else None
                if not (placed or recorded or partner is not None):
                    continue
                handler = partial(self._operate, slot, action, partner)
                if bus.subscribe_if_absent(f"loc_transition_op{slot}", loc_id, handler):
                    registered.add((loc_id, slot))

        def route(session, target, route):
            slot = target["op"]
            if ((target["id"], slot) not in registered
                    or bus.contains(f"loc_op{slot}", target["id"])):
                return
            entry = self.catalog.entry_for(target, slot, session.cur_level)
            if entry is not None and "approach" in entry:
                x, z, plane = entry["approach"]
                if plane == session.cur_level and route.destination is None:
                    route.destination = x, z

        bus.subscribe_unbound("loc_route", route)
        logger.info("LocTeleports: %d loc options registered", len(registered))

    def _operate(self, slot, action, partner, session, info, interaction, **kwargs):
        position = session.cur_x, session.cur_z, session.cur_level
        entry = self.catalog.entry_for(info, slot, session.cur_level)
        if entry and "toggle" in entry:
            toggle = entry["toggle"]
            varbit = self.warning_varbits[toggle["varbit"]]
            if varbit is not None:
                _toggle_warning(session, toggle, varbit, position, interaction.target_is_present)
            return
        destination = tc.destination_for(entry, position) if entry else None
        if destination is not None and "ask" in entry:
            _ask(session, entry["ask"], position, lambda _: telejump(session, *destination))
            return
        if destination is None:
            destination = self.catalog.recorded_destination(info, action, position)
        if destination is None and partner is not None:
            destination = find_partner_pos(
                self.map_loader.loc_angles, partner, info["x"], info["z"], self.map_loader,
            )
        if destination is not None:
            telejump(session, *destination)
        else:
            self.bus.publish(f"loc_op{slot}_text", hash(action), session=session, info=info,
                             interaction=interaction, **kwargs)


def _ask(session, prompt, start, travel, climb=None):
    def choose(index):
        if (session.cur_x, session.cur_z, session.cur_level) != start:
            return
        option = prompt["options"][index - 1]
        if option.get("go"):
            travel(prompt.get("answer", {"animTick": 0, "tick": 1}))
        elif climb and option.get("ladder"):
            climb(UP if option["ladder"] == "up" else DOWN, reply=True)

    choice_dialog(session, prompt["prompt"], [row["text"] for row in prompt["options"]], choose)


def _toggle_warning(session, toggle, varbit, start, target_is_present):
    disabled = session.varps.get_varbit(varbit)

    def choose(index):
        if index != 1 or (session.cur_x, session.cur_z, session.cur_level) != start:
            return
        if target_is_present is None or target_is_present():
            session.varps.set_varbit(varbit, int(not disabled))

    prompt = toggle["enable"] if disabled else toggle["disable"]
    choice_dialog(session, prompt, ("Yes.", "No."), choose)
