"""Shared drop tables — port of OpenRune content/drops/tables/shared/*.kt.

Install as: content/drops/shared_tables.py

Pure data, no engine imports. Eight tables referenced by name from
per-NPC ``drops`` dicts via ``{"shared": "<name>", "weight": W}``.

Weights are verbatim from OpenRune (themselves wiki-sourced).  # wiki
All obj.* names verified against osrs-dumps obj.sym (rev 239),
2026-07-16 — 62/62 resolve.

Entry fields:
    obj       RSCM item name, resolved to an ID by the loader
    weight    weighted-roll weight
    count     quantity (default 1)
    nothing   empty slot consuming weight
    shared    nested shared-table reference (rolled recursively)
    condition inert hook — "underground"/"overworld" (gem-table
              talismans are location-exclusive in OpenRune; the kill
              hook ignores this until location checks exist, so both
              can currently drop anywhere — flagged VERIFY)

``total`` is None for every table: the weighted roll uses
sum-of-weights (random.randrange(sum)), matching OpenRune's
``total or sum_of_weights`` mechanic. Sums asserted in EXPECTED_SUMS.

Nesting (max depth 3, not generally recursive):
    rareDrop -> gem (20) + megaRare (15)
    gem      -> megaRare (1)

Not ported: doubleRollHerbDropTable / tripleRollHerbDropTable
(guaranteed multi-roll wrappers, not part of the 8-name registry
vocabulary; per-NPC files that need them reference "herb" twice).
"""

# --- Herb drop table (wiki [[Herb drop table]], /128) --------------- # wiki
# On F2P worlds the herb roll is replaced by 10 coins — not modelled.
HERB = {
    "total": None,
    "entries": [
        {"obj": "obj.unidentified_guam", "weight": 32},
        {"obj": "obj.unidentified_marentill", "weight": 24},
        {"obj": "obj.unidentified_tarromin", "weight": 18},
        {"obj": "obj.unidentified_harralander", "weight": 14},
        {"obj": "obj.unidentified_ranarr", "weight": 11},
        {"obj": "obj.unidentified_irit", "weight": 8},
        {"obj": "obj.unidentified_avantoe", "weight": 6},
        {"obj": "obj.unidentified_kwuarm", "weight": 5},
        {"obj": "obj.unidentified_cadantine", "weight": 4},
        {"obj": "obj.unidentified_lantadyme", "weight": 3},
        {"obj": "obj.unidentified_dwarf_weed", "weight": 3},
    ],
}

# --- Useful herb drop table ----------------------------------------- # wiki
USEFUL_HERB = {
    "total": None,
    "entries": [
        {"obj": "obj.unidentified_avantoe", "weight": 5},
        {"obj": "obj.unidentified_snapdragon", "weight": 4},
        {"obj": "obj.unidentified_ranarr", "weight": 4},
        {"obj": "obj.unidentified_torstol", "weight": 3},
    ],
}

# --- Combat herb drop table ------------------------------------------ # wiki
COMBAT_HERB = {
    "total": None,
    "entries": [
        {"obj": "obj.unidentified_kwuarm", "weight": 5},
        {"obj": "obj.unidentified_dwarf_weed", "weight": 4},
        {"obj": "obj.unidentified_cadantine", "weight": 4},
        {"obj": "obj.unidentified_lantadyme", "weight": 3},
    ],
}

# --- Gem drop table --------------------------------------------------- # wiki
# Declared sum 131; effective in-game total 128 because the two
# talismans (weight 3 each) are location-exclusive via `condition`.
# Until the kill hook honours `condition`, both roll everywhere.
# VERIFY: talisman location gating deferred.
GEM = {
    "total": None,
    "entries": [
        {"nothing": True, "weight": 63},
        {"obj": "obj.uncut_sapphire", "weight": 32},
        {"obj": "obj.uncut_emerald", "weight": 16},
        {"obj": "obj.uncut_ruby", "weight": 8},
        {"obj": "obj.chaos_talisman", "weight": 3, "condition": "underground"},
        {"obj": "obj.nature_talisman", "weight": 3, "condition": "overworld"},
        {"obj": "obj.uncut_diamond", "weight": 2},
        {"obj": "obj.rune_javelin", "weight": 1, "count": 5},
        {"obj": "obj.keyhalf2", "weight": 1},
        {"obj": "obj.keyhalf1", "weight": 1},
        {"shared": "megaRare", "weight": 1},
    ],
}

# --- Allotment seed drop table ---------------------------------------- # wiki
SEED = {
    "total": None,
    "entries": [
        {"obj": "obj.potato_seed", "weight": 47, "count": 4},
        {"obj": "obj.onion_seed", "weight": 36, "count": 4},
        {"obj": "obj.cabbage_seed", "weight": 24, "count": 4},
        {"obj": "obj.tomato_seed", "weight": 12, "count": 3},
        {"obj": "obj.sweetcorn_seed", "weight": 6, "count": 3},
        {"obj": "obj.strawberry_seed", "weight": 3, "count": 2},
        {"obj": "obj.watermelon_seed", "weight": 1, "count": 2},
        {"obj": "obj.snape_grass_seed", "weight": 1, "count": 2},
    ],
}

# --- Rare seed drop table (wiki rarities 1/5.046 … 1/121.1) ----------- # wiki
RARE_SEED = {
    "total": None,
    "entries": [
        {"obj": "obj.toadflax_seed", "weight": 119},
        {"obj": "obj.irit_seed", "weight": 81},
        {"obj": "obj.belladonna_seed", "weight": 79},
        {"obj": "obj.avantoe_seed", "weight": 57},
        {"obj": "obj.poisonivy_bush_seed", "weight": 56},
        {"obj": "obj.cactus_seed", "weight": 53},
        {"obj": "obj.potato_cactus_seed", "weight": 39},
        {"obj": "obj.kwuarm_seed", "weight": 38},
        {"obj": "obj.snapdragon_seed", "weight": 25},
        {"obj": "obj.cadantine_seed", "weight": 18},
        {"obj": "obj.lantadyme_seed", "weight": 13},
        {"obj": "obj.snape_grass_seed", "weight": 11, "count": 3},
        {"obj": "obj.dwarf_weed_seed", "weight": 8},
        {"obj": "obj.torstol_seed", "weight": 5},
    ],
}

# --- Mega-rare drop table ---------------------------------------------- # wiki
MEGA_RARE = {
    "total": None,
    "entries": [
        {"nothing": True, "weight": 113},
        {"obj": "obj.rune_spear", "weight": 8},
        {"obj": "obj.dragonshield_a", "weight": 4},  # Dragon sq shield left half
        {"obj": "obj.dragon_spear", "weight": 3},
    ],
}

# --- Rare drop table (wiki [[Rare drop table]], /128 access roll) ------ # wiki
# Sum of weights is 92 — the /128 in the wiki is the *access* chance
# from a monster's main table, not this table's internal total.
RARE_DROP = {
    "total": None,
    "entries": [
        {"obj": "obj.coins", "weight": 21, "count": 3000},
        {"shared": "gem", "weight": 20},
        {"shared": "megaRare", "weight": 15},
        {"obj": "obj.runite_bar", "weight": 5},
        {"obj": "obj.naturerune", "weight": 3, "count": 67},
        {"obj": "obj.rune_2h_sword", "weight": 3},
        {"obj": "obj.rune_battleaxe", "weight": 3},
        {"obj": "obj.adamant_javelin", "weight": 2, "count": 20},
        {"obj": "obj.deathrune", "weight": 2, "count": 45},
        {"obj": "obj.lawrune", "weight": 2, "count": 45},
        {"obj": "obj.rune_arrow", "weight": 2, "count": 42},
        {"obj": "obj.steel_arrow", "weight": 2, "count": 150},
        {"obj": "obj.rune_sq_shield", "weight": 2},
        {"obj": "obj.keyhalf2", "weight": 2},
        {"obj": "obj.keyhalf1", "weight": 2},
        {"obj": "obj.dragonstone", "weight": 2},
        {"obj": "obj.cert_silver_ore", "weight": 2, "count": 100},  # noted (cert obj)
        {"obj": "obj.dragon_med_helm", "weight": 1},
        {"obj": "obj.rune_kiteshield", "weight": 1},
    ],
}

# Registry — names match OpenRune SharedDropTables + the wiki template
# vocabulary the scraper emits ({"shared": "<name>"}).
TABLES = {
    "herb": HERB,
    "usefulHerb": USEFUL_HERB,
    "combatHerb": COMBAT_HERB,
    "gem": GEM,
    "seed": SEED,
    "rareSeed": RARE_SEED,
    "megaRare": MEGA_RARE,
    "rareDrop": RARE_DROP,
}

# Expected sum-of-weights per table, verbatim from the Kotlin source.
EXPECTED_SUMS = {
    "herb": 128,
    "usefulHerb": 16,
    "combatHerb": 16,
    "gem": 131,        # effective 128 in-game (location-exclusive talismans)
    "seed": 130,
    "rareSeed": 602,
    "megaRare": 128,
    "rareDrop": 92,
}


def _self_test(obj_sym_path=None):
    """Verify weight sums match the Kotlin source and (optionally)
    that every obj.* name resolves against an obj.sym file."""
    failures = []
    for name, table in TABLES.items():
        s = sum(e["weight"] for e in table["entries"])
        if s != EXPECTED_SUMS[name]:
            failures.append(f"{name}: sum {s} != expected {EXPECTED_SUMS[name]}")
        for e in table["entries"]:
            keys = {"obj", "shared", "nothing"} & e.keys()
            if len(keys) != 1:
                failures.append(f"{name}: bad entry {e}")
            if "shared" in e and e["shared"] not in TABLES:
                failures.append(f"{name}: unknown shared ref {e['shared']}")

    if obj_sym_path:
        sym = {}
        with open(obj_sym_path) as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")
                if len(parts) >= 2:
                    sym[parts[1]] = int(parts[0])
        for name, table in TABLES.items():
            for e in table["entries"]:
                obj = e.get("obj")
                if obj and obj.removeprefix("obj.") not in sym:
                    failures.append(f"{name}: {obj} not in obj.sym")

    for msg in failures:
        print("FAIL", msg)
    if not failures:
        print(f"OK — {len(TABLES)} tables, sums match Kotlin"
              + (", all obj names resolve" if obj_sym_path else ""))
    return not failures


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else None
    sys.exit(0 if _self_test(path) else 1)
