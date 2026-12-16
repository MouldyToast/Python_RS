"""Ladder and staircase interactions, following TSPS Ladders.plugin.js at d0aa2a86."""

from api.player_output.dialogs import choice_dialog
from content.skills.agility.agility import ALL_OBSTACLES
from engine.plugin.scripts.plugin_script import PluginScript
from api.player.player_extensions import clear_route
from engine.game.entity.util.pathing_entity_common import telejump
from engine.game.entity.pathing_entity import delay
from engine.game.player_queue import queue_action

from api.locs.climb_links import (
    CLIMB_MESSAGES, CLIMB_NAMES, DOWN, DOWN_OPTIONS, UP, UP_OPTIONS, ClimbLinks,
)
from api.locs.transport_connections import destination_for, load_transitions

_AGILITY_LOCS = frozenset(loc for obstacle in ALL_OBSTACLES for loc in obstacle.locs)
_STANDARD_OPTIONS = UP_OPTIONS | DOWN_OPTIONS | {"climb"}
_LEGACY_UP = frozenset(("go-up", "crawl-up"))
_LEGACY_DOWN = frozenset(("go-down", "crawl-down", "jump-down"))
CLIMB_OPTIONS = _STANDARD_OPTIONS | _LEGACY_UP | _LEGACY_DOWN
_CLIMB_UP_ANIM = 828
_CLIMB_DOWN_ANIM = 827


def _position(session):
    return session.cur_x, session.cur_z, session.cur_level


def _can_climb(session):
    combat = getattr(session, "combat", None)
    return (getattr(session, "logged_in", True) and not session.is_delayed
            and (combat is None or getattr(combat, "dying_ticks", -1) < 0))


class LadderScript(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        self.links = ClimbLinks(server.loc_world, server.map_loader)
        self.transitions = load_transitions()

        for loc_id, definition in server.loc_world.loc_types.items():
            if loc_id in _AGILITY_LOCS:
                continue
            name = definition.name
            for slot, action in definition.actions.items():
                action = action.lower()
                if action not in CLIMB_OPTIONS:
                    continue
                if ((name in CLIMB_NAMES and action in _STANDARD_OPTIONS)
                        or (slot, action) in self.transitions.placed_options.get(loc_id, ())
                        or (loc_id, action) in self.transitions.recorded):
                    bus.subscribe_if_absent(f"loc_op{slot}", loc_id, self._operation(name, slot, action))

    def _operation(self, name, slot, action):
        def operate(session, dispatcher, info, **_):
            if action == "climb":
                self._prompt(session, dispatcher, info, name, slot)
                return
            direction = UP if action in UP_OPTIONS or action in _LEGACY_UP else DOWN
            self._climb(session, dispatcher, info, name, direction, action, slot)
        return operate

    def _prompt(self, session, dispatcher, info, name, slot):
        if not _can_climb(session):
            return
        start = _position(session)

        entry = self.transitions.entry_for(info, slot, start[2])
        prompt = entry.get("ask") if entry else None

        def choose(index):
            if _position(session) != start:
                return
            direction = UP if index == 1 else DOWN
            action = "climb-up" if direction == UP else "climb-down"
            captured = entry if prompt and prompt["options"][index - 1].get("go") else None
            self._climb(session, dispatcher, info, name, direction, action, slot, captured)

        choice_dialog(session, "Which way would you like to climb?",
                      ("Climb up", "Climb down"), choose)

    def _climb(self, session, dispatcher, info, name, direction, action, slot, captured=None):
        if not _can_climb(session):
            return
        start = _position(session)
        visible_id = info["id"]
        physical_id = info.get("base_id", visible_id)
        loc = self.links.placed(physical_id, info["x"], info["z"], start[2])
        if loc is None or (physical_id != visible_id
                           and dispatcher._resolve_multiloc(session, physical_id) != visible_id):
            return

        entry = self.transitions.entry_for(info, slot, start[2])
        if entry is not None and entry["option"].lower() != action:
            entry = None
        entry = captured or entry
        dest = destination_for(entry, start) if entry else None
        if dest is None:
            dest = self.links.destination(loc, direction, start, to_end=action in ("top-floor", "bottom-floor"))
        if dest is None:
            dest = self.links.adjacent_floor(loc, direction, name, start)
        if dest is None:
            dest = self.transitions.recorded_destination(info, action, start, climb=True)
        if dest is None or dest == start:
            return

        def arrive(player):
            if _position(player) != start or not _can_climb(player):
                return
            message = CLIMB_MESSAGES.get(loc.id)
            if message:
                dispatcher.send_message(player, message)
            telejump(player, *dest)

        if "stair" in (name or "").lower():
            arrive(session)
        else:
            clear_route(session)
            session.player_info_state.set_sequence(_CLIMB_UP_ANIM if direction == UP else _CLIMB_DOWN_ANIM, 0)
            delay(session, 1)
            queue_action(session, 1, arrive)
