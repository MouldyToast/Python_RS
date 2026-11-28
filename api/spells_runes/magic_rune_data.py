"""
magic_rune_data.py — OpenRune server-only rune enum data (Phase 3).

The vanilla cache defines fake_runes (enum 13), rune_compact_ids (enum 55)
and the four elemental rune_staves enums (988/989/996/997) — those load
from osrs-dumps at boot. The remaining rune enums are OpenRune custom
server-side additions (.data/raw-cache/server/enums.toml, enum ids 65478+)
and are embedded here, keyed by obj sym name (osrs-dumps obj.sym) to stay
cache-revision independent. magic_rune_repos resolves syms -> obj ids at
init via EntityDefs.objs_by_sym.

Generated from OpenRune-Server enums.toml — do not hand-edit values;
regenerate if OpenRune updates the data.
"""

__all__ = [
    "COMBO_RUNES",
    "RUNE_SUBSTITUTES",
    "STAFF_SUBSTITUTES",
    "UNLIMITED_RUNES_HIPRIO",
    "UNLIMITED_RUNES_LOPRIO",
]

# enum.combo_runes: combo rune -> (first, second) base runes
COMBO_RUNES = {
    "dustrune": ("airrune", "earthrune"),
    "lavarune": ("earthrune", "firerune"),
    "mistrune": ("airrune", "waterrune"),
    "mudrune": ("waterrune", "earthrune"),
    "smokerune": ("airrune", "firerune"),
    "steamrune": ("waterrune", "firerune"),
}

# enum.staff_substitutes: base staff -> equivalent staves
STAFF_SUBSTITUTES = {
    "guthix_staff": ("pest_void_knight_mace", "pest_void_knight_mace_trouver", "staff_of_balance"),
    "ibanstaff": ("ibanstaff_upgraded",),
    "saradomin_staff": ("staff_of_light",),
    "slayer_staff": ("slayer_staff_enchanted", "sotd", "toxic_sotd", "toxic_sotd_charged", "staff_of_light", "staff_of_balance"),
    "zamorak_staff": ("sotd", "toxic_sotd_charged", "toxic_sotd", "wild_cave_sceptre_charged", "wild_cave_sceptre_charged_recol", "wild_cave_sceptre_uncharged_recol", "wild_cave_accursed_charged", "wild_cave_accursed_charged_recol", "wild_cave_accursed_uncharged_recol"),
}

# enum.rune_substitutes: base rune -> substitute objs (checked in order)
RUNE_SUBSTITUTES = {
    "airrune": ("nzone_airrune",),
    "bloodrune": ("nzone_bloodrune",),
    "chaosrune": ("nzone_deathrune",),
    "earthrune": ("nzone_earthrune",),
    "firerune": ("nzone_firerune", "sunfirerune"),
    "waterrune": ("nzone_waterrune",),
}

# enum.unlimited_runes_hiprio: rune -> unlimited sources checked BEFORE
# the fake-runes condition (merged with the vanilla rune_staves enums)
UNLIMITED_RUNES_HIPRIO = {
    "airrune": ("devils_element",),
    "earthrune": ("devils_element",),
    "firerune": ("devils_element",),
    "waterrune": ("devils_element",),
}

# enum.unlimited_runes_loprio: rune -> unlimited sources checked AFTER
# the fake-runes condition (tomes, charged nature staff)
UNLIMITED_RUNES_LOPRIO = {
    "earthrune": ("tome_of_earth",),
    "firerune": ("tome_of_fire",),
    "naturerune": ("nature_staff_charged",),
    "waterrune": ("tome_of_water",),
}
