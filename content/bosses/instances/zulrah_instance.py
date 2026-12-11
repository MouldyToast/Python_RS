"""Private shrine entry and Zulrah fight ownership."""

from copy import copy

from api.combat.death.npc_death import spawn_death_drops
from api.instances.instance_script import InstanceScript
from api.instances.instance_settings import InstanceSettings, register_settings
from content.bosses.zulrah import FORMS, POSITIONS, ZulrahFight


BOARD_ONLY_BOAT = 46241
BOAT = 46242
BOAT_MULTILOC = 10068
LANDING = (2268, 3068)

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


class ZulrahInstanceScript(InstanceScript):
    key = "zulrah"

    def configure(self, bus, server):
        self.fights = {}
        for boat in (BOAT, BOAT_MULTILOC):
            bus.subscribe_if_absent("loc_op2", boat, self._enter_handler)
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
            npc.drops_loot = False
            self.fights[instance.id] = fight
            fight.start()

        self.manager.schedule(1, await_movement)

    def _ended(self, key, instance_id, **_):
        if key == self.key:
            fight = self.fights.pop(instance_id, None)
            if fight is not None:
                fight.close()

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

        drop_source = copy(npc)
        drop_source.cur_x, drop_source.cur_z = player.cur_x, player.cur_z
        defs = self.server.combat_system.npc_combat.get(npc.type_id)
        spawn_death_drops(player, drop_source, defs, self.server)
