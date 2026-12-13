"""
content/items/skillcapes.py — Skillcape perk plugin.

Auto-discovered by load_plugins("content", ...).

Each skillcape perk is an inventory item op (iop3/iop4 in dump.obj).
This plugin owns all of them in one place — capes are items, not
skills, so they belong here rather than scattered across each skill's
plugin.

Perks are data-driven: CAPE_PERKS maps (cape_id, op) → handler.
Both untrimmed and trimmed variants are registered.  Adding a new
perk: add one entry to CAPE_PERKS and write the handler.

Reference: OpenRune-Server _shared/plugins/items/*Cape.java
All IDs verified against rev-239 osrs-dumps.

Daily caps (e.g. fletching cape 3/day) are NOT implemented yet —
they need a daily-reset infrastructure that applies to all capes
equally.  When that exists, each handler gets a counter check.

Passive perks (cooking cape burn immunity, crafting cape bank access,
etc.) are NOT handled here — those are inline checks in the relevant
skill plugins. This file handles ACTIVE perks: item ops that do
something when clicked.
"""

__all__ = ["SkillcapePlugin"]

import logging

from api.config import refs
from api.player_output.dialogs import choice_dialog
from api.player_output.output import (_flush_varps, _play_player_anim,
                                      _send, _send_player_spotanim)
from api.player_output.ui_api import mes
from api.script.script_dsl import on_if_subop, on_op_held
from engine.events.event_bus import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_has,
                             inv_has_space, inv_send)
from engine.game.teleport import standard_teleport
from net.protocol_defs_r243 import ServerProt

logger = logging.getLogger("rsprox.skillcapes")

# ────────────────────────────────────────────────────────────────
# Cape IDs — (untrimmed, trimmed) pairs.
# rev-239 osrs-dumps symbols/obj.sym.
# ────────────────────────────────────────────────────────────────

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

SEARCH_ANIM = 1376   # shared search/teleport emote

# Teleport visuals — OpenRune SpellTeleportScript.kt constants.
# Instant jump for now; TODO: 4-tick delay via player queue when
# player_timer is wired.
TELE_START_ANIM = 714      # seq: teleport start
TELE_END_ANIM   = 715      # seq: teleport end (not used until delayed)
TELE_GFX        = 111      # spotanim: teleport graphic
TELE_GFX_HEIGHT = 92       # spotanim height (OpenRune constant)

# Stamina / spellbook varbits — defined locally to avoid cross-plugin
# imports.  Values from rev-239 osrs-dumps varbit.sym.
VARBIT_STAMINA   = refs.varbits.stamina_active      # stamina orb indicator
VARBIT_SPELLBOOK = refs.varbits.spellbook    # spellbook (0=std, 1=ancient, 2=lunar, 3=arceuus)
STAMINA_DURATION = 200     # ticks (same as stamina potion)

# ────────────────────────────────────────────────────────────────
# Max cape variant IDs — rev-239 osrs-dumps obj.sym.
# ────────────────────────────────────────────────────────────────

MAX_CAPE_IDS = frozenset((
    13280,   # skillcape_max
    13329,   # skillcape_max_firecape
    13331,   # skillcape_max_saradomin
    13333,   # skillcape_max_zamorak
    13335,   # skillcape_max_guthix
    13337,   # skillcape_max_anma
    20760,   # skillcape_max_ardy
    21285,   # skillcape_max_infernalcape
))

# ────────────────────────────────────────────────────────────────
# Teleport destinations — coords from OpenRune / OSRS wiki.
# Fine-tune on live testing if landing tile is off.
# ────────────────────────────────────────────────────────────────

TELE_DESTINATIONS = {
    "warriors_guild":  (2846, 3541, 0),   # strength cape
    "crafting_guild":  (2933, 3285, 0),   # crafting cape
    "farming_guild":   (1248, 3718, 0),   # farming cape
    "fishing_guild":   (2611, 3393, 0),   # fishing cape iop3
    "ottos_grotto":    (2501, 3488, 0),   # fishing cape iop4
    "feldip_hills":    (2525, 2916, 0),   # hunter cape — chinchompas
    "wilderness_chin": (3138, 3783, 0),   # hunter cape — black chins
}

CONSTRUCTION_PORTALS = {
    "Rimmington":   (2953, 3224, 0),
    "Taverley":     (2893, 3465, 0),
    "Pollnivneach": (3340, 3003, 0),
    "Hosidius":     (1743, 3517, 0),
    "Rellekka":     (2670, 3631, 0),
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

        # ── Active perks: (skill_name, op, handler) ─────────
        # op numbers match iop numbering in dump.obj.
        #   iop3 → op 3
        #   iop4 → op 4
        perks = [
            # Phase 1 — search / give-item
            ("fletching",    3, self._fletching_search),
            ("herblore",     3, self._herblore_search),
            # Phase 2 — stamina boost
            ("agility",      3, self._agility_stamina),
            # Phase 3 — teleports
            ("strength",     3, self._strength_teleport),
            ("crafting",     3, self._crafting_teleport),
            ("construction", 3, self._construction_teleport),
            ("farming",      3, self._farming_teleport),
            ("fishing",      3, self._fishing_teleport),
            ("fishing",      4, self._fishing_ottos),
            ("hunter",       3, self._hunter_teleport),
            # Phase 4 — spellbook swap
            ("magic",        3, self._magic_spellbook),
            ("magic",        4, self._magic_check),
            # Blocked — needs ring-of-life passive:
            # ("defence",    3, self._defence_toggle_effect),
            # Blocked — needs respawn point system:
            # ("defence",    4, self._defence_toggle_respawn),
            # Blocked — needs Ava's device passive:
            # ("ranging",    3, self._ranging_commune),
            # Blocked — needs POH system:
            # ("construction", 4, self._construction_poh),
        ]

        count = 0
        for skill_name, op, handler in perks:
            pair = CAPES.get(skill_name)
            if not pair:
                continue
            untrimmed, trimmed = pair
            on_op_held(bus, op, untrimmed, handler)
            on_op_held(bus, op, trimmed, handler)
            count += 1

        # ── Max cape: uses IF_SUBOP (client-side submenus) ────
        # The client never sends OPHELD for the max cape — it sends
        # IF_SUBOP with op (iop number) and subop (submenu index)
        # from the isubop definitions in dump.obj.
        for cape_id in MAX_CAPE_IDS:
            on_if_subop(bus, cape_id, 2, self._max_cape_subop)
            on_if_subop(bus, cape_id, 3, self._max_cape_subop)
            on_if_subop(bus, cape_id, 4, self._max_cape_subop)

        logger.info(f"SkillcapePlugin: {count} active perk(s) + "
                    f"{len(MAX_CAPE_IDS)} max cape variants registered")

    # ════════════════════════════════════════════════════════════
    # Perk handlers
    # ════════════════════════════════════════════════════════════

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

    # ════════════════════════════════════════════════════════════
    # Phase 2 — Stamina boost (agility cape)
    # ════════════════════════════════════════════════════════════

    def _agility_stamina(self, session=None, **kw):
        """Stamina Boost: restore run energy to 100%, apply stamina
        potion effect (varbit 25, 200-tick window).  The existing
        ConsumablesPlugin._tick already checks session.stamina_until
        and clears the varbit on expiry — no new timer needed."""
        session.run_energy = 100.0
        units = 10000   # 100.0 * 100
        _send(session, ServerProt.UPDATE_RUNENERGY,
              units.to_bytes(2, "big"), "UPDATE_RUNENERGY(10000)")
        session.stamina_until = self.server.tick + STAMINA_DURATION
        session.varps.set_varbit(VARBIT_STAMINA, 1)
        _play_player_anim(session, session.combat, SEARCH_ANIM,
                          prio=0)
        mes(session, "Your run energy has been fully restored and "
                     "you feel invigorated.")

    # ════════════════════════════════════════════════════════════
    # Phase 3 — Teleport perks
    # ════════════════════════════════════════════════════════════

    def _cape_teleport(self, session, dest_key):
        """Shared cape teleport via the standard teleport system.

        Plays departure anim + spotanim at the source tile, queues
        the telejump 3 ticks later.  Validation (wilderness level,
        teleblock) runs before the anim plays.
        """
        dest = TELE_DESTINATIONS.get(dest_key)
        if dest is None:
            mes(session, "That teleport destination is not available.")
            return
        x, z, level = dest
        standard_teleport(session, x, z, level)

    def _strength_teleport(self, session=None, **kw):
        """Teleport → Warriors' Guild."""
        self._cape_teleport(session, "warriors_guild")

    def _crafting_teleport(self, session=None, **kw):
        """Teleport → Crafting Guild."""
        self._cape_teleport(session, "crafting_guild")

    def _farming_teleport(self, session=None, **kw):
        """Teleport → Farming Guild."""
        self._cape_teleport(session, "farming_guild")

    def _fishing_teleport(self, session=None, **kw):
        """iop3: Teleport → Fishing Guild."""
        self._cape_teleport(session, "fishing_guild")

    def _fishing_ottos(self, session=None, **kw):
        """iop4: Teleport → Otto's Grotto."""
        self._cape_teleport(session, "ottos_grotto")

    def _construction_teleport(self, session=None, **kw):
        """iop3: Teleport → nearest POH portal (dialogue)."""
        portals = list(CONSTRUCTION_PORTALS.keys())
        def _pick(pick):
            name = portals[pick - 1]
            x, z, level = CONSTRUCTION_PORTALS[name]
            standard_teleport(session, x, z, level)
        choice_dialog(session, "Teleport to which portal?",
                      portals, _pick)

    def _hunter_teleport(self, session=None, **kw):
        """Teleport → chinchompa hunting grounds (2-option dialogue)."""
        def _pick(pick):
            if pick == 1:
                self._cape_teleport(session, "feldip_hills")
            elif pick == 2:
                self._cape_teleport(session, "wilderness_chin")
        choice_dialog(session, "Where would you like to hunt?",
                      ["Carnivorous chinchompas", "Black chinchompas"],
                      _pick)

    # ════════════════════════════════════════════════════════════
    # Phase 4 — Magic cape (spellbook swap)
    # ════════════════════════════════════════════════════════════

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

    # ════════════════════════════════════════════════════════════
    # Max cape — IF_SUBOP dispatcher
    # ════════════════════════════════════════════════════════════
    #
    # The max cape uses isubop (client-side submenus) defined in
    # dump.obj.  The client sends IF_SUBOP with op (base iop) and
    # subop (1-based submenu index).  No chat dialogues needed.

    # isubop2 — Teleports
    _TELE_SUBOPS = {
        1:  "warriors_guild",   # Warrior's Guild
        2:  "fishing_guild",    # Fishing Guild
        3:  "crafting_guild",   # Crafting Guild
        4:  "farming_guild",    # Farming Guild
        5:  "ottos_grotto",     # Otto's Grotto
        6:  "feldip_hills",     # Feldip Hills
        7:  "wilderness_chin",  # Black chinchompas
        # 8: Hunter Guild — not implemented
        # 9: The Pandemonium — not implemented
        # 10: Home — not implemented
    }
    _PORTAL_SUBOPS = {
        11: "Rimmington",
        12: "Taverley",
        13: "Pollnivneach",
        14: "Hosidius",
        # 15: Aldarin — not implemented
        16: "Rellekka",
        # 17: Brimhaven — not implemented
        # 18: Yanille — not implemented
        # 19: Prifddinas — not implemented
    }

    # isubop3 — Spellbook
    _SPELLBOOK_SUBOPS = {1: 0, 2: 1, 3: 2, 4: 3}  # subop → varbit value
    # subop 5 = Check

    def _max_cape_subop(self, session=None, op=-1, subop=-1, **kw):
        """Dispatch max cape IF_SUBOP by op + subop."""
        if op == 2:
            # Teleports
            dest = self._TELE_SUBOPS.get(subop)
            if dest is not None:
                self._cape_teleport(session, dest)
                return
            portal = self._PORTAL_SUBOPS.get(subop)
            if portal is not None:
                x, z, level = CONSTRUCTION_PORTALS[portal]
                standard_teleport(session, x, z, level)
                return
        elif op == 3:
            # Spellbook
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
            # Features
            if subop == 1:
                self._fletching_search(session=session)
                return
            if subop == 4:
                self._agility_stamina(session=session)
                return
            # 2 = Ring of Life — blocked (needs ROL passive)
            # 3 = Commune — blocked (needs Ava's passive)
