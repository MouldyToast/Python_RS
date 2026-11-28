"""
content/skills/cooking/gnome_cocktail_defs.py — the gnome cocktail
tables (roadmap Phase 5, section 4).

PURE DATA. No logic, no engine imports — cooking_defs.py's contract.

Sources, in trust order: the Zenyte GnomeCocktail enum (recipes,
levels, mix xp, mixed-shaker products), CocktailShaker enum (pour xp,
garnish lists, pour products), and GnomeCocktailInterface (the mix
flow: consume ingredients + the shaker, hand back the mixed shaker,
award mix xp, and speak the "you just need to pour this..." guidance
line) — all held verbatim in the archive. The item-op side
(CocktailShakerItem.java) is NOT in the archive; that layer is
reconstructed from the rev-239 item ops themselves, which fully
determine the state machine:

    cocktail_shaker (2025)                iop1=Mix-cocktail
    every mixed shaker (9566-9571, 9574)  iop1=Pour
    saturday_preheat (9572)               no iop  -> the OVEN step
    saturday_heated (9573)                iop1=Add-ingreds
    dragon_prefinish (9575)               iop1=Add-ingreds
    dragon_preheat (9576)                 no iop  -> the OVEN step

So the chains are:

  five simple cocktails:
      Mix -> mixed shaker -> Pour (empty glass + FULL garnish,
      all consumed; empty shaker returned) -> the drink + pour xp.

  drunk dragon:
      Mix -> 9574 -> Pour (glass only; Zenyte hasGarnish exempts
      dragon/saturday at pour) -> 9575 -> Add-ingreds (pineapple
      chunks + cream; shaker returned; pour xp here — the last
      manual xp-bearing step) -> 9576 -> oven -> drunk_dragon 2092.
      The oven row is ALREADY in cooking_defs.py (Phase 1), and
      Zenyte hard-codes 2092 as the heat output — the dragon chain
      ends on the old-style drink.

  choc saturday:
      Mix -> 9571 -> Pour (glass only) -> 9572 -> oven -> 9573 ->
      Add-ingreds (chocolate dust + cream; shaker returned; pour xp
      here) -> aluft_choc_saturday (9518). The oven row is the
      Phase-1 9572 -> 9573 entry. RECONSTRUCTED TARGET: Zenyte never
      names the Add-ingreds product; 9518 is the Gnome-Restaurant
      serveable paired with these aluft shakers (its cert sits at
      9519). The old-style chocolate_saturday (2074) is the
      alternative if a live capture disagrees.

Every sym below machine-verified against rev-239 dump.obj; the
Zenyte numeric ids in comments all match this cache 1:1 (note
9517/9519 in the Zenyte-era notes are the CERTS of 9516/9518).

The mix menu: rev-239 keeps no dedicated gnome cocktail interface in
its symbols — only interface 49 `aluft_cooking`, the Gnome Restaurant
cooking multi-menu, which would be a from-scratch UI recreation. The
plugin uses the interface-270 skillmulti wire every other cooking
flow here uses (buttons draw the finished drinks); iface 49 is noted
for future fidelity work.
"""

from dataclasses import dataclass

__all__ = ["ADD_INGREDS", "COCKTAILS", "Cocktail", "GLASS_SYM",
           "IngredsStep", "SHAKER_SYM"]

SHAKER_SYM = "cocktail_shaker"          # 2025, iop1=Mix-cocktail
GLASS_SYM = "cocktail_glass_empty"      # 2026


@dataclass(frozen=True)
class Cocktail:
    """One recipe. ingredients: (sym, qty) consumed at mix along
    with the shaker. garnish: syms consumed at Pour (simple five) or
    at the Add-ingreds step (dragon/saturday — garnish_at_pour
    False). poured: the Pour product. pour_xp is awarded at the last
    manual step (Pour for the simple five, Add-ingreds otherwise)."""
    name: str
    button: str             # menu button obj (the finished drink)
    mixed: str              # mix product (the mixed shaker)
    level: int
    mix_xp: float
    ingredients: tuple      # ((sym, qty), ...)
    poured: str             # Pour product
    pour_xp: float
    garnish: tuple          # syms, one of each
    garnish_at_pour: bool = True


COCKTAILS = [
    # Zenyte GnomeCocktail + CocktailShaker rows, in slot order.
    Cocktail("Fruit blast", "fruit_blast",
             "aluft_shaker_fruit_blast", 6, 9,          # 9568
             (("pineapple", 1), ("lemon", 1), ("orange", 1)),
             "fruit_blast", 50,                         # 2084
             ("lemon_slices",)),                        # 2106
    Cocktail("Pineapple punch", "pineapple_punch",
             "aluft_shaker_pineapple_punch", 8, 9,      # 9569
             (("pineapple", 2), ("lemon", 1), ("orange", 1)),
             "pineapple_punch", 70,                     # 2048
             ("lime_chunks", "pineapple_chunks",        # 2122/2116
              "orange_slices")),                        # 2112
    Cocktail("Wizard blizzard", "wizard_blizzard",
             "aluft_shaker_wizzard_blizzard", 18, 5,    # 9566
             (("vodka", 2), ("gin", 1), ("lime", 1),
              ("lemon", 1), ("orange", 1)),
             "wizard_blizzard", 110,                    # 2054
             ("pineapple_chunks", "lime_slices")),      # 2116/2124
    Cocktail("Short green guy", "sgg",
             "aluft_shaker_sgg", 20, 5,                 # 9567
             (("vodka", 1), ("lime", 3)),
             "sgg", 120,                                # 2080
             ("lime_slices", "equa_leaves")),           # 2124/2128
    Cocktail("Drunk dragon", "drunk_dragon",
             "aluft_shaker_drunk_dragon", 32, 5,        # 9574
             (("vodka", 1), ("gin", 1), ("dwellberries", 1)),
             "aluft_shaker_drunk_dragon_prefinish",     # 9575
             160,
             ("pineapple_chunks", "pot_of_cream"),      # 2116/2130
             garnish_at_pour=False),
    Cocktail("Choc saturday", "aluft_choc_saturday",
             "aluft_shaker_choc_saturday", 33, 5,       # 9571
             (("whisky", 1), ("chocolate_bar", 1),
              ("equa_leaves", 1), ("bucket_milk", 1)),
             "aluft_shaker_choc_saturday_preheat",      # 9572
             170,
             ("chocolate_dust", "pot_of_cream"),        # 1975/2130
             garnish_at_pour=False),
    Cocktail("Blurberry special", "aluft_blurberry_special",
             "aluft_shaker_blurberry_special", 37, 7,   # 9570
             (("vodka", 1), ("brandy", 1), ("gin", 1),
              ("lemon", 2), ("orange", 1)),
             "aluft_blurberry_special", 180,            # 9520
             ("lemon_chunks", "orange_chunks",          # 2104/2110
              "equa_leaves", "lime_slices")),           # 2128/2124


]


@dataclass(frozen=True)
class IngredsStep:
    """One Add-ingreds transition (dragon 9575->9576, saturday
    9573->9518). Consumes the cocktail's garnish, returns the empty
    shaker, awards its pour_xp (module doc)."""
    src: str
    dst: str
    cocktail: int           # COCKTAILS index (for garnish + xp)


ADD_INGREDS = [
    IngredsStep("aluft_shaker_drunk_dragon_prefinish",      # 9575
                "aluft_shaker_drunk_dragon_preheat",        # 9576
                4),
    IngredsStep("aluft_shaker_choc_saturday_heated",        # 9573
                "aluft_choc_saturday",                      # 9518
                5),
]
