
"""Solo Vorkath instance and encounter lifecycle."""

import random

from api.account.character.persistence_registry import PersistenceSegment
from api.instances.instance_script import InstanceScript
from api.instances import instance_kill_timer
from engine.game.npc_world import DEFAULT_ADD_DIRECTION
from engine.world import current_world
from api.combat.encounter_targeting import EncounterTargeting
from api.combat.combat_scripts.combat_nvp import _npc_swing
from .mechanics import end_special
from api.player_output.output import _synth_sound
from api.player_output.ui_api import mes
from engine.routefinder.collision_flags import BLOCK_TILE
from api.instances.instance_settings import InstanceSettings, register_settings
from engine.game.movement import exact_move, run_movement


RISING_VORKATH = 8058
SLEEPING_VORKATH = 8059
AWAKE_VORKATH = 8061
ICE_CHUNKS = 31990
INSIDE_TILE = (2272, 4054)
OUTSIDE_TILE = (2272, 4052, 0)
CLIMB_ANIM = 839
CLIMB_TICKS = 2
NORTH = 1024
SOUTH = 0
SPAWN_TILE = (2269, 4062)
POKE_ANIM = 827
WAKE_ANIM = 7950
VORKATH_HEAD = 21907


def inside_crater(x, z, level):
    return level == 0 and 2258 <= x <= 2286 and 4054 <= z <= 4078


def quest_fight(player):
    return (player.varps.get_varp(1685) & 255) == 125 and getattr(player, "ungael_trip", False)


def can_attack(player, npc):
    if npc.type_id == SLEEPING_VORKATH:
        mes(player, "You need to poke Vorkath awake first.")
        return False
    return npc.type_id != RISING_VORKATH


def loot_tile(npc, player):
    collision = npc.private_area.loc_world.collision
    tiles = [(npc.cur_x + dx, npc.cur_z + dz)
             for dx in (-1, 3, 7) for dz in (-1, 3, 7) if (dx, dz) != (3, 3)]
    tiles = [(x, z) for x, z in tiles if not collision.get_static(x, z, npc.level) & BLOCK_TILE]
    if not tiles:
        return npc.cur_x, npc.cur_z
    random.shuffle(tiles)
    return min(tiles, key=lambda t: (t[0] - player.cur_x) ** 2 + (t[1] - player.cur_z) ** 2)


register_settings(InstanceSettings(
    key="vorkath",
    region_ids=[],
    boundary=inside_crater,
    ground_lifetime=18000,
    loot_tile=loot_tile,
    can_attack=can_attack,
    attack_distance=10,
    enter_coord=INSIDE_TILE,
    exit_coord=OUTSIDE_TILE,
    destroy_when_empty=True,
    boss_npcs=[8060, AWAKE_VORKATH],
    boss_name="Vorkath",
    description="A solo encounter with Vorkath.",
    enter_objects=(ICE_CHUNKS,),
))


class VorkathKillCount(PersistenceSegment):
    key = "vorkath_kills"

    def save(self, session):
        return getattr(session, "vorkath_kills", None)

    def load(self, session, data):
        if isinstance(data, int) and data >= 0:
            session.vorkath_kills = data


class VorkathInstanceScript(InstanceScript):
    key = "vorkath"

    def configure(self, bus, server):
        server.persistence_registry.register(VorkathKillCount())
        bus.subscribe_if_absent("npc_op1", SLEEPING_VORKATH, self._poke)
        bus.subscribe_unbound("npc_death", self._on_death)
        bus.subscribe_unbound("player_death_finish", self._on_player_death)

        self.manager.register_boundary(self.key, self._process_crater)
        bus.subscribe_unbound("instance_player_leave", self._on_leave)
        world = server.npc_world
        outside = next((npc for npc in world.npcs_in_range(*SPAWN_TILE, 0, 0)
                        if npc.type_id == RISING_VORKATH), None)
        if outside is None:
            outside = world.spawn(RISING_VORKATH, *SPAWN_TILE, 0, stationary=True)
        if outside:
            outside.movement_locked = True
            outside.wander_radius = 0
            # The 243 add block carries south. A held face mask repeats every tick.
            outside.last_direction = DEFAULT_ADD_DIRECTION

    def on_enter_object(self, player):
        if player.cur_level != 0:
            return
        leaving = inside_crater(player.cur_x, player.cur_z, player.cur_level)
        landing = OUTSIDE_TILE[:2] if leaving else INSIDE_TILE

        def climb(session):
            session.player_info_state.set_sequence(CLIMB_ANIM)
            exact_move(session, session.cur_x, session.cur_z, *landing, 0, 60,
                       SOUTH if leaving else NORTH)

        def finish(session, arrived):
            if arrived and session.hp > 0:
                self.manager._mes(session, "You climb over the ice.")

        run_movement(player, CLIMB_TICKS, climb, finish)

    def _process_crater(self, player):
        manager = self.manager
        if player.hp <= 0 or player.combat.dying_ticks >= 0:
            return
        if player.varps.get_varp(1685) & 255 != 215 and not quest_fight(player):
            if player.private_area is not None:
                manager.leave(player, player.private_area, self._tick())
            manager._mes(player, "You need to complete Dragon Slayer II to fight Vorkath.")
            manager._telejump(player, 2272, 4053, 0)
            return
        area = player.private_area
        if area is None or area.key != self.key:
            area = manager.open_area(player, self.key)
        if area is None or any(n.type_id in (8058, 8059, 8060, 8061)
                               for n in manager.npcs.members(area.id)):
            return
        # The public sleeper disappears on this very update.
        sleeper = manager.npcs.spawn_at(area, SLEEPING_VORKATH, *SPAWN_TILE, movement_locked=True)
        if sleeper:
            sleeper.targeting = EncounterTargeting()

    def _poke(self, session, npc=None, **_):
        manager = self.manager
        area = manager.session_for_player(session)
        if (area is None or area.key != self.key or session.hp <= 0
                or not manager.npcs.is_live(area, npc) or npc.type_id != SLEEPING_VORKATH):
            return
        world = self.server.npc_world
        life = npc.life_id
        first_turn = self._tick() + 9
        session.player_info_state.set_sequence(POKE_ANIM, 0)
        _synth_sound(session, 2581, delay=15)
        world.change_type(npc, RISING_VORKATH)

        def valid():
            return (session.logged_in and session.hp > 0 and session.private_area is area
                    and inside_crater(session.cur_x, session.cur_z, session.cur_level)
                    and npc.life_id == life and manager.npcs.is_live(area, npc))

        def rise():
            if not valid() or npc.type_id != RISING_VORKATH:
                return
            npc.anim_id = WAKE_ANIM
            _synth_sound(session, 1522, delay=25)
            _synth_sound(session, 1518, delay=115)
            quest_fight_at_rise = quest_fight(session)
            manager.schedule(7, lambda: wake(quest_fight_at_rise), session=area)
            manager.schedule(13, attack, session=area)

        def wake(quest):
            if not valid() or npc.type_id != RISING_VORKATH:
                return
            world.change_type(npc, 8060 if quest else AWAKE_VORKATH)
            npc.hp = npc.max_hp = 460 if quest else 750
            instance_kill_timer.start(area, npc, self._tick())

            area.on_attack = answer

        def answer(attacker, target, tick):
            if target is npc and attacker is session and tick == first_turn:
                attack(reply=True)

        def attack(reply=False):
            if not valid() or not area.spec.counts_as_boss(npc) or area.on_attack is not answer:
                return
            area.on_attack = None
            npc.targeting = None
            combat = self.server.combat_system
            if not combat.engage_npc(npc, session):
                return
            encounters = current_world().encounters
            entry = encounters.lookup(npc.type_id)
            if entry is not None:
                if not reply:
                    encounters.of(npc, entry).credit_basic_attack()
                # Controllers run after NPC main. Answer on this turn, before player output.
                _npc_swing(combat.equipment, session, session.combat, npc,
                           combat.npc_combat.get(npc.type_id), self._tick())

        manager.schedule(1, rise, session=area)

    def _on_death(self, npc=None, killer_session=None, **_):
        if npc is None or npc.type_id not in (8060, AWAKE_VORKATH):
            return
        area = npc.private_area
        if area is None or area.destroyed or area.key != self.key:
            return
        end_special(area)
        area.on_attack = None
        if npc.type_id == AWAKE_VORKATH and killer_session is not None and killer_session.private_area is area:
            player = killer_session
            player.vorkath_kills = getattr(player, "vorkath_kills", 0) + 1
            if player.vorkath_kills == 50 or random.randrange(50) == 0:
                self.server.ground_objs.add(
                    VORKATH_HEAD, 1, *loot_tile(npc, player), level=npc.level,
                    receiver=player.username, tick=self._tick(), area=area)

    def _on_leave(self, player, instance, **_):
        if instance.key == self.key and (not instance.occupants or instance.owner == player.username.lower()):
            instance.on_attack = None
            end_special(instance)

    def _on_player_death(self, session, **_):
        instance = self.manager.session_for_player(session)
        if instance is not None and instance.key == self.key:
            self.manager.handle_death(session, self._tick())
