"""Private shrine entry and Zulrah fight ownership."""

from api.account.character.persistence_registry import PersistenceSegment
from api.combat.encounter_targeting import can_target_player
from api.combat.death.npc_death_hooks import NpcDeathKillContext
from content.drops.npc_drop_table_kill_hook import give_drops
from api.instances.instance_script import InstanceScript
from api.instances.instance_settings import InstanceSettings, register_settings
from api.player_output.dialogs import Dialogue, choice_dialog
from api.player_output.output import _send
from api.player_output.ui_api import mes
from api.script.script_dsl import on_npc_dialogue
from .mechanics import FORMS, POSITIONS, ZulrahFight
from engine.game.teleport import standard_teleport
from engine.routefinder.collision_flags import BLOCK_WALK, GROUND_DECOR, LOC
from net.social_codecs import game_message


SNAKEBOSS_INFO = 4391
SHRINE_ACCESS = 3
HIGH_PRIESTESS = 1616
PRIESTESS = 2124
PRIESTESS_WITH_COLLECT = 2033
BOARD_ONLY_BOAT = 46241
BOAT = 46242
BOAT_MULTILOC = 10068
PIER = (2213, 3056, 0)
LANDING = (2268, 3068)
EXIT_SCROLL = 11701
EXIT_SCROLL_SHAPE = 10
ZUL_ANDRA = (2196, 3056, 0)
SCROLL_ANIM = 3864
SCROLL_GRAPHIC = 1039
SCROLL_BLOCKED = LOC | GROUND_DECOR | BLOCK_WALK
KILL_TIMER_OFFSET = 3
BOSS_KILLCOUNT_FILTERED = 4930
CHAT_SPAM = 105


def inside_shrine(x, z, level):
    return level == 0 and 2250 <= x <= 2285 and 3055 <= z <= 3085


register_settings(InstanceSettings(
    key="zulrah",
    region_ids=[],
    boundary=inside_shrine,
    leave_on_teleport=True,
    enter_coord=LANDING,
    exit_coord=PIER,
    destroy_when_empty=True,
    boss_npcs=list(FORMS.values()),
    boss_name="Zulrah",
    record_kill_time=False,  # The shrine reports its own duration.
    description="A solo encounter with Zulrah.",
    enter_objects=(BOARD_ONLY_BOAT, BOAT, BOAT_MULTILOC),
))


def _format_fight_duration(ticks):
    minutes, centiseconds = divmod(ticks * 60, 6000)
    seconds, fraction = divmod(centiseconds, 100)
    return f"{minutes}:{seconds:02d}.{fraction:02d}"


class ZulrahKillStats(PersistenceSegment):
    key = "zulrah_kill_stats"

    def save(self, session):
        kills = getattr(session, "zulrah_kills", 0)
        if kills:
            return {"kills": kills, "best_ticks": getattr(session, "zulrah_best_ticks", 0)}
        return None

    def load(self, session, data):
        if not isinstance(data, dict):
            return
        for key, attr in (("kills", "zulrah_kills"), ("best_ticks", "zulrah_best_ticks")):
            value = data.get(key)
            if type(value) is int and value >= 0:
                setattr(session, attr, value)


class ZulrahInstanceScript(InstanceScript):
    key = "zulrah"

    def configure(self, bus, server):
        server.persistence_registry.register(ZulrahKillStats())
        self.fights = {}
        bus.subscribe_unbound("session_engine_login", self._login)
        on_npc_dialogue(bus, 1, HIGH_PRIESTESS, server.npc_world, self._high_priestess)
        on_npc_dialogue(bus, 1, PRIESTESS, server.npc_world, self._priestess)
        on_npc_dialogue(bus, 3, PRIESTESS, server.npc_world, self._collect)
        for boat in (BOAT, BOAT_MULTILOC):
            bus.subscribe_if_absent("loc_op2", boat, self._quick_board)
        bus.subscribe_if_absent("loc_op1", EXIT_SCROLL, self._read_exit_scroll)
        bus.subscribe_unbound("instance_ended", self._ended)
        bus.subscribe_unbound("player_death_finish", self._player_death)
        bus.subscribe_unbound("instance_player_leave", self._leave)
        bus.subscribe_unbound("npc_death", self._death)

    def _login(self, session, **_):
        # Apply after saved varps. Both the boat and the priestess use this transform.
        session.varps.set_varbit(SNAKEBOSS_INFO, SHRINE_ACCESS)

    def _enter_handler(self, session, info, interaction=None, **_):
        Dialogue.for_loc(session, interaction).start(self._confirm_trip)

    def _quick_board(self, session, **_):
        self.on_enter_object(session)

    def _confirm_trip(self, chat):
        if (yield chat.choice("Travel to Zulrah's shrine?", ("Yes.", "No."))) == 1:
            self.on_enter_object(chat.session)

    def _high_priestess(self, chat):
        yield chat.npc("Welcome to Zul-Andra. What brings you to our village?")
        while True:
            answer = yield chat.choice("Select an option", (
                "Tell me about Zulrah.", "I want to offer myself as a sacrifice.", "Goodbye.",
            ))
            if answer == 1:
                yield chat.npc("Zulrah is the serpent of the swamp. "
                               "We send offerings to its shrine so it will spare our village.")
            elif answer == 2:
                yield chat.npc("Then go east to the pier. Priestess Zul-Gwenwynig will send you across the water.")
                return
            else:
                return

    def _priestess(self, chat):
        # NPC operations use the base id, but only the visible form has a name and chathead.
        chat.npc_id, chat.name = PRIESTESS_WITH_COLLECT, "Priestess Zul-Gwenwynig"
        yield chat.npc("The boat is ready. Have you come to face Zulrah?")
        while True:
            killed = getattr(chat.session, "zulrah_kills", 0) > 0
            answer = yield chat.choice("Select an option", (
                "Take me to the shrine.", "What happens at the shrine?",
                "I've killed Zulrah." if killed else "Can I come back if I leave?", "Not today.",
            ))
            if answer == 1:
                yield from self._confirm_trip(chat)
                return
            if answer == 2:
                yield chat.npc("You will face Zulrah alone. "
                               "It rises from the water when you step away from the landing.")
            elif answer == 3:
                if killed:
                    yield chat.npc("And yet the serpent lives. You may face it again whenever you wish.")
                else:
                    yield chat.npc("Yes. Use Quick-Board on the boat to sail straight back to the shrine.")
            else:
                return

    def _collect(self, chat):
        yield chat.message("The priestess has no items to return to you.")

    def on_enter_object(self, player):
        if self.manager.session_for_player(player) is not None:
            return
        result = self.manager.create(player, self.key, self._tick())
        self.complete_instance_entry(player, result)
        if result[0] == "failed":
            return
        instance = result[1]

        def await_movement():
            if (player.private_area is not instance or not can_target_player(player)
                    or not inside_shrine(player.cur_x, player.cur_z, player.cur_level)):
                return
            if (player.cur_x, player.cur_z) == LANDING:
                self.manager.schedule(1, await_movement, session=instance)
                return
            npc = self.manager.npcs.spawn(instance, FORMS["green"], *POSITIONS["middle"])
            if npc is None:
                self.default_leave_flow(player)
                return
            fight = ZulrahFight(self.manager, self.server, instance, player, npc)
            npc.drops_loot = False
            self.fights[instance.id] = fight
            fight.start()

        self.manager.schedule(1, await_movement, session=instance)

    def _player_death(self, session, **_):
        area = session.private_area
        if area is not None and area.key == self.key:
            self.manager.leave(session, area, self._tick())

    def _leave(self, player, key, **_):
        # A closed connection can be reconciled before the logout save.
        if key == self.key and not player.logged_in and inside_shrine(
                player.cur_x, player.cur_z, player.cur_level):
            player.cur_x, player.cur_z, player.cur_level = PIER

    def _ended(self, key, instance_id, **_):
        if key != self.key:
            return
        fight = self.fights.pop(instance_id, None)
        if fight is not None:
            fight.close()

    def _death(self, npc=None, killer_session=None, **_):
        if npc is None:
            return
        instance_id = self.manager.npcs.instance_id(npc)
        fight = self.fights.get(instance_id)
        if fight is None or npc is not fight.npc:
            return
        self.fights.pop(instance_id)
        fight.close()

        player = fight.player
        if (killer_session is not player
                or self.manager.session_for_player(player) is not fight.instance
                or player.cur_level != npc.level
                or not inside_shrine(player.cur_x, player.cur_z, player.cur_level)):
            return

        # Only relocate loot. The normal death path already ran other kill hooks.
        defs = self.server.combat_system.npc_combat.get(npc.type_id)
        give_drops(self.server, NpcDeathKillContext(
            player, npc, defs, (player.cur_x, player.cur_z)))
        self._announce_kill(fight, defs.death_anim)
        self._place_exit_scroll(fight.instance, player)

    def _announce_kill(self, fight, death_anim):
        player = fight.player
        kills = getattr(player, "zulrah_kills", 0) + 1
        player.zulrah_kills = kills
        # TSPS reports three ticks less than rise-to-death-animation time.
        # Subtract the delay used by Python_RS's death event as well.
        death_ticks = self.server.combat_system.seq_durations.get(death_anim)
        ticks = max(0, self._tick() - fight.started_at - death_ticks - KILL_TIMER_OFFSET)
        best = getattr(player, "zulrah_best_ticks", 0)
        new_best = not best or ticks < best
        if new_best:
            player.zulrah_best_ticks = ticks

        count_message = f"Your Zulrah kill count is: <col=ff0000>{kills}</col>."
        if player.varps.get_varbit(BOSS_KILLCOUNT_FILTERED) == 1:
            _send(player, *game_message(count_message, msg_type=CHAT_SPAM), "MESSAGE_GAME")
        else:
            mes(player, count_message)

        duration = f"Fight duration: <col=ff0000>{_format_fight_duration(ticks)}</col>"
        if new_best:
            mes(player, f"{duration} (new personal best)")
        else:
            mes(player, f"{duration}. Personal best: {_format_fight_duration(best)}")

    def _place_exit_scroll(self, instance, player):
        x, z, level = player.cur_x, player.cur_z, player.cur_level
        collision = instance.loc_world.collision
        # TSPS scans north to south, east to west, skipping the player's tile.
        tile = next(
            (
                (x + dx, z + dz, level)
                for dz in (1, 0, -1)
                for dx in (1, 0, -1)
                if (dx or dz)
                and inside_shrine(x + dx, z + dz, level)
                and not (collision.get(x + dx, z + dz, level) & SCROLL_BLOCKED)
            ),
            (x, z, level),
        )
        instance.loc_world.place_loc(*tile, EXIT_SCROLL, EXIT_SCROLL_SHAPE, 0)

    def _read_exit_scroll(self, session, info, **_):
        instance = self.manager.session_for_player(session)
        if instance is None or instance.key != self.key:
            return
        scroll = instance.loc_world.capture_loc(info["x"], info["z"], session.cur_level, EXIT_SCROLL)
        if scroll is None:
            return

        def scroll_present():
            return self.manager.session_for_player(session) is instance and scroll.active

        def confirm(pick):
            if pick == 1:
                standard_teleport(session, *ZUL_ANDRA, start_anim=SCROLL_ANIM,
                                  gfx=SCROLL_GRAPHIC, gfx_height=0, still_valid=scroll_present)

        choice_dialog(session, "Leave Zulrah's shrine?", ("Yes.", "No."), confirm)
