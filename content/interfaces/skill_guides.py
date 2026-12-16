"""
content/interfaces/skill_guides.py — stats tab skill guide open/close.

Phase 4 of the event-bus migration. Ported verbatim from
tab_content._install_stats().

OpenRune equivalent: content/interfaces/skill-guides/
(SkillGuideScript), adapted for the rev-239 movable guide
(skill_guide_v2, interface 860).

Each stats.if3 skill button has onload=stats_init(event_com, tooltip,
SKILL_VALUE, x). SKILL_VALUE is the id the guide's CS2 uses (enum_108:
attack=1, strength=2, ranged=3, magic=4, defence=5, ...). Op2 on the
button is "View <skill> guide" and reaches the server as a plain
IF_BUTTON — the server must open the guide:
  1. IF_OPENSUB(skill_guide_v2 → toplevel:floater, Overlay)
  2. RUNCLIENTSCRIPT(1902 skill_guide_v2_init, skill, tab=0, 0, 0)
The guide window is client-side movable; the floater target (161:18)
matches rsmod's ifOpenOverlay(single-arg) → toplevel_target_floater.
"""

import logging

from api.config import refs
from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_if_button_id
from api.config.refs import components, interfaces
from api.player_output.ui_api import if_open_overlay, if_close_sub, run_client_script

logger = logging.getLogger("rsprox.tabs")

CS2_SKILL_GUIDE_V2_INIT = refs.client_scripts.skill_guide_v2_init
GUIDE_IFACE = interfaces.skill_guide_v2

# stats.if3 skill button -> skill-guide value (CS2 1902 arg 0).
# Was parsed at boot from each button's stats_init(...) onload hook.
# These are skill-guide ordinals from enum_108, NOT stat ids and not
# alphabetical -- attack is 1, runecraft 12, construction 22. Verified
# identical to the runtime parse: 24 entries, exact match.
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


class SkillGuidesPlugin(PluginScript):
    def startup(self, context):
        bus = context.event_bus
        floater = components.toplevel_osrs_stretch_floater

        def make_guide(value):
            def open_guide(session, op, sub=-1, _v=value, **_):
                # OpenRune: ifOpenOverlay(skill_guide) → floater +
                # skill_guide init clientscript
                if_open_overlay(session, GUIDE_IFACE, floater)
                run_client_script(session, CS2_SKILL_GUIDE_V2_INIT,
                                  _v, 0, 0, 0)
                logger.info(f"[{session.username}] skill guide → "
                            f"skill {_v}")
            open_guide.__name__ = f"skill_guide_{value}"
            return open_guide

        for comp, value in SKILL_GUIDE_VALUES.items():
            on_if_button_id(bus, *comp, make_guide(value))

        # Close button on the guide window.
        def close_guide(session, op, sub=-1, **_):
            if_close_sub(session, floater, "skill_guide_v2")
        on_if_button_id(bus, *components.skill_guide_v2_close, close_guide)

        logger.info(f"skill_guides: {len(SKILL_GUIDE_VALUES)} guide buttons")
