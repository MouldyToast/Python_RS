"""Release NPC references before the departing player's slot is reused."""
from api.combat.combat_scripts import combat_nvp
from api.script.script_dsl import on_player_logout
from engine.game.npc_world import NpcWorld
from engine.plugin.scripts.plugin_script import PluginScript


class NpcCombatLogoutScript(PluginScript):
    def __init__(self, npc_world: NpcWorld):
        self.npc_world = npc_world

    def startup(self, context):
        on_player_logout(context.event_bus, self.on_logout)

    def on_logout(self, session, **_):
        combat_nvp.disengage_on_logout(self.npc_world, session)
