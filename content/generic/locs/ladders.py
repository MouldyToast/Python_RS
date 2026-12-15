"""Ladder and staircase interactions, following TSPS Ladders.plugin.js at d0aa2a86."""

from api.player_output.dialogs import choice_dialog
from content.skills.agility.agility import ALL_OBSTACLES
from engine.events.event_bus import PluginScript
from engine.game.movement import clear_route, telejump
from engine.game.player_queue import delay, is_delayed, queue_action

from .climb_links import (
    CLIMB_MESSAGES, CLIMB_NAMES, DOWN, DOWN_OPTIONS, UP, UP_OPTIONS, ClimbLinks,
)
from .transport_connections import climb_dest, load

_AGILITY_LOCS = frozenset(loc for obstacle in ALL_OBSTACLES for loc in obstacle.locs)
_CLIMB_OPTIONS = UP_OPTIONS | DOWN_OPTIONS | {"climb"}
_LEGACY_UP = frozenset(("go-up", "crawl-up"))
_LEGACY_DOWN = frozenset(("go-down", "crawl-down", "jump-down"))
_LEGACY_OPTIONS = _CLIMB_OPTIONS | _LEGACY_UP | _LEGACY_DOWN
_CLIMB_UP_ANIM = 828
_CLIMB_DOWN_ANIM = 827


def _position(session):
    return session.cur_x, session.cur_z, session.cur_level


def _can_climb(session):
    combat = getattr(session, "combat", None)
    return (getattr(session, "logged_in", True) and not is_delayed(session)
            and (combat is None or getattr(combat, "dying_ticks", -1) < 0))


class LadderScript(PluginScript):
    def startup(self, bus, server):
        self.links = ClimbLinks(server.loc_world, server.map_loader)
        legacy = load("climb_connections.json")

        for loc_id, definition in server.loc_world.loc_types.items():
            if loc_id in _AGILITY_LOCS:
                continue
            name = definition.get("name")
            for slot, action in definition.get("ops", {}).items():
                action = action.lower()
                if ((name in CLIMB_NAMES and action in _CLIMB_OPTIONS)
                        or ((loc_id, action) in legacy and
                            action in _LEGACY_OPTIONS)):
                    bus.subscribe_if_absent(f"loc_op{slot}", loc_id, self._operation(bus, name, action))

    def _operation(self, bus, name, action):
        def operate(session, dispatcher, info, **_):
            request = dict(session=session, dispatcher=dispatcher, info=info, handled=False)
            bus.publish_unbound("ladders:climb", request=request)
            if request["handled"]:
                return
            if action == "climb":
                self._prompt(session, dispatcher, info, name)
                return
            direction = UP if action in UP_OPTIONS or action in _LEGACY_UP else DOWN
            self._climb(session, dispatcher, info, name, direction, action)
        return operate

    def _prompt(self, session, dispatcher, info, name):
        if not _can_climb(session):
            return
        start = _position(session)

        def choose(index):
            if _position(session) != start:
                return
            direction = UP if index == 1 else DOWN
            action = "climb-up" if direction == UP else "climb-down"
            self._climb(session, dispatcher, info, name, direction, action)

        choice_dialog(session, "Which way would you like to climb?",
                      ("Climb up", "Climb down"), choose)

    def _climb(self, session, dispatcher, info, name, direction, action):
        if not _can_climb(session):
            return
        start = _position(session)
        visible_id = info["id"]
        physical_id = info.get("base_id", visible_id)
        loc = self.links.placed(physical_id, info["x"], info["z"], start[2])
        if loc is None or (physical_id != visible_id
                           and dispatcher._resolve_multiloc(session, physical_id) != visible_id):
            return

        dest = self.links.destination(loc, direction, start, to_end=action in ("top-floor", "bottom-floor"))
        if dest is None:
            dest = self.links.adjacent_floor(loc, direction, name, start)
        if dest is None:
            dest = climb_dest(info, action, session)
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
