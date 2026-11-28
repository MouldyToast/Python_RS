"""
content/skills/cooking/cooking_combo_defs.py — the item-on-item
Cooking assembly tables (roadmap Phase 2, sections 2a-2l).

PURE DATA. No logic, no engine imports — same contract as
cooking_defs.py. The dataclass below is schema, not behaviour.

Ported from the Zenyte reference's CookingComboItemAction enum —
located in the archive at _shared/plugins/itemonitem/
CookingComboItemAction.java, so the levels, xp, delays and messages
below can be checked against the source directly rather than through
the roadmap's transcription — cross-checked against OpenRune-Server's
Kotlin cooking events (DoughMakingEvents / PizzaAssemblyEvents /
PieAssemblyEvents / StewEvents) where they exist. Every sym below was
machine-verified against rev-239 osrs-dumps dump.obj.

Non-obvious rev-239 sym spellings the verification pass surfaced:
    * pie dish             -> piedish (no underscore)
    * pat of butter        -> pot_of_butter (name "Pat of butter")
    * pie intermediates    -> unfinished_<x>_pie_1 / _2
                              (names all read "Part <x> pie")
    * incomplete stews     -> stew1 (potato) / stew2 (meat; unused
                              here — see the stew note below)
    * chopped foods        -> bowl_<x> (the bowl becomes the item)
    * spicy sauce          -> bowl_chilli; chilli con carne ->
                              bowl_chilli+carne ('+' is literal)
    * cooked sweetcorn in a bowl -> bowl_sweetcorn (7088), distinct
                              from the cob sweetcorn_cooked (5988)
    * mushroom (pie)       -> bittercap_mushroom
    * compost              -> bucket_compost (returns bucket_empty)

INPUT MODEL. Each combo consumes ONE of each input group per make.
An input group is a tuple of (sym, returned_sym_or_None) alternatives
— the first alternative present in the inventory is consumed, and if
its `returned` slot is set, that empty container comes back (Zenyte's
ContainerItem/consume=false semantics made explicit per item: dough
hands back the empty pot AND the empty water vessel, a chilli topping
hands back the bowl, chopping consumes the bowl because the bowl IS
the product). inputs[0] is the PRIMARY: the held_u trigger pairs are
derived as (primary alt, X) for every other input alternative and
every tool, so chopping registers both (tomato, bowl) and
(tomato, knife) exactly as the reference does. `tools` are required
in the inventory but never consumed (the knife).

Multiple combos sharing a trigger pair (the four doughs on
flour+water, slice-vs-chunks on fruit+knife) open one skillmulti menu
listing every product; a single-combo pair goes straight to the
quantity flow. Levels gate at selection (Zenyte hasRequirements), not
at menu build, so the menu teaches what exists.

Deviations from the roadmap, each deliberate:
    * "Spicy tomato" — the earlier note here was wrong: the obj does
      exist in rev-239 as bowl_spicytomato (9994, name "Spicy
      tomato"), and the row is in (2g). It is Gnome Restaurant
      content, so nothing consumes it yet.
    * Nettle-water (2k "consume=false on water") — on live the water
      bowl BECOMES the nettle-water; no empty bowl comes back. The
      row consumes bowl_water with no return.
    * Added over the roadmap (live-required for its own rows to be
      reachable): egg & tomato (23, 50xp), mushroom & onion (57,
      55xp), mushroom potato (64, 10xp) — without the first two, the
      egg potato the roadmap DOES list cannot be assembled. Values
      from the wiki (neither reference covers them).
    * Water sources for dough — OpenRune registers jug, bucket AND
      bowl of water; the roadmap lists only the jug. All three are in
      as alternatives (live-faithful), each returning its own empty.
    * Stew — live also allows the meat-first path through stew2; the
      roadmap specifies the potato-first path only, so only stew1 is
      wired. Adding the mirror path later is two more rows.
    * The chinacup (porcelain) nettle-tea pour is left out with the
      roadmap; one more row when POH tea sets matter.

Messages: the dough / pizza / potato-topping lines are Zenyte's
verbatim. The pie-step, chopping, slicing and mixing lines were
written best-effort before the enum was found; the enum's own lines
are listed in cooking_combo_gaps_patch_v1.md §Appendix and differ in
wording (Zenyte chops with "You cut up the X and put it into the
bowl."). Note the archive's copy has "enqueue" wherever it should say
"add" — a find/replace artefact, not a live string.

Anim: only the watermelon slice animates (Zenyte CUT_WATERMELON);
rev-239 seq.sym calls it farming_slice_watermelon = 2269.
"""

from dataclasses import dataclass, field

__all__ = ["ANIM_SLICE_WATERMELON", "COMBOS", "CookCombo",
           "DELAY_DEFAULT", "MODE_CUT", "MODE_MAKE"]

# skillmulti (interface 270 / cs2 2046) verb rows — enum_1809.
MODE_MAKE = 22              # "Make"
MODE_CUT = 12               # "Cut" (the fruit-knife menus)

DELAY_DEFAULT = 3           # ticks per make (Zenyte CookingCombo)
ANIM_SLICE_WATERMELON = 2269    # seq.sym: farming_slice_watermelon


@dataclass(frozen=True)
class CookCombo:
    """One item-on-item assembly.

    inputs: tuple of input GROUPS; each group is a tuple of
    (sym, returned_sym_or_None) alternatives — one alternative per
    group is consumed per make, first-present wins, and a non-None
    second element is the empty container handed back. inputs[0] is
    the primary for trigger derivation (see module doc).
    """
    product: str
    level: int
    xp: float
    inputs: tuple
    msg: str
    tools: tuple = ()           # required, never consumed (knife)
    qty_out: int = 1            # products per make (rings 4, melon 3)
    delay: int = DELAY_DEFAULT  # ticks per make
    mode: int = MODE_MAKE       # skillmulti verb row
    anim: int = None            # per-make anim (watermelon only)


# ── shared alternative groups ──────────────────────────────────────

def _in(sym, ret=None):
    """A single-alternative input group."""
    return ((sym, ret),)


# Any water vessel; each returns its own empty (OpenRune's three
# registered sources).
WATER = (("jug_water", "jug_empty"),
         ("bucket_water", "bucket_empty"),
         ("bowl_water", "bowl_empty"))

# Cooked meat or cooked chicken, interchangeable everywhere the
# roadmap says "cooked meat/chicken".
MEAT = (("cooked_meat", None), ("cooked_chicken", None))

# Pineapple in either prepared form (pizza topping).
PINEAPPLE_BITS = (("pineapple_chunks", None), ("pineapple_ring", None))

# Chocolate in either form (cake).
CHOCOLATE = (("chocolate_bar", None), ("chocolate_dust", None))

# Cooked sweetcorn, on the cob or in a bowl (tuna & corn).
SWEETCORN_COOKED = (("sweetcorn_cooked", None),
                    ("bowl_sweetcorn", "bowl_empty"))


# ── the table ──────────────────────────────────────────────────────
# Grouping and order match the roadmap sections; within a shared
# trigger pair, table order = menu order.

COMBOS = [
    # -- 2a dough: pot of flour + any water, four products, one menu.
    #    Both containers come back empty (OpenRune DoughMakingEvents).
    CookCombo("bread_dough", 1, 0,
              (_in("pot_flour", "pot_empty"), WATER),
              "You mix the water and flour to make some bread dough."),
    CookCombo("pastry_dough", 1, 0,
              (_in("pot_flour", "pot_empty"), WATER),
              "You mix the water and flour to make some pastry dough."),
    CookCombo("pizza_base", 35, 1,
              (_in("pot_flour", "pot_empty"), WATER),
              "You mix the water and flour to make a pizza base."),
    CookCombo("uncooked_pitta_bread", 58, 1,
              (_in("pot_flour", "pot_empty"), WATER),
              "You mix the water and flour to make some pitta dough."),

    # Cake mix (OpenRune CakeEvents.kt). level 1: the 40 is on the bake.
    CookCombo("uncooked_cake", 1, 0,
              (_in("cake_tin"), _in("egg"),
               _in("bucket_milk", "bucket_empty"),
               _in("pot_flour", "pot_empty")),
              "You mix the ingredients into a cake tin."),

    # -- 2b pizza assembly (2-tick cadence per the roadmap) --
    CookCombo("incomplete_pizza", 35, 0,
              (_in("pizza_base"), _in("tomato")),
              "You add the tomato to the pizza.", delay=2),
    CookCombo("uncooked_pizza", 35, 0,
              (_in("incomplete_pizza"), _in("cheese")),
              "You add the cheese to the pizza.", delay=2),
    CookCombo("meat_pizza", 45, 26,
              (_in("plain_pizza"), MEAT),
              "You add the meat to the pizza.", delay=2),
    CookCombo("anchovie_pizza", 55, 39,
              (_in("plain_pizza"), _in("anchovies")),
              "You add the anchovies to the pizza.", delay=2),
    CookCombo("pineapple_pizza", 65, 45,
              (_in("plain_pizza"), PINEAPPLE_BITS),
              "You add the pineapple to the pizza.", delay=2),

    # -- 2c pies: the shell, then the fillings in order --
    CookCombo("pie_shell", 10, 0,
              (_in("pastry_dough"), _in("piedish")),
              "You put the pastry dough into the pie dish to make "
              "a pie shell."),

    CookCombo("uncooked_redberry_pie", 10, 0,
              (_in("pie_shell"), _in("redberries")),
              "You fill the pie with redberries."),
    CookCombo("uncooked_meat_pie", 20, 0,
              (_in("pie_shell"), MEAT),
              "You fill the pie with meat."),
    # Mud pie: compost -> water -> clay; both buckets come back.
    CookCombo("unfinished_mud_pie_1", 29, 0,
              (_in("pie_shell"), _in("bucket_compost", "bucket_empty")),
              "You put the compost into the pie shell."),
    CookCombo("unfinished_mud_pie_2", 29, 0,
              (_in("unfinished_mud_pie_1"),
               _in("bucket_water", "bucket_empty")),
              "You add the water to the pie."),
    CookCombo("uncooked_mud_pie", 29, 0,
              (_in("unfinished_mud_pie_2"), _in("clay")),
              "You add the clay to complete the mud pie."),
    CookCombo("uncooked_apple_pie", 30, 0,
              (_in("pie_shell"), _in("cooking_apple")),
              "You fill the pie with apple."),
    # Garden: tomato -> onion -> cabbage.
    CookCombo("unfinished_garden_pie_1", 34, 0,
              (_in("pie_shell"), _in("tomato")),
              "You add the tomato to the pie."),
    CookCombo("unfinished_garden_pie_2", 34, 0,
              (_in("unfinished_garden_pie_1"), _in("onion")),
              "You add the onion to the pie."),
    CookCombo("uncooked_garden_pie", 34, 0,
              (_in("unfinished_garden_pie_2"), _in("cabbage")),
              "You add the cabbage to complete the garden pie."),
    # Fish: trout -> cod -> potato.
    CookCombo("unfinished_fish_pie_1", 47, 0,
              (_in("pie_shell"), _in("trout")),
              "You add the trout to the pie."),
    CookCombo("unfinished_fish_pie_2", 47, 0,
              (_in("unfinished_fish_pie_1"), _in("cod")),
              "You add the cod to the pie."),
    CookCombo("uncooked_fish_pie", 47, 0,
              (_in("unfinished_fish_pie_2"), _in("potato")),
              "You add the potato to complete the fish pie."),
    CookCombo("uncooked_botanical_pie", 52, 0,
              (_in("pie_shell"), _in("golovanova_top")),
              "You fill the pie with the golovanova fruit top."),
    CookCombo("uncooked_mushroom_pie", 60, 0,
              (_in("pie_shell"), _in("bittercap_mushroom")),
              "You fill the pie with mushrooms."),
    # Admiral: salmon -> tuna -> potato.
    CookCombo("unfinished_admiral_pie_1", 70, 0,
              (_in("pie_shell"), _in("salmon")),
              "You add the salmon to the pie."),
    CookCombo("unfinished_admiral_pie_2", 70, 0,
              (_in("unfinished_admiral_pie_1"), _in("tuna")),
              "You add the tuna to the pie."),
    CookCombo("uncooked_admiral_pie", 70, 0,
              (_in("unfinished_admiral_pie_2"), _in("potato")),
              "You add the potato to complete the admiral pie."),
    CookCombo("uncooked_dragonfruit_pie", 73, 0,
              (_in("pie_shell"), _in("dragonfruit")),
              "You fill the pie with dragonfruit."),
    # Wild: bear -> chompy -> rabbit (all raw).
    CookCombo("unfinished_wild_pie_1", 85, 0,
              (_in("pie_shell"), _in("raw_bear_meat")),
              "You add the bear meat to the pie."),
    CookCombo("unfinished_wild_pie_2", 85, 0,
              (_in("unfinished_wild_pie_1"), _in("raw_chompy")),
              "You add the chompy meat to the pie."),
    CookCombo("uncooked_wild_pie", 85, 0,
              (_in("unfinished_wild_pie_2"), _in("raw_rabbit")),
              "You add the rabbit meat to complete the wild pie."),
    # Summer: strawberry -> watermelon -> apple.
    CookCombo("unfinished_summer_pie_1", 95, 0,
              (_in("pie_shell"), _in("strawberry")),
              "You add the strawberry to the pie."),
    CookCombo("unfinished_summer_pie_2", 95, 0,
              (_in("unfinished_summer_pie_1"), _in("watermelon")),
              "You add the watermelon to the pie."),
    CookCombo("uncooked_summer_pie", 95, 0,
              (_in("unfinished_summer_pie_2"), _in("cooking_apple")),
              "You add the apple to complete the summer pie."),

    # -- 2d stew (potato-first path; the bowl becomes the stew) --
    CookCombo("stew1", 25, 1,
              (_in("bowl_water"), _in("potato")),
              "You cut up the potato and put it into the stew."),
    CookCombo("uncooked_stew", 25, 1,
              (_in("stew1"), MEAT),
              "You add the meat to the stew."),

    # -- 2e baked potato toppings (bowl toppings return the bowl) --
    CookCombo("potato_butter", 39, 40,
              (_in("potato_baked"), _in("pot_of_butter")),
              "You add the butter to the potato."),
    CookCombo("potato_chilli+carne", 41, 15,
              (_in("potato_butter"),
               _in("bowl_chilli+carne", "bowl_empty")),
              "You add the topping to the potato."),
    CookCombo("potato_cheese", 47, 40,
              (_in("potato_butter"), _in("cheese")),
              "You add the cheese to the potato."),
    CookCombo("potato_egg+tomato", 51, 45,
              (_in("potato_butter"), _in("bowl_egg+tomato", "bowl_empty")),
              "You add the egg to the potato."),
    # Added over the roadmap (wiki 64/10) — see module doc.
    CookCombo("potato_mushroom+onion", 64, 10,
              (_in("potato_butter"),
               _in("bowl_mushroom+onion", "bowl_empty")),
              "You add the topping to the potato."),
    CookCombo("potato_tuna+sweetcorn", 68, 10,
              (_in("potato_butter"),
               _in("bowl_tuna+sweetcorn", "bowl_empty")),
              "You add the topping to the potato."),

    # -- bowl mixes feeding 2e (first two added over the roadmap;
    #    two bowls merge into one, so one empty comes back) --
    CookCombo("bowl_egg+tomato", 23, 50,
              (_in("bowl_egg_scrambled"), _in("bowl_tomato", "bowl_empty")),
              "You mix the scrambled egg with the tomato."),
    CookCombo("bowl_mushroom+onion", 57, 55,
              (_in("bowl_mushroom_fried"),
               _in("bowl_onion_fried", "bowl_empty")),
              "You mix the fried mushrooms with the fried onions."),
    # -- 2l tuna & corn --
    CookCombo("bowl_tuna+sweetcorn", 67, 0,
              (_in("bowl_tuna"), SWEETCORN_COOKED),
              "You mix the sweetcorn with the chopped tuna."),

    # -- 2f chopping: ingredient + bowl, knife required; both the
    #    (x, bowl) and (x, knife) pairs trigger (derived) --
    CookCombo("bowl_tomato", 1, 0,
              (_in("tomato"), _in("bowl_empty")),
              "You chop the tomato into the bowl.", tools=("knife",)),
    CookCombo("bowl_onion", 1, 0,
              (_in("onion"), _in("bowl_empty")),
              "You chop the onion into the bowl.", tools=("knife",)),
    CookCombo("bowl_garlic", 1, 0,
              (_in("garlic"), _in("bowl_empty")),
              "You chop the garlic into the bowl.", tools=("knife",)),
    CookCombo("bowl_tuna", 1, 0,
              (_in("tuna"), _in("bowl_empty")),
              "You chop the tuna into the bowl.", tools=("knife",)),
    CookCombo("bowl_ugthanki", 1, 0,
              (_in("cooked_ugthanki_meat"), _in("bowl_empty")),
              "You chop the ugthanki meat into the bowl.",
              tools=("knife",)),
    # RECONSTRUCTED — in no reference; verify inputs against live.
    CookCombo("bowl_mushroom_raw", 1, 0,
              (_in("bittercap_mushroom"), _in("bowl_empty")),
              "You chop the mushroom into the bowl.", tools=("knife",)),

    # -- 2g spicy sauce chain --
    CookCombo("bowl_spicytomato", 1, 0,
              (_in("bowl_tomato"), _in("gnome_spice")),
              "You mix the gnome spice into the bowl of tomato."),
    CookCombo("bowl_chilli", 9, 25,
              (_in("bowl_garlic"), _in("gnome_spice")),
              "You mix the gnome spice with the chopped garlic to "
              "make a spicy sauce."),
    CookCombo("bowl_chilli+carne", 9, 25,
              (_in("bowl_chilli"), MEAT),
              "You mix the meat with the spicy sauce."),

    # -- 2h scrambled egg, bowl step (cook it on a range after) --
    CookCombo("bowl_egg_raw", 13, 0,
              (_in("egg"), _in("bowl_empty")),
              "You crack the egg into the bowl."),

    # -- 2i chocolate: the grind, then the cake (bar or dust) --
    CookCombo("chocolate_dust", 1, 0, (_in("chocolate_bar"),),
              "You grind the chocolate bar into a fine dust.",
              tools=("pestle_and_mortar",)),
    CookCombo("chocolate_cake", 50, 30,
              (_in("cake"), CHOCOLATE),
              "You add the chocolate to the cake."),

    # -- 2j fruit slicing (Cut menus, 1-tick, knife, xp 1);
    #    slice/chunk pairs share the (fruit, knife) trigger --
    CookCombo("orange_slices", 1, 1, (_in("orange"),),
              "You slice the orange.", tools=("knife",),
              delay=1, mode=MODE_CUT),
    CookCombo("orange_chunks", 1, 1, (_in("orange"),),
              "You chop the orange into chunks.", tools=("knife",),
              delay=1, mode=MODE_CUT),
    CookCombo("pineapple_ring", 1, 1, (_in("pineapple"),),
              "You slice the pineapple into rings.", tools=("knife",),
              qty_out=4, delay=1, mode=MODE_CUT),
    CookCombo("pineapple_chunks", 1, 1, (_in("pineapple"),),
              "You chop the pineapple into chunks.", tools=("knife",),
              delay=1, mode=MODE_CUT),
    CookCombo("lime_slices", 1, 1, (_in("lime"),),
              "You slice the lime.", tools=("knife",),
              delay=1, mode=MODE_CUT),
    CookCombo("lime_chunks", 1, 1, (_in("lime"),),
              "You chop the lime into chunks.", tools=("knife",),
              delay=1, mode=MODE_CUT),
    CookCombo("lemon_slices", 1, 1, (_in("lemon"),),
              "You slice the lemon.", tools=("knife",),
              delay=1, mode=MODE_CUT),
    CookCombo("lemon_chunks", 1, 1, (_in("lemon"),),
              "You chop the lemon into chunks.", tools=("knife",),
              delay=1, mode=MODE_CUT),
    CookCombo("watermelon_slice", 1, 1, (_in("watermelon"),),
              "You slice the watermelon into three slices.",
              tools=("knife",), qty_out=3, delay=1, mode=MODE_CUT,
              anim=ANIM_SLICE_WATERMELON),

    # -- 2k nettle tea chain (bake the nettle-water on a range; the
    #    warmed nettle tea then pours into a cup) --
    CookCombo("bowl_nettlewater", 1, 1,
              (_in("bowl_water"), _in("nettles_picked")),
              "You place the nettles into the bowl of water."),
    CookCombo("cup_of_nettletea", 1, 1,
              (_in("cup_empty"), _in("bowl_nettletea", "bowl_empty")),
              "You pour the nettle tea into the cup."),
]
