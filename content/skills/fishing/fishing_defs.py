"""
content/skills/fishing/fishing_defs.py — the Fishing tables.

PURE DATA. No logic, no engine imports. Same contract as
woodcutting_defs.py / mining_defs.py: reviewable against the sources
without reading any code.

Neither rsmod nor OpenRune implements Fishing, so unlike Woodcutting
and Mining there is no Kotlin source table — the sources here are the
rev-239 cache dumps and the wiki's Mod Ash-derived success charts.

RATES. Every (low, high) pair below was fitted this session against
the wiki's rendered "Fishing chance" chart data (the exact per-level
curves, not the prose), verified point-for-point through the formula
in api/skills/success_rate.py — which is confirmed IDENTICAL to the
wiki's Module:Skilling success chart interpolation:

    value = floor(low*(99-lvl)/98 + high*(lvl-1)/98 + 0.5) + 1
    success chance = value / 256

Fits are exact across every unconditional chart point except:
  * shrimps (48, 228) — exact at lv1-4 on two independent charts
    (small-net and karambwanji pages); the small-net chart drifts
    ~2% above pure interpolation over lv5-14 for reasons the chart
    doesn't explain. Least consequential rate in the skill.
  * mackerel (14, 85) — the whole curve is conditional on the big
    net's junk rolls; exact on the only clean window (lv16-22, under
    casket+oyster preconditioning), approximate elsewhere. BEST-FIT.

The wiki charts also prove the roll ORDER: the tuna curve turns
conditional at exactly 50 (swordfish's level) — each fish is rolled
separately, highest requirement first, first success wins. The plugin
sorts each method's fish descending by level for this reason.

CYCLE. A catch roll every 5 ticks, ALL methods — wiki (Raw pike page,
Mod Ash 28 Oct 2022; Tick manipulation page: "Barbarian fishing and
fly fishing are both normally a 5-tick action"). The famous "3-tick
barb" is manual tick manipulation, not the natural cycle. Skipped
detail: the 1/5 chance of a 6-tick interval with a doubled cast anim
(pike page) — cosmetic jitter.

XP. Verified per-fish from wiki item-page infoboxes this session.
Corrections vs the Zenyte reference implementation: anglerfish 120
(not 123), lava eel 60 (not 30), sacred eel 105 (not 107), slimy eel
is SPOT-DEPENDENT — 80 xp at the Lumbridge Swamp Caves spots, 65 xp
at the Mort Myre swamp spots (two infoboxes on its wiki page), hence
two rows below.

SYMS. Every npc/obj sym below was machine-checked against rev-239
osrs-dumps symbols/npc.sym and symbols/obj.sym — zero missing. NOTE
the id quirk found this session: the `// <id>` comments in
config/dump.npc / dump.obj run +1 relative to the canonical ids in
symbols/*.sym; the resolver loads symbols/*.sym, so syms here resolve
to canonical ids (raw_shrimp -> 317, net -> 303, saltfish -> 1532).

SPOT FAMILIES (rev-239 dump.npc sweep, op slots verified per npc):
    saltfish    op1 Small Net/Net  op3 Bait     shrimps+anch / sard+herring
    freshfish   op1 Lure           op3 Bait     trout+salmon / pike
    rarefish    op1 Cage           op3 Harpoon  lobster / tuna+swordfish
    memberfish  op1 Big Net or Net op3 Harpoon  mackerel+cod+bass / shark
    (the Net-op1 memberfish variants — 0_40_53, 0_18_57, 0_19_58,
     0_18_58, 0_35_44, plus 0_37_59_tuna — are the same big-net class;
     their "Net" still requires the big fishing net, per the wiki's
     Jatizso/Lunar big-net locations and the Zenyte precedent)
    swan_fishingspot  op1 Net op3 Harpoon   monkfish / tuna+swordfish
    cavefish    op1 Small Net      op3 Bait     frog spawn / slimy+cave eel
    slimey_eel  op1 Bait                        slimy eel (Mort Myre)
    karambwanji op1 Net;  karambwan op1 Fish (vessel + raw karambwanji)
    brut        op1 Use-rod                     leaping trout/salmon/sturgeon
    lavafish / morulrek eels / snakeboss / piscariliusfish  op1 Bait
    crabs       op1 Cage                        dark crab (dark bait)

Deliberately NOT in the table (will surface via ::skillgaps):
minnows (7730-3, stackable + exchange system), Tempoross, Camdozaal,
lanternfish (Varlamore squid), aldarin_special_fishing, the sailing
shoal (15383), and quest/tutorial spots (0_41_53_* Fishing Contest,
deal_squid, fairy2_fakefish, tut2/newbie). Content layers deferred
with them: heron pet, clue bottles, big-fish 1/1000-1/5000 rolls, big
net junk (caskets/seaweed/boots), anglers outfit washing ashore,
infernal harpoon incineration, the dragon+/crystal harpoon shark-rate
boosts (dragon (3,48), crystal (3,54) — base (3,40) used for all
harpoons), and the Fishing Guild's invisible +7.

ANIMS. Verified one-for-one against rsmod .data/symbols/seq.sym:
618 human_harpoon, 619 human_lobster, 620 human_largenet,
621 human_smallnet, 622 human_fishing_casting (bait rod),
623 human_fish_onspot (fly rod), 1193 human_octopus_pot (karambwan
vessel), 5108 human_harpoon_barbed, 7401 human_harpoon_dragon,
7402 human_harpoon_infernal, 8336 human_harpoon_crystal,
9349 human_fishing_casting_brut (barbarian rod — NOT 623, which the
Zenyte reference wrongly uses), 8188/8189/8190 pearl rod variants.
The oily rod has no named seq — 622 assumed (casting; cosmetic).

TOOL LEVELS. crystal_harpoon carries param_23=71 in dump.obj and is
read from the cache at registration, exactly like the pickaxes.
dragon/infernal harpoons carry NO param_23 despite their 61
requirement — explicit `level=61` overrides below (the Woodcutting
blessed-axe precedent).
"""

from dataclasses import dataclass

__all__ = ["Fish", "FishTool", "Method", "Spot", "SPOTS", "FISH_CYCLE"]

# A catch roll every 5 ticks, all methods (see header).
FISH_CYCLE = 5


@dataclass(frozen=True)
class Fish:
    product: str            # obj sym
    name: str               # display name for catch/level messages
    level: int              # Fishing requirement
    xp: float               # Fishing xp per catch (wiki units)
    low: int                # statrandom weight at level 1
    high: int               # statrandom weight at level 99
    plural: bool = False    # "You catch some x." vs "You catch a x."
    str_agi_level: int = 0  # barbarian: Agility AND Strength gate
    str_agi_xp: float = 0.0  # barbarian: bonus xp in EACH of Agi+Str


@dataclass(frozen=True)
class FishTool:
    sym: str                # obj sym
    anim: int               # rev-239 seq id (rsmod seq.sym names above)
    level: int = 1          # explicit Fishing req; raised by obj
                            # param_23 at registration when present


@dataclass(frozen=True)
class Method:
    verbs: tuple            # op texts that select this method
    action: str             # verb word for the level-gate message
    tool_name: str          # basic tool's display name (tool message)
    tools: tuple            # FishTool, best-first
    fish: tuple             # Fish (plugin re-sorts descending by level)
    attempt: str            # first-cast filtered message
    bait: tuple = ()        # obj syms; ONE consumed per catch, first
                            # held wins (order below = consume order)
    bait_msg: str = ""      # shown when no bait held
    count_scaling: bool = False  # karambwanji: 1 + level//5 per catch


@dataclass(frozen=True)
class Spot:
    npcs: tuple             # npc syms
    methods: tuple          # Method — matched to op slots per npc at
                            # registration via the cache's op texts


# ── fish ───────────────────────────────────────────────────────────
# (product sym, name, level, xp, low, high [, plural] [, barb])
SHRIMPS = Fish("raw_shrimp", "shrimps", 1, 10, 48, 228, plural=True)
SARDINE = Fish("raw_sardine", "sardine", 5, 20, 32, 192)
KARAMBWANJI = Fish("tbwt_raw_karambwanji", "karambwanji", 5, 5,
                   100, 250, plural=True)
HERRING = Fish("raw_herring", "herring", 10, 30, 24, 128)
ANCHOVIES = Fish("raw_anchovies", "anchovies", 15, 40, 24, 128,
                 plural=True)
MACKEREL = Fish("raw_mackerel", "mackerel", 16, 20, 14, 85)  # BEST-FIT
TROUT = Fish("raw_trout", "trout", 20, 50, 32, 192)
COD = Fish("raw_cod", "cod", 23, 45, 4, 55)
PIKE = Fish("raw_pike", "pike", 25, 60, 16, 96)
SLIMY_EEL_CAVE = Fish("mort_slimey_eel", "slimy eel", 28, 80, 9, 82)
SLIMY_EEL_SWAMP = Fish("mort_slimey_eel", "slimy eel", 28, 65, 9, 82)
SALMON = Fish("raw_salmon", "salmon", 30, 70, 16, 96)
FROG_SPAWN = Fish("giant_frogspawn", "frog spawn", 33, 75, 16, 96,
                  plural=True)
TUNA = Fish("raw_tuna", "tuna", 35, 80, 8, 64)
CAVE_EEL = Fish("raw_cave_eel", "cave eel", 38, 80, 10, 80)
LOBSTER = Fish("raw_lobster", "lobster", 40, 90, 6, 95)
BASS = Fish("raw_bass", "bass", 46, 100, 3, 40)
LEAPING_TROUT = Fish("brut_spawning_trout", "leaping trout", 48, 50,
                     32, 192, str_agi_level=15, str_agi_xp=5)
SWORDFISH = Fish("raw_swordfish", "swordfish", 50, 100, 4, 48)
LAVA_EEL = Fish("raw_lava_eel", "lava eel", 53, 60, 16, 96)
LEAPING_SALMON = Fish("brut_spawning_salmon", "leaping salmon", 58, 70,
                      16, 96, str_agi_level=30, str_agi_xp=6)
MONKFISH = Fish("raw_monkfish", "monkfish", 62, 120, 48, 90)
KARAMBWAN = Fish("tbwt_raw_karambwan", "karambwan", 65, 50, 5, 160)
LEAPING_STURGEON = Fish("brut_sturgeon", "leaping sturgeon", 70, 80,
                        8, 64, str_agi_level=45, str_agi_xp=7)
SHARK = Fish("raw_shark", "shark", 76, 110, 3, 40)
INFERNAL_EEL = Fish("infernal_eel", "infernal eel", 80, 95, 30, 93)
ANGLERFISH = Fish("raw_anglerfish", "anglerfish", 82, 120, 3, 36)
DARK_CRAB = Fish("raw_dark_crab", "dark crab", 85, 130, 2, 40)
SACRED_EEL = Fish("snakeboss_eel", "sacred eel", 87, 105, 0, 60)

# ── tools (best-first within each family) ──────────────────────────
SMALL_NET = (FishTool("net", 621),)
BIG_NET = (FishTool("big_net", 620),)
ROD = (FishTool("fishingrod_pearl", 8188),
       FishTool("fishing_rod", 622))
FLY_ROD = (FishTool("fishingrod_pearl_fly", 8189),
           FishTool("fly_fishing_rod", 623))
OILY_ROD = (FishTool("fishingrod_pearl_oily", 622),
            FishTool("oily_fishing_rod", 622))
HARPOONS = (FishTool("crystal_harpoon", 8336),        # param_23=71
            FishTool("infernal_harpoon", 7402, level=61),
            FishTool("infernal_harpoon_empty", 7402, level=61),
            FishTool("dragon_harpoon", 7401, level=61),
            FishTool("hunting_barbed_harpoon", 5108),
            FishTool("harpoon", 618))
BARB_ROD = (FishTool("fishingrod_pearl_brut", 8190),
            FishTool("brut_fishing_rod", 9349))
LOBSTER_POT = (FishTool("lobster_pot", 619),)
VESSEL = (FishTool("tbwt_karambwan_vessel_loaded_with_karambwanji", 1193),
          FishTool("tbwt_karambwan_vessel", 1193))

# ── methods ────────────────────────────────────────────────────────
SALT_NET = Method(
    verbs=("Small Net", "Net"), action="net",
    tool_name="small fishing net", tools=SMALL_NET,
    fish=(SHRIMPS, ANCHOVIES),
    attempt="You cast out your net...")
SALT_BAIT = Method(
    verbs=("Bait",), action="bait",
    tool_name="fishing rod", tools=ROD,
    fish=(SARDINE, HERRING),
    attempt="You cast out your line...",
    bait=("fishing_bait",),
    bait_msg="You don't have any fishing bait.")
FRESH_LURE = Method(
    verbs=("Lure",), action="lure",
    tool_name="fly fishing rod", tools=FLY_ROD,
    fish=(TROUT, SALMON),
    attempt="You cast out your line...",
    bait=("feather",),
    bait_msg="You don't have any feathers.")
FRESH_BAIT = Method(
    verbs=("Bait",), action="bait",
    tool_name="fishing rod", tools=ROD,
    fish=(PIKE,),
    attempt="You cast out your line...",
    bait=("fishing_bait",),
    bait_msg="You don't have any fishing bait.")
CAGE_LOBSTER = Method(
    verbs=("Cage",), action="cage",
    tool_name="lobster pot", tools=LOBSTER_POT,
    fish=(LOBSTER,),
    attempt="You attempt to catch a lobster.")
HARPOON_TS = Method(
    verbs=("Harpoon",), action="harpoon",
    tool_name="harpoon", tools=HARPOONS,
    fish=(TUNA, SWORDFISH),
    attempt="You start harpooning fish.")
BIG_NET_FISH = Method(
    verbs=("Big Net", "Net"), action="net",
    tool_name="big fishing net", tools=BIG_NET,
    fish=(MACKEREL, COD, BASS),
    attempt="You cast out your net...")
HARPOON_SHARK = Method(
    verbs=("Harpoon",), action="harpoon",
    tool_name="harpoon", tools=HARPOONS,
    fish=(SHARK,),
    attempt="You start harpooning fish.")
MONK_NET = Method(
    verbs=("Net",), action="net",
    tool_name="small fishing net", tools=SMALL_NET,
    fish=(MONKFISH,),
    attempt="You cast out your net...")
CAVE_NET = Method(
    verbs=("Small Net", "Net"), action="net",
    tool_name="small fishing net", tools=SMALL_NET,
    fish=(FROG_SPAWN,),
    attempt="You cast out your net...")
CAVE_BAIT = Method(
    verbs=("Bait",), action="bait",
    tool_name="fishing rod", tools=ROD,
    fish=(SLIMY_EEL_CAVE, CAVE_EEL),
    attempt="You cast out your line...",
    bait=("fishing_bait",),
    bait_msg="You don't have any fishing bait.")
SWAMP_BAIT = Method(
    verbs=("Bait",), action="bait",
    tool_name="fishing rod", tools=ROD,
    fish=(SLIMY_EEL_SWAMP,),
    attempt="You cast out your line...",
    bait=("fishing_bait",),
    bait_msg="You don't have any fishing bait.")
KARAMBWANJI_NET = Method(
    verbs=("Net",), action="net",
    tool_name="small fishing net", tools=SMALL_NET,
    fish=(KARAMBWANJI,),
    attempt="You cast out your net...",
    count_scaling=True)
KARAMBWAN_FISH = Method(
    verbs=("Fish",), action="catch",
    tool_name="karambwan vessel", tools=VESSEL,
    fish=(KARAMBWAN,),
    attempt="You attempt to catch a karambwan.",
    bait=("tbwt_raw_karambwanji",),
    bait_msg="You don't have any raw karambwanji to use as bait.")
BARBARIAN_ROD = Method(
    verbs=("Use-rod",), action="catch",
    tool_name="barbarian rod", tools=BARB_ROD,
    fish=(LEAPING_TROUT, LEAPING_SALMON, LEAPING_STURGEON),
    attempt="You cast out your line...",
    bait=("feather", "fishing_bait", "brut_roe", "brut_caviar",
          "brut_fish_cuts"),
    bait_msg="You don't have any feathers, fishing bait, roe, caviar "
             "or fish offcuts.")
LAVA_BAIT = Method(
    verbs=("Bait",), action="bait",
    tool_name="oily fishing rod", tools=OILY_ROD,
    fish=(LAVA_EEL,),
    attempt="You cast out your line...",
    bait=("fishing_bait",),
    bait_msg="You don't have any fishing bait.")
INFERNAL_BAIT = Method(
    verbs=("Bait",), action="bait",
    tool_name="oily fishing rod", tools=OILY_ROD,
    fish=(INFERNAL_EEL,),
    attempt="You cast out your line...",
    bait=("fishing_bait",),
    bait_msg="You don't have any fishing bait.")
SACRED_BAIT = Method(
    verbs=("Bait",), action="bait",
    tool_name="fishing rod", tools=ROD,
    fish=(SACRED_EEL,),
    attempt="You cast out your line...",
    bait=("fishing_bait",),
    bait_msg="You don't have any fishing bait.")
ANGLER_BAIT = Method(
    verbs=("Bait",), action="bait",
    tool_name="fishing rod", tools=ROD,
    fish=(ANGLERFISH,),
    attempt="You cast out your line...",
    bait=("piscarilius_sandworms",),
    bait_msg="You don't have any sandworms.")
CRAB_CAGE = Method(
    verbs=("Cage",), action="cage",
    tool_name="lobster pot", tools=LOBSTER_POT,
    fish=(DARK_CRAB,),
    attempt="You attempt to catch a crab.",
    bait=("wilderness_fishing_bait",),
    bait_msg="You don't have any dark fishing bait.")

# ── spots ──────────────────────────────────────────────────────────
# Sym lists are the complete rev-239 dump.npc sweep per family (op
# slots verified per npc; see header for the sweep method).

_SALTFISH = (
    "saltfish",
    "0_20_46_saltfish", "0_20_47_saltfish", "0_21_46_saltfish",
    "0_23_53_saltfish", "0_24_51_saltfish", "0_24_53_saltfish",
    "0_26_54_saltfish", "0_27_46_saltfish", "0_27_59_saltfish",
    "0_28_56_saltfish", "0_33_43_saltfish", "0_39_44_saltfish",
    "0_39_55_saltfish", "0_41_57_saltfish", "0_43_51_saltfish",
    "0_44_52_saltfish", "0_44_53_saltfish", "0_45_49_saltfish",
    "0_46_49_saltfish", "0_47_46_saltfish", "0_47_57_saltfish",
    "0_48_50_saltfish", "0_50_49_saltfish", "0_51_49_saltfish",
)

_FRESHFISH = (
    "freshfish",
    "0_19_48_freshfish", "0_19_53_freshfish", "0_19_57_freshfish",
    "0_20_52_freshfish", "0_20_152_freshfish", "0_21_51_freshfish",
    "0_22_52_freshfish", "0_24_49_freshfish", "0_24_55_freshfish",
    "0_25_50_freshfish", "0_25_55_freshfish", "0_26_56_freshfish",
    "0_26_57_freshfish", "0_34_50_freshfish", "0_35_50_freshfish",
    "0_37_53_freshfish", "0_38_49_freshfish", "0_39_53_freshfish",
    "0_40_52_freshfish", "0_41_73_freshfish", "0_42_55_freshfish",
    "0_44_46_freshfish", "0_44_52_freshfish", "0_48_53_freshfish",
    "0_49_38_freshfish", "0_50_37_freshfish", "0_50_50_freshfish",
    "0_52_149_freshfish",
)

_RAREFISH = (
    "rarefish", "52_59_rarefish", "0_37_59_lobster",
    "0_21_44_rarefish", "0_23_53_rarefish", "0_24_43_rarefish",
    "0_24_46_rarefish", "0_26_54_rarefish", "0_27_59_rarefish",
    "0_28_56_rarefish", "0_29_46_rarefish", "0_32_49_rarefish",
    "0_33_52_rarefish", "0_33_55_rarefish", "0_34_53_rarefish",
    "0_35_46_rarefish", "0_38_42_rarefish", "0_38_45_rarefish",
    "0_40_53_rarefish", "0_40_60_rarefish", "0_41_57_rarefish",
    "0_44_53_rarefish", "0_45_49_rarefish", "0_49_39_rarefish",
    "0_49_43_rarefish", "0_51_37_rarefish",
)

# Big Net op1 AND Net op1 variants — one big-net class (see header).
_MEMBERFISH = (
    "memberfish", "0_37_59_tuna",
    "0_18_43_memberfish", "0_18_57_memberfish", "0_18_58_memberfish",
    "0_19_49_memberfish", "0_19_58_memberfish", "0_23_53_memberfish",
    "0_24_43_memberfish", "0_24_46_memberfish", "0_24_51_memberfish",
    "0_26_54_memberfish", "0_27_46_memberfish", "0_28_56_memberfish",
    "0_29_53_memberfish", "0_33_51_memberfish", "0_33_52_memberfish",
    "0_33_55_memberfish", "0_34_53_memberfish", "0_35_44_memberfish",
    "0_38_42_memberfish", "0_40_53_memberfish", "0_41_57_memberfish",
    "0_42_42_memberfish", "0_43_42_memberfish", "0_44_53_memberfish",
    "0_47_41_memberfish", "0_49_37_memberfish", "0_50_38_memberfish",
    "0_54_49_memberfish", "0_55_49_memberfish",
)

_CAVEFISH = (
    "0_42_81_cavefish_east", "0_42_81_cavefish_west",
    "0_45_90_cavefish", "0_49_149_cavefish", "0_50_149_cavefish",
)

_SLIMEY_EEL = (
    "0_53_51_slimey_eel", "0_53_53_slimey_eel", "0_54_53_slimey_eel",
)

_BRUT = ("0_39_54_brut_fishing_spot", "0_19_55_brut_fishing_spot")

_LAVA = ("0_45_152_lavafish", "0_47_59_lavafish", "0_42_138_lavafish")

SPOTS = (
    Spot(_SALTFISH, (SALT_NET, SALT_BAIT)),
    Spot(_FRESHFISH, (FRESH_LURE, FRESH_BAIT)),
    Spot(_RAREFISH, (CAGE_LOBSTER, HARPOON_TS)),
    Spot(_MEMBERFISH, (BIG_NET_FISH, HARPOON_SHARK)),
    Spot(("swan_fishingspot",), (MONK_NET, HARPOON_TS)),
    Spot(_CAVEFISH, (CAVE_NET, CAVE_BAIT)),
    Spot(_SLIMEY_EEL, (SWAMP_BAIT,)),
    Spot(("0_43_47_karambwanji", "general_karambwanji"),
         (KARAMBWANJI_NET,)),
    Spot(("0_45_48_karambwan", "general_karambwan", "lubufu_karambwan"),
         (KARAMBWAN_FISH,)),
    Spot(_BRUT, (BARBARIAN_ROD,)),
    Spot(_LAVA, (LAVA_BAIT,)),
    Spot(("morulrek_eels_fishingspot",), (INFERNAL_BAIT,)),
    Spot(("snakeboss_fishingspot",), (SACRED_BAIT,)),
    Spot(("piscariliusfish",), (ANGLER_BAIT,)),
    Spot(("52_59_crabs", "49_61_crabs"), (CRAB_CAGE,)),
)
