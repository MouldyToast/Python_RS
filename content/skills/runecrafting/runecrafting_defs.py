"""
content/skills/runecrafting/runecrafting_defs.py — the Runecrafting
tables.

PURE DATA. No logic, no engine imports — same discipline as
woodcutting_defs / mining_defs, so the table can be reviewed against
the wiki without reading any code.

Ported from OpenRune-Server or-cache tables/skills/runecrafting/
(Alters.kt, RunecraftRune.kt, Tiara.kt) with three fidelity
corrections, all wiki-verified:

  1. XP is the LIVE per-essence value, not OpenRune's floored int
     (mind 5.5 not 5, astral 8.7 not 9, blood 10.5 not 10, ...).
  2. Astral's x2-at-82 multiplier is present. OpenRune's
     getBonusMultiplier simply omits astral — the live game has it.
  3. Bonus runes give NO extra XP (wiki: "crafting multiple runes per
     essence does not affect experience"). OpenRune multiplies XP by
     the rune multiplier; the plugin here awards xp * essence only.

Every loc/obj sym below was machine-checked against rev-239
osrs-dumps: symbols/loc.sym, symbols/obj.sym, config/dump.loc. All
resolve; zero missing. The varbit ids are hardcoded VERIFIED values
from symbols/varbit.sym (refs.py philosophy: explicit declarations
over runtime name resolution) — note the cache order is NOT the
elemental order (law=614, nature=615, chaos=616).

THE RUINS ARE MULTILOCS in rev-239. The placed loc is the base
(`airtemple_ruined` etc.), resolved client- AND server-side through
`multivar=rc_no_tally_required_*`:
    varbit 0 -> `*_ruined_old`  (NO ops — talisman-use entry only)
    varbit 1 -> `*_ruined_new`  (op1=Enter — the tiara-worn entry)
Wrath (and the deferred blood temple) use `_0op` / `_1op` naming for
the same pair. Setting the varbit when the tiara is worn is therefore
what makes the left-click option exist at all; the dispatcher's
existing multiloc table does the rest.

Entrance/exit coordinates are OpenRune's (Alters.kt Coord values) —
the one piece of this table that cannot be checked against the cache.
They match wiki interior maps to the tile where spot-checked.

DEFERRED LAYERS (deliberately not modelled — the framework-correctness
over cosmetic-completeness rule):
  * Ourania altar (random runes; `rc_zmi_dungeon_cracked_center_altar`
    is INERT in the plugin so it never pollutes ::skillgaps)
  * Sunfire runes — rev-239 `ralos_shrine` carries op1=Bask, not
    Craft-rune; the mechanic is not a plain altar craft
  * Essence pouches, daeyalt / guardian essence, GOTR
  * Combination runes, binding necklace, magic imbue
  * Raiments of the eye (a rune-COUNT bonus; xp_modifiers has no
    produce-count hook — same gap as forestry / prospector set bonus)
  * Blood-temple ruins entry (Sins of the Father quest gate); the
    true blood altar itself IS in the table and crafts normally
  * The Abyss
"""

from dataclasses import dataclass

# ── essence ────────────────────────────────────────────────────────
# Cache sym names (obj.sym): blankrune 1436, blankrune_high 7936,
# bigblankrune 7938. The _high/_big naming is Jagex's own.
RUNE_ESSENCE = "blankrune"            # rune essence
PURE_ESSENCE = "blankrune_high"       # pure essence
DARK_ESSENCE = "bigblankrune"         # dark essence fragments

# Standard-altar essence sets. Rune essence works up to Body; pure
# essence works everywhere. Dark fragments are Arceuus-only.
_RUNE_OR_PURE = (RUNE_ESSENCE, PURE_ESSENCE)
_PURE_ONLY = (PURE_ESSENCE,)
_DARK_ONLY = (DARK_ESSENCE,)

# The plain (unenchanted) tiara used at an altar with the matching
# talisman to craft the enchanted tiara. obj 5525.
PLAIN_TIARA = "tiara"

# Capes that bypass the tiara requirement for ruins entry (the varbit
# is forced to 1 while one is worn). OpenRune's three; the ~30
# skillcape_max_* cosmetic variants are out of scope.
RC_CAPES = ("skillcape_runecrafting",
            "skillcape_runecrafting_trimmed",
            "skillcape_max")


@dataclass(frozen=True)
class RuneAltar:
    """One craftable altar.

    essence     obj syms accepted, checked/consumed in listed order.
    mult_div    bonus-rune divisor: runes = ess * (level//div + 1).
                None = always 1 rune per essence (law and above).
    ruins       every loc id the outside ruins can present as — the
                multiloc BASE plus both variants. loc_u (talisman /
                tiara used on the ruins) is registered on all of
                them, because OPLOCT arrives with the base id but the
                dispatcher may resolve it to either variant.
    ruins_enter the variant carrying op1=Enter (the varbit==1 form).
    varbit      rc_no_tally_required_* id, VERIFIED per-field below.
    entrance    (x, z) telejump target inside the altar plane.
    exit        (x, z) telejump target outside, by the ruins.
    tiara_xp    XP for binding talisman+tiara at this altar.

    Altars without ruins wiring (astral, the three blood/soul altars)
    leave the entry fields at their None/() defaults — they are
    walk-up locs, or their entry is quest content (deferred).
    """
    name: str                 # message text: "air rune" -> "air runes"
    altar: str                # loc sym carrying Craft-rune / Bind
    level: int
    xp: float                 # per ESSENCE consumed (wiki value)
    product: str              # obj sym of the rune
    essence: tuple = _PURE_ONLY
    mult_div: int = None
    ruins: tuple = ()
    ruins_enter: str = None
    exit_portal: str = None
    talisman: str = None
    tiara: str = None
    varbit: int = None
    entrance: tuple = None
    exit: tuple = None
    tiara_xp: float = 0.0


def _ruins(prefix, old="_old", new="_new"):
    """(base, varbit-0 variant, varbit-1 variant) sym triple."""
    return (prefix, prefix + old, prefix + new)


# ── the altars ─────────────────────────────────────────────────────
# Levels / XP / multiplier divisors: wiki. Locs / talismans / tiaras:
# rev-239 cache. Entrance/exit coords: OpenRune Alters.kt.
ALTARS = [
    RuneAltar(
        name="air rune", altar="air_altar", level=1, xp=5.0,
        product="airrune", essence=_RUNE_OR_PURE, mult_div=11,
        ruins=_ruins("airtemple_ruined"),
        ruins_enter="airtemple_ruined_new",
        exit_portal="airtemple_exit_portal",
        talisman="air_talisman", tiara="tiara_air",
        varbit=607,                       # rc_no_tally_required_air
        entrance=(2841, 4830), exit=(2983, 3288), tiara_xp=25.0),
    RuneAltar(
        name="mind rune", altar="mind_altar", level=2, xp=5.5,
        product="mindrune", essence=_RUNE_OR_PURE, mult_div=14,
        ruins=_ruins("mindtemple_ruined"),
        ruins_enter="mindtemple_ruined_new",
        exit_portal="mindtemple_exit_portal",
        talisman="mind_talisman", tiara="tiara_mind",
        varbit=608,                       # rc_no_tally_required_mind
        entrance=(2793, 4829), exit=(2980, 3511), tiara_xp=27.5),
    RuneAltar(
        name="water rune", altar="water_altar", level=5, xp=6.0,
        product="waterrune", essence=_RUNE_OR_PURE, mult_div=19,
        ruins=_ruins("watertemple_ruined"),
        ruins_enter="watertemple_ruined_new",
        exit_portal="watertemple_exit_portal",
        talisman="water_talisman", tiara="tiara_water",
        varbit=609,                       # rc_no_tally_required_water
        entrance=(2725, 4832), exit=(3182, 3162), tiara_xp=30.0),
    RuneAltar(
        name="earth rune", altar="earth_altar", level=9, xp=6.5,
        product="earthrune", essence=_RUNE_OR_PURE, mult_div=26,
        ruins=_ruins("earthtemple_ruined"),
        ruins_enter="earthtemple_ruined_new",
        exit_portal="earthtemple_exit_portal",
        talisman="earth_talisman", tiara="tiara_earth",
        varbit=610,                       # rc_no_tally_required_earth
        entrance=(2657, 4830), exit=(3302, 3477), tiara_xp=32.5),
    RuneAltar(
        name="fire rune", altar="fire_altar", level=14, xp=7.0,
        product="firerune", essence=_RUNE_OR_PURE, mult_div=35,
        ruins=_ruins("firetemple_ruined"),
        ruins_enter="firetemple_ruined_new",
        exit_portal="firetemple_exit_portal",
        talisman="fire_talisman", tiara="tiara_fire",
        varbit=611,                       # rc_no_tally_required_fire
        entrance=(2576, 4848), exit=(3310, 3252), tiara_xp=35.0),
    RuneAltar(
        name="body rune", altar="body_altar", level=20, xp=7.5,
        product="bodyrune", essence=_RUNE_OR_PURE, mult_div=46,
        ruins=_ruins("bodytemple_ruined"),
        ruins_enter="bodytemple_ruined_new",
        exit_portal="bodytemple_exit_portal",
        talisman="body_talisman", tiara="tiara_body",
        varbit=612,                       # rc_no_tally_required_body
        entrance=(2519, 4847), exit=(3050, 3442), tiara_xp=37.5),
    RuneAltar(
        name="cosmic rune", altar="cosmic_altar", level=27, xp=8.0,
        product="cosmicrune", mult_div=59,
        ruins=_ruins("cosmictemple_ruined"),
        ruins_enter="cosmictemple_ruined_new",
        exit_portal="cosmictemple_exit_portal",
        talisman="cosmic_talisman", tiara="tiara_cosmic",
        varbit=613,                       # rc_no_tally_required_cosmic
        entrance=(2142, 4813), exit=(2405, 4381), tiara_xp=40.0),
    RuneAltar(
        name="chaos rune", altar="chaos_altar", level=35, xp=8.5,
        product="chaosrune", mult_div=74,
        ruins=_ruins("chaostemple_ruined"),
        ruins_enter="chaostemple_ruined_new",
        exit_portal="chaostemple_exit_portal",
        talisman="chaos_talisman", tiara="tiara_chaos",
        varbit=616,                       # rc_no_tally_required_chaos
        entrance=(2280, 4837), exit=(3060, 3585), tiara_xp=42.5),
    RuneAltar(
        # Open-air on Lunar Isle: no ruins, no portal, no talisman.
        # x2 at 82 — the divisor OpenRune forgot.
        name="astral rune", altar="astral_altar", level=40, xp=8.7,
        product="astralrune", mult_div=82),
    RuneAltar(
        name="nature rune", altar="nature_altar", level=44, xp=9.0,
        product="naturerune", mult_div=91,
        ruins=_ruins("naturetemple_ruined"),
        ruins_enter="naturetemple_ruined_new",
        exit_portal="naturetemple_exit_portal",
        talisman="nature_talisman", tiara="tiara_nature",
        varbit=615,                       # rc_no_tally_required_nature
        entrance=(2400, 4835), exit=(2865, 3022), tiara_xp=45.0),
    RuneAltar(
        name="law rune", altar="law_altar", level=54, xp=9.5,
        product="lawrune",
        ruins=_ruins("lawtemple_ruined"),
        ruins_enter="lawtemple_ruined_new",
        exit_portal="lawtemple_exit_portal",
        talisman="law_talisman", tiara="tiara_law",
        varbit=614,                       # rc_no_tally_required_law
        entrance=(2464, 4819), exit=(2858, 3378), tiara_xp=47.5),
    RuneAltar(
        name="death rune", altar="death_altar", level=65, xp=10.0,
        product="deathrune",
        ruins=_ruins("deathtemple_ruined"),
        ruins_enter="deathtemple_ruined_new",
        exit_portal="deathtemple_exit_portal",
        talisman="death_talisman", tiara="tiara_death",
        varbit=617,                       # rc_no_tally_required_death
        entrance=(2208, 4830), exit=(1863, 4639), tiara_xp=50.0),
    RuneAltar(
        # The true (Meiyerditch) blood altar — plain Craft-rune from
        # pure essence. Its ruins entry is Sins of the Father quest
        # content: deferred, reach it with ::tele.
        name="blood rune", altar="blood_altar", level=77, xp=10.5,
        product="bloodrune"),
    RuneAltar(
        name="wrath rune", altar="wrath_altar", level=95, xp=8.0,
        product="wrathrune",
        ruins=_ruins("wrathtemple_ruined", "_0op", "_1op"),
        ruins_enter="wrathtemple_ruined_1op",
        exit_portal="wrathtemple_exit_portal",
        talisman="wrath_talisman", tiara="tiara_wrath",
        varbit=6220,                      # rc_no_tally_required_wrath
        entrance=(2335, 4826), exit=(2447, 2822), tiara_xp=52.5),
    # ── Arceuus (Zeah) — walk-up altars, op1=Bind, dark essence ──
    RuneAltar(
        name="blood rune", altar="archeus_altar_blood", level=77,
        xp=23.8, product="bloodrune", essence=_DARK_ONLY),
    RuneAltar(
        name="soul rune", altar="archeus_altar_soul", level=90,
        xp=29.7, product="soulrune", essence=_DARK_ONLY),
]
