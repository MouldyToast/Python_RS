from functools import partial

from api.config.refs import client_scripts, components, interfaces
from api.player_output.ui_api import if_close_overlay, if_open_overlay, run_client_script
from api.script.script_dsl import on_overlay_button
from engine.events.event_bus import PluginScript

GUIDE_IFACE = interfaces.skill_guide_v2

SKILL_GUIDE_VALUES = {
    components.stats_attack: 1,
    components.stats_strength: 2,
    components.stats_ranged: 3,
    components.stats_magic: 4,
    components.stats_defence: 5,
    components.stats_hitpoints: 6,
    components.stats_prayer: 7,
    components.stats_agility: 8,
    components.stats_herblore: 9,
    components.stats_thieving: 10,
    components.stats_crafting: 11,
    components.stats_runecraft: 12,
    components.stats_mining: 13,
    components.stats_smithing: 14,
    components.stats_fishing: 15,
    components.stats_cooking: 16,
    components.stats_firemaking: 17,
    components.stats_woodcutting: 18,
    components.stats_fletching: 19,
    components.stats_slayer: 20,
    components.stats_farming: 21,
    components.stats_construction: 22,
    components.stats_hunter: 23,
    components.stats_sailing: 24,
}


def open_guide(session, skill):
    if_open_overlay(session, GUIDE_IFACE)
    run_client_script(session, client_scripts.skill_guide_v2_init, skill, 0, 0, 0)


class SkillGuidesPlugin(PluginScript):
    def startup(self, bus, server):
        for component, skill in SKILL_GUIDE_VALUES.items():
            on_overlay_button(bus, component, partial(open_guide, skill=skill), operation=2)
        on_overlay_button(bus, components.skill_guide_v2_close,
                          lambda player: if_close_overlay(player, GUIDE_IFACE))
