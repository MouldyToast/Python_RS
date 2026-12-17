from api.config import refs
from content.skills.magic.magic_defs import BookFx, SpellTeleport

__all__ = ["FX", "HOME", "STUBS", "TELEPORTS"]

FX = BookFx(anim=3865, spotanim=1296, spotanim_height=0, jump_delay=4)

# Arceuus Home Teleport — no runes, 0 xp, 5-stage choreography.
HOME = SpellTeleport("deadman_level99_lamp", 1700, 3882)

TELEPORTS = (
    SpellTeleport("br_mithril_platebody", 1632, 3837),    # Arceuus Library  6
    SpellTeleport("br_mithril_platelegs", 3109, 3351),    # Draynor Manor   17
    SpellTeleport("23_teleport_battlefront", 1347, 3740),  # Battlefront    23
    SpellTeleport("br_greendhide_body", 2979, 3510),      # Mind Altar      28
    SpellTeleport("poh_guide_guildtrophy", 3221, 3218),   # Respawn         34
    SpellTeleport("br_greendhide_chaps", 3433, 3459),     # Salve Graveyard 40
    SpellTeleport("br_moonclan_body", 3548, 3529),        # Fenkenstrain's  48
    SpellTeleport("br_moonclan_legs", 2500, 3290),        # West Ardougne   61
    SpellTeleport("br_xeric_body", 3797, 2866),           # Harmony Island  65
    SpellTeleport("br_xeric_legs", 2981, 3762),           # Cemetery        71
    SpellTeleport("br_air_staff", 3564, 3315),            # Barrows         83
    SpellTeleport("br_dragon_helm", 2771, 9102),          # Ape Atoll dung. 90
)

# Teleport to Target (placeholder_caveorb4dot) is the SAME obj in all
# four book enums — its stub is registered once, from standard_defs.
STUBS = (
    ("arceuus_minigame_teleport",
     "Minigame teleports aren't implemented on this server yet."),
)


OFFERING_LIMIT = 3
OFFERING_XP_MULTIPLIER = 3
OFFERING_COOLDOWN_TICKS = 10
OFFERING_ANIM = 8975
DEMONIC_OFFERING_GFX = 1871
DEMONIC_OFFERING_SOUND = 5051
SINISTER_OFFERING_GFX = 1872
SINISTER_OFFERING_SOUND = 5033

# ── Degrime ───────────────────────────────────────────────────────
# 2-stage cast: prepare anim (8981) for 4 ticks, then cast anim
# (8980) + gfx (1885) + sound (5052) at tick 4. Cleans ALL grimy
# herbs in inventory. Awards half herblore xp per herb.
DEGRIME_PREPARE_ANIM = 8981      # human_prepare_degrime
DEGRIME_CAST_ANIM = 8980         # human_spellcast_degrime
DEGRIME_GFX = 1885               # degrime_cast_spotanim
DEGRIME_SOUND = 5052
DEGRIME_PREPARE_TICKS = 4        # ticks before the actual cast

# ── Vile Vigour ───────────────────────────────────────────────────
# Drains prayer points → restores run energy 1:1 (up to 100).
# 17-tick cooldown (10 seconds). Varbit 12292.
VILE_VIGOUR_ANIM = 8978          # human_cast_vilevigour
VILE_VIGOUR_GFX = 1876           # vile_vigour_cast_spotanim
VILE_VIGOUR_SOUND = 5049
VILE_VIGOUR_COOLDOWN_VARBIT = refs.varbits.arceuus_vile_vigour_cooldown  # arceuus_vile_vigour_cooldown
VILE_VIGOUR_COOLDOWN_TICKS = 17  # Zenyte schedule(16)

# ── Shadow Veil ───────────────────────────────────────────────────
# Enhances thieving for Magic-level ticks. 31-tick cooldown (30s CD
# from Zenyte schedule(30)). Varbits 12291 (cooldown), 12414 (active).
SHADOW_VEIL_ANIM = 8979          # human_spellcast_shadowveil
SHADOW_VEIL_GFX = 1881           # shadow_veil_cast_spotanim
SHADOW_VEIL_SOUND = 5032
SHADOW_VEIL_COOLDOWN_VARBIT = refs.varbits.arceuus_shadow_veil_cooldown  # arceuus_shadow_veil_cooldown
SHADOW_VEIL_ACTIVE_VARBIT = refs.varbits.arceuus_shadow_veil_active    # arceuus_shadow_veil_active
SHADOW_VEIL_COOLDOWN_TICKS = 31

# ── Dark Lure ─────────────────────────────────────────────────────
# Cast on NPC to force aggro. This is a combat spell effect, not a
# self-cast — hooks into the demonbane/grasp attack system via
# SpellEffect. Varbit 12289 (cooldown), 17-tick CD.
# DEFERRED to M7 (SpellEffect system integration).
DARK_LURE_COOLDOWN_VARBIT = refs.varbits.arceuus_dark_lure_cooldown

# ── Mark of Darkness ──────────────────────────────────────────────
# Cast on NPC (OPNPCT). Sets a flag that boosts arceuus combat
# spells against the target. Duration = caster's Magic level ticks.
# Already registered as a combat spell via the allspells fix.
# DEFERRED to M7 (combat spell effect integration).

# ── Ward of Arceuus ──────────────────────────────────────────────
# Self-cast defensive buff against arceuus magic. Duration = Magic
# level ticks. 51-tick cooldown. Varbit 12293.
WARD_ANIM = 8970                 # human_cast_selfimbue
WARD_GFX = 1851                  # ward_of_arceuus_cast_spotanim
WARD_SOUND = 5044
WARD_COOLDOWN_VARBIT = refs.varbits.arceuus_ward_cooldown     # arceuus_ward_cooldown
WARD_COOLDOWN_TICKS = 51

# ── Lesser Corruption ─────────────────────────────────────────────
# Self-cast combat buff: 33% chance next hit applies corruption
# (prayer drain + damage over time on target). 51-tick cooldown.
# Varbit 12288 (cooldown), 12136 (corruption type: 1=lesser, 2=greater).
LESSER_CORR_ANIM = 8977          # human_spellcast_demonbane
LESSER_CORR_GFX = 1877           # lesser_corruption_cast_spotanim
LESSER_CORR_SOUND = 5037
CORRUPTION_COOLDOWN_VARBIT = refs.varbits.arceuus_corruption_cooldown  # arceuus_corruption_cooldown
CORRUPTION_TYPE_VARBIT = refs.varbits.arceuus_corruption      # arceuus_corruption
CORRUPTION_COOLDOWN_TICKS = 51

# ── Greater Corruption ────────────────────────────────────────────
# Same as lesser but 66% proc chance.
GREATER_CORR_ANIM = 8977
GREATER_CORR_GFX = 1878          # greater_corruption_cast_spotanim
GREATER_CORR_SOUND = 5045

# ── Death Charge ──────────────────────────────────────────────────
# Self-cast: on next NPC kill, restore 15% spec. Duration = Magic
# level ticks. 101-tick cooldown. Varbits 12138 (CD), 12411 (active).
DEATH_CHARGE_ANIM = 8970         # human_cast_selfimbue
DEATH_CHARGE_GFX = 1854          # death_charge_cast_spotanim
DEATH_CHARGE_SOUND = 5034
DEATH_CHARGE_COOLDOWN_VARBIT = refs.varbits.arceuus_death_charge_cooldown  # arceuus_death_charge_cooldown
DEATH_CHARGE_ACTIVE_VARBIT = refs.varbits.arceuus_death_charge_active    # arceuus_death_charge_active
DEATH_CHARGE_COOLDOWN_TICKS = 100
DEATH_CHARGE_END_GFX = 1855
DEATH_CHARGE_UPGRADED_GFX = 3288
DEATH_CHARGE_UPGRADED_END_GFX = 3289
DEATH_CHARGE_FADE_SOUND = 5056

# ── Resurrect Crops ───────────────────────────────────────────────
# Spell-on-loc (farming patch). DEFERRED — farming system dependency.