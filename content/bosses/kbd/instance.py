from api.instances.instance_script import InstanceScript
from api.instances.instance_settings import InstanceSettings, register_settings


LOC_KBD_ENTER = 1816

register_settings(InstanceSettings(
    key="kbd",
    region_ids=[9033],
    enter_coord=(2271, 4680),
    exit_coord=(3067, 10253, 0),
    fee=50000,
    max_players=5,
    boss_npcs=[239],
    respawn_npcs=True,
    boss_name="King Black Dragon",
    recommended_combat=(80, 90),
    description="King of the dragons.",
    npc_spawns=[(239, 2271, 4694)],
    enter_objects=(LOC_KBD_ENTER,),
    exit_objects=(1817,),
))


class KbdInstanceScript(InstanceScript):
    key = "kbd"

    def configure(self, bus, server):
        bus.subscribe_if_absent("loc_op2", LOC_KBD_ENTER, self._peek)
        bus.subscribe_if_absent("loc_op5", LOC_KBD_ENTER, self.default_instance_entry)

    def _peek(self, session, info, **_):
        self.peek_public_room(session)
