"""Private shrine entry and Zulrah fight ownership."""

from copy import copy

from api.account.character.persistence_registry import PersistenceSegment
from api.combat.death.npc_death import spawn_death_drops
from api.instances.instance_script import InstanceScript
from api.instances.instance_settings import InstanceSettings, register_settings
from api.player_output.dialogs import choice_dialog
from api.player_output.output import _build_message_game, _send
from api.player_output.ui_api import mes
from content.bosses.zulrah import FORMS, POSITIONS, ZulrahFight
from engine.game.player_queue import delay, is_delayed
from engine.game.teleport import standard_teleport
from engine.routefinder.collision_flags import BLOCK_WALK, GROUND_DECOR, LOC
from net.protocol_defs_r243 import ServerProt


BOARD_ONLY_BOAT = 46241
BOAT = 46242
BOAT_MULTILOC = 10068
LANDING = (2268, 3068)
EXIT_SCROLL = 11701
EXIT_SCROLL_SHAPE = 10
ZUL_ANDRA = (2196, 3056, 0)
SCROLL_ANIM = 3864
SCROLL_GRAPHIC = 1039
SCROLL_TELEPORT_TICKS = 3
SCROLL_BLOCKED = LOC | GROUND_DECOR | BLOCK_WALK
KILL_TIMER_OFFSET = 3
BOSS_KILLCOUNT_FILTERED = 4930
CHAT_SPAM = 105

register_settings(InstanceSettings(
    key="zulrah",
    region_ids=[9007, 9008],
    enter_coord=LANDING,
    exit_coord=(2213, 3056, 0),
    destroy_when_empty=True,
    boss_npcs=list(FORMS.values()),
    boss_name="Zulrah",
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
        self.exit_scrolls = {}
        for boat in (BOAT, BOAT_MULTILOC):
            bus.subscribe_if_absent("loc_op2", boat, self._enter_handler)
        bus.subscribe_if_absent("loc_op1", EXIT_SCROLL, self._read_exit_scroll)
        bus.subscribe_unbound("instance_ended", self._ended)
        bus.subscribe_unbound("npc_death", self._death)

    def on_enter_object(self, player):
        if self.manager.session_for_player(player) is not None:
            return
        result = self.manager.create(player, self.key, self._tick())
        self.complete_instance_entry(player, result)
        if result[0] == "failed":
            return
        instance = result[1]

        def await_movement():
            if (player.hp <= 0
                    or self.manager.session_for_player(player) is not instance):
                return
            if (player.cur_x, player.cur_z) == instance.region.to_instance(*LANDING):
                self.manager.schedule(1, await_movement)
                return
            npc = self.manager.spawn_in_instance(instance, FORMS["green"], *POSITIONS["middle"])
            if npc is None:
                self.default_leave_flow(player)
                return
            fight = ZulrahFight(self.manager, self.server, instance, player, npc)
            # The shrine sends its own TSPS kill-time message.
            instance.boss_fight_start_tick = None
            npc.drops_loot = False
            self.fights[instance.id] = fight
            fight.start()

        self.manager.schedule(1, await_movement)

    def _ended(self, key, instance_id, **_):
        if key != self.key:
            return
        fight = self.fights.pop(instance_id, None)
        if fight is not None:
            fight.close()
        tile = self.exit_scrolls.pop(instance_id, None)
        if tile is not None:
            x, z, level = tile
            self.server.loc_world.remove_loc(x, z, level, EXIT_SCROLL, EXIT_SCROLL_SHAPE, 0)
            self.server.loc_world.clear_rect(x, z, x + 1, z + 1)

    def _death(self, npc=None, killer_session=None, **_):
        if npc is None:
            return
        instance_id = self.manager.instance_for_npc(npc)
        fight = self.fights.get(instance_id)
        if fight is None or npc is not fight.npc:
            return
        self.fights.pop(instance_id)
        fight.close()
        self.manager.schedule(1, lambda: self.manager.remove_instance_npc(fight.instance, npc))

        player = fight.player
        if (killer_session is not player
                or self.manager.session_for_player(player) is not fight.instance
                or player.cur_level != npc.level
                or not fight.instance.region.contains(player.cur_x, player.cur_z)):
            return

        # The standard drop roller reads coordinates from its NPC argument.
        # Keep the defeated NPC's position intact for the death event.
        drop_source = copy(npc)
        drop_source.cur_x, drop_source.cur_z = player.cur_x, player.cur_z
        defs = self.server.combat_system.npc_combat.get(npc.type_id)
        spawn_death_drops(player, drop_source, defs, self.server)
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
            _send(player, ServerProt.MESSAGE_GAME,
                  _build_message_game(count_message, msg_type=CHAT_SPAM), "MESSAGE_GAME")
        else:
            mes(player, count_message)

        duration = f"Fight duration: <col=ff0000>{_format_fight_duration(ticks)}</col>"
        if new_best:
            mes(player, f"{duration} (new personal best)")
        else:
            mes(player, f"{duration}. Personal best: {_format_fight_duration(best)}")

    def _place_exit_scroll(self, instance, player):
        x, z, level = player.cur_x, player.cur_z, player.cur_level
        collision = self.server.loc_world.collision
        # TSPS scans north to south, east to west, skipping the player's tile.
        tile = next(
            (
                (x + dx, z + dz, level)
                for dz in (1, 0, -1)
                for dx in (1, 0, -1)
                if (dx or dz)
                and instance.region.contains(x + dx, z + dz)
                and not (collision.get(x + dx, z + dz, level) & SCROLL_BLOCKED)
            ),
            (x, z, level),
        )
        self.server.loc_world.place_loc(*tile, EXIT_SCROLL, EXIT_SCROLL_SHAPE, 0)
        self.exit_scrolls[instance.id] = tile

    def _read_exit_scroll(self, session, info, **_):
        instance = self.manager.session_for_player(session)
        tile = (info["x"], info["z"], session.cur_level)
        if instance is None or self.exit_scrolls.get(instance.id) != tile:
            return

        def confirm(pick):
            if (pick != 1 or session.hp <= 0 or is_delayed(session)
                    or self.manager.session_for_player(session) is not instance
                    or self.exit_scrolls.get(instance.id) != tile):
                return
            if standard_teleport(
                session, *ZUL_ANDRA, delay=SCROLL_TELEPORT_TICKS,
                start_anim=SCROLL_ANIM, gfx=SCROLL_GRAPHIC, gfx_height=0,
            ):
                delay(session, SCROLL_TELEPORT_TICKS)

        choice_dialog(session, "Leave Zulrah's shrine?", ("Yes.", "No."), confirm)
