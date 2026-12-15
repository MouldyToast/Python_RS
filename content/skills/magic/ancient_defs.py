"""
content/skills/magic/ancient_defs.py — Ancient Magicks spellbook data
(Sitting M1: teleports; the 16 combat spells stay in
content/skills/magic/ancient_spells.py per the do-not-port ledger).

PURE DATA. Spell obj syms from rev-239 osrs-dumps (enum_1983 walk).

Destination tiles: RuneLite Skretzo/shortest-path
teleportation_spells.tsv, cross-checked against Zenyte
SpellbookTeleport.java (Zenyte's Lassar/Paddewwa tiles were a few
squares off the live-verified rows; the tsv wins).

Cast fx (Zenyte AncientStructure, ids verified rev-239):
    seq 1979 zaros_vertical_casting, spotanim 392 zaros_teleport.
Jump delay 5 — the ancient teleports run one tick longer than the
other books (RuneLite duration column: 5 vs 4).
"""

from content.skills.magic.magic_defs import BookFx, SpellTeleport

__all__ = ["FX", "HOME", "STUBS", "TELEPORTS"]

FX = BookFx(anim=1979, spotanim=392, spotanim_height=0, jump_delay=5)

# Edgeville Home Teleport — no runes, 0 xp, 5-stage choreography.
HOME = SpellTeleport("01_zaros_home_tele", 3087, 3504)

TELEPORTS = (
    SpellTeleport("54_paddewwa_teleport", 3097, 9881),   # Edgeville dungeon
    SpellTeleport("60_senntisten_teleport", 3320, 3337),  # Digsite
    SpellTeleport("66_kharyllyl_teleport", 3494, 3473),   # Canifis
    SpellTeleport("72_lassar_teleport", 3004, 3470),      # Ice Mountain
    SpellTeleport("78_dareeyak_teleport", 2968, 3696),    # W. Ruins (wildy)
    SpellTeleport("84_carrallagar_teleport", 3158, 3666),  # Graveyard of
                                                           # Shadows (wildy)
    SpellTeleport("90_annakarl_teleport", 3288, 3888),    # Demonic Ruins
                                                           # (wildy)
    SpellTeleport("96_ghorrock_teleport", 2976, 3875),    # Frozen Waste
                                                           # Plateau (wildy)
)

# Teleport to Target (placeholder_caveorb4dot) is the SAME obj in all
# four book enums — its stub is registered once, from standard_defs.
STUBS = (
    ("ancient_minigame_teleport",
     "Minigame teleports aren't implemented on this server yet."),
)
