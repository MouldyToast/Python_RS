__all__ = ["SkillcapePlugin"]

from functools import partial

from api.combat.combat_weapon.combat_equipment import WEARPOS_BACK
from api.config import refs
from api.player.worn.equipment_checks import MAX_CAPE, MAX_CAPE_WORN
from api.player_output.dialogs import choice_dialog
from api.player_output.output import _flush_varps, _play_player_anim
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, on_op_held_subop, on_op_worn, on_op_worn_subop
from api.stats.stats import STAT_CRAFTING, STAT_IDS, base_level, set_run_energy
from content.consumables.consumables import apply_stamina
from engine.events.event_bus import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_has,
                             inv_has_space, inv_send)
from engine.game.teleport import TELE_DELAY, standard_teleport

CAPES = {
    "attack":       (9747, 9748),
    "strength":     (9750, 9751),
    "defence":      (9753, 9754),
    "ranging":      (9756, 9757),
    "prayer":       (9759, 9760),
    "magic":        (9762, 9763),
    "runecrafting":  (9765, 9766),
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
}

SEARCH_ANIM = 1376
VARBIT_SPELLBOOK = refs.varbits.spellbook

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
    pair = CAPES.get(skill_name)
    worn = getattr(session, "worn", None)
    if not pair or not worn:
        return False
    cape = worn[WEARPOS_BACK]
    return cape is not None and (cape[0] in pair or cape[0] in MAX_CAPE_IDS)


class SkillcapePlugin(PluginScript):
    _TELEPORT_STATS = {
        cape: STAT_IDS[skill]
        for skill in ("strength", "fishing", "crafting", "farming", "hunter", "construction")
        for cape in CAPES[skill]
    }

    def startup(self, bus, server):
        self.server = server

        portal_choices = {name: CONSTRUCTION_PORTALS[name] for name in
                          ("Rimmington", "Taverley", "Pollnivneach", "Hosidius", "Rellekka")}
        perks = [
            ("fletching",    3, self._fletching_search),
            ("herblore",     3, self._herblore_search),
            ("agility",      3, self._agility_stamina),
            ("construction", 3, partial(self._teleport_menu, "Teleport to which portal?", portal_choices)),
            ("hunter", 3, partial(self._teleport_menu, "Where would you like to hunt?", HUNTING_GROUNDS)),
            ("magic",        3, self._magic_spellbook),
            ("magic",        4, self._magic_check),
        ]

        for skill_name, op, handler in perks:
            for cape_id in CAPES[skill_name]:
                on_op_held(bus, op, cape_id, handler)

        for skill, op, destination in (
            ("strength", 3, WARRIORS_GUILD),
            ("fishing", 3, FISHING_GUILD),
            ("fishing", 4, OTTOS_GROTTO),
            ("crafting", 3, CRAFTING_GUILD),
            ("farming", 3, FARMING_GUILD),
        ):
            teleport = partial(self._cape_teleport, destination)
            for cape_id in CAPES[skill]:
                on_op_held(bus, op, cape_id, teleport)
                on_op_worn(bus, op, cape_id, teleport)

        for cape_id in CAPES["hunter"]:
            on_op_held_subop(bus, 3, cape_id, partial(self._teleport_subop, self._HUNTER_SUBOPS))
            for row, destination in self._HUNTER_SUBOPS.items():
                on_op_worn(bus, row + 2, cape_id, partial(self._cape_teleport, destination))

        portal = partial(self._teleport_subop, self._PORTAL_SUBOPS)
        for cape_id in CAPES["construction"]:
            on_op_held_subop(bus, 3, cape_id, portal)
            on_op_worn_subop(bus, 3, cape_id, portal)
        on_op_worn(bus, 3, MAX_CAPE_WORN, partial(self._cape_teleport, CRAFTING_GUILD))
        on_op_worn_subop(bus, 4, MAX_CAPE_WORN, partial(self._teleport_subop, self._MAX_GUILDS))
        on_op_worn_subop(bus, 5, MAX_CAPE_WORN, partial(self._teleport_subop, self._MAX_SKILLING))
        on_op_worn_subop(bus, 6, MAX_CAPE_WORN, portal)
        on_op_held_subop(bus, 2, MAX_CAPE, partial(self._teleport_subop, self._MAX_TELE_SUBOPS))
        on_op_held_subop(bus, 3, MAX_CAPE, self._spellbook_subop)
        on_op_held_subop(bus, 4, MAX_CAPE, self._feature_subop)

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
        stat = self._TELEPORT_STATS.get(obj_id)
        if stat is not None and base_level(session.stats, stat) < 99:
            mes(session, "You need to have a level of 99 in that skill.")
            return

        def still_in_slot():
            return container[slot] is selected

        delay = 4 if stat == STAT_CRAFTING else TELE_DELAY
        if standard_teleport(session, *destination, delay=delay, still_valid=still_in_slot):
            session.combat.action_delay = self.server.tick + CAPE_ACTION_DELAY

    def _teleport_menu(self, title, destinations, session, slot, obj_id, **_):
        options = list(destinations)

        def choose(pick):
            self._cape_teleport(destinations[options[pick - 1]], session, obj_id, slot=slot)

        choice_dialog(session, title, options, choose)

    def _magic_spellbook(self, session, **_):
        current = session.varps.get_varbit(VARBIT_SPELLBOOK)
        books = [index for index in range(len(SPELLBOOK_NAMES)) if index != current]
        options = [SPELLBOOK_NAMES[index] for index in books]
        choice_dialog(session, "Switch to which spellbook?", options,
                      lambda pick: self._switch_spellbook(session, books[pick - 1]))

    def _switch_spellbook(self, session, book):
        if session.varps.get_varbit(VARBIT_SPELLBOOK) == book:
            mes(session, "You are already on that spellbook.")
            return
        session.varps.set_varbit(VARBIT_SPELLBOOK, book)
        _flush_varps(session)
        mes(session, f"You switch to the {SPELLBOOK_NAMES[book]} spellbook.")

    def _magic_check(self, session, **_):
        current = session.varps.get_varbit(VARBIT_SPELLBOOK)
        name = SPELLBOOK_NAMES[current] if current < len(SPELLBOOK_NAMES) else "Unknown"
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

    def _spellbook_subop(self, session, subop, **_):
        if subop == 5:
            self._magic_check(session)
        elif 1 <= subop <= len(SPELLBOOK_NAMES):
            self._switch_spellbook(session, subop - 1)

    def _feature_subop(self, session, subop, **_):
        if subop == 1:
            self._fletching_search(session)
        elif subop == 4:
            self._agility_stamina(session)
