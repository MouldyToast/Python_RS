"""
content/skills/slayer/slayer_defs.py — Slayer data tables (Phase 1).

Port of OpenRune/Zenyte content/skills/slayer/{SlayerMaster,Task,
RegularTask}.java onto rev-239 cache truth.  Data-only module: no
imports from engine/api (correct layering — slayer.py owns behavior).

REV-239 VERIFICATION (osrs-dumps, all checked this sitting):
  Master NPC ids     symbols/npc.sym + config/dump.npc.  Turael /
                     Mazchna / Duradel / Nieve moved off their classic
                     ids post-While-Guthix-Sleeps:
                       Turael  13618 (401 is now tog_light_creature)
                       Mazchna 13620, Duradel 13622, Nieve 6797
                     Vannaka 403, Chaeldar 404, Krystilia 7663 and
                     Konar 8623 are unchanged.  The op-less multinpc
                     bases (13651/13652/13654/490) and the WGS variants
                     (Aya 13619, Kuradal 13623, Steve 6798) are listed
                     too — the client resolves multinpc via varbit, so
                     the server may see either id on OPNPC.
  Task ids           config/dump.dbrow table=slayer_task rows.  These
                     are the values varp 395 (slayer_target) takes.
                     Fixes vs the Zenyte source: ARAXYTES 4 -> 124,
                     VAMPYRE 109 -> 34 (109 is rune dragons).
  Varps/varbits      varp 394 slayer_count, varp 395 slayer_target,
                     varbit 4067 slayer_master (value = the number in
                     the npc sym, e.g. slayer_master_7 = Krystilia = 7;
                     confirmed by [proc,helper_slayer_streak] checking
                     %slayer_master = 7 for the wilderness streak),
                     varbit 4068 slayer_points (17 bits, cap 131071),
                     varbit 4069 slayer_tasks_completed (14 bits),
                     varbit 5617 slayer_wilderness_tasks_completed.
  Master ops         dump.npc: op1=Talk-to, op3=Assignment, op4=Trade,
                     op5=Rewards on every master.
  Items              slayer_gem 4155 (iop2=Check), slayer_helm 11864,
                     black mask 8901(10)..8921, facemask 4164,
                     earmuffs 4166, nosepeg 4168, spiny helmet 4551
                     (wallbeast_spike_helmet), mirror shield 4156,
                     bag of salt 4161, rock hammer 4162, fungicide
                     7432, witchwood icon 8923, bracelet of slaughter
                     21183, expeditious bracelet 21177.
  Block costs        [proc,script823] per-master block cost (kept as
                     data for the future rewards-interface sitting;
                     Phase 1 uses the flat legacy BLOCK cost below).

PHASE 1 SCOPE NOTES (deliberate deferrals, do not "fix" silently):
  - Konar's task weights are ported (data-complete) but the master is
    inactive: her identity is area-locked tasks + brimstone keys, and
    the area system is a later sitting.  Konar-only tasks (wyrms,
    drakes, hydras) ride along inactive.
  - BOSS (98) / TZTOK_JAD (97) / TZKAL_ZUK (105) tasks are not ported:
    they need the boss-task subsystem and fight-caves/inferno area
    validation.
  - Zenyte's HALVED_QUANTITIES / DOUBLE_POINTS server QoL toggles are
    ported as constants but OFF — vanilla amounts and points.  The
    cave kraken amounts below are therefore the un-doubled OSRS values.
  - "Stop the Wyvern" / "Bigger and Badder" toggles, task storage and
    the per-master block lists (varbits 17812+) wait for the rewards
    interface sitting.
"""

from api.config import refs

__all__ = [
    "BLOCK_COST",
    "BLOCK_COST_BY_MASTER",
    "CANCEL_COST",
    "DOUBLE_POINTS",
    "FIXED_XP",
    "GEM_OBJ",
    "HALVED_QUANTITIES",
    "MASTERS",
    "POINT_CAP",
    "STREAK_CAP",
    "STREAK_MULTIPLIERS",
    "TASKS",
    "VARBIT_SLAYER_MASTER",
    "VARBIT_SLAYER_POINTS",
    "VARBIT_STREAK",
    "VARBIT_WILDY_STREAK",
    "VARP_TASK_AMOUNT",
    "VARP_TASK_TARGET",
    "WILDERNESS_BOXES",
]

# ── client state channels (rev-239) ────────────────────────────────
VARP_TASK_AMOUNT = refs.varps.slayer_count        # varp.sym slayer_count
VARP_TASK_TARGET = refs.varps.slayer_target        # varp.sym slayer_target (slayer_task db id)
VARBIT_SLAYER_MASTER = refs.varbits.slayer_master   # 4 bits — master number (see MASTERS value)
VARBIT_SLAYER_POINTS = refs.varbits.slayer_points   # 17 bits
VARBIT_STREAK = refs.varbits.slayer_tasks_completed          # 14 bits — normal completion streak
VARBIT_WILDY_STREAK = refs.varbits.slayer_wilderness_tasks_completed    # 14 bits — Krystilia completion streak
POINT_CAP = (1 << 17) - 1     # varbit 4068 capacity
STREAK_CAP = (1 << 14) - 1    # varbit 4069/5617 capacity

# ── items ──────────────────────────────────────────────────────────
GEM_OBJ = 4155                # slayer_gem — iop2=Check

# ── economy ────────────────────────────────────────────────────────
CANCEL_COST = 30              # Zenyte POINTS_REQUIRED_FOR_CANCELLATION
BLOCK_COST = 100              # Zenyte POINTS_REQUIRED_FOR_BLOCKING
# [proc,script823]: modern per-master block costs, keyed by the
# slayer_master varbit value.  Unused until the rewards UI sitting.
BLOCK_COST_BY_MASTER = {1: 40, 2: 50, 3: 60, 4: 70, 5: 100,
                        6: 90, 7: 100, 8: 80, 9: 40}
HALVED_QUANTITIES = False     # Zenyte QoL — off (vanilla)
DOUBLE_POINTS = False         # Zenyte QoL — off (vanilla)

# SlayerMaster.getMultiplier — (streak modulo, points multiplier),
# checked in order.
STREAK_MULTIPLIERS = ((1000, 50), (250, 35), (100, 25), (50, 15), (10, 5))

# ── wilderness (Krystilia kill gate) ───────────────────────────────
# (x_min, x_max, z_min, z_max) inclusive.  Surface wilderness plus the
# two underground wilderness zones with slayer targets.  Extend when
# the Wilderness sittings (W1-W5) land a real area system.
WILDERNESS_BOXES = (
    (2944, 3391, 3520, 3967),     # surface wilderness, levels 1-56
    (3174, 3253, 10057, 10135),   # revenant caves
    (3327, 3455, 10112, 10175),   # wilderness slayer cave
)

# ── fixed slayer-xp overrides (lowercase npc name) ─────────────────
# RegularTask.getExperience overrides.  Everything else awards the
# NPC's max hitpoints.
FIXED_XP = {
    "dusk": 1350.0,               # Grotesque Guardians pair total
    "alchemical hydra": 1320.0,   # phase total
    "tztok-jad": 25250.0,
    "tzkal-zuk": 101890.0,
}

# ── masters ────────────────────────────────────────────────────────
# value       -> varbit 4067 (number in the npc sym name)
# npc_ids     -> every id the server may see on OPNPC for this master:
#                (primary, WGS variant, multinpc base)
# points      -> per-task points before the streak multiplier
# active      -> Phase 1 registration flag (Konar deferred — areas)
MASTERS = {
    "turael": {
        "display": "Turael", "value": 1,
        "npc_ids": (13618, 13619, 13651),
        "slayer_req": 1, "combat_req": 3, "points": 0,
        "location": "in Burthorpe", "active": True,
    },
    "mazchna": {
        "display": "Mazchna", "value": 2,
        "npc_ids": (13620, 13653, 13652),
        "slayer_req": 1, "combat_req": 20, "points": 2,
        "location": "in Canifis", "active": True,
    },
    "vannaka": {
        "display": "Vannaka", "value": 3,
        "npc_ids": (403,),
        "slayer_req": 1, "combat_req": 40, "points": 4,
        "location": "in the Edgeville Dungeon", "active": True,
    },
    "chaeldar": {
        "display": "Chaeldar", "value": 4,
        "npc_ids": (404,),
        "slayer_req": 1, "combat_req": 70, "points": 10,
        "location": "in Zanaris", "active": True,
    },
    "duradel": {
        "display": "Duradel", "value": 5,
        "npc_ids": (13622, 13623, 13654),
        "slayer_req": 50, "combat_req": 100, "points": 15,
        "location": "in Shilo Village", "active": True,
    },
    "nieve": {
        "display": "Nieve", "value": 6,
        "npc_ids": (6797, 6798, 490),
        "slayer_req": 1, "combat_req": 85, "points": 12,
        "location": "in the Tree Gnome Stronghold", "active": True,
    },
    "krystilia": {
        "display": "Krystilia", "value": 7,
        "npc_ids": (7663,),
        "slayer_req": 1, "combat_req": 1, "points": 25,
        "location": "in Edgeville", "active": True,
    },
    "konar": {
        "display": "Konar quo Maten", "value": 8,
        "npc_ids": (8623,),
        "slayer_req": 1, "combat_req": 75, "points": 18,
        "location": "on Mount Karuulm",
        "active": False,   # deferred: area-locked tasks + brimstone keys
    },
}

# ── task table ─────────────────────────────────────────────────────
# Port of RegularTask.java with rev-239 task ids.  Per entry:
#   id           slayer_task db id -> varp 395
#   name         display, verbatim dbtable name_lowercase
#   req          slayer level requirement
#   combat       combat level requirement (skipped for Krystilia and
#                when the player disables combat checking)
#   tip          master "Got any tips?" line
#   monsters     lowercase npc-name match set (kill credit + gem)
#   monster_ids  optional explicit npc type-id matches
#   masters      {master_key: (weight, min_amount, max_amount)}
#   extended     optional ("<unlock name>", min, max) — used once the
#                unlock is owned (rewards UI sitting sells them)
#   defence_req / firemaking_req   optional predicate levels
#   unlock       optional unlock gating assignment at ALL masters
#   unlock_for   optional ("<unlock name>", (master, ...)) gating
#                assignment only at those masters
TASKS = {
    # ── Turael tier ────────────────────────────────────────────
    "banshees": {
        "id": 38, "name": "banshees", "req": 15, "combat": 20,
        "tip": "Banshees are low level tortured souls, however they "
               "should not be taken lightly. You'll need something to "
               "protect yourself from their screams.",
        "monsters": ("banshee", "twisted banshee", "screaming banshee",
                     "screaming twisted banshee"),
        "masters": {"turael": (8, 15, 50), "mazchna": (8, 40, 70),
                    "vannaka": (6, 60, 120), "chaeldar": (5, 110, 170)},
    },
    "bats": {
        "id": 8, "name": "bats", "req": 1, "combat": 5,
        "tip": "Bats are low level flappy monsters, commonly found "
               "within dark areas.",
        "monsters": ("bat", "giant bat", "albino bat", "deathwing"),
        "masters": {"turael": (7, 15, 50), "mazchna": (7, 40, 70)},
    },
    "birds": {
        "id": 5, "name": "birds", "req": 1, "combat": 0,
        "tip": "Birds can be found all across Gielinor. You should "
               "have no problems knocking them out.",
        "monsters": ("duck", "chicken", "undead chicken", "rooster",
                     "seagull", "penguin", "entrana firebird", "bird",
                     "chompy bird", "terrorbird", "mounted terrorbird",
                     "mounted terrorbird gnome", "vulture",
                     "oomlie bird", "baby roc"),
        "masters": {"turael": (6, 15, 50)},
    },
    "bears": {
        "id": 13, "name": "bears", "req": 1, "combat": 13,
        "tip": "Bears are fierce monsters found within the forests of "
               "Gielinor.",
        "monsters": ("black bear", "bear cub", "grizzly bear",
                     "grizzly bear cub", "callisto", "bear",
                     "reanimated bear", "artio"),
        "masters": {"turael": (7, 15, 50), "mazchna": (6, 40, 70),
                    "krystilia": (6, 50, 100)},
    },
    "cave_bugs": {
        "id": 63, "name": "Cave Bugs", "req": 7, "combat": 0,
        "tip": "Cave bugs are found only in the darkest, moist "
               "caverns. Thou shall not forget a light source, or thou "
               "will be bit by bugs.",
        "monsters": ("cave bug",),
        "masters": {"turael": (8, 10, 20), "mazchna": (8, 40, 70),
                    "vannaka": (7, 60, 120)},
    },
    "cave_crawlers": {
        "id": 37, "name": "cave crawlers", "req": 10, "combat": 10,
        "tip": "Cave crawlers are spiky poisonous critters. Slay them "
               "fast or they'll heal right back up.",
        "monsters": ("cave crawler", "chasm crawler"),
        "masters": {"turael": (8, 15, 20), "mazchna": (8, 40, 70),
                    "vannaka": (7, 60, 120), "chaeldar": (5, 110, 170)},
    },
    "cave_slimes": {
        "id": 62, "name": "cave slimes", "req": 17, "combat": 15,
        "tip": "Cave slime, a poisonous blob can be found in the "
               "darkest moist caverns. Beware of explosions!",
        "monsters": ("cave slime",),
        "masters": {"turael": (8, 10, 20), "mazchna": (8, 40, 70),
                    "vannaka": (7, 60, 120), "chaeldar": (6, 110, 170)},
    },
    "cows": {
        "id": 6, "name": "cows", "req": 1, "combat": 5,
        "tip": "Cows are commonly in large farms. You should have no "
               "problems defeating them.",
        "monsters": ("cow", "cow calf", "undead cow", "unicow"),
        "masters": {"turael": (8, 15, 50)},
    },
    "crawling_hands": {
        "id": 39, "name": "crawling hands", "req": 5, "combat": 0,
        "tip": "Crawling hands can only be found in the Slayer tower.",
        "monsters": ("crawling hand", "crushing hand"),
        "masters": {"turael": (8, 15, 50), "mazchna": (8, 40, 70),
                    "vannaka": (6, 60, 120)},
    },
    "desert_lizards": {
        "id": 68, "name": "lizards", "req": 22, "combat": 15,
        "tip": "Desert lizards, as their name suggests, can be found "
               "in the desert. Don't forget to bring some ice coolers.",
        "monsters": ("desert lizard", "lizard", "small lizard",
                     "sulphur lizard"),
        "masters": {"turael": (8, 15, 50), "mazchna": (8, 40, 70),
                    "vannaka": (7, 60, 120), "chaeldar": (5, 110, 170)},
    },
    "dogs": {
        "id": 22, "name": "dogs", "req": 1, "combat": 15,
        "tip": "Dogs can be found all across Gielinor. Don't take them "
               "lightly though; while they may be a man's best friend, "
               "they can become fierce predators.",
        "monsters": ("wild dog", "guard dog", "jackal", "dog",
                     "reanimated dog"),
        "masters": {"turael": (7, 15, 50), "mazchna": (7, 40, 70)},
    },
    "dwarves": {
        "id": 57, "name": "dwarves", "req": 1, "combat": 6,
        "tip": "Dwarves are characterised by their short stature. They "
               "can often be found mining rocks or drinking beer.",
        "monsters": ("dwarf", "dwarf gang member", "chaos dwarf",
                     "black guard"),
        "masters": {"turael": (7, 15, 50)},
    },
    "ghosts": {
        "id": 12, "name": "ghosts", "req": 1, "combat": 13,
        "tip": "Ghosts can be found in all haunted, dark places. You "
               "should have no trouble defeating them.",
        "monsters": ("ghost", "tortured soul"),
        "masters": {"turael": (7, 15, 50), "mazchna": (7, 40, 70)},
    },
    "goblins": {
        "id": 2, "name": "goblins", "req": 1, "combat": 0,
        "tip": "Goblins are mainly found in their village, however you "
               "may also find some clusters in other locations across "
               "Gielinor.",
        "monsters": ("goblin", "reanimated goblin", "cave goblin guard",
                     "goblin champion", "sergeant strongstack",
                     "sergeant grimspike", "sergeant steelwill"),
        "masters": {"turael": (7, 15, 50)},
    },
    "icefiends": {
        "id": 75, "name": "icefiends", "req": 1, "combat": 20,
        "tip": "Icefiends are small demons often found in icy areas. "
               "Their attacks shouldn't be underestimated, as they "
               "deal damage in an odd fashion.",
        "monsters": ("icefiend",),
        "masters": {"turael": (8, 15, 50)},
    },
    "kalphite": {
        "id": 53, "name": "kalphites", "req": 1, "combat": 15,
        "tip": "Kalphite are large bugs found within the depths of the "
               "desert. You might want to defeat them with a Keris.",
        "monsters": ("kalphite worker", "kalphite soldier",
                     "kalphite guardian", "kalphite queen",
                     "reanimated kalphite"),
        "masters": {"turael": (6, 15, 50), "mazchna": (6, 40, 70),
                    "vannaka": (7, 60, 120), "chaeldar": (11, 110, 170),
                    "nieve": (9, 120, 185), "duradel": (9, 130, 200),
                    "konar": (9, 120, 170)},
    },
    "minotaurs": {
        "id": 76, "name": "minotaurs", "req": 1, "combat": 7,
        "tip": "Minotaurs are accurate, yet weak creatures. Their high "
               "accuracy however makes up for the lack of defence.",
        "monsters": ("minotaur", "reanimated minotaur"),
        "masters": {"turael": (7, 10, 20)},
    },
    "monkeys": {
        "id": 1, "name": "monkeys", "req": 1, "combat": 0,
        "tip": "Monkeys are small creatures often found inhabiting "
               "leafy, thick jungles.",
        "monsters": ("monkey", "reanimated monkey", "monkey guard",
                     "monkey archer", "zombie monkey", "aberab",
                     "awowogei", "bonzara", "daga", "dugopul", "duke",
                     "elder guard", "hamab", "ifaba", "iwazaru",
                     "jumaane", "kikazaru", "kruk", "mizaru",
                     "monkey child", "muruwoi", "oobapohk", "padulah",
                     "solihib", "sleeping monkey", "trefaji", "tutab",
                     "uwogo", "tortured gorilla", "maniacal monkey",
                     "maniacal monkey archer", "demonic gorilla"),
        "masters": {"turael": (6, 15, 50)},
    },
    "rats": {
        "id": 3, "name": "rats", "req": 1, "combat": 0,
        "tip": "Rats are tiny animals found around cities, sewers and "
               "dungeons. You should have no problems crushing them.",
        "monsters": ("rat", "giant rat", "dungeon rat", "crypt rat",
                     "brine rat", "giant crypt rat",
                     "blessed giant rat", "angry giant rat"),
        "masters": {"turael": (7, 15, 50)},
    },
    "scorpions": {
        "id": 7, "name": "scorpions", "req": 1, "combat": 7,
        "tip": "Scorpions are vicious monsters found all across "
               "Gielinor.",
        "monsters": ("scorpion", "reanimated scorpion", "king scorpion",
                     "poison scorpion", "pit scorpion", "scorpia",
                     "scorpia's offspring"),
        "masters": {"turael": (7, 15, 50), "mazchna": (7, 40, 70),
                    "krystilia": (6, 60, 100)},
    },
    "skeletons": {
        "id": 11, "name": "skeletons", "req": 1, "combat": 15,
        "tip": "Skeletons are undead monsters found all across "
               "Gielinor, often inhabiting graveyards and dungeons.",
        "monsters": ("skeleton", "skeleton mage", "skeleton champion",
                     "calvar'ion", "calvar'ion reborn", "vet'ion",
                     "vet'ion reborn"),
        "masters": {"turael": (7, 15, 50), "mazchna": (6, 40, 70),
                    "krystilia": (5, 60, 100)},
    },
    "spiders": {
        "id": 4, "name": "spiders", "req": 1, "combat": 0,
        "tip": "Spiders are usually small, eight legged creatures "
               "found roaming all across Gielinor.",
        "monsters": ("spider", "giant spider", "shadow spider",
                     "giant crypt spider", "venenatis", "kalrag",
                     "jungle spider", "deadly red spider",
                     "blessed spider", "crypt spider", "poison spider",
                     "temple spider", "sarachnis", "spindel", "araxxor"),
        "masters": {"turael": (6, 15, 50), "krystilia": (6, 60, 100)},
    },
    "araxytes": {
        # Zenyte source had taskId 4 (spiders) — rev-239 db id is 124.
        "id": 124, "name": "araxytes", "req": 92, "combat": 0,
        "tip": "Araxytes are venomous arachnids found in the Morytania "
               "cave beneath the Slepe graveyard.",
        "monsters": ("araxxor", "araxyte", "dreadborn araxyte"),
        "masters": {"turael": (6, 15, 30), "nieve": (6, 40, 60),
                    "duradel": (6, 60, 80)},
    },
    "wolves": {
        "id": 9, "name": "wolves", "req": 1, "combat": 20,
        "tip": "Wolves are dog-like animals usually found in a herd.",
        "monsters": ("wolf", "white wolf", "big wolf", "dire wolf",
                     "jungle wolf", "desert wolf", "ice wolf"),
        "masters": {"turael": (7, 15, 50), "mazchna": (7, 40, 70)},
    },
    "zombies": {
        "id": 10, "name": "zombies", "req": 1, "combat": 10,
        "tip": "Zombies are undead monsters often found in dungeons "
               "and sewers.",
        "monsters": ("zombie", "summoned zombie", "zombie pirate",
                     "zombie swab", "zombies champion", "zombie rat",
                     "monkey zombie", "small zombie monkey",
                     "large zombie monkey", "undead cow",
                     "undead chicken"),
        "masters": {"turael": (7, 15, 50), "mazchna": (7, 40, 70)},
    },
    # ── Mazchna tier ───────────────────────────────────────────
    "catablepon": {
        "id": 78, "name": "catablepon", "req": 1, "combat": 35,
        "tip": "Catablepons are cow-like creatures held within the "
               "Stronghold of Security, draining the strength of "
               "their enemies.",
        "monsters": ("catablepon",),
        "masters": {"mazchna": (8, 40, 70)},
    },
    "cockatrice": {
        "id": 44, "name": "cockatrice", "req": 25, "combat": 25,
        "defence_req": 20,
        "tip": "Cockatrice are winged reptiles with a piercing gaze. "
               "Don't forget a mirror shield before fighting them.",
        "monsters": ("cockatrice", "cockathrice"),
        "masters": {"mazchna": (8, 40, 70), "vannaka": (8, 60, 120),
                    "chaeldar": (6, 110, 170)},
    },
    "earth_warriors": {
        "id": 54, "name": "earth warriors", "req": 1, "combat": 35,
        "tip": "Earth warriors are humanoid elementals of earth, found "
               "in a dark dirt-lined chamber in Edgeville.",
        "monsters": ("earth warrior",),
        "masters": {"mazchna": (6, 40, 70), "vannaka": (6, 60, 120),
                    "krystilia": (6, 75, 130)},
    },
    "flesh_crawlers": {
        "id": 77, "name": "fleshcrawlers", "req": 1, "combat": 15,
        "tip": "Flesh crawlers are six-legged insects found in the "
               "Stronghold of Security.",
        "monsters": ("flesh crawler",),
        "masters": {"mazchna": (7, 40, 70)},
    },
    "ghouls": {
        "id": 23, "name": "ghouls", "req": 1, "combat": 25,
        "tip": "Ghouls are zombie-like creatures found in dark places.",
        "monsters": ("ghoul", "ghoul champion"),
        "masters": {"mazchna": (7, 40, 70), "vannaka": (7, 60, 120)},
    },
    "hill_giants": {
        "id": 14, "name": "hill giants", "req": 1, "combat": 25,
        "tip": "Hill giants are large foes with high, but inaccurate "
               "attacks.",
        "monsters": ("hill giant", "giant champion", "cyclops"),
        "masters": {"mazchna": (7, 40, 70), "vannaka": (7, 60, 120)},
    },
    "hobgoblins": {
        "id": 21, "name": "hobgoblins", "req": 1, "combat": 20,
        "tip": "Hobgoblins are smelly creatures with strong attacks.",
        "monsters": ("hobgoblin", "hobgoblin champion"),
        "masters": {"mazchna": (7, 40, 70), "vannaka": (7, 60, 120)},
    },
    "ice_warriors": {
        "id": 19, "name": "ice warriors", "req": 1, "combat": 45,
        "tip": "Ice warriors are cold-hearted elemental warriors, "
               "often found in icy caverns.",
        "monsters": ("ice warrior",),
        "masters": {"mazchna": (7, 40, 70), "vannaka": (7, 60, 120),
                    "krystilia": (7, 100, 150)},
    },
    "mogres": {
        "id": 67, "name": "mogres", "req": 32, "combat": 30,
        "tip": "Mogres are large foes often found inhabiting areas "
               "close to water.",
        "monsters": ("mogre",),
        "masters": {"mazchna": (6, 40, 70), "vannaka": (7, 60, 120),
                    "chaeldar": (6, 110, 170)},
    },
    "pyrefiends": {
        "id": 47, "name": "pyrefiends", "req": 30, "combat": 25,
        "tip": "Pyrefiends are small demons of fire, striking magical "
               "attacks close-up.",
        "monsters": ("pyrefiend", "flaming pyrelord"),
        "masters": {"mazchna": (8, 40, 70), "vannaka": (8, 60, 120),
                    "chaeldar": (6, 110, 170)},
    },
    "rockslugs": {
        "id": 51, "name": "rockslugs", "req": 20, "combat": 20,
        "tip": "Rockslugs are slimy small creatures who can only be "
               "defeated with the use of a brine sabre or salt.",
        "monsters": ("rockslug", "giant rockslug"),
        "masters": {"mazchna": (8, 40, 70), "vannaka": (7, 60, 120),
                    "chaeldar": (5, 110, 170)},
    },
    "shades": {
        "id": 64, "name": "shades", "req": 1, "combat": 30,
        "tip": "Shades are undead, shadowy remains of a long departed "
               "soul.",
        "monsters": ("shade", "loar shade", "phrin shade", "riyl shade",
                     "asyn shade", "fiyr shade"),
        "masters": {"mazchna": (8, 40, 70), "vannaka": (8, 60, 120)},
    },
    "wall_beasts": {
        "id": 61, "name": "wall beasts", "req": 35, "combat": 30,
        "defence_req": 5,
        "tip": "Wall beasts are found in the darkest of caverns around "
               "Gielinor. Bring a spiny helmet to avoid its deathly "
               "grasp.",
        "monsters": ("wall beast",),
        "masters": {"mazchna": (7, 10, 20), "vannaka": (6, 60, 120),
                    "chaeldar": (6, 110, 170)},
    },
    "vampyres": {
        # Zenyte source had taskId 109 (rune dragons) — rev-239 id 34.
        "id": 34, "name": "vampyres", "req": 1, "combat": 35,
        "unlock_for": ("Actual Vampyre Slayer",
                       ("chaeldar", "nieve", "duradel", "konar")),
        "tip": "Vampyres are the bloodthirsty inhabitants of "
               "Morytania. Weapons of silver or blisterwood serve "
               "best against them.",
        "monsters": ("vampyre juvinate", "vampyre juvenile", "vyre",
                     "vyrewatch sentinel", "vyrewatch", "feral vampyre",
                     "vanstrom klause"),
        "masters": {"mazchna": (5, 10, 20), "vannaka": (5, 10, 20),
                    "chaeldar": (5, 80, 120), "konar": (5, 100, 160),
                    "nieve": (5, 110, 170), "duradel": (5, 100, 210)},
    },
    # ── Vannaka tier ───────────────────────────────────────────
    "abyssal_demons": {
        "id": 42, "name": "abyssal demons", "req": 85, "combat": 85,
        "extended": ("Augment my abbies", 200, 250),
        "tip": "Abyssal demons are demons from the abyss, possessing "
               "the ability to teleport themselves as well as their "
               "target.",
        "monsters": ("abyssal demon", "abyssal sire",
                     "greater abyssal demon", "reanimated abyssal"),
        "masters": {"vannaka": (5, 60, 120), "krystilia": (5, 75, 125),
                    "chaeldar": (12, 110, 170), "nieve": (9, 120, 185),
                    "duradel": (12, 130, 250), "konar": (9, 120, 170)},
    },
    "aberrant_spectres": {
        "id": 41, "name": "aberrant spectres", "req": 60, "combat": 65,
        "extended": ("Smell ya later", 200, 250),
        "tip": "Aberrant spectres are large smelly ghosts. It's "
               "suggested that you use a nose peg to avoid the foul "
               "smell.",
        "monsters": ("aberrant spectre", "deviant spectre",
                     "abhorrent spectre", "repugnant spectre"),
        "masters": {"vannaka": (8, 60, 120), "chaeldar": (8, 110, 170),
                    "nieve": (6, 120, 185), "duradel": (7, 130, 200),
                    "konar": (6, 120, 170)},
    },
    "ankou": {
        "id": 79, "name": "ankou", "req": 1, "combat": 40,
        "extended": ("Ankou very much", 91, 149),
        "tip": "Ankou are skeletal, ghostly undead humanoids, found in "
               "numerous locations across Gielinor.",
        "monsters": ("ankou",),
        "masters": {"vannaka": (7, 30, 60), "nieve": (5, 50, 90),
                    "duradel": (5, 40, 130), "krystilia": (6, 40, 130),
                    "konar": (5, 50, 50)},
    },
    "basilisks": {
        "id": 43, "name": "basilisks", "req": 40, "combat": 25,
        "defence_req": 20,
        "unlock_for": ("Basilocked", ("nieve", "duradel", "konar")),
        "tip": "Basilisks are deadly creatures possessing the eyes of "
               "evil. A mirror shield is suggested when fighting them.",
        "monsters": ("basilisk", "monstrous basilisk",
                     "basilisk knight"),
        "masters": {"vannaka": (8, 60, 120), "chaeldar": (7, 110, 170),
                    "konar": (5, 110, 170), "nieve": (6, 120, 185),
                    "duradel": (7, 130, 200)},
    },
    "blue_dragons": {
        "id": 25, "name": "blue dragons", "req": 1, "combat": 65,
        "tip": "Blue dragons are one of the weakest chromatic dragons, "
               "but should not be underestimated as their breath can "
               "defeat even the strongest of opponents.",
        "monsters": ("blue dragon", "baby blue dragon", "vorkath",
                     "brutal blue dragon"),
        "monster_ids": (241, 242, 243),
        "masters": {"vannaka": (7, 60, 120), "chaeldar": (8, 110, 170),
                    "nieve": (4, 120, 185), "duradel": (4, 138, 150),
                    "konar": (4, 120, 170)},
    },
    "bloodveld": {
        "id": 48, "name": "bloodveld", "req": 50, "combat": 50,
        "extended": ("Bleed me dry", 200, 250),
        "tip": "Bloodveld are creatures with a large tongue.",
        "monsters": ("bloodveld", "mutated bloodveld",
                     "insatiable bloodveld",
                     "insatiable mutated bloodveld",
                     "reanimated bloodveld"),
        "masters": {"vannaka": (8, 60, 120), "chaeldar": (8, 110, 170),
                    "nieve": (9, 120, 185), "duradel": (8, 130, 200),
                    "konar": (9, 120, 170)},
    },
    "bronze_dragons": {
        "id": 58, "name": "bronze dragons", "req": 1, "combat": 75,
        "extended": ("Pedal to the metals", 30, 50),
        "tip": "Bronze dragons are the weakest metallic dragons, but "
               "should definitely not be taken lightly.",
        "monsters": ("bronze dragon",),
        "masters": {"vannaka": (7, 30, 60), "chaeldar": (8, 60, 120),
                    "konar": (5, 30, 50)},
    },
    "crocodiles": {
        "id": 65, "name": "crocodiles", "req": 1, "combat": 50,
        "tip": "Crocodiles are mostly found in desert areas, near "
               "water. Their bite can be quite dangerous.",
        "monsters": ("crocodile",),
        "masters": {"vannaka": (6, 60, 120)},
    },
    "dagannoth": {
        "id": 35, "name": "dagannoth", "req": 1, "combat": 75,
        "tip": "Dagannoth are sea monsters, often found near the "
               "Fremennik.",
        "monsters": ("dagannoth fledgeling", "dagannoth spawn",
                     "dagannoth rex", "dagannoth prime",
                     "dagannoth supreme", "dagannoth mother",
                     "dagannoth", "reanimated dagannoth"),
        "masters": {"vannaka": (7, 60, 120), "chaeldar": (11, 110, 170),
                    "nieve": (8, 120, 185), "duradel": (9, 130, 200),
                    "konar": (8, 120, 170)},
    },
    "dust_devils": {
        "id": 49, "name": "dust devils", "req": 65, "combat": 70,
        "extended": ("To dust you shall return", 200, 250),
        "tip": "Dust devils are creatures made of a lot of dust, sand "
               "and ash. You might want to protect yourself from their "
               "dust with a facemask.",
        "monsters": ("dust devil", "choke devil"),
        "masters": {"vannaka": (8, 60, 120), "krystilia": (5, 75, 125),
                    "chaeldar": (9, 110, 170), "nieve": (6, 120, 185),
                    "duradel": (5, 130, 200), "konar": (6, 120, 170)},
    },
    "fever_spiders": {
        "id": 69, "name": "fever spiders", "req": 42, "combat": 40,
        "tip": "Fever spiders are large spiders known to only be found "
               "on Braindeath Island. It's suggested that you protect "
               "your hands with slayer gloves while fighting them, to "
               "avoid their fierce diseasing attacks.",
        "monsters": ("fever spider",),
        "masters": {"vannaka": (7, 60, 120), "chaeldar": (7, 110, 170)},
    },
    "fire_giants": {
        "id": 16, "name": "fire giants", "req": 1, "combat": 65,
        "tip": "Fire giants are large fiery foes found all across "
               "Gielinor.",
        "monsters": ("fire giant",),
        "masters": {"vannaka": (7, 60, 120), "chaeldar": (12, 110, 170),
                    "nieve": (9, 120, 190), "duradel": (7, 130, 200),
                    "krystilia": (7, 100, 150), "konar": (9, 120, 170)},
    },
    "gargoyles": {
        "id": 46, "name": "gargoyles", "req": 75, "combat": 80,
        "extended": ("Get smashed", 200, 250),
        "tip": "Gargoyles are large winged bat-like creatures known to "
               "only be found in the Slayer Tower. You'll need to "
               "finish them off with a rock hammer.",
        "monsters": ("gargoyle", "dusk", "marble gargoyle"),
        "masters": {"vannaka": (5, 60, 120), "chaeldar": (11, 110, 170),
                    "nieve": (6, 120, 185), "duradel": (8, 130, 244),
                    "konar": (5, 120, 170)},
    },
    "green_dragons": {
        "id": 24, "name": "green dragons", "req": 1, "combat": 52,
        "tip": "Green dragons are the weakest of chromatic dragons, "
               "found across the Wilderness.",
        "monsters": ("green dragon", "baby green dragon",
                     "brutal green dragon"),
        "monster_ids": (5194, 5872, 5873),
        "masters": {"vannaka": (6, 30, 60), "krystilia": (4, 60, 100)},
    },
    "harpie_bug_swarms": {
        "id": 70, "name": "harpie bug swarms", "req": 33, "combat": 45,
        "firemaking_req": 33,
        "tip": "Harpie bug swarms are accurate, small insects bundled "
               "up. You'll need to wield a lit bug lantern to shed "
               "some light on them and land a successful hit.",
        "monsters": ("harpie bug swarm",),
        "masters": {"vannaka": (8, 30, 60), "chaeldar": (6, 60, 120)},
    },
    "hellhounds": {
        "id": 31, "name": "hellhounds", "req": 1, "combat": 75,
        "tip": "Hellhounds are fierce demonic dogs, found in the "
               "darkest dungeons.",
        "monsters": ("hellhound", "cerberus"),
        "masters": {"vannaka": (7, 60, 120), "chaeldar": (9, 110, 170),
                    "nieve": (8, 120, 185), "duradel": (10, 130, 200),
                    "krystilia": (7, 70, 123), "konar": (8, 120, 170)},
    },
    "ice_giants": {
        "id": 15, "name": "ice giants", "req": 1, "combat": 50,
        "tip": "Ice giants are large foes only found in cold, icy "
               "caverns.",
        "monsters": ("ice giant",),
        "masters": {"vannaka": (7, 60, 120), "krystilia": (6, 100, 160)},
    },
    "infernal_mages": {
        "id": 40, "name": "infernal mages", "req": 45, "combat": 40,
        "tip": "Infernal mages are evil magicians, only known to be "
               "found in the Slayer Tower.",
        "monsters": ("infernal mage", "malevolent mage"),
        "masters": {"vannaka": (8, 60, 120), "chaeldar": (7, 110, 170)},
    },
    "jellies": {
        "id": 50, "name": "jellies", "req": 52, "combat": 57,
        "tip": "Jellies are wobbly cubes of jelly, known to be found "
               "in the Fremennik Slayer Dungeon.",
        "monsters": ("jelly", "warped jelly", "vitreous jelly",
                     "vitreous warped jelly"),
        "masters": {"vannaka": (8, 60, 120), "krystilia": (5, 100, 150),
                    "chaeldar": (10, 110, 170), "konar": (6, 120, 170)},
    },
    "jungle_horrors": {
        "id": 81, "name": "jungle horrors", "req": 1, "combat": 65,
        "tip": "Jungle horrors are horrible emaciated apes, found on "
               "the Mos Le'Harmless island.",
        "monsters": ("jungle horror",),
        "masters": {"vannaka": (8, 60, 120), "chaeldar": (10, 110, 170)},
    },
    "kurask": {
        "id": 45, "name": "kurask", "req": 70, "combat": 65,
        "tip": "Kurasks are large horned apes, dealing inaccurate but "
               "wild strikes. You'll need a leaf-bladed weapon to "
               "damage them.",
        "monsters": ("kurask", "king kurask"),
        "masters": {"vannaka": (7, 60, 120), "chaeldar": (12, 110, 170),
                    "nieve": (3, 120, 185), "duradel": (4, 130, 200),
                    "konar": (3, 120, 170)},
    },
    "lesser_demons": {
        "id": 28, "name": "lesser demons", "req": 1, "combat": 60,
        "tip": "Lesser demons are one of the smallest standard demons, "
               "yet they shouldn't be underestimated.",
        "monsters": ("lesser demon",),
        "masters": {"vannaka": (7, 60, 120), "chaeldar": (9, 110, 170),
                    "krystilia": (6, 80, 120)},
    },
    "moss_giants": {
        "id": 17, "name": "moss giants", "req": 1, "combat": 40,
        "tip": "Moss giants are large, humanoid creatures tied to "
               "nature. They can mostly be found in dungeons and "
               "caverns.",
        "monsters": ("moss giant",),
        "masters": {"vannaka": (7, 60, 120)},
    },
    "nechryael": {
        "id": 52, "name": "nechryael", "req": 80, "combat": 85,
        "extended": ("Nechs please", 200, 250),
        "tip": "Nechryael are humanoid demons, possessing the power to "
               "spawn small death spawns.",
        "monsters": ("nechryael", "nechryarch", "greater nechryael"),
        "masters": {"vannaka": (5, 60, 120), "krystilia": (5, 75, 125),
                    "chaeldar": (12, 110, 170), "nieve": (7, 120, 185),
                    "duradel": (9, 130, 200), "konar": (7, 110, 110)},
    },
    "ogres": {
        "id": 20, "name": "ogres", "req": 1, "combat": 40,
        "tip": "Ogres are large humanoids found all across Gielinor.",
        "monsters": ("ogre", "ogre chieftain", "enclave ogre",
                     "reanimated ogre", "ogress warrior",
                     "ogress shaman"),
        "masters": {"vannaka": (7, 60, 120)},
    },
    "otherworldly_beings": {
        "id": 55, "name": "otherworldly beings", "req": 1, "combat": 40,
        "tip": "Otherworldly beings are ghostly, invisible creatures "
               "only to be found on Zanaris.",
        "monsters": ("otherworldly being",),
        "masters": {"vannaka": (8, 30, 60)},
    },
    "spiritual_creatures": {
        "id": 89, "name": "Spiritual creatures", "req": 63, "combat": 60,
        "tip": "Spiritual creatures are religious monsters found in "
               "the God Wars Dungeon.",
        "monsters": ("spiritual ranger", "spiritual mage",
                     "spiritual warrior"),
        "masters": {"vannaka": (5, 60, 120), "chaeldar": (10, 110, 170),
                    "nieve": (6, 120, 240), "duradel": (7, 130, 200),
                    "krystilia": (6, 100, 150)},
    },
    "trolls": {
        "id": 18, "name": "trolls", "req": 1, "combat": 60,
        "tip": "Trolls are ugly, brutish creatures found all across "
               "the mountains of Gielinor.",
        "monsters": ("mountain troll", "troll", "ice troll grunt",
                     "ice troll runt", "ice troll male",
                     "ice troll female", "ice troll", "river troll",
                     "troll spectator", "thrower troll", "stick",
                     "kraka", "pee hat", "troll general",
                     "reanimated troll"),
        "masters": {"vannaka": (7, 60, 120), "chaeldar": (11, 110, 170),
                    "nieve": (6, 120, 185), "duradel": (6, 130, 200),
                    "konar": (6, 120, 170)},
    },
    "turoth": {
        "id": 36, "name": "turoth", "req": 55, "combat": 60,
        "tip": "Turoth are three-legged hairless creatures found in "
               "dark dungeons. You'll need a leaf-bladed weapon to "
               "inflict damage on them.",
        "monsters": ("turoth",),
        "masters": {"vannaka": (8, 60, 120), "chaeldar": (10, 110, 170),
                    "nieve": (3, 120, 185), "konar": (3, 120, 170)},
    },
    "werewolves": {
        "id": 33, "name": "werewolves", "req": 1, "combat": 60,
        "tip": "Werewolves are part human, part wolf creatures found "
               "in Canifis. You might find wolfbane to be quite useful "
               "there.",
        "monsters": ("werewolf",),
        "masters": {"vannaka": (7, 60, 120)},
    },
    # ── Chaeldar tier ──────────────────────────────────────────
    "aviansies": {
        "id": 94, "name": "aviansies", "req": 1, "combat": 0,
        "unlock": "Watch the Birdie",
        "extended": ("Birds of a feather", 130, 250),
        "tip": "Aviansies are strong vicious birds known to only be "
               "found in the God Wars Dungeon.",
        "monsters": ("aviansie", "kree'arra", "flight kilisa",
                     "wingman skree", "flockleader geerin",
                     "reanimated aviansie"),
        "masters": {"chaeldar": (8, 110, 170), "nieve": (6, 120, 200),
                    "duradel": (8, 120, 250), "krystilia": (7, 80, 150),
                    "konar": (6, 120, 170)},
    },
    "black_demons": {
        "id": 30, "name": "black demons", "req": 1, "combat": 80,
        "extended": ("It's dark in here", 200, 250),
        "tip": "Black demons are large winged demons, found in many "
               "areas around Gielinor.",
        "monsters": ("black demon", "demonic gorilla",
                     "balfrug kreeyath", "skotizo", "porazdir"),
        "masters": {"chaeldar": (8, 110, 170), "nieve": (9, 120, 185),
                    "duradel": (8, 130, 200), "krystilia": (7, 100, 150),
                    "konar": (9, 120, 170)},
    },
    "cave_horrors": {
        "id": 80, "name": "cave horrors", "req": 58, "combat": 85,
        "extended": ("Horrorific", 200, 250),
        "tip": "Cave horrors are large horrible apes found on the Mos "
               "Le'Harmless island. You'll need a witchwood icon to "
               "fight them.",
        "monsters": ("cave horror", "cave abomination",
                     "reanimated horror"),
        "masters": {"chaeldar": (10, 110, 170), "nieve": (5, 120, 185),
                    "duradel": (4, 80, 200)},
    },
    "cave_kraken": {
        "id": 92, "name": "cave kraken", "req": 87, "combat": 80,
        "extended": ("Krack on", 150, 250),
        "tip": "Cave kraken are large monsters found in their cove. "
               "You'll find that magic is the most suitable style for "
               "defeating them.",
        "monsters": ("cave kraken", "kraken", "whirlpool"),
        "masters": {"chaeldar": (12, 110, 170), "nieve": (6, 100, 120),
                    "duradel": (9, 100, 120), "konar": (9, 80, 100)},
    },
    "fossil_island_wyverns": {
        "id": 106, "name": "fossil island wyverns", "req": 66,
        "combat": 60,
        "extended": ("Wyver-nother two", 55, 75),
        "tip": "Fossil island wyverns are flying wyverns found only on "
               "Fossil Island. They're large and have many different "
               "shapes.",
        "monsters": ("spitting wyvern", "taloned wyvern",
                     "long-tailed wyvern", "ancient wyvern"),
        "masters": {"chaeldar": (7, 110, 170), "nieve": (5, 20, 60),
                    "duradel": (5, 20, 60)},
    },
    "greater_demons": {
        "id": 29, "name": "greater demons", "req": 1, "combat": 70,
        "extended": ("Greater challenge", 150, 200),
        "tip": "Greater demons are large winged demons found all "
               "across Gielinor.",
        "monsters": ("tormented demon", "greater demon",
                     "k'ril tsutsaroth", "tstanon karlak", "skotizo"),
        "masters": {"chaeldar": (8, 110, 170), "nieve": (7, 120, 185),
                    "duradel": (9, 130, 200), "krystilia": (8, 100, 150),
                    "konar": (7, 120, 170)},
    },
    "lizardmen": {
        "id": 90, "name": "lizardmen", "req": 1, "combat": 0,
        "unlock": "Reptile got ripped",
        "tip": "Lizardmen are reptilian humanoids found in their "
               "canyon and settlement.",
        "monsters": ("lizardman", "lizardman shaman",
                     "lizardman brute"),
        "masters": {"chaeldar": (8, 110, 170), "nieve": (8, 90, 120),
                    "duradel": (10, 130, 210), "konar": (8, 90, 110)},
    },
    "mutated_zygomites": {
        "id": 74, "name": "mutated zygomites", "req": 57, "combat": 60,
        "tip": "Mutated zygomites are giant mushrooms found in "
               "Zanaris. You'll need fungicide spray to finish them "
               "off.",
        "monsters": ("zygomite", "ancient zygomite",
                     "mutated zygomite"),
        "masters": {"chaeldar": (7, 60, 120), "nieve": (2, 11, 86),
                    "duradel": (2, 20, 30), "konar": (2, 10, 25)},
    },
    "iron_dragons": {
        "id": 59, "name": "iron dragons", "req": 1, "combat": 80,
        "extended": ("Pedal to the metals", 60, 100),
        "tip": "Iron dragons are fierce metallic dragons found mainly "
               "in the Brimhaven Dungeon.",
        "monsters": ("iron dragon",),
        "masters": {"chaeldar": (12, 60, 120), "nieve": (5, 25, 60),
                    "duradel": (5, 40, 60), "konar": (5, 30, 50)},
    },
    "skeletal_wyverns": {
        "id": 72, "name": "skeletal wyverns", "req": 72, "combat": 70,
        "extended": ("Wyver-nother one", 50, 70),
        "tip": "Skeletal wyverns are large winged reptiles, known to "
               "only be found in icy dungeons.",
        "monsters": ("skeletal wyvern",),
        "masters": {"chaeldar": (7, 110, 170), "nieve": (5, 3, 70),
                    "duradel": (7, 20, 50), "konar": (9, 50, 70)},
    },
    "steel_dragons": {
        "id": 60, "name": "steel dragons", "req": 1, "combat": 85,
        "extended": ("Pedal to the metals", 40, 60),
        "tip": "Steel dragons are fierce metallic dragons found mainly "
               "in the Brimhaven Dungeon.",
        "monsters": ("steel dragon",),
        "masters": {"chaeldar": (9, 110, 170), "nieve": (5, 30, 110),
                    "duradel": (7, 10, 20), "konar": (5, 30, 50)},
    },
    "tzhaar": {
        "id": 96, "name": "tzhaar", "req": 1, "combat": 0,
        "unlock": "Hot stuff",
        "tip": "TzHaar are golem-like creatures found inhabiting the "
               "city of fire.",
        "monsters": ("tzhaar-ket", "tzhaar-xil", "tzhaar-mej",
                     "tzhaar-hur", "tz-kih", "tz-kek", "tok-xil",
                     "yt-mejkot", "ket-zek", "tztok-jad", "yt-hurkot",
                     "jal-nib", "jal-mejrah", "jal-ak", "jal-imkot",
                     "jal-xil", "jal-zek", "jaltok-jad", "tzkal-zuk",
                     "jal-mejjak", "reanimated tzhaar"),
        "masters": {"chaeldar": (8, 110, 170), "nieve": (10, 130, 200),
                    "duradel": (10, 130, 200)},
    },
    # ── Nieve / Duradel tier ───────────────────────────────────
    "black_dragons": {
        "id": 27, "name": "black dragons", "req": 1, "combat": 80,
        "extended": ("Fire & Darkness", 40, 60),
        "tip": "Black dragons are the most fierce chromatic dragons "
               "around Gielinor. Do not treat them lightly.",
        "monsters": ("black dragon", "baby black dragon",
                     "king black dragon", "brutal black dragon"),
        "monster_ids": (1871, 1872, 7955),
        "masters": {"nieve": (6, 10, 40), "duradel": (9, 10, 20),
                    "krystilia": (7, 5, 20), "konar": (6, 10, 15)},
    },
    "dark_beasts": {
        "id": 66, "name": "dark beasts", "req": 90, "combat": 90,
        "extended": ("Need more darkness", 100, 149),
        "tip": "Dark beasts are horned beasts from a darker dimension.",
        "monsters": ("dark beast", "night beast"),
        "masters": {"nieve": (5, 10, 20), "duradel": (11, 10, 20),
                    "konar": (8, 10, 15)},
    },
    "mithril_dragons": {
        "id": 93, "name": "mithril dragons", "req": 1, "combat": 0,
        "unlock": "I hope you mith me",
        "extended": ("I really mith you", 20, 40),
        "tip": "Mithril dragons are one of the most dangerous dragons "
               "in all of Gielinor. You might want to use magic to "
               "defeat them.",
        "monsters": ("mithril dragon",),
        "masters": {"nieve": (5, 4, 9), "duradel": (10, 5, 10),
                    "konar": (5, 3, 6)},
    },
    "red_dragons": {
        "id": 26, "name": "red dragons", "req": 1, "combat": 68,
        "unlock": "Seeing red",
        "tip": "Red dragons are powerful chromatic dragons found in "
               "the Brimhaven Dungeon.",
        "monsters": ("red dragon", "baby red dragon",
                     "brutal red dragon"),
        "monster_ids": (244, 245, 246),
        "masters": {"nieve": (5, 30, 80), "duradel": (8, 30, 65),
                    "konar": (5, 120, 170)},
    },
    "smoke_devils": {
        "id": 95, "name": "smoke devils", "req": 93, "combat": 85,
        "tip": "Smoke devils are creatures made of smoke, dust and "
               "dirt. They are found in their own dungeon. You might "
               "want to use some type of face protection to protect "
               "yourself from the smoke.",
        "monsters": ("smoke devil", "thermonuclear smoke devil",
                     "nuclear smoke devil"),
        "masters": {"nieve": (7, 110, 185), "duradel": (9, 130, 200),
                    "konar": (7, 120, 170)},
    },
    "suqahs": {
        "id": 83, "name": "suqahs", "req": 1, "combat": 85,
        "extended": ("Suq-a-nother one", 185, 250),
        "tip": "Suqahs are strange creatures unique to the Lunar Isle.",
        "monsters": ("suqah",),
        "masters": {"nieve": (8, 130, 185), "duradel": (8, 60, 90)},
    },
    "waterfiends": {
        "id": 88, "name": "waterfiends", "req": 1, "combat": 75,
        "tip": "Waterfiends are fiendish embodiments of water. You'll "
               "find that crushing them is the easiest way to slay "
               "them.",
        "monsters": ("waterfiend",),
        "masters": {"duradel": (2, 130, 200), "konar": (2, 120, 170)},
    },
    "adamant_dragons": {
        "id": 108, "name": "adamant dragons", "req": 1, "combat": 0,
        "extended": ("Ada'mind some more", 20, 30),
        "tip": "Adamant dragons are metallic dragons created by "
               "Zorgoth. You may wish to protect yourself against "
               "their powerful dragonfire.",
        "monsters": ("adamant dragon",),
        "masters": {"nieve": (2, 3, 7), "duradel": (2, 4, 9),
                    "konar": (5, 3, 6)},
    },
    "rune_dragons": {
        "id": 109, "name": "rune dragons", "req": 1, "combat": 0,
        "extended": ("RUUUUUNE", 30, 60),
        "tip": "Rune dragons are metallic dragons created by Zorgoth. "
               "You may wish to protect yourself against their "
               "powerful dragonfire.",
        "monsters": ("rune dragon",),
        "masters": {"nieve": (2, 3, 6), "duradel": (2, 3, 8),
                    "konar": (5, 3, 6)},
    },
    # ── Krystilia only ─────────────────────────────────────────
    "bandits": {
        "id": 102, "name": "bandits", "req": 1, "combat": 0,
        "tip": "Bandits are wilderness outlaws. You'll find them at "
               "their camp.",
        "monsters": ("bandit", "guard bandit", "black heather",
                     "speedy keith", "donny the lad"),
        "masters": {"krystilia": (6, 75, 125)},
    },
    "dark_warriors": {
        "id": 103, "name": "dark warriors", "req": 1, "combat": 0,
        "tip": "Dark warriors are chaotic warriors found in their own "
               "fortress.",
        "monsters": ("dark warrior",),
        "masters": {"krystilia": (6, 70, 125)},
    },
    "ents": {
        "id": 101, "name": "ents", "req": 1, "combat": 0,
        "tip": "Ents are large living trees near the Woodcutting "
               "Guild.",
        "monsters": ("ent",),
        "masters": {"krystilia": (6, 35, 60)},
    },
    "lava_dragons": {
        "id": 104, "name": "lava dragons", "req": 1, "combat": 0,
        "tip": "Lava dragons are large dragons found deep in the "
               "Wilderness. You might want to protect yourself from "
               "their fierce fire.",
        "monsters": ("lava dragon",),
        "masters": {"krystilia": (6, 35, 60)},
    },
    "magic_axes": {
        "id": 91, "name": "magic axes", "req": 1, "combat": 40,
        "tip": "Magic axes are animated steel battleaxes, found deep "
               "in the Wilderness. You'll need a lockpick to reach "
               "them.",
        "monsters": ("magic axe",),
        "masters": {"krystilia": (7, 70, 125)},
    },
    "mammoths": {
        "id": 99, "name": "mammoths", "req": 1, "combat": 0,
        "tip": "Mammoths are large beautiful creatures found in the "
               "Wilderness.",
        "monsters": ("mammoth",),
        "masters": {"krystilia": (6, 75, 125)},
    },
    "rogues": {
        "id": 100, "name": "rogues", "req": 1, "combat": 0,
        "tip": "Rogues are humans gone rogue. They can be found deep "
               "in the Wilderness.",
        "monsters": ("rogue",),
        "masters": {"krystilia": (5, 75, 125)},
    },
    "revenants": {
        "id": 107, "name": "revenants", "req": 1, "combat": 30,
        "tip": "Revenants are the ghostly versions of creatures slain "
               "during the God Wars. You may wish to protect yourself "
               "with a bracelet of ethereum.",
        "monsters": ("revenant imp", "revenant goblin",
                     "revenant pyrefiend", "revenant hobgoblin",
                     "revenant cyclops", "revenant hellhound",
                     "revenant demon", "revenant ork",
                     "revenant dark beast", "revenant knight",
                     "revenant dragon"),
        "masters": {"krystilia": (5, 40, 100)},
    },
    "chaos_druids": {
        "id": 110, "name": "chaos druids", "req": 1, "combat": 0,
        "tip": "Chaos druids are followers of Guthix and Zamorak. "
               "I've found that ranging them works the best.",
        "monsters": ("chaos druid", "elder chaos druid",
                     "reanimated chaos druid"),
        "masters": {"krystilia": (5, 50, 85)},
    },
    # ── Konar only (inactive until the areas sitting) ──────────
    "wyrms": {
        "id": 111, "name": "wyrms", "req": 62, "combat": 0,
        "tip": "Wyrms are draconic creatures found in the lower level "
               "of the Karuulm Slayer Dungeon on Mount Karuulm.",
        "monsters": ("wyrm",),
        "masters": {"konar": (10, 125, 190)},
    },
    "drakes": {
        "id": 112, "name": "drakes", "req": 84, "combat": 0,
        "tip": "Drakes are wingless dragons found in the middle level "
               "of the Karuulm Slayer Dungeon on Mount Karuulm.",
        "monsters": ("drake",),
        "masters": {"konar": (10, 125, 140)},
    },
    "hydras": {
        "id": 113, "name": "hydras", "req": 95, "combat": 0,
        "tip": "Hydras are draconic creatures found in the lower level "
               "of the Karuulm Slayer Dungeon on Mount Karuulm.",
        "monsters": ("hydra", "alchemical hydra"),
        "masters": {"konar": (10, 125, 190)},
    },
}
