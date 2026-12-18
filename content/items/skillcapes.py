__all__ = ["SkillcapePlugin"]

from functools import partial

from api.config import refs
from api.player_output.dialogs import choice_dialog
from api.player_output.output import _flush_varps, _play_player_anim
from api.player_output.ui_api import mes
from api.script.script_dsl import on_if_subop, on_op_held
from api.stats.stats import STAT_CONSTRUCTION, base_level, set_run_energy
from content.consumables.consumables import apply_stamina
from engine.events.event_bus import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_has,
                             inv_has_space, inv_send)
from engine.game.teleport import standard_teleport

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

MAX_CAPE = 13280
MAX_CAPE_IDS = frozenset((MAX_CAPE, 13329, 13331, 13333, 13335, 13337, 20760, 21285))

CAPE_ACTION_DELAY = 5

TELE_DESTINATIONS = {
    "warriors_guild": (2846, 3541, 0),
    "crafting_guild": (2933, 3285, 0),
    "farming_guild": (1248, 3718, 0),
    "fishing_guild": (2611, 3393, 0),
    "ottos_grotto": (2501, 3488, 0),
    "feldip_hills": (2525, 2916, 0),
    "wilderness_chin": (3138, 3783, 0),
}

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
    "Carnivorous chinchompas": TELE_DESTINATIONS["feldip_hills"],
    "Black chinchompas": TELE_DESTINATIONS["wilderness_chin"],
}

SPELLBOOK_NAMES = ["Standard", "Ancient", "Lunar", "Arceuus"]

# Cape slot in session.worn — WEARPOS_BACK from combat_equipment.py.
_WEARPOS_BACK = 1


def is_wearing_cape(session, skill_name):
    """True if the player is wearing this skill's cape (or any max cape).

    Public API for passive perk checks in other skill plugins — e.g.
    cooking.py can call ``is_wearing_cape(session, "cooking")`` to
    check burn immunity without hardcoding cape IDs.
    """
    pair = CAPES.get(skill_name)
    if pair is None:
        return False
    worn = getattr(session, "worn", None)
    if not worn:
        return False
    slot = worn[_WEARPOS_BACK]
    if slot is None:
        return False
    obj_id = slot[0]
    return obj_id in (pair[0], pair[1]) or obj_id in MAX_CAPE_IDS


class SkillcapePlugin(PluginScript):

    def startup(self, bus, server):
        self.server = server

        portal_choices = {name: CONSTRUCTION_PORTALS[name] for name in
                          ("Rimmington", "Taverley", "Pollnivneach", "Hosidius", "Rellekka")}
        perks = [
            ("fletching",    3, self._fletching_search),
            ("herblore",     3, self._herblore_search),
            ("agility",      3, self._agility_stamina),
            ("strength", 3, partial(self._cape_teleport, TELE_DESTINATIONS["warriors_guild"])),
            ("crafting", 3, partial(self._cape_teleport, TELE_DESTINATIONS["crafting_guild"])),
            ("farming", 3, partial(self._cape_teleport, TELE_DESTINATIONS["farming_guild"])),
            ("fishing", 3, partial(self._cape_teleport, TELE_DESTINATIONS["fishing_guild"])),
            ("fishing", 4, partial(self._cape_teleport, TELE_DESTINATIONS["ottos_grotto"])),
            ("construction", 3, partial(self._teleport_menu, "Teleport to which portal?", portal_choices)),
            ("hunter", 3, partial(self._teleport_menu, "Where would you like to hunt?", HUNTING_GROUNDS)),
            ("magic",        3, self._magic_spellbook),
            ("magic",        4, self._magic_check),
        ]

        for skill_name, op, handler in perks:
            for cape_id in CAPES[skill_name]:
                on_op_held(bus, op, cape_id, handler)

        for cape_id in CAPES["construction"]:
            on_if_subop(bus, cape_id, 3, self._cape_subop)
        for op in (2, 3, 4):
            on_if_subop(bus, MAX_CAPE, op, self._cape_subop)

    def _fletching_search(self, session=None, **kw):
        """Search → bronze crossbow (9174) + mithril grapple (9419).
        OpenRune: FletchingCape.java. No daily cap yet."""
        CROSSBOW = 9174   # xbows_crossbow_bronze
        GRAPPLE  = 9419   # xbows_grapple_tip_bolt_mithril_rope
        inv = _get_inv(session)
        if inv_has(inv, CROSSBOW) and inv_has(inv, GRAPPLE):
            mes(session, "You already have a crossbow and a mith "
                         "grapple with you.")
            return
        if not inv_has_space(inv, self.server, CROSSBOW, 1) \
           or not inv_has_space(inv, self.server, GRAPPLE, 1):
            mes(session, "You need some more free inventory space.")
            return
        inv_add(inv, self.server, CROSSBOW, 1)
        inv_add(inv, self.server, GRAPPLE, 1)
        inv_send(session, inv)
        _play_player_anim(session, session.combat, SEARCH_ANIM,
                          prio=0)
        mes(session, "You search the cape and find a bronze crossbow "
                     "and mithril grapple.")

    def _herblore_search(self, session=None, **kw):
        """Search → vial of water. OpenRune: HerbloreCape.java.
        No daily cap yet."""
        VIAL_OF_WATER = 227   # vial_of_water
        inv = _get_inv(session)
        if not inv_has_space(inv, self.server, VIAL_OF_WATER, 1):
            mes(session, "You need some more free inventory space.")
            return
        inv_add(inv, self.server, VIAL_OF_WATER, 1)
        inv_send(session, inv)
        _play_player_anim(session, session.combat, SEARCH_ANIM,
                          prio=0)
        mes(session, "You search the cape and find a vial of water.")

    def _agility_stamina(self, session, **_):
        set_run_energy(session, 100)
        apply_stamina(session, self.server.tick)
        _play_player_anim(session, session.combat, SEARCH_ANIM, prio=0)
        mes(session, "Your run energy has been fully restored and "
                     "you feel invigorated.")

    def _cape_teleport(self, destination, session, slot, obj_id, **_):
        if session.combat.action_delay > self.server.tick:
            return

        selected = _get_inv(session)[slot]
        if selected is None or selected[0] != obj_id:
            return
        if obj_id in CAPES["construction"] and base_level(session.stats, STAT_CONSTRUCTION) < 99:
            mes(session, "You need to have a level of 99 in that skill.")
            return

        def holding_cape():
            return _get_inv(session)[slot] is selected

        if standard_teleport(session, *destination, still_valid=holding_cape):
            session.combat.action_delay = self.server.tick + CAPE_ACTION_DELAY

    def _teleport_menu(self, title, destinations, session, slot, obj_id, **_):
        options = list(destinations)

        def choose(pick):
            self._cape_teleport(destinations[options[pick - 1]], session, slot, obj_id)

        choice_dialog(session, title, options, choose)

    def _magic_spellbook(self, session=None, **kw):
        """iop3: Spellbook — swap between the four spellbooks.

        Varbit 4070 controls the active spellbook.  The client
        auto-redraws interface 218 via setonvartransmit on the
        alternate_spells varp (confirmed in cs2 script5743).
        Daily cap skipped for now.
        """
        current = session.varps.get_varbit(VARBIT_SPELLBOOK)
        # Build option list excluding the currently active book.
        options = []
        indices = []
        for i, name in enumerate(SPELLBOOK_NAMES):
            if i != current:
                options.append(name)
                indices.append(i)
        def _pick(pick):
            new_book = indices[pick - 1]
            session.varps.set_varbit(VARBIT_SPELLBOOK, new_book)
            _flush_varps(session)
            mes(session, f"You switch to the "
                         f"{SPELLBOOK_NAMES[new_book]} spellbook.")
        choice_dialog(session, "Switch to which spellbook?",
                      options, _pick)

    def _magic_check(self, session=None, **kw):
        """iop4: Check — show current spellbook.  Daily swap count
        is not tracked yet."""
        current = session.varps.get_varbit(VARBIT_SPELLBOOK)
        name = SPELLBOOK_NAMES[current] if current < 4 else "Unknown"
        mes(session, f"Your spellbook is currently set to "
                     f"{name}.")

    _PORTAL_SUBOPS = dict(enumerate(CONSTRUCTION_PORTALS.values(), start=2))
    _MAX_TELE_SUBOPS = {
        1: TELE_DESTINATIONS["warriors_guild"],
        2: TELE_DESTINATIONS["fishing_guild"],
        3: TELE_DESTINATIONS["crafting_guild"],
        4: TELE_DESTINATIONS["farming_guild"],
        5: TELE_DESTINATIONS["ottos_grotto"],
        6: TELE_DESTINATIONS["feldip_hills"],
        7: TELE_DESTINATIONS["wilderness_chin"],
        **dict(enumerate(CONSTRUCTION_PORTALS.values(), start=11)),
    }
    _SPELLBOOK_SUBOPS = {1: 0, 2: 1, 3: 2, 4: 3}

    def _cape_subop(self, session, op, subop, sub, obj):
        if obj in CAPES["construction"] or op == 2:
            destinations = self._MAX_TELE_SUBOPS if obj == MAX_CAPE else self._PORTAL_SUBOPS
            destination = destinations.get(subop)
            if destination is not None:
                self._cape_teleport(destination, session, sub, obj)
        elif op == 3:
            book_val = self._SPELLBOOK_SUBOPS.get(subop)
            if book_val is not None:
                current = session.varps.get_varbit(VARBIT_SPELLBOOK)
                if book_val == current:
                    mes(session, "You are already on that spellbook.")
                    return
                session.varps.set_varbit(VARBIT_SPELLBOOK, book_val)
                _flush_varps(session)
                mes(session, f"You switch to the "
                             f"{SPELLBOOK_NAMES[book_val]} spellbook.")
                return
            if subop == 5:
                self._magic_check(session=session)
                return
        elif op == 4:
            if subop == 1:
                self._fletching_search(session)
            elif subop == 4:
                self._agility_stamina(session)
