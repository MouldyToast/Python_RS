"""Captured location travel from TSPS LocTeleports at d0aa2a86."""

from collections import defaultdict
import json
from pathlib import Path

from api.config.refs import client_scripts, interfaces, varbits
from api.instances.instance_manager import get_instance_manager
from api.player_output.dialogs import mesbox
from api.player_output.output import _flush_varps, _synth_sound
from api.player_output.ui_api import OVERLAY_ATMOSPHERE, if_close_sub, if_open_overlay, run_client_script
from engine.events.event_bus import PluginScript
from engine.game.movement import clear_route, telejump
from engine.game.player_queue import delay, is_delayed, queue_action
from net.session_output import send
from net.social_codecs import game_message

DATA_DIR = Path(__file__).with_name("data")
_HANDLER_TICK = 1
_FADE_CYCLES = 50
_MINIMAP_OFF = 2
_CHAT_SPAM = 105

# Cache 2796 placements with verified playback. The rest of the imported
# catalog is available for the requirements, warnings and coverage passes.
_PLAYBACK_NAMES = frozenset({
    "araxyte_cave_entry",
    "dagannoth_caveentrance_ice",
    "ds2_lithkren_dungeon_stairs_lower",
    "eaglepeak_entrance_cave_multi",
    "karuulm_cave_exit_up",
})


class LocTeleports:
    def __init__(self, path=DATA_DIR / "loc-teleports.json"):
        rows = json.loads(path.read_text(encoding="utf-8"))["locs"]
        self._entries = {}
        for row in rows:
            # TSPS y is north/south and z is the plane.
            key = (row["x"], row["y"], row["z"], row["op"])
            if key in self._entries:
                raise ValueError(f"Duplicate loc teleport placement and option: {key}")
            self._entries[key] = row

    def __iter__(self):
        return iter(self._entries.values())

    def entry_for(self, x, z, level, op, loc_id):
        entry = self._entries.get((x, z, level, op))
        return entry if entry is not None and entry["id"] == loc_id else None


def destination_for(entry, x, z):
    if "to" in entry:
        return tuple(entry["to"])
    # TSPS uses Chebyshev distance and keeps the first side on a tie.
    side = min(entry.get("sides", ()), default=None,
               key=lambda side: max(abs(x - side["from"][0]), abs(z - side["from"][1])))
    return tuple(side["to"]) if side is not None else None


def _position(session):
    return session.cur_x, session.cur_z, session.cur_level


def _instance(session):
    manager = get_instance_manager()
    return manager.session_for_player(session) if manager is not None else None


def _can_travel(session):
    return (session.logged_in and getattr(session, "hp", 1) > 0
            and getattr(getattr(session, "combat", None), "dying_ticks", -1) < 0)


def _say(session, text, message_type):
    send(session, *game_message(text, msg_type=_CHAT_SPAM if message_type == "spam" else 0),
         "MESSAGE_GAME")


class _Travel:
    def __init__(self, session, bus, entry, destination, answer):
        self.session = session
        self.bus = bus
        self.entry = entry
        self.destination = destination
        self.start = _position(session)
        self.instance = _instance(session)
        self.steps = defaultdict(list)
        self.fade_open = False
        self.minimap_before_fade = None

        if answer is None:
            animation_tick = max(0, entry.get("animTick", entry["tick"]) - _HANDLER_TICK)
            plays_first = "anim" in entry or "sound" in entry or entry.get("fade") or entry.get("mesbox")
            self.move_tick = max(animation_tick + bool(plays_first), entry["tick"] - _HANDLER_TICK)
        else:
            animation_tick = answer["animTick"]
            self.move_tick = max(animation_tick, answer["tick"])

        self.steps[animation_tick].append(self._begin)
        fades = entry.get("fade")
        if fades:
            self.steps[animation_tick + 1].append(self._hide_minimap)
        if "message" in entry:
            message = entry["message"]
            for text in message if isinstance(message, list) else (message,):
                self._message_at(self.move_tick, text, entry.get("messageType"))
        self.after_move = []
        for line in entry.get("messages", ()):
            offset = line.get("afterMove", 0)
            text, kind = line["text"], line.get("type")
            if offset > 0:
                self.after_move.append((offset, text, kind))
            else:
                self._message_at(max(0, self.move_tick + offset), text, kind)
        self.steps[self.move_tick].append(self._arrive)
        self.release_tick = None
        if fades:
            fade_in_tick = self.move_tick + entry.get("fadeInTicks", 1)
            self.steps[fade_in_tick].append(self._fade_in)
            self.steps[fade_in_tick + 2].append(self._close_fade)
            if "fadeInTicks" in entry:
                self.release_tick = fade_in_tick + 1
        self.last_tick = max(self.steps)
        if self.release_tick is None:
            self.release_tick = self.last_tick

    def _message_at(self, tick, text, kind):
        self.steps[tick].append(lambda: _say(self.session, text, kind))

    def _begin(self):
        entry, session = self.entry, self.session
        if "anim" in entry:
            session.player_info_state.set_sequence(entry["anim"], 0)
        if "sound" in entry:
            _synth_sound(session, entry["sound"], delay=entry.get("soundDelay", 0))
        if entry.get("fade"):
            self._fade(out=True)
        if entry.get("mesbox"):
            mesbox(session, entry["mesbox"], None)

    def _arrive(self):
        session, entry = self.session, self.entry
        telejump(session, *self.destination)
        if _position(session) != self.destination:
            return
        self.bus.publish_unbound("loc-teleports:arrived", session=session, loc_id=entry["id"],
                                 location=(entry["x"], entry["y"], entry["z"]))

        def say_after_move(player, text, kind):
            if player.logged_in:
                _say(player, text, kind)

        for offset, text, kind in self.after_move:
            queue_action(session, offset, lambda player, text=text, kind=kind:
                         say_after_move(player, text, kind))

    def _fade(self, *, out):
        if_open_overlay(self.session, interfaces.fade_overlay, OVERLAY_ATMOSPHERE)
        args = (0, 255, 0, 0) if out else (0, 0, 0, 255)
        run_client_script(self.session, client_scripts.fade_overlay, *args, _FADE_CYCLES)
        self.fade_open = True

    def _set_minimap(self, value):
        self.session.varps.set_varbit(varbits.minimap_state, value)
        if self.session.logged_in:
            _flush_varps(self.session)

    def _hide_minimap(self):
        self.minimap_before_fade = self.session.varps.get_varbit(varbits.minimap_state)
        self._set_minimap(_MINIMAP_OFF)

    def _fade_in(self):
        self._set_minimap(0)
        self.minimap_before_fade = None
        self._fade(out=False)

    def _close_fade(self):
        if self.fade_open and self.session.logged_in:
            if_close_sub(self.session, OVERLAY_ATMOSPHERE)
        self.fade_open = False

    def stop(self):
        if self.session._loc_teleport is not self:
            return
        if self.minimap_before_fade is not None:
            self._set_minimap(self.minimap_before_fade)
            self.minimap_before_fade = None
        self._close_fade()
        self.session._loc_teleport = None

    def run_tick(self, tick):
        session = self.session
        if session._loc_teleport is not self:
            return
        if not _can_travel(session) or (
            tick <= self.move_tick and (_position(session) != self.start or _instance(session) is not self.instance)
        ):
            self.stop()
            return

        # Renew only this tick's lock. An interrupted trip expires on its
        # next queue tick without clearing delays owned by other content.
        if tick < self.release_tick and not is_delayed(session):
            delay(session, 1)
        try:
            for step in self.steps.get(tick, ()):
                step()
                if session._loc_teleport is not self:
                    return
        except Exception:
            self.stop()
            raise
        if tick < self.last_tick:
            queue_action(session, 1, lambda _: self.run_tick(tick + 1))
        else:
            self.stop()


class LocTeleportsScript(PluginScript):
    def startup(self, bus, server):
        self.entries = LocTeleports()
        self.bus = bus
        self.skills = getattr(server, "skill_registry", None)
        self.skill_verbs = self.skills.verbs() if self.skills is not None else {}
        bus.subscribe_unbound("loc_op_select", self.select)
        bus.subscribe_unbound("ladders:climb", self.claim_ladder)
        bus.subscribe("loc-teleports:use", 0, self.use_loc)
        bus.subscribe_unbound("session_before_logout_save", self.on_logout)

    def _entry(self, session, dispatcher, info):
        visible_id = info["id"]
        base_id = info.get("base_id", visible_id)
        level = dispatcher._loc_target_level(session, info["x"])
        args = (info["x"], info["z"], level, info["op"])
        entry = self.entries.entry_for(*args, visible_id)
        if entry is None and base_id != visible_id:
            entry = self.entries.entry_for(*args, base_id)
        if (entry is None or entry["name"] not in _PLAYBACK_NAMES
                or entry["option"].casefold() != info["op_text"].casefold()):
            return None
        if ("loc", info["op"], info["op_text"].lower()) in self.skill_verbs and any(
            self.skills.node("loc", id_) is not None or self.skills.is_inert("loc", id_)
            for id_ in {visible_id, base_id}
        ):
            return None
        present = dispatcher._loc_presence_check(session, info)
        if present is None or not present():
            return None
        if entry["id"] != visible_id and (
            dispatcher.loc_world.live_loc_is(*args[:3], base_id)[0] is None
            or dispatcher._resolve_multiloc(session, base_id) != visible_id
        ):
            return None
        return entry

    def select(self, session, dispatcher, info, selection):
        if selection["event"] is not None:
            return
        entry = self._entry(session, dispatcher, info)
        if entry is not None:
            selection["event"] = ("loc-teleports:use", 0)
            approach = entry.get("approach")
            if approach is not None and approach[2] == session.cur_level:
                selection["approach"] = approach[:2]

    def claim_ladder(self, request):
        if not request["handled"]:
            request["handled"] = self.use_loc(request["session"], request["dispatcher"], request["info"])

    def use_loc(self, session, dispatcher, info, **_):
        entry = self._entry(session, dispatcher, info)
        if entry is None:
            return False
        destination = destination_for(entry, session.cur_x, session.cur_z)
        if destination is None:
            return False
        if _can_travel(session) and not is_delayed(session):
            self.travel(session, entry, destination)
        return True

    def travel(self, session, entry, destination, answer=None):
        active = getattr(session, "_loc_teleport", None)
        if active is not None:
            active.stop()
        clear_route(session)
        travel = _Travel(session, self.bus, entry, destination, answer)
        session._loc_teleport = travel
        travel.run_tick(0)

    @staticmethod
    def on_logout(session, **_):
        active = getattr(session, "_loc_teleport", None)
        if active is not None:
            active.stop()
