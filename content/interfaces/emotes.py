"""
content/interfaces/emotes.py — emote tab: click → PLAYER_INFO SEQUENCE anim.

Phase 4 of the event-bus migration. Ported verbatim from
tab_content._install_emotes(); emote_login (unlock varbits) moved
from LOGIN_UI_ACTIONS → on_player_login.

OpenRune equivalent: content/interfaces/emotes/ (EmotesScript +
EmotesConfig).

emote:contents (216:2) is an empty layer; emote_init (CS2 699) fills
it with clickable rectangles at comsub 0..55 (enum_1000 slot ids).
Server must IF_SETEVENTS the range (COMPONENT_EVENTS — sent at login)
and answer clicks with a PLAYER_INFO SEQUENCE extended-info block.

Seq names below are rsmod's refs verified against rev-239 seq.sym.
(perform, loop) pairs; loop = op2 "Loop" where supported.
"""

import logging

from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_if_button_id, on_player_login
from api.player_output.interfaces import IfEvent
from api.parsers.component_names import COMPONENT_EVENTS
from api.parsers.sym_resolve import _load_seq_ids
from api.config.refs import components
from api.player_output.ui_api import mes

logger = logging.getLogger("rsprox.tabs")

_EMOTE_SEQS = {
    #  slot: (perform seq name, loop seq name or None)
    0:  ("emote_yes", "emote_yes_loop"),
    1:  ("emote_no", "emote_no_loop"),
    2:  ("emote_bow", "emote_bow_loop"),
    3:  ("emote_angry", "emote_angry_loop"),
    4:  ("emote_think", "emote_think_loop"),
    5:  ("emote_wave", "emote_wave_loop"),
    6:  ("emote_shrug", "emote_shrug_loop"),
    7:  ("emote_cheer", "emote_cheer_loop"),
    8:  ("emote_beckon", "emote_beckon_loop"),
    9:  ("emote_laugh", "emote_laugh_loop"),
    10: ("emote_jump_with_joy", "emote_jump_with_joy_loop"),
    11: ("emote_yawn", "emote_yawn_loop"),
    12: ("emote_dance", "emote_dance_loop"),
    13: ("emote_dance_scottish", "emote_dance_scottish_loop"),
    14: ("emote_dance_spin", "emote_dance_spin_loop"),
    15: ("emote_dance_headbang", "emote_dance_headbang_loop"),
    16: ("emote_cry", "emote_cry_loop"),
    17: ("emote_blow_kiss", "emote_blow_kiss_loop"),
    18: ("emote_panic", "emote_panic_loop"),
    19: ("emote_ya_boo_sucks", "emote_ya_boo_sucks_loop"),
    20: ("emote_clap", "emote_clap_loop"),
    21: ("emote_fremmenik_salute", "emote_fremmenik_salute_loop"),
    22: ("human_cave_goblin_bow", "human_cave_goblin_bow_loop"),
    23: ("human_cave_goblin_dance", "human_cave_goblin_dance_loop"),
    24: ("emote_glass_box", "emote_glass_box_loop"),
    25: ("emote_climbing_rope", "emote_climbing_rope_loop"),
    26: ("emote_mime_lean", "emote_mime_lean_loop"),
    27: ("emote_glass_wall", "emote_glass_wall_loop"),
    28: ("emote_lightbulb", "emote_lightbulb_loop"),
    29: ("emote_stampfeet", "emote_stampfeet_loop"),
    30: ("emote_panic_flap", None),
    31: ("emote_slap_head", "emote_slap_head_loop"),
    32: ("zombie_walk_emote", "zombie_walk_emote_loop"),
    33: ("zombie_dance", "zombie_dance_loop"),
    34: ("terrified_emote", "terrified_emote_loop"),
    35: ("rabbit_emote", "rabbit_emote_loop"),
    36: ("emote_situps_5", "emote_situps_5_loop"),
    37: ("emote_pushups_5", "emote_pushups_5_loop"),
    38: ("emote_starjump_5", "emote_starjump_5_loop"),
    39: ("emote_run_on_spot", "emote_run_on_spot_loop"),
    40: ("emote_flex", "emote_flex_loop"),
    41: ("hw07_arm_from_the_ground_emote", None),
    42: ("ash_emote", "ash_emote_loop"),
    44: ("emote_air_guitar", None),
    46: ("bday17_bling", None),
    49: ("emote_explore", "emote_explore_loop"),
    51: ("emote_party", "emote_party_loop"),
    52: ("emote_trick", None),
    54: ("emote_sit_loop", "emote_sit"),  # rsmod: Sit down swaps the pair
}

# Unlock varbits from [proc,emote_checkunlocked] — set to 1 at login so
# no emote renders greyed-out on the offline server. lost_tribe_quest
# needs >= 7 for the goblin emotes.
_EMOTE_UNLOCK_VARBITS = [
    ("lost_tribe_quest", 7),
    ("emote_glassbox", 1), ("emote_climbrope", 1), ("emote_lean", 1),
    ("emote_glasswall", 1), ("sos_emote_idea", 1), ("sos_emote_stamp", 1),
    ("sos_emote_flap", 1), ("sos_emote_doh", 1), ("emote_zombie_walk", 1),
    ("emote_zombie_dance", 1), ("emote_terrified", 1),
    ("emote_bunny_hop", 1), ("emote_zombie_hand", 1),
    ("emote_drilldemon", 1), ("emote_flex", 1), ("emote_ash", 1),
    ("emote_uri_transform", 1), ("emote_hotline_bling", 1),
    ("emote_gangnam", 1), ("emote_premier_club_2018", 1),
    ("emote_explore", 1), ("emote_party", 1), ("emote_trick", 1),
    ("emote_crab", 1), ("emote_musiccape", 1),
]


class EmotesPlugin(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        loader = getattr(server, "dumps_loader", None)
        if loader is None:
            logger.warning("emotes: no dumps_loader — disabled")
            return
        L = loader
        seq_ids = _load_seq_ids(loader)

        contents = components.emote_contents

        # slot → (anim_id, loop_anim_id, display name)
        names = L.enums.get(1000, {}).get("values", {})  # emote names
        anims = {}
        for slot, (perform, loop) in _EMOTE_SEQS.items():
            pid = seq_ids.get(perform)
            lid = seq_ids.get(loop) if loop else None
            if pid is None:
                logger.warning(f"emote slot {slot}: seq {perform} "
                               f"not in seq.sym")
                continue
            anims[slot] = (pid, lid, names.get(slot, f"slot {slot}"))

        def emote(session, op, sub=-1, **_):
            entry = anims.get(sub)
            if entry is None:
                name = names.get(sub, f"slot {sub}")
                mes(session, f"The {name} emote isn't implemented yet.")
                return
            anim_id, loop_id, name = entry
            seq = loop_id if (op == 2 and loop_id is not None) else anim_id
            session.player_info_state.set_sequence(seq)
            logger.info(f"[{session.username}] emote {name} → seq {seq}"
                        f"{' (loop)' if seq == loop_id else ''}")

        on_if_button_id(bus, contents[0], contents[1], emote)
        COMPONENT_EVENTS.setdefault(
            contents, (0, 55, IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3))

        def emote_login(session, send, **_):
            for vb_name, value in _EMOTE_UNLOCK_VARBITS:
                vtype, vid = L.resolve_var(vb_name)
                if vtype == "varbit" and vid is not None:
                    session.varps.set_varbit(vid, value)

        on_player_login(bus, emote_login)
        logger.info(f"emotes: {len(anims)} animations mapped, "
                    f"56-slot events registered")
