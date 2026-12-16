"""
content/items/containers.py — filling and emptying water vessels.

Not a skill: no xp, no level, and no reference implementation in
OpenRune or rsmod. Cooking, Herblore, Farming and Construction all
consume it — until now jug_water / bucket_water / bowl_water were
shop-or-spawn only, and farming.py's watering cans could never refill.

FILL is use-item-on-loc: rev-239 water sources carry NO ops, so they
are reachable only through OPLOCT. Registered per VESSEL
(on_op_loc_u_obj, cooking.py's raw-food-on-range shape) — 6 obj
registrations instead of 83 loc ones — then the loc is checked against
SOURCES. One click fills every vessel of that type in the inventory;
the wiki's Hosidius rate (3 inventories a minute) is only reachable if
a fill is inventory-wide.

EMPTY is iop4 on each filled vessel (dump.obj), so held_op4, and only
the clicked one. Watering cans carry no Empty op and so have no row.

COLLISIONS checked: cooking.py owns bowl_water on loc_u_obj (the oven
warmer) — a different event from the held_op4 claimed here; farming.py
owns watering_can_1..8 and the Zeah can on loc_u_obj, so only
watering_can_0 is taken below; nothing else claims held_op4.

SOURCES: every rev-239 loc named Sink / Fountain / Well / Tap /
Water pump / Waterpump / Water barrel carrying no ops. On these names
an op means something else — Climb-down and Search wells are dungeon
entrances, Deposit troughs are animal feed — and the op-bearing locs
that DO fill on live are all minigame or instanced
(blast_furnace_sink, tempoross_water_pump*, gauntlet_sink,
icthalarins_waters_edge), excluded exactly as cooking_defs excludes
the Gauntlet ranges. Also dropped from the no-op set: decorative
"Water" (waterfalls, dorgesh wall anims, inactivefishspot), food
troughs, fairy_trough, the two cider applebarrel taps, the drained /
frozen / blood / shadow / splash fountain variants, the ruined Drakan
wells, the damaged and burning brewery pumps, and both *_noop scenery
copies.

Three judgement calls, kept IN and easy to drop: castlewars_tap,
goldfountain, greybox_utility_sink01.

Messages are best-effort live-style (the plural is a naive +s over
five known names) — flagged for a live capture. Emptying is silent.
"""

__all__ = ["ContainerPlugin"]

import logging

from api.player_output.ui_api import mes
from api.script.script_dsl import (on_op_held, on_op_loc_u_obj,
                                   resolve_sym)
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                             inv_remove, inv_send)

logger = logging.getLogger("rsprox.items")

NOTHING_MSG = "Nothing interesting happens."

# empty sym -> filled sym. Cans fill to full from any state.
VESSELS = {
    "bucket_empty": "bucket_water",
    "jug_empty": "jug_water",
    "bowl_empty": "bowl_water",
    "vial_empty": "vial_water",
    "cup_empty": "cup_water",
}
# Only the EMPTY can: farming.py already owns loc_u_obj for cans 1-8
# and the Zeah can (its item-on-patch route), so registering those here
# would either raise on a duplicate key or steal watering from patches.
# Refilling a partly-full can belongs in farming's _on_item_on_patch,
# two lines against the SOURCES set exported below.
VESSELS["watering_can_0"] = "watering_can_8"

# filled sym -> empty sym, for iop4 Empty.
EMPTIABLE = {"bucket_water": "bucket_empty", "jug_water": "jug_empty",
             "bowl_water": "bowl_empty", "vial_water": "vial_empty",
             "cup_water": "cup_empty"}

SOURCES = (
    # sink (31)
    "100_dave_sink", "aide_sink", "akd_shayzien_sink",
    "con_contract_hosidius_north_sink_fixed", "contact_sink",
    "darkm_middle_sink", "darkm_poor_sink", "darkm_rich_sink",
    "deal_sink", "dorgesh_sink", "dwarf_keldagrim_sink",
    "fai_varrock_cooking_kitchen_sink", "fai_varrock_dirty_sink",
    "fai_varrock_posh_sink", "farm_sink", "greybox_utility_sink01",
    "kr_sin_sink2", "kr_sink", "lovakengj_sink",
    "lunar_moonclan_sink", "lunar_moonclan_sink_small",
    "mortton_sink", "myq6_kitchen01_sink01", "piscarilius_sink_01",
    "piscarilius_sink_02", "qip_cook_sink",
    "qip_sheep_shearer_sink", "rimmington_sink", "sink", "sink2",
    "swan_sink1",
    # fountain (20)
    "aldarin_fountain01", "aldarin_fountain02", "ates_fountain",
    "civitas_fountain01", "darkm_fountain", "dorgesh_fountain",
    "draynor_fountain", "elid_fountain", "fai_falador_fountain",
    "fai_varrock_central_square01", "fai_varrock_small_fountain",
    "feud_fountain", "fountain", "fountain_2x3",
    "fountain_sangvesti01_default01",
    "fountain_sangvesti01_default02", "goldfountain",
    "hos_fountain", "shayzien_fountain",
    "talkasti01_fountain01_default01",
    # well (17)
    "aldarin_well", "burgh_well", "desertwell",
    "dwarf_keldagrim_well", "elf_village_well", "fai_falador_well",
    "fai_varrock_well", "feud_desert_well", "fossil_well_built",
    "four_diamonds_well", "gh_well", "gnome_well", "mole_well",
    "rellekka_well", "sote_well_normal", "well", "well_oasis",
    # waterpump (3)
    "barrows_waterpump", "fai_falador_waterpump",
    "fai_varrock_waterpump",
    # water pump (5)
    "amenity_water_pump_built", "brew_water_pump",
    "fortis_water_pump", "pandemonium_water_pump",
    "sink_lassar01_default01",
    # water barrel (4)
    "farm_water_barrel1", "farm_water_barrel2", "water_barrel1",
    "water_barrel2",
    # tap (3)
    "castlewars_tap", "viking_seers_tap", "viking_tap",
)


class ContainerPlugin(PluginScript):

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        self._sources = {resolve_sym("loc", s) for s in SOURCES}
        self._fill = {}
        self._names = {}
        for empty, full in VESSELS.items():
            eid = resolve_sym("obj", empty)
            self._fill[eid] = resolve_sym("obj", full)
            self._names[eid] = self._obj_name(server, eid, empty)
            on_op_loc_u_obj(bus, eid, self._on_fill)
        self._empty = {}
        for full, empty in EMPTIABLE.items():
            fid = resolve_sym("obj", full)
            self._empty[fid] = resolve_sym("obj", empty)
            on_op_held(bus, 4, fid, self._on_empty)
        logger.info(f"ContainerPlugin: {len(self._fill)} vessel(s), "
                    f"{len(self._sources)} source loc(s)")

    def _obj_name(self, server, obj_id, sym):
        defn = server.entity_defs.objs.get(obj_id)
        if defn is None or not defn.name:
            raise ValueError(f"ContainerPlugin: obj {sym!r} ({obj_id}) "
                             f"has no definition/name")
        return defn.name.lower()

    def _on_fill(self, session=None, info=None, **_):
        """A vessel used on some loc. We own the obj id globally, so a
        non-source loc gets the classic line and the flow ends."""
        obj_id = info["obj"]
        full_id = self._fill.get(obj_id)
        if full_id is None:
            return
        if info["id"] not in self._sources:
            mes(session, NOTHING_MSG)
            return
        inv = _get_inv(session)
        count = inv_count(inv, obj_id)      # the id is client-supplied
        if count < 1:
            mes(session, NOTHING_MSG)
            return
        inv_remove(inv, obj_id, count)
        inv_add(inv, self.server, full_id, count)
        inv_send(session, inv)
        name = self._names[obj_id]
        mes(session, f"You fill the {name} with water." if count == 1
            else f"You fill the {name}s with water.")

    def _on_empty(self, session=None, obj_id=None, **_):
        empty_id = self._empty.get(obj_id)
        inv = _get_inv(session)
        if empty_id is None or not inv_has(inv, obj_id):
            return
        inv_remove(inv, obj_id, 1)
        inv_add(inv, self.server, empty_id, 1)
        inv_send(session, inv)
