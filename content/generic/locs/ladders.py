"""Ladder and staircase interactions, following TSPS Ladders.plugin.js."""

from api.player_output.dialogs import choice_dialog
from content.skills.agility.agility import ALL_OBSTACLES
from engine.events.event_bus import PluginScript
from engine.game.movement import action_position, clear_route, run_movement, telejump
from engine.game.player_queue import is_delayed

from api.locs.climb_links import (
    CLIMB_MESSAGES, CLIMB_NAMES, CLIMB_OPTIONS, STANDARD_OPTIONS, LEGACY_UP, DOWN, UP, UP_OPTIONS, ClimbLinks,
)
from api.locs.transport_connections import destination_for, load_transitions
from content.generic.locs.loc_teleports import claim_ladder
from engine.world import current_world

_AGILITY_LOCS = frozenset(loc for obstacle in ALL_OBSTACLES for loc in obstacle.locs)
_CLIMB_UP_ANIM = 828
_CLIMB_DOWN_ANIM = 827


def _private_area(session):
    manager = current_world().instance_manager
    return manager.session_for_player(session) if manager else None


def _can_climb(session):
    combat = getattr(session, "combat", None)
    return (getattr(session, "logged_in", True) and not is_delayed(session)
            and getattr(session, "hp", 1) > 0
            and (combat is None or getattr(combat, "dying_ticks", -1) < 0))


class LadderScript(PluginScript):
    def startup(self, bus, server):
        self.links = ClimbLinks(server.loc_world, server.map_loader)
        self.transitions = load_transitions()

        for loc_id, definition in server.loc_world.loc_types.items():
            if loc_id in _AGILITY_LOCS:
                continue
            name = definition.get("name")
            for slot, action in definition.get("ops", {}).items():
                action = action.lower()
                if action not in CLIMB_OPTIONS:
                    continue
                if ((name in CLIMB_NAMES and action in STANDARD_OPTIONS)
                        or (slot, action) in self.transitions.placed_options.get(loc_id, ())
                        or (loc_id, action) in self.transitions.recorded):
                    bus.subscribe_if_absent(f"loc_op{slot}", loc_id, self._operation(name, slot, action))

    def _operation(self, name, slot, action):
        def operate(session, dispatcher, info, tick=0, interaction=None, **_):
            if not _can_climb(session):
                return
            present = interaction.target_is_present if interaction else None
            start = action_position(session)
            area = _private_area(session)
            entry = self.transitions.entry_for(info, slot, session.cur_level)

            def choose(direction=None, *, reply=False, captured=None):
                if (not _can_climb(session) or action_position(session) != start
                        or _private_area(session) is not area or (present and not present())):
                    return
                cycle = getattr(current_world(), "tick", tick) if reply else tick
                self._climb(session, dispatcher, info, name, direction, action, entry,
                            cycle=cycle, reply=reply, captured=captured, present=present)

            if claim_ladder(session, entry, choose):
                return
            if action == "climb":
                choice_dialog(session, "Which way would you like to climb?", ("Climb up", "Climb down"),
                              lambda index: choose(UP if index == 1 else DOWN, reply=True))
                return
            choose(UP if action in UP_OPTIONS or action in LEGACY_UP else DOWN)
        return operate

    def _climb(self, session, dispatcher, info, name, direction, action, entry, *, cycle, reply, captured, present):
        start = session.cur_x, session.cur_z, session.cur_level
        visible_id = info["id"]
        physical_id = info.get("base_id", visible_id)
        loc = self.links.placed(physical_id, info["x"], info["z"], start[2])
        if loc is None or (physical_id != visible_id
                           and dispatcher._resolve_multiloc(session, physical_id) != visible_id):
            return

        if captured:
            dest, animation, anim_tick, move_tick = captured
        else:
            option = action
            if reply:
                option = "climb-up" if direction == UP else "climb-down"
            dest = self.links.destination(loc, direction, start, to_end=option in ("top-floor", "bottom-floor"))
            if dest is None:
                dest = self.links.adjacent_floor(loc, direction, name, start)
            # Python-only recordings are fallbacks. They cannot claim a mapped climb.
            if dest is None and entry and entry["option"].lower() == option:
                dest = destination_for(entry, start)
            if dest is None:
                dest = self.transitions.recorded_destination(info, option, start, climb=True)
            animation = None if "stair" in (name or "").lower() else (
                _CLIMB_UP_ANIM if direction == UP else _CLIMB_DOWN_ANIM)
            anim_tick = int(getattr(session, "last_move_cycle", None) == cycle - 1)
            move_tick = anim_tick + int(animation is not None)
        if dest is None or dest == start:
            return

        def arrive(player, completed):
            if not completed or not _can_climb(player) or (present and not present()):
                return
            message = entry.get("message") if captured else CLIMB_MESSAGES.get(loc.id)
            if message:
                dispatcher.send_message(player, message)
            telejump(player, *dest)

        area = _private_area(session)

        def position(player):
            return action_position(player), _private_area(player) is area, getattr(player, "hp", 1) > 0

        # Input replies precede this cycle's queue pass. Count that pass once
        # in the deadline. Direct operations already run after it.
        queue_offset = int(reply and move_tick > 0)

        def climb(player):
            if anim_tick:
                yield anim_tick + queue_offset
            if animation is not None:
                player.player_info_state.set_sequence(animation, 0)

        clear_route(session)
        run_movement(session, move_tick + queue_offset, climb, arrive, position_of=position)
