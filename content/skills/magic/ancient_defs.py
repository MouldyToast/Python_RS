from content.skills.magic.magic_defs import BookFx, SpellTeleport

__all__ = ["FX", "HOME", "STUBS", "TELEPORTS"]

FX = BookFx(anim=1979, spotanim=392, spotanim_height=0, jump_delay=5)

HOME = SpellTeleport("01_zaros_home_tele", 3087, 3504, landing_radius=0)

TELEPORTS = (
    SpellTeleport("54_paddewwa_teleport", 3097, 9881),
    SpellTeleport("60_senntisten_teleport", 3320, 3337),
    SpellTeleport("66_kharyllyl_teleport", 3494, 3473),
    SpellTeleport("72_lassar_teleport", 3004, 3470),
    SpellTeleport("78_dareeyak_teleport", 2968, 3696),
    SpellTeleport("84_carrallagar_teleport", 3158, 3666),
    SpellTeleport("90_annakarl_teleport", 3288, 3888),
    SpellTeleport("96_ghorrock_teleport", 2976, 3875),
)

STUBS = (
    ("ancient_minigame_teleport",
     "Minigame teleports aren't implemented on this server yet."),
)
