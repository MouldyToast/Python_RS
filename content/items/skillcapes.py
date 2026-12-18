__all__ = ["SkillcapePlugin"]

from functools import partial

from api.areas import KOUREND_VISITED
from api.combat.combat_weapon.combat_equipment import WEARPOS_BACK
from api.player.worn.equipment_checks import MAX_CAPE, MAX_CAPE_WORN, PRAYER_CAPES, WORN_FORMS
from api.player_output.dialogs import choice_dialog
from api.player_output.output import _flush_varps, _play_player_anim
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, on_op_held_subop, on_op_worn, on_op_worn_subop
from api.spells_autocast.autocast_weapons import active_spellbook, set_spellbook
from api.stats.stats import (
    STAT_CRAFTING, STAT_FARMING, STAT_HITPOINTS, STAT_IDS, STAT_PRAYER,
    base_level, boost_stat, set_run_energy,
)
from content.consumables.consumables import apply_stamina
from engine.events.event_bus import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_has,
                             inv_has_space, inv_send)
from engine.game.teleport import TELE_DELAY, standard_teleport

CAPES = {
    "attack":       (9747, 9748),
    "strength":     (9750, 9751),
    "defence":      (9753, 9754),
    "ranged":       (9756, 9757),
    "prayer":       PRAYER_CAPES,
    "magic":        (9762, 9763),
    "runecraft":    (9765, 9766),
    "hitpoints":    (9768, 9769),
    "agility":      (9771, 9772),
    "herblore":     (9774, 9775),
    "thieving":     (9777, 9778),
    "crafting":     (9780, 9781),
    "fletching":    (9783, 9784),
    "slayer":       (9786, 9787),
    "construction": (9789, 9790),
    "mining":       (9792, 9793),
    "smithing":     (9795, 9796),
    "fishing":      (9798, 9799),
    "cooking":      (9801, 9802),
    "firemaking":   (9804, 9805),
    "woodcutting":  (9807, 9808),
    "farming":      (9810, 9811),
    "hunter":       (9948, 9949),
    "sailing":      (31288, 31290),
}

WORN_CAPE_STATS = {
    WORN_FORMS.get(cape, cape): STAT_IDS[skill]
    for skill, capes in CAPES.items()
    for cape in capes
}

SEARCH_ANIM = 1376

MAX_CAPE_IDS = frozenset((MAX_CAPE, MAX_CAPE_WORN, 13329, 13331, 13333, 13335, 13337, 20760, 21285))

CAPE_ACTION_DELAY = 5

WARRIORS_GUILD = (2846, 3541, 0)
FISHING_GUILD = (2611, 3393, 0)
CRAFTING_GUILD = (2933, 3285, 0)
FARMING_GUILD = (1248, 3718, 0)
OTTOS_GROTTO = (2501, 3488, 0)
FELDIP_HILLS = (2525, 2916, 0)
WILDERNESS_CHIN = (3138, 3783, 0)
HUNTER_GUILD = (1558, 3046, 0)
PANDEMONIUM = (3048, 2972, 0)

CONSTRUCTION_PORTALS = {
    "Rimmington": (2954, 3224, 0),
    "Taverley": (2894, 3465, 0),
    "Pollnivneach": (3340, 3004, 0),
    "Hosidius": (1744, 3517, 0),
    "Aldarin": (1422, 2965, 0),
    "Rellekka": (2670, 3632, 0),
    "Brimhaven": (2758, 3178, 0),
    "Yanille": (2544, 3095, 0),
    "Prifddinas": (3239, 6076, 0),
}

HUNTING_GROUNDS = {
    "Carnivorous chinchompas": FELDIP_HILLS,
    "Black chinchompas": WILDERNESS_CHIN,
}

SPELLBOOK_NAMES = ["Standard", "Ancient", "Lunar", "Arceuus"]

def is_wearing_cape(session, skill_name):
    worn = getattr(session, "worn", None)
    if not worn or skill_name not in CAPES:
        return False
    cape = worn[WEARPOS_BACK]
    return cape is not None and (
        cape[0] in MAX_CAPE_IDS or WORN_CAPE_STATS.get(cape[0]) == STAT_IDS[skill_name]
    )


class SkillcapePlugin(PluginScript):
    def startup(self, bus, server):
        self.server = server

        for cape, stat in WORN_CAPE_STATS.items():
            if stat not in (STAT_HITPOINTS, STAT_PRAYER):
                on_op_worn(bus, 2, cape, self._boost)

        for skill, op, handler in (
            ("fletching", 3, self._fletching_search),
            ("herblore", 3, self._herblore_search),
            ("magic", 4, self._magic_check),
            ("strength", 3, partial(self._cape_teleport, WARRIORS_GUILD)),
            ("fishing", 3, partial(self._cape_teleport, FISHING_GUILD)),
            ("fishing", 4, partial(self._cape_teleport, OTTOS_GROTTO)),
            ("crafting", 3, partial(self._cape_teleport, CRAFTING_GUILD)),
            ("farming", 3, partial(self._cape_teleport, FARMING_GUILD)),
        ):
            for cape_id in CAPES[skill]:
                on_op_held(bus, op, cape_id, handler)
                on_op_worn(bus, op, cape_id, handler)

        for cape_id in CAPES["agility"]:
            on_op_held(bus, 3, cape_id, self._agility_stamina)

        for cape_id in CAPES["magic"]:
            on_op_held(bus, 3, cape_id, self._magic_spellbook)
            on_op_held_subop(bus, 3, cape_id, self._spellbook_subop)
            on_op_worn_subop(bus, 3, cape_id, self._spellbook_subop)

        hunting = partial(self._teleport_menu, "Where would you like to hunt?", HUNTING_GROUNDS)
        for cape_id in CAPES["hunter"]:
            on_op_held(bus, 3, cape_id, hunting)
            on_op_held_subop(bus, 3, cape_id, partial(self._teleport_subop, self._HUNTER_SUBOPS))
            for row, destination in self._HUNTER_SUBOPS.items():
                on_op_worn(bus, row + 2, cape_id, partial(self._cape_teleport, destination))

        portal_choices = {name: CONSTRUCTION_PORTALS[name] for name in
                          ("Rimmington", "Taverley", "Pollnivneach", "Hosidius", "Rellekka")}
        choose_portal = partial(self._teleport_menu, "Teleport to which portal?", portal_choices)
        portal = partial(self._teleport_subop, self._PORTAL_SUBOPS)
        for cape_id in CAPES["construction"]:
            on_op_held(bus, 3, cape_id, choose_portal)
            on_op_held_subop(bus, 3, cape_id, portal)
            on_op_worn_subop(bus, 3, cape_id, portal)
        on_op_worn(bus, 3, MAX_CAPE_WORN, partial(self._cape_teleport, CRAFTING_GUILD))
        on_op_worn_subop(bus, 4, MAX_CAPE_WORN, partial(self._teleport_subop, self._MAX_GUILDS))
        on_op_worn_subop(bus, 5, MAX_CAPE_WORN, partial(self._teleport_subop, self._MAX_SKILLING))
        on_op_worn_subop(bus, 6, MAX_CAPE_WORN, portal)
        on_op_held_subop(bus, 2, MAX_CAPE, partial(self._teleport_subop, self._MAX_TELE_SUBOPS))
        for held_op, worn_op, handler in (
            (3, 7, self._spellbook_subop),
            (4, 8, self._feature_subop),
        ):
            on_op_held_subop(bus, held_op, MAX_CAPE, handler)
            on_op_worn_subop(bus, worn_op, MAX_CAPE_WORN, handler)

    @staticmethod
    def _has_level(session, stat):
        if stat is None or base_level(session.stats, stat) >= 99:
            return True
        mes(session, "You need to have a level of 99 in that skill.")
        return False

    def _boost(self, session, obj_id, **_):
        stat = WORN_CAPE_STATS[obj_id]
        if self._has_level(session, stat):
            boost_stat(session, stat, 1)

    def _fletching_search(self, session, **_):
        CROSSBOW = 9174
        GRAPPLE = 9419
        inv = _get_inv(session)
        if inv_has(inv, CROSSBOW) and inv_has(inv, GRAPPLE):
            mes(session, "You already have a crossbow and a mith "
                         "grapple with you.")
            return
        if inv.free_space() < 2:
            mes(session, "You need some more free inventory space.")
            return
        inv_add(inv, self.server, CROSSBOW, 1)
        inv_add(inv, self.server, GRAPPLE, 1)
        inv_send(session, inv)
        _play_player_anim(session, session.combat, SEARCH_ANIM, prio=0)
        mes(session, "You search the cape and find a bronze crossbow "
                     "and mithril grapple.")

    def _herblore_search(self, session, **_):
        VIAL_OF_WATER = 227
        inv = _get_inv(session)
        if not inv_has_space(inv, self.server, VIAL_OF_WATER, 1):
            mes(session, "You need some more free inventory space.")
            return
        inv_add(inv, self.server, VIAL_OF_WATER, 1)
        inv_send(session, inv)
        _play_player_anim(session, session.combat, SEARCH_ANIM, prio=0)
        mes(session, "You search the cape and find a vial of water.")

    def _agility_stamina(self, session, **_):
        set_run_energy(session, 100)
        apply_stamina(session, self.server.tick)
        _play_player_anim(session, session.combat, SEARCH_ANIM, prio=0)
        mes(session, "Your run energy has been fully restored and "
                     "you feel invigorated.")

    def _cape_teleport(self, destination, session, obj_id, slot=None, wearpos=None, container=None, **_):
        if session.combat.action_delay > self.server.tick:
            return

        if wearpos is not None:
            container, slot = session.worn, wearpos
        elif container is None:
            container = _get_inv(session)
        selected = container[slot]
        if selected is None or selected[0] != obj_id:
            return
        stat = WORN_CAPE_STATS.get(obj_id)
        if not self._has_level(session, stat):
            return

        def still_valid():
            if container[slot] is not selected:
                return False
            if stat == STAT_FARMING and not session.varps.get_varbit(KOUREND_VISITED):
                mes(session, "You must travel to Great Kourend before you can use this teleport.")
                return False
            return True

        delay = 4 if stat == STAT_CRAFTING else TELE_DELAY
        if standard_teleport(session, *destination, delay=delay, still_valid=still_valid):
            session.combat.action_delay = self.server.tick + CAPE_ACTION_DELAY

    def _teleport_menu(self, title, destinations, session, slot, obj_id, **_):
        options = list(destinations)

        def choose(pick):
            self._cape_teleport(destinations[options[pick - 1]], session, obj_id, slot=slot)

        choice_dialog(session, title, options, choose)

    def _magic_spellbook(self, session, slot, **_):
        inv = _get_inv(session)
        cape = inv[slot]
        current = active_spellbook(session)
        books = [index for index in range(len(SPELLBOOK_NAMES)) if index != current]
        options = [SPELLBOOK_NAMES[index] for index in books]

        def choose(pick):
            if inv[slot] is cape:
                self._switch_spellbook(session, books[pick - 1])

        choice_dialog(session, "Switch to which spellbook?", options, choose)

    def _switch_spellbook(self, session, book):
        if not set_spellbook(session, book, getattr(self.server, "autocast_weapons", None)):
            mes(session, "You are already on that spellbook.")
            return
        _flush_varps(session)
        mes(session, f"You switch to the {SPELLBOOK_NAMES[book]} spellbook.")

    def _magic_check(self, session, **_):
        current = active_spellbook(session)
        name = SPELLBOOK_NAMES[current]
        mes(session, f"Your spellbook is currently set to {name}.")

    _HUNTER_SUBOPS = {1: HUNTER_GUILD, 2: FELDIP_HILLS, 3: WILDERNESS_CHIN}
    _PORTAL_SUBOPS = dict(enumerate(CONSTRUCTION_PORTALS.values(), start=2))
    _MAX_TELE_SUBOPS = {
        1: WARRIORS_GUILD,
        2: FISHING_GUILD,
        3: CRAFTING_GUILD,
        4: FARMING_GUILD,
        5: OTTOS_GROTTO,
        6: FELDIP_HILLS,
        7: WILDERNESS_CHIN,
        8: HUNTER_GUILD,
        9: PANDEMONIUM,
        **dict(enumerate(CONSTRUCTION_PORTALS.values(), start=11)),
    }
    _MAX_GUILDS = {
        1: CRAFTING_GUILD,
        2: FARMING_GUILD,
        3: FISHING_GUILD,
        4: HUNTER_GUILD,
        5: WARRIORS_GUILD,
    }
    _MAX_SKILLING = {
        1: OTTOS_GROTTO,
        2: FELDIP_HILLS,
        3: WILDERNESS_CHIN,
        4: PANDEMONIUM,
    }

    def _teleport_subop(self, destinations, subop, **event):
        destination = destinations.get(subop)
        if destination is not None:
            self._cape_teleport(destination, **event)

    def _spellbook_subop(self, session, subop, obj_id, **_):
        if subop == 5 and obj_id in (MAX_CAPE, MAX_CAPE_WORN):
            self._magic_check(session)
        elif 1 <= subop <= len(SPELLBOOK_NAMES):
            self._switch_spellbook(session, subop - 1)

    def _feature_subop(self, session, subop, **_):
        if subop == 1:
            self._fletching_search(session)
        elif subop == 4:
            self._agility_stamina(session)
