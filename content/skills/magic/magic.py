"""
content/skills/magic/magic.py — the Magic skill plugin.

Sitting M1: spellbook teleports for all four books.
Sitting M2: standard-book utility — jewellery enchantments (Lvl-1…7),
crossbow bolt enchantments, Superheat Item, Bones to Bananas/Peaches.
Sitting M3: the targeted-cast spells riding the new OPOBJT/OPPLAYERT
engine routes — Telekinetic Grab, Teleother ×3 — plus Charge Orbs
(OPLOCT on the obelisks) and the Charge self-buff.

Cast pipelines mirror OpenRune spell-teleports (M1) and Zenyte
JewelleryEnchantment / BoltEnchantment / SuperheatItem / BonesTo*
(M2 — OpenRune carries no utility-spell content), adapted to the
alchemy.py engine conventions. All CACHE spell resolution goes through
MagicSpellRegistry (components / levels / rune costs / cast xp are
cache truth) — the jewellery tier spells arrive via the enum_5280
sublist walk added by the Sitting-M2 registry patch. Only the bolt
enchantments carry defs-side levels/runes/xp (no per-bolt spell objs
exist in rev-239); those are wrapped in synthetic MagicSpell objects
at startup so MagicRuneManager still does every validation,
consumption, and failure message uniformly.

Rev-239 UI model for enchantments (osrs-dumps, magic_spellbook_op.cs2):
the book shows combined "Jewellery Enchantments" / "Crossbow Bolt
Enchantments" buttons. The jewellery button switches the book to a
CLIENT-SIDE sublist (param_1883 → %spellbook_sublist redraw) exposing
the seven tier spells, which then cast as ordinary IF_BUTTONT on their
own components — so the server sees per-tier casts exactly like
alchemy. The bolt button has no sublist: its op1 reaches the server,
which opens the skillmulti chatbox picker (fletching.py's 270 wiring,
verb 19 "Enchant") and runs a production-task loop of up-to-10-bolt
casts.

Cast-delay model (matches Zenyte's per-spell lunar delays, in ticks):
teleports gate+set 5; jewellery enchants gate+set 3; bones-to gate+set
2; telegrab and teleother gate+set 3; Charge gates+sets 2; superheat
and the bolt/orb loops GATE on action_delay but set none —
superheat is famously spam-castable in the live game, yet a pending
alch/teleport delay still blocks it, which this model reproduces.

Adaptation notes (engine differences, per module convention):
  - No ProtectedAccess coroutines; the actionDelay gate IS ported.
  - clearPendingAction + stopAll -> session.interaction = None +
    combat_commons.cancel(session).
  - Zenyte auto-repeats jewellery enchants every 5 ticks; the live
    game casts once per click — one cast per click here (deviation
    from Zenyte toward live).
  - Zenyte's superheat fail-splash gfx 339 is roving_mossgiant_impact
    in rev-239; the engine's SPOT_FAILEDSPELL_IMPACT (85) is used.
  - Ruby necklace → digsite pendant has no museum-unlock gate (the
    quest/unlock ledger deviation, masterplan).
  - No cast sounds in M2 — no grounded synth ids (polish note).

Sitting M3 model. OPOBJT/OPPLAYERT publish obj_t/player_t immediately
(the OPNPCT shape — see the M3 engine patch), so ranged casts run a
PURSUIT loop here: each player_tick, path toward the target until
within 10 tiles WITH projectile line of sight, then fire (Zenyte
FollowAction: distance < 11 && !isProjectileClipped). Pursuit cancels
when the player starts any other tracked interaction, when the target
vanishes/changes plane, or after two stationary ticks without reaching
range ("I can't reach that."). Known limitation: a plain walk click
during pursuit is re-routed next tick — breaking off requires clicking
any op/spell (queue-interrupt semantics land with the input hooks,
masterplan). Charge orbs ride the existing OPLOCT walk-to machinery
(loc_u by obelisk loc id, component-checked in the handler) and cast
adjacent, like the live game.
"""

__all__ = ["MagicPlugin"]

import dataclasses
import logging

from api.config import refs
from api.combat.combat_weapon.special_attack_energy import (
    MAX_ENERGY, add_special_energy, special_energy, take_special_energy,
)
from api.combat.combat_commons import (
    MagicSpell, MagicSpellType, Spellbook, cancel,
)
from api.player_output.output import (
    _flush_varps, _play_player_anim, _send_inv, _send_map_anim,
    _send_player_spotanim, _send_proj_anim, _synth_sound,
)
from api.player_output.ui_api import (
    _close_sub, _open_sub, MAINMODAL, SUB_MODAL, if_open_main,
    if_set_events, if_set_text, mes, run_client_script,
)
from api.skills.skill_xp import stat_advance
from api.stats.stats import (
    STAT_MAGIC, STAT_SMITHING, STAT_COOKING, STAT_CRAFTING, _add_xp,
)
from engine.events.event_bus import EventBus
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import (
    INV_INVENTORY, _get_inv, inv_add, inv_count, inv_has,
    inv_has_space, inv_remove,
)
from engine.game.ground_obj import get_ground_objs
from engine.game.movement import clear_route, set_route, telejump
from engine.game.player_queue import queue_action
from engine.game.proj_types import (
    SPOT_FAILEDSPELL_IMPACT, proj_end_time, proj_hit_delay,
)
from engine.game.teleport import TeleportType, validate_teleport
from engine.routefinder.line_validator import has_line_of_sight

from content.skills.magic import (
    ancient_defs, arceuus_defs, lunar_defs, standard_defs,
)
from content.skills.magic.magic_defs import (
    HOME_JUMP_OFFSET, HOME_STAGES, TELEPORT_ACTION_DELAY, TELEPORT_SOUND,
)
from content.skills.smithing.smithing_defs import (
    GOLD_XP_WITH_GAUNTLETS, GOLDSMITH_GAUNTLETS, SMELTABLE,
)

logger = logging.getLogger("rsprox.magic")

_BOOKS = (standard_defs, ancient_defs, lunar_defs, arceuus_defs)

# Chatbox make menu — interface 270 `skillmulti` wire constants
# (fletching.py's block verbatim, rev-239 symbols/component.sym).
SKILLMULTI_IFACE = refs.interfaces.skillmulti
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MENU_CAP = len(refs.SKILLMULTI_ITEMS)

# Spellbook side-tab switch after item-targeted casts (alchemy.py).
CS2_TOPLEVEL_SIDEBUTTON_SWITCH = refs.client_scripts.toplevel_sidebutton_switch
SPELLBOOK_SIDE_TAB = 6

_INV_ITEMS_COMPONENT = "inventory:items"


class _MagicTask:
    """Duck-typed production-loop task (api.skills.production_task)."""

    def __init__(self, count, step, anim, gfx, cycle, anchor, guard):
        self.count = count
        self.step = step
        self.anim = anim
        self.gfx = gfx
        self.cycle = cycle
        self.anchor = anchor
        self.guard = guard
        self.t = 0
        self.done = 0


class MagicPlugin(PluginScript):
    def __init__(self):
        self.server = None
        self.runes = None
        self._bound = set()          # if_button components (M1)
        self._bound_t = set()        # if_button_t compose keys (M2)
        self._stafforb_id = -1
        self._teleother_text = ((326, 89), (326, 91))
        # skillmulti 270 chaining (fletching.py protocol)
        self._route_fn = None
        self._prior_270 = None
        self._forwarding = False

    def startup(self, context, server):
        bus = context.event_bus
        registry = getattr(server, "magic_spell_registry", None)
        runes = getattr(server, "magic_rune_manager", None)
        defs = getattr(server, "entity_defs", None)
        loader = getattr(server, "dumps_loader", None)
        if None in (registry, runes, defs, loader):
            logger.warning("magic: magic services/defs missing — disabled")
            return
        self.server = server
        self.runes = runes
        self._route_fn = self._menu_route
        by_sym = getattr(defs, "objs_by_sym", {}) or {}

        # ── Sitting M1: teleports ────────────────────────────────────
        teleports = homes = stubs = 0
        for mod in _BOOKS:
            fx = mod.FX

            for tele in mod.TELEPORTS:
                spell = self._resolve(registry, by_sym, tele.sym)
                if spell is None:
                    continue
                consume_id = None
                if tele.consume_sym is not None:
                    cdef = by_sym.get(tele.consume_sym)
                    if cdef is None:
                        logger.warning(
                            f"magic: consumable sym "
                            f"{tele.consume_sym!r} unresolved — "
                            f"{tele.sym} skipped")
                        continue
                    consume_id = cdef.id

                def handler(session, op=1, spell=spell, tele=tele,
                            fx=fx, consume_id=consume_id, **_):
                    self._cast_teleport(session, spell, tele, fx,
                                        consume_id, op)

                if self._bind(bus, spell.component, handler, tele.sym):
                    teleports += 1

            home = self._resolve(registry, by_sym, mod.HOME.sym)
            if home is not None:
                def home_handler(session, op=1, spell=home,
                                 tele=mod.HOME, **_):
                    self._cast_home_teleport(session, spell, tele, op)

                if self._bind(bus, home.component, home_handler,
                              mod.HOME.sym):
                    homes += 1

            for sym, msg in mod.STUBS:
                spell = self._resolve(registry, by_sym, sym)
                if spell is None:
                    continue

                def stub_handler(session, op=1, msg=msg, **_):
                    if op == 1:
                        mes(session, msg)

                if self._bind(bus, spell.component, stub_handler, sym):
                    stubs += 1

        logger.info(f"magic: {teleports} teleports, {homes} home "
                    f"teleports, {stubs} stubs registered")

        # ── Sitting M2: standard utility ─────────────────────────────
        self._register_standard_utility(bus, registry, by_sym, loader)

        # ── Sitting M3: targeted casts + orbs + Charge ───────────────
        self._register_m3(bus, registry, by_sym, loader)

        # ── Sitting M4: lunar production ─────────────────────────────
        self._register_lunar(bus, registry, by_sym)

        # ── Sitting M5: lunar targeted + book swap ───────────────────
        self._register_m5_lunar(bus, registry, by_sym)

        # ── Sitting M6: arceuus utility ──────────────────────────────
        self._register_arceuus(bus, registry, by_sym)

        from api.skills.production_task import register
        register("magic_task")
        bus.subscribe_unbound("player_tick", self._player_tick)

    # ── registration plumbing ────────────────────────────────────────

    @staticmethod
    def _resolve(registry, by_sym, sym):
        """Spell obj sym → MagicSpell via the cache registry."""
        obj_def = by_sym.get(sym)
        spell = (registry.get_obj_spell(obj_def.id)
                 if obj_def is not None else None)
        if spell is None:
            logger.warning(f"magic: no spell for {sym!r} — skipped")
        return spell

    def _bind(self, bus, component, handler, what):
        """subscribe with a duplicate guard.

        bus.subscribe raises on a taken key, which would abort the
        whole plugin startup mid-loop — a defs slip (or a stale
        handler in another plugin, cf. the old content/spellbook.py
        home stub) becomes a loud warning instead of a dead plugin.
        """
        if component in self._bound:
            logger.warning(f"magic: component {component >> 16}:"
                           f"{component & 0xFFFF} already bound — "
                           f"{what} skipped")
            return False
        try:
            bus.subscribe("if_button", component, handler)
        except ValueError:
            logger.warning(f"magic: component {component >> 16}:"
                           f"{component & 0xFFFF} taken by another "
                           f"plugin — {what} skipped")
            return False
        self._bound.add(component)
        return True

    def _bind_t(self, bus, sel_component, tgt_packed, handler, what):
        """if_button_t (spell-on-item) subscribe with the same guard."""
        key = EventBus.compose_key(sel_component, tgt_packed)
        if key in self._bound_t:
            logger.warning(f"magic: spell-on-item key for {what} "
                           f"already bound — skipped")
            return False
        try:
            bus.subscribe("if_button_t", key, handler)
        except ValueError:
            logger.warning(f"magic: spell-on-item key for {what} "
                           f"taken by another plugin — skipped")
            return False
        self._bound_t.add(key)
        return True

    # ════════════════════════════════════════════════════════════════
    # Sitting M2 registration
    # ════════════════════════════════════════════════════════════════

    def _register_standard_utility(self, bus, registry, by_sym, loader):
        comp_ids = getattr(loader, "component_ids", {}) or {}
        inv_items = comp_ids.get(_INV_ITEMS_COMPONENT)
        if inv_items is None:
            logger.warning("magic: inventory:items component missing — "
                           "utility spells disabled")
            return
        inv_packed = (inv_items[0] << 16) | inv_items[1]

        # Pure-UI book buttons → silent no-ops (client-side sublist).
        ui = self._resolve(registry, by_sym, standard_defs.UI_JEWELLERY_SYM)
        if ui is not None:
            self._bind(bus, ui.component,
                       lambda session=None, **_: None,
                       standard_defs.UI_JEWELLERY_SYM)
        back = comp_ids.get(standard_defs.UI_BACK_COMPONENT)
        if back is not None:
            self._bind(bus, (back[0] << 16) | back[1],
                       lambda session=None, **_: None,
                       standard_defs.UI_BACK_COMPONENT)

        # ── jewellery enchantments (sublist spells via registry) ────
        enchants = 0
        for tier in standard_defs.ENCHANT_TIERS:
            spell = self._resolve(registry, by_sym, tier.sym)
            if spell is None:
                if enchants == 0:
                    logger.warning(
                        "magic: sublist spells missing — is the "
                        "Sitting-M2 registry patch applied?")
                continue
            table = {}
            ok = True
            for base_sym, product_sym, kind in tier.items:
                b, p = by_sym.get(base_sym), by_sym.get(product_sym)
                if b is None or p is None:
                    logger.warning(f"magic: enchant sym miss "
                                   f"{base_sym}/{product_sym}")
                    ok = False
                    continue
                table[b.id] = (p.id, kind)
            if not ok and not table:
                continue

            def ench_handler(session, op=1, sub=-1, spell=spell,
                             tier=tier, table=table, **_):
                self._cast_enchant(session, spell, tier, table, op, sub)

            if self._bind_t(bus, spell.component, inv_packed,
                            ench_handler, tier.sym):
                enchants += 1

        # ── Superheat Item ──────────────────────────────────────────
        superheat_ok = False
        sh_spell = self._resolve(registry, by_sym,
                                 standard_defs.SUPERHEAT_SYM)
        if sh_spell is not None:
            rows = {}        # any non-coal material id → row
            coal_id = None
            iron_ore_id = None
            iron_row = steel_row = None
            for bar_sym, level, xp, mats in SMELTABLE:
                bar = by_sym.get(bar_sym)
                mat_ids = []
                miss = False
                for mat_sym, count in mats:
                    m = by_sym.get(mat_sym)
                    if m is None:
                        miss = True
                        break
                    if mat_sym == "coal":
                        coal_id = m.id
                    if mat_sym == "iron_ore":
                        iron_ore_id = m.id
                    mat_ids.append((m.id, count))
                if bar is None or miss:
                    logger.warning(f"magic: superheat sym miss on "
                                   f"{bar_sym}")
                    continue
                row = (bar.id, level, xp, tuple(mat_ids))
                if bar_sym == "iron_bar":
                    iron_row = row       # iron_ore routes specially
                elif bar_sym == "steel_bar":
                    steel_row = row
                else:
                    for mid, _c in mat_ids:
                        if mid != coal_id:
                            rows[mid] = row
            gauntlets = by_sym.get(GOLDSMITH_GAUNTLETS)
            gold_bar = by_sym.get("gold_bar")

            def sh_handler(session, op=1, sub=-1, **_):
                self._cast_superheat(
                    session, sh_spell, rows, iron_ore_id, iron_row,
                    steel_row, coal_id,
                    gauntlets.id if gauntlets else -1,
                    gold_bar.id if gold_bar else -1, op, sub)

            superheat_ok = self._bind_t(bus, sh_spell.component,
                                        inv_packed, sh_handler,
                                        standard_defs.SUPERHEAT_SYM)

        # ── Bones to Bananas / Peaches ──────────────────────────────
        bones_n = 0
        bone_ids = frozenset(
            d.id for d in (by_sym.get(s) for s in standard_defs.BONES)
            if d is not None)
        if len(bone_ids) != len(standard_defs.BONES):
            logger.warning("magic: some bone syms unresolved")
        for bspell in standard_defs.BONES_TO:
            spell = self._resolve(registry, by_sym, bspell.sym)
            product = by_sym.get(bspell.product_sym)
            if spell is None or product is None:
                continue

            def bones_handler(session, op=1, spell=spell,
                              product_id=product.id,
                              noun=bspell.noun, **_):
                self._cast_bones(session, spell, bone_ids, product_id,
                                 noun, op)

            if self._bind(bus, spell.component, bones_handler,
                          bspell.sym):
                bones_n += 1

        # ── crossbow bolt enchantments (chatbox picker) ─────────────
        bolts_ok = False
        bolt_btn = self._resolve(registry, by_sym, "50_slayer_dart")
        if bolt_btn is not None:
            entries = []
            for be in standard_defs.BOLT_ENCHANTS:
                b, p = by_sym.get(be.bolt_sym), by_sym.get(be.product_sym)
                runes = []
                rmiss = False
                for rsym, rcount in be.runes:
                    r = by_sym.get(rsym)
                    if r is None:
                        rmiss = True
                        break
                    runes.append(
                        MagicSpell.ObjRequirement(r.id, rcount, None))
                if b is None or p is None or rmiss:
                    logger.warning(f"magic: bolt sym miss "
                                   f"{be.bolt_sym}")
                    continue
                # Synthetic spell: MagicRuneManager does level/rune
                # validation + consumption + failure messages.
                synth = MagicSpell(
                    obj=p.id, name=f"Enchant ({be.bolt_sym})",
                    component=0, spellbook=Spellbook.Standard,
                    type=MagicSpellType.Utility, max_hit=0,
                    level_req=be.level, cast_xp=0.0,
                    obj_reqs=tuple(runes))
                entries.append((b.id, p.id, be.xp_tenths, synth))

            def bolt_handler(session, op=1, entries=entries, **_):
                self._op_bolt_menu(session, entries, op)

            bolts_ok = (bool(entries)
                        and self._bind(bus, bolt_btn.component,
                                       bolt_handler, "50_slayer_dart"))

        logger.info(
            f"magic: {enchants} enchant tiers, superheat "
            f"{'on' if superheat_ok else 'OFF'}, {bones_n} bones-to, "
            f"bolt enchants {'on' if bolts_ok else 'OFF'}")

    # ── spell teleports (castSpellTeleport, 1:1 order) ───────────────

    def _cast_teleport(self, session, spell, tele, fx, consume_id, op):
        if op == 2 and tele.alt is not None:
            x, z, level = tele.alt
        elif op == 1:
            x, z, level = tele.x, tele.z, tele.level
        else:
            return   # Configure (op10) etc. — not served in M1

        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return

        denial = validate_teleport(session, TeleportType.STANDARD)
        if denial is not None:
            mes(session, denial)
            return

        if not self._consume_requirements(session, spell, consume_id,
                                          tele.consume_msg):
            return

        # Casting interrupts combat and any pending interaction.
        session.interaction = None
        cancel(session)

        st.action_delay = tick + TELEPORT_ACTION_DELAY
        _play_player_anim(session, st, fx.anim, prio=0)
        _send_player_spotanim(session, fx.spotanim,
                              height=fx.spotanim_height)
        _synth_sound(session, TELEPORT_SOUND)

        xp_h = int(round(spell.cast_xp * 100))
        end_anim = fx.end_anim

        def _resolve_jump(s, x=x, z=z, level=level, xp_h=xp_h,
                          end_anim=end_anim):
            # processQueuedTeleport: canTeleport re-check at fire time.
            denial2 = validate_teleport(s, TeleportType.STANDARD)
            if denial2 is not None:
                mes(s, denial2)
                return
            telejump(s, x, z, level)
            if end_anim is not None:
                _play_player_anim(s, s.combat, end_anim, prio=0)
            else:
                # No arrival anim on this book — drop the cast anim so
                # the client returns to idle (see engine teleport.py).
                s.player_info_state.set_sequence(-1)
            if xp_h > 0:
                _add_xp(s, STAT_MAGIC, xp_h)

        queue_action(session, delay=fx.jump_delay, callback=_resolve_jump)

    # ── requirement consumption (consumeRequirements) ────────────────

    def _consume_requirements(self, session, spell, consume_id,
                              consume_msg):
        cast_spell = spell
        if consume_id is not None:
            # Ape Atoll: the banana is a cache obj-req but is consumed
            # separately with its own message (withoutBananaReq +
            # deleteBanana). Rune order matches OpenRune: validate the
            # reduced spell, take the banana, then attempt_cast below
            # consumes the runes.
            cast_spell = dataclasses.replace(
                spell,
                obj_reqs=tuple(r for r in spell.obj_reqs
                               if r.obj != consume_id))
            if not self.runes.can_cast_spell(session, cast_spell):
                return False
            if not self._delete_one(session, consume_id):
                mes(session, consume_msg)
                return False

        if not cast_spell.obj_reqs:
            # Rune-less spells (home teleports): level/book check only.
            return self.runes.can_cast_spell(session, cast_spell)
        return not self.runes.attempt_cast(session,
                                           cast_spell).is_failure

    @staticmethod
    def _delete_one(session, obj_id):
        """Remove exactly one obj_id from the backpack
        (delete{strictCount=1} + resync)."""
        inv = _get_inv(session)
        for i, slot in enumerate(inv):
            if slot is not None and slot[0] == obj_id:
                inv[i] = ((obj_id, slot[1] - 1) if slot[1] > 1
                          else None)
                _send_inv(session, INV_INVENTORY, inv)
                return True
        return False

    # ── home teleports (Zenyte HomeTeleportAction choreography) ──────

    def _cast_home_teleport(self, session, spell, tele, op):
        if op != 1:
            return   # op10 = RuneFest anim picker — not served
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if getattr(session, "magic_home_tele", None) is not None:
            return   # one pending choreography at a time

        denial = validate_teleport(session, TeleportType.STANDARD)
        if denial is not None:
            mes(session, denial)
            return

        # No runes on any home teleport — level/book validation only.
        if not self.runes.can_cast_spell(session, spell):
            return

        session.interaction = None
        cancel(session)
        st.action_delay = tick + HOME_JUMP_OFFSET + 1

        # Per-cast token + start tile: every queued stage checks both,
        # so moving off the tile fizzles the rest of the sequence and
        # a stale queue entry from a cancelled cast can never fire
        # into a newer one.
        token = object()
        start = (session.cur_x, session.cur_z, session.cur_level)
        session.magic_home_tele = token

        for offset, seq, gfx, sound in HOME_STAGES:
            if offset == 0:
                self._home_stage(session, token, start, seq, gfx,
                                 sound)
            else:
                def stage(s, seq=seq, gfx=gfx, sound=sound,
                          token=token, start=start):
                    self._home_stage(s, token, start, seq, gfx, sound)

                queue_action(session, delay=offset, callback=stage)

        def _jump(s, token=token, start=start, x=tele.x, z=tele.z,
                  level=tele.level):
            if getattr(s, "magic_home_tele", None) is not token:
                return
            s.magic_home_tele = None
            if (s.cur_x, s.cur_z, s.cur_level) != start:
                return
            denial2 = validate_teleport(s, TeleportType.STANDARD)
            if denial2 is not None:
                mes(s, denial2)
                return
            telejump(s, x, z, level)
            s.player_info_state.set_sequence(-1)
            # Home teleports award no xp (cast_xp 0 in the overlay).

        queue_action(session, delay=HOME_JUMP_OFFSET, callback=_jump)

    def _home_stage(self, session, token, start, seq, gfx, sound):
        if getattr(session, "magic_home_tele", None) is not token:
            return
        if (session.cur_x, session.cur_z, session.cur_level) != start:
            # The player moved — cancel the remaining stages and free
            # the action delay so they can act immediately.
            session.magic_home_tele = None
            session.combat.action_delay = 0
            session.player_info_state.set_sequence(-1)
            return
        _play_player_anim(session, session.combat, seq, prio=0)
        if gfx is not None:
            _send_player_spotanim(session, gfx)
        if sound is not None:
            _synth_sound(session, sound)

    # ════════════════════════════════════════════════════════════════
    # Sitting M2 — jewellery enchantments
    # ════════════════════════════════════════════════════════════════

    def _cast_enchant(self, session, spell, tier, table, op, sub):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return

        inv = _get_inv(session)
        slot = sub
        if not (0 <= slot < len(inv)) or inv[slot] is None:
            return
        base_id = inv[slot][0]
        entry = table.get(base_id)
        if entry is None:
            mes(session,
                f"This spell can only be cast on {tier.wrong_gems} "
                f"amulets, necklaces, rings and bracelets, and on "
                f"shapes in the Mage Training Arena.")
            return

        session.interaction = None
        cancel(session)

        if self.runes.attempt_cast(session, spell).is_failure:
            return

        product_id, kind = entry
        inv[slot] = (product_id, 1)
        _send_inv(session, INV_INVENTORY, inv)

        if kind == "ring":
            _play_player_anim(session, st, standard_defs.RING_ANIM,
                              prio=0)
            _send_player_spotanim(session, standard_defs.RING_GFX,
                                  height=standard_defs.GFX_HEIGHT)
        else:
            _play_player_anim(session, st, tier.neck_anim, prio=0)
            if kind == "neck":
                _send_player_spotanim(session, tier.neck_gfx,
                                      height=standard_defs.GFX_HEIGHT)

        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        run_client_script(session, CS2_TOPLEVEL_SIDEBUTTON_SWITCH,
                          SPELLBOOK_SIDE_TAB)
        st.action_delay = tick + standard_defs.ENCHANT_DELAY

    # ════════════════════════════════════════════════════════════════
    # Sitting M2 — Superheat Item
    # ════════════════════════════════════════════════════════════════

    def _cast_superheat(self, session, spell, rows, iron_ore_id,
                        iron_row, steel_row, coal_id, gauntlet_id,
                        gold_bar_id, op, sub):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return

        inv = _get_inv(session)
        slot = sub
        if not (0 <= slot < len(inv)) or inv[slot] is None:
            return
        target_id = inv[slot][0]

        session.interaction = None
        cancel(session)

        # Zenyte order: rune/level validation FIRST (no consumption),
        # then target checks — a wrong target splashes without eating
        # runes.
        if not self.runes.can_cast_spell(session, spell):
            return
        if target_id == coal_id:
            mes(session, standard_defs.SUPERHEAT_COAL_MSG)
            return

        if target_id == iron_ore_id:
            # 30+ Smithing and 2+ coal in the backpack → steel bar.
            smith = session.stats[STAT_SMITHING][0]
            if (steel_row is not None and smith >= steel_row[1]
                    and inv_count(inv, coal_id) >= 2):
                row = steel_row
            else:
                row = iron_row
        else:
            row = rows.get(target_id)
        if row is None:
            # Not a smeltable source: failed-spell splash, runes kept.
            _send_player_spotanim(session, SPOT_FAILEDSPELL_IMPACT,
                                  height=standard_defs.GFX_HEIGHT)
            mes(session, standard_defs.SUPERHEAT_NOT_ORE_MSG)
            return

        bar_id, level, xp, mats = row
        if any(inv_count(inv, mid) < need for mid, need in mats):
            parts = " & ".join(
                f"{need} x {self._obj_name(mid)}" for mid, need in mats)
            mes(session, f"You need {parts} to superheat this bar.")
            return
        if session.stats[STAT_SMITHING][0] < level:
            mes(session, f"You need at least level {level} smithing "
                         f"to smelt this bar.")
            return

        if self.runes.attempt_cast(session, spell).is_failure:
            return

        for mid, need in mats:
            inv_remove(inv, mid, need)
        inv_add(inv, self.server, bar_id, 1)
        _send_inv(session, INV_INVENTORY, inv)

        _play_player_anim(session, st, standard_defs.SUPERHEAT_ANIM,
                          prio=0)
        _send_player_spotanim(
            session, standard_defs.SUPERHEAT_GFX,
            height=standard_defs.SUPERHEAT_GFX_HEIGHT)

        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        smith_xp = xp
        if bar_id == gold_bar_id and self._worn(session, gauntlet_id):
            smith_xp = GOLD_XP_WITH_GAUNTLETS
        # Skill xp goes through the rate stack, exactly like furnace
        # smelting (smithing.py) — magic cast xp stays raw per the
        # alchemy.py convention.
        stat_advance(session, STAT_SMITHING, smith_xp)

        run_client_script(session, CS2_TOPLEVEL_SIDEBUTTON_SWITCH,
                          SPELLBOOK_SIDE_TAB)
        # No action delay — superheat is spam-castable (gate-only).

    @staticmethod
    def _worn(session, obj_id):
        for entry in (getattr(session, "worn", None) or []):
            if entry is not None and entry[0] == obj_id:
                return True
        return False

    def _obj_name(self, obj_id):
        defs = getattr(self.server, "entity_defs", None)
        d = defs.objs.get(obj_id) if defs else None
        return getattr(d, "name", None) or f"item {obj_id}"

    # ════════════════════════════════════════════════════════════════
    # Sitting M2 — Bones to Bananas / Peaches
    # ════════════════════════════════════════════════════════════════

    def _cast_bones(self, session, spell, bone_ids, product_id, noun,
                    op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return

        inv = _get_inv(session)
        slots = [i for i, s in enumerate(inv)
                 if s is not None and s[0] in bone_ids]
        if not slots:
            mes(session, standard_defs.BONES_NONE_MSG)
            return

        session.interaction = None
        cancel(session)

        if self.runes.attempt_cast(session, spell).is_failure:
            return

        for i in slots:
            inv[i] = (product_id, 1)     # bones are 1-per-slot
        _send_inv(session, INV_INVENTORY, inv)

        _play_player_anim(session, st, standard_defs.BONES_ANIM, prio=0)
        _send_player_spotanim(session, standard_defs.BONES_GFX)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, f"You convert {len(slots)} x bones to {noun}.")
        st.action_delay = tick + standard_defs.BONES_DELAY

    # ════════════════════════════════════════════════════════════════
    # Sitting M2 — crossbow bolt enchantments (skillmulti picker)
    # ════════════════════════════════════════════════════════════════

    def _op_bolt_menu(self, session, entries, op):
        if op != 1:
            return
        if session.combat.action_delay > self.server.tick:
            return
        inv = _get_inv(session)
        avail = [e for e in entries if inv_has(inv, e[0])]
        if not avail:
            mes(session, standard_defs.BOLT_NO_BOLTS_MSG)
            return
        session.interaction = None
        cancel(session)
        show = avail[:MENU_CAP]
        self._open_menu(session, standard_defs.BOLT_MENU_TITLE,
                        standard_defs.MODE_ENCHANT,
                        [e[1] for e in show], ("bolt", show))

    def _open_menu(self, session, title, mode, product_ids, pending):
        """fletching.py's skillmulti opener, magic-tagged. Shared by
        the bolt picker (verb 19 Enchant) and the orb quantity menu
        (verb 11 Charge)."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "magicmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        names = "|".join([title] +
                         [self._obj_name(p) for p in product_ids])
        objs = list(product_ids)
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          mode, names, 28, *objs, 28)

        for i in range(len(product_ids)):
            if_set_events(session,
                          refs.SKILLMULTI_ITEMS[i],
                          start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_magic_menu = pending

    # ── 270 chaining (cooking/fletching protocol verbatim) ───────────

    def _claim_pausebutton(self):
        from api.player_output.dialogs import (
            PAUSEBUTTON_HANDLERS, register_pausebutton_handler)
        cur = PAUSEBUTTON_HANDLERS.get(SKILLMULTI_IFACE)
        if cur is self._route_fn:
            return
        self._prior_270 = cur
        register_pausebutton_handler(SKILLMULTI_IFACE, self._route_fn)

    def _menu_route(self, session, child, sub):
        if getattr(session, "pending_magic_menu", None) is not None:
            self._menu_resume(session, child, sub)
            return
        if self._prior_270 is None or self._forwarding:
            return
        self._forwarding = True
        try:
            self._prior_270(session, child, sub)
        finally:
            self._forwarding = False

    def _menu_resume(self, session, child, sub):
        """child identifies the bolt slot, sub = number of casts."""
        from api.player_output.dialogs import CHAT_MODAL

        pending = getattr(session, "pending_magic_menu", None)
        session.pending_magic_menu = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "magicmenu")
        if pending is None:
            return
        tag, data = pending
        slot = refs.SKILLMULTI_ITEM_INDEX.get(child, -1)
        qty = sub if 1 <= sub <= 28 else 1

        from api.skills.production_task import cancel_others

        if tag == "bolt" and 0 <= slot < len(data):
            bolt_id, product_id, xp_tenths, synth = data[slot]
            cancel_others(session, keep="magic_task")

            def step(s, bolt_id=bolt_id, product_id=product_id,
                     xp_tenths=xp_tenths, synth=synth):
                return self._bolt_step(s, bolt_id, product_id,
                                       xp_tenths, synth)

            session.magic_task = _MagicTask(
                count=qty, step=step,
                anim=standard_defs.BOLT_ANIM,
                gfx=standard_defs.BOLT_GFX,
                cycle=standard_defs.BOLT_CYCLE,
                anchor=(session.cur_x, session.cur_z),
                guard=lambda s, bolt_id=bolt_id: inv_has(_get_inv(s),
                                                         bolt_id))
            return

        if tag == "orb" and slot == 0:
            spell, product_id, gfx = data
            orb_id = self._stafforb_id
            cancel_others(session, keep="magic_task")

            def step(s, spell=spell, product_id=product_id):
                return self._orb_step(s, spell, product_id)

            session.magic_task = _MagicTask(
                count=qty, step=step,
                anim=standard_defs.ORB_ANIM, gfx=gfx,
                cycle=standard_defs.ORB_CYCLE,
                anchor=(session.cur_x, session.cur_z),
                guard=lambda s, orb_id=orb_id: inv_has(_get_inv(s),
                                                       orb_id))

    def _bolt_step(self, session, bolt_id, product_id, xp_tenths,
                   synth):
        inv = _get_inv(session)
        amount = min(standard_defs.BOLT_SET_SIZE,
                     inv_count(inv, bolt_id))
        if amount <= 0:
            return False
        if not (inv_has(inv, product_id)
                or inv_has_space(inv, self.server, product_id, 1)):
            mes(session, "You need some more free inventory space "
                         "to do this.")
            return False
        # Rune manager: level check, rune consumption, failure msgs.
        if self.runes.attempt_cast(session, synth).is_failure:
            return False
        inv_remove(inv, bolt_id, amount)
        inv_add(inv, self.server, product_id, amount)
        _send_inv(session, INV_INVENTORY, inv)
        _add_xp(session, STAT_MAGIC, xp_tenths * amount * 10)
        mes(session, standard_defs.BOLT_MSG)
        return True

    def _player_tick(self, session=None, **_):
        from api.skills.production_task import tick
        tick(session, "magic_task")
        self._pursue(session)
        self._tick_imbue(session)
        self._tick_dream(session)
        self._tick_spellbook_swap(session)
        self._tick_arceuus_timers(session)

    def _tick_imbue(self, session):
        until = getattr(session, "magic_imbue_until", 0)
        if until <= 0:
            return
        if self.server.tick >= until:
            session.magic_imbue_until = 0
            session.varps.set_varbit(lunar_defs.MAGIC_IMBUE_VARBIT, 0)

    def _tick_dream(self, session):
        ds = getattr(session, "dream_state", None)
        if ds is None:
            return
        ld = lunar_defs
        # Wake on movement
        if hasattr(session, '_dream_anchor'):
            if (session.cur_x, session.cur_z) != session._dream_anchor:
                self._wake_dream(session)
                return
        else:
            session._dream_anchor = (session.cur_x, session.cur_z)
        # Wake on full HP
        hp = session.stats[3][1]
        max_hp = session.stats[3][0]
        if hp >= max_hp:
            self._wake_dream(session)
            return
        # Heal every DREAM_HEAL_INTERVAL ticks
        ds["heal_counter"] += 1
        if ds["heal_counter"] >= ld.DREAM_HEAL_INTERVAL:
            ds["heal_counter"] = 0
            session.stats[3] = (max_hp, min(hp + 1, max_hp))
            from api.player_output.output import _send_stat
            _send_stat(session, 3)
        # Repeat gfx
        ds["gfx_counter"] += 1
        if ds["gfx_counter"] >= ld.DREAM_GFX_CYCLE:
            ds["gfx_counter"] = 0
            _send_player_spotanim(session, ld.DREAM_GFX)

    def _wake_dream(self, session):
        session.dream_state = None
        if hasattr(session, '_dream_anchor'):
            del session._dream_anchor
        st = session.combat
        _play_player_anim(session, st, lunar_defs.DREAM_WAKE_ANIM,
                          prio=0)
        st.action_delay = self.server.tick + 2

    # ════════════════════════════════════════════════════════════════
    # Sitting M3 registration
    # ════════════════════════════════════════════════════════════════

    def _register_m3(self, bus, registry, by_sym, loader):
        comp_ids = getattr(loader, "component_ids", {}) or {}
        defs = self.server.entity_defs
        sd = standard_defs

        # ── Telekinetic Grab (obj_t) ────────────────────────────────
        telegrab_ok = False
        tg = self._resolve(registry, by_sym, sd.TELEGRAB.sym)
        if tg is not None:
            def tg_handler(session, info=None, spell=tg, **_):
                self._op_telegrab(session, spell, info)

            try:
                bus.subscribe("obj_t", tg.component, tg_handler)
                telegrab_ok = True
            except ValueError:
                logger.warning("magic: obj_t key taken — telegrab off")

        # ── Teleother ×3 (player_t) + the 326 buttons ───────────────
        teleother_n = 0
        for tele in sd.TELEOTHER:
            spell = self._resolve(registry, by_sym, tele.sym)
            if spell is None:
                continue

            def to_handler(session, target=None, info=None,
                           spell=spell, tele=tele, **_):
                self._op_teleother(session, target, spell, tele)

            try:
                bus.subscribe("player_t", spell.component, to_handler)
                teleother_n += 1
            except ValueError:
                logger.warning(f"magic: player_t key taken — "
                               f"{tele.sym} off")
        self._teleother_text = (
            comp_ids.get(sd.TELEOTHER_NAME_COMPONENT)
            or (sd.TELEOTHER_IFACE, 89),
            comp_ids.get(sd.TELEOTHER_PLACE_COMPONENT)
            or (sd.TELEOTHER_IFACE, 91))
        for comp_sym, fn in (
                (sd.TELEOTHER_ACCEPT_COMPONENT, self._teleother_accept),
                (sd.TELEOTHER_DECLINE_COMPONENT,
                 self._teleother_decline)):
            comp = comp_ids.get(comp_sym)
            if comp is None:
                logger.warning(f"magic: {comp_sym} unresolved")
                continue

            def btn(session, op=1, fn=fn, **_):
                fn(session, op)

            self._bind(bus, (comp[0] << 16) | comp[1], btn, comp_sym)

        # ── Charge Orbs (loc_u on the obelisks) ─────────────────────
        orbs_n = 0
        stafforb = by_sym.get(sd.ORB_UNPOWERED_SYM)
        self._stafforb_id = stafforb.id if stafforb else -1
        loc_by_sym = {}
        wanted = {o.obelisk_sym for o in sd.CHARGE_ORBS}
        for lid, d in (getattr(defs, "locs", {}) or {}).items():
            s = getattr(d, "sym_name", None)
            if s in wanted:
                loc_by_sym[s] = lid
        for orb in sd.CHARGE_ORBS:
            spell = self._resolve(registry, by_sym, orb.sym)
            product = by_sym.get(orb.product_sym)
            loc_id = loc_by_sym.get(orb.obelisk_sym)
            if spell is None or product is None or loc_id is None:
                logger.warning(f"magic: charge-orb wiring miss "
                               f"{orb.sym}")
                continue

            def obelisk_handler(session=None, info=None, spell=spell,
                                orb=orb, product_id=product.id, **_):
                self._op_obelisk(session, info, spell, orb, product_id)

            try:
                bus.subscribe("loc_u", loc_id, obelisk_handler)
                orbs_n += 1
            except ValueError:
                logger.warning(f"magic: loc_u {loc_id} taken — "
                               f"{orb.sym} off")

        # ── Charge (book click) ─────────────────────────────────────
        charge_ok = False
        ch = self._resolve(registry, by_sym, sd.CHARGE_SYM)
        if ch is not None:
            def ch_handler(session, op=1, spell=ch, **_):
                self._cast_charge(session, spell, op)

            charge_ok = self._bind(bus, ch.component, ch_handler,
                                   sd.CHARGE_SYM)

        logger.info(
            f"magic: telegrab {'on' if telegrab_ok else 'OFF'}, "
            f"{teleother_n} teleother, {orbs_n} charge orbs, "
            f"charge {'on' if charge_ok else 'OFF'}")

    # ════════════════════════════════════════════════════════════════
    # Sitting M3 — the pursuit loop (ranged targeted casts)
    # ════════════════════════════════════════════════════════════════

    def _start_pursuit(self, session, target_fn, fire, rng, reach_msg):
        """Path toward target_fn() each tick; fire() at rng + LOS.

        Replaces any prior pursuit; the immediate _pursue call makes
        an already-in-range cast fire on the click tick, like every
        other spell."""
        session.magic_pursuit = {"target": target_fn, "fire": fire,
                                 "rng": rng, "reach": reach_msg,
                                 "last": None, "stuck": 0}
        self._pursue(session)

    def _pursue(self, session):
        p = getattr(session, "magic_pursuit", None)
        if p is None:
            return
        if session.interaction is not None:
            # The player clicked something else — pursuit yields.
            session.magic_pursuit = None
            return
        tgt = p["target"](session)
        if tgt is None:
            session.magic_pursuit = None
            clear_route(session)
            return
        tx, tz, tlvl = tgt
        if tlvl != session.cur_level:
            session.magic_pursuit = None
            clear_route(session)
            mes(session, p["reach"])
            return
        dist = max(abs(session.cur_x - tx), abs(session.cur_z - tz))
        coll = getattr(session, "_collision_ref", None)
        los = (dist == 0 or coll is None
               or has_line_of_sight(coll, session.cur_level,
                                    session.cur_x, session.cur_z,
                                    tx, tz))
        if dist <= p["rng"] and los:
            session.magic_pursuit = None
            clear_route(session)
            p["fire"](session)
            return
        pos = (session.cur_x, session.cur_z)
        if pos == p["last"]:
            p["stuck"] += 1
            if p["stuck"] >= 2:
                session.magic_pursuit = None
                clear_route(session)
                mes(session, p["reach"])
                return
        else:
            p["stuck"] = 0
        p["last"] = pos
        set_route(session, tx, tz)

    # ════════════════════════════════════════════════════════════════
    # Sitting M3 — Telekinetic Grab
    # ════════════════════════════════════════════════════════════════

    def _op_telegrab(self, session, spell, info):
        if info is None:
            return
        if session.combat.action_delay > self.server.tick:
            return
        session.interaction = None
        cancel(session)
        obj_id, x, z = info["id"], info["x"], info["z"]
        level = session.cur_level     # OPOBJT carries no plane

        def target_fn(s, x=x, z=z, level=level):
            return (x, z, level)

        def fire(s, spell=spell, obj_id=obj_id, x=x, z=z):
            self._telegrab_fire(s, spell, obj_id, x, z)

        self._start_pursuit(session, target_fn, fire,
                            standard_defs.TELEGRAB.rng,
                            standard_defs.TELEGRAB.reach_msg)

    def _telegrab_fire(self, session, spell, obj_id, x, z):
        tg = standard_defs.TELEGRAB
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        reg = get_ground_objs()
        level = session.cur_level
        gobj = (reg.find(obj_id, x, z, level,
                         receiver=session.username)
                or reg.find(obj_id, x, z, level))
        if gobj is None:
            mes(session, tg.gone_msg)
            return
        if self.runes.attempt_cast(session, spell).is_failure:
            return

        st.action_delay = tick + tg.delay
        session.player_info_state.set_face_square(x, z)
        _play_player_anim(session, st, tg.cast_anim, prio=0)
        _send_player_spotanim(session, tg.cast_gfx,
                              height=standard_defs.GFX_HEIGHT)
        _synth_sound(session, tg.synth)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))

        dist = max(abs(session.cur_x - x), abs(session.cur_z - z))
        end_time = proj_end_time(tg.proj_cfg, dist)
        hit = max(1, proj_hit_delay(end_time))
        _send_proj_anim(session, tg.travel_spot, tg.proj_cfg, end_time,
                        -(session.player_index + 1),
                        session.cur_x, session.cur_z,
                        0, x, z, level)

        catch = max(1, hit - 1)

        def _catch(s, x=x, z=z):
            _send_map_anim(s, tg.impact_spot, x, z)

        def _pickup(s, obj_id=obj_id, x=x, z=z, level=level):
            reg = get_ground_objs()
            g = (reg.find(obj_id, x, z, level, receiver=s.username)
                 or reg.find(obj_id, x, z, level))
            if g is None or not reg.remove_and_send(s, g):
                mes(s, tg.gone_msg)     # click→landing race (rsmod
                return                  # repo.del failure branch)
            inv = _get_inv(s)
            if inv_has_space(inv, self.server, g.obj_id, g.count):
                inv_add(inv, self.server, g.obj_id, g.count)
                _send_inv(s, INV_INVENTORY, inv)
            else:
                # Full backpack pulls the item to the caster's tile
                # (Zenyte addItem onFailure → spawnFloorItem).
                dt = getattr(g, "despawn_tick", -1)
                remaining = (max(1, dt - self.server.tick)
                             if dt and dt > 0 else -1)
                reg.spawn_and_send(s, g.obj_id, g.count,
                                   s.cur_x, s.cur_z, s.cur_level,
                                   receiver=s.username,
                                   despawn_ticks=remaining,
                                   tick=self.server.tick)

        queue_action(session, delay=catch, callback=_catch)
        queue_action(session, delay=catch + 1, callback=_pickup)

    # ════════════════════════════════════════════════════════════════
    # Sitting M3 — Teleother
    # ════════════════════════════════════════════════════════════════

    def _op_teleother(self, session, target, spell, tele):
        if target is None:
            return
        if session.combat.action_delay > self.server.tick:
            return
        session.interaction = None
        cancel(session)

        def target_fn(s, t=target):
            if not getattr(t, "fully_ready", False):
                return None
            return (t.cur_x, t.cur_z, t.cur_level)

        def fire(s, t=target, spell=spell, tele=tele):
            self._teleother_fire(s, t, spell, tele)

        self._start_pursuit(session, target_fn, fire,
                            standard_defs.TELEOTHER_RANGE,
                            standard_defs.TELEGRAB.reach_msg)

    def _teleother_fire(self, session, target, spell, tele):
        sd = standard_defs
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if not getattr(target, "fully_ready", False):
            return
        if target.varps.get_varbit(sd.ACCEPT_AID_VARBIT) != 1:
            mes(session, sd.TELEOTHER_NO_AID_MSG)
            return
        if getattr(target, "pending_teleother", None) is not None:
            mes(session, sd.TELEOTHER_BUSY_MSG)
            return
        if self.runes.attempt_cast(session, spell).is_failure:
            return

        st.action_delay = tick + sd.TELEOTHER_DELAY
        session.player_info_state.set_face_square(target.cur_x,
                                                  target.cur_z)
        _play_player_anim(session, st, sd.TELEOTHER_ANIM, prio=0)
        _send_player_spotanim(session, sd.TELEOTHER_GFX)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))

        # The offer rides the TARGET's session: interface 326 with the
        # caster's name and the destination; accept/decline resolve it.
        target.pending_teleother = (tele.x, tele.z, tele.level,
                                    tele.place)
        if_open_main(target, sd.TELEOTHER_IFACE)
        name_comp, place_comp = self._teleother_text
        if_set_text(target, name_comp, session.username)
        if_set_text(target, place_comp, tele.place)

    def _teleother_accept(self, session, op):
        pending = getattr(session, "pending_teleother", None)
        session.pending_teleother = None
        _close_sub(session, MAINMODAL[0], MAINMODAL[1],
                   f"{standard_defs.TELEOTHER_IFACE}→mainmodal")
        if pending is None or op != 1:
            return
        x, z, level, _place = pending
        denial = validate_teleport(session, TeleportType.STANDARD)
        if denial is not None:
            mes(session, denial)
            return
        # The standard-book choreography, no runes, no xp — the caster
        # paid both (Zenyte TELEOTHER_* are plain NORMAL teleports).
        self._launch_standard_teleport(session, x, z, level)

    def _teleother_decline(self, session, op):
        session.pending_teleother = None
        _close_sub(session, MAINMODAL[0], MAINMODAL[1],
                   f"{standard_defs.TELEOTHER_IFACE}→mainmodal")

    def _launch_standard_teleport(self, session, x, z, level):
        """Standard-book teleport fx + queued jump, zero xp. The
        teleother-accept path; _cast_teleport keeps its own copy
        because its jump closure also carries per-book end-anim and
        cast-xp variants."""
        fx = standard_defs.FX
        st = session.combat
        st.action_delay = self.server.tick + TELEPORT_ACTION_DELAY
        _play_player_anim(session, st, fx.anim, prio=0)
        _send_player_spotanim(session, fx.spotanim,
                              height=fx.spotanim_height)
        _synth_sound(session, TELEPORT_SOUND)

        def _jump(s, x=x, z=z, level=level, end_anim=fx.end_anim):
            denial = validate_teleport(s, TeleportType.STANDARD)
            if denial is not None:
                mes(s, denial)
                return
            telejump(s, x, z, level)
            if end_anim is not None:
                _play_player_anim(s, s.combat, end_anim, prio=0)
            else:
                s.player_info_state.set_sequence(-1)

        queue_action(session, delay=fx.jump_delay, callback=_jump)

    # ════════════════════════════════════════════════════════════════
    # Sitting M3 — Charge Orbs
    # ════════════════════════════════════════════════════════════════

    def _op_obelisk(self, session, info, spell, orb, product_id):
        """loc_u on an obelisk — fires ON ARRIVAL via the OPLOCT
        walk-to machinery. Any component other than the matching
        charge spell (wrong charge spell, use-item, ...) gets the
        classic line."""
        if info is None or session is None:
            return
        if info.get("component") != spell.component:
            mes(session, standard_defs.ORB_NOTHING_MSG)
            return
        if session.combat.action_delay > self.server.tick:
            return
        if not inv_has(_get_inv(session), self._stafforb_id):
            mes(session, standard_defs.ORB_NO_ORB_MSG)
            return
        self._open_menu(session, standard_defs.ORB_MENU_TITLE,
                        standard_defs.MODE_CHARGE, [product_id],
                        ("orb", (spell, product_id, orb.gfx)))

    def _orb_step(self, session, spell, product_id):
        # attempt_cast consumes 3 cosmic + 30 elemental + the
        # unpowered orb (all cache obj_reqs), so the freed orb slot
        # always fits the product.
        if self.runes.attempt_cast(session, spell).is_failure:
            return False
        inv = _get_inv(session)
        inv_add(inv, self.server, product_id, 1)
        _send_inv(session, INV_INVENTORY, inv)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        return True

    # ════════════════════════════════════════════════════════════════
    # Sitting M3 — Charge
    # ════════════════════════════════════════════════════════════════

    def _cast_charge(self, session, spell, op):
        if op != 1:
            return
        sd = standard_defs
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if getattr(session, "magic_charge_recast", 0) > tick:
            mes(session, sd.CHARGE_RECAST_MSG)
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        # The god-spell max-hit consumer reads magic_charge_until from
        # combat (masterplan integration note).
        session.magic_charge_until = tick + sd.CHARGE_DURATION
        session.magic_charge_recast = tick + sd.CHARGE_RECAST
        _play_player_anim(session, st, sd.CHARGE_ANIM, prio=0)
        _send_player_spotanim(session, sd.CHARGE_GFX,
                              height=sd.CHARGE_GFX_HEIGHT)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, sd.CHARGE_MSG)
        st.action_delay = tick + sd.CHARGE_DELAY



    # ════════════════════════════════════════════════════════════════
    # Sitting M4 — Lunar production spells
    # ════════════════════════════════════════════════════════════════

    def _register_lunar(self, bus, registry, by_sym):
        ld = lunar_defs
        count = 0

        # ── single-cast inventory transforms ─────────────────────
        for sym, handler_name in (
            ("68_humidify", "_cast_humidify"),
            ("caveorb4dot", "_cast_recharge_ds"),
            ("leather", "_cast_tan_leather"),
            ("76_spin_flax", "_cast_spin_flax"),
            ("77_superglass", "_cast_superglass"),
            ("82_magic_imbue", "_cast_magic_imbue"),
            ("71_hunter_kit", "_cast_hunter_kit"),
            ("79_dream", "_cast_dream"),
            ("watering_can_dummy", "_cast_geomancy"),
        ):
            spell = self._resolve(registry, by_sym, sym)
            if spell is None:
                continue
            handler = getattr(self, handler_name)

            def _h(session, op=1, _spell=spell, _fn=handler, **_):
                _fn(session, _spell, op)

            if self._bind(bus, spell.component, _h, sym):
                count += 1

        # ── repeating queued-cast spells ──────────────────────────
        for sym, handler_name in (
            ("65_bake_pie", "_cast_bake_pie"),
            ("80_string_jewelry", "_cast_string_jewel"),
        ):
            spell = self._resolve(registry, by_sym, sym)
            if spell is None:
                continue
            handler = getattr(self, handler_name)

            def _h(session, op=1, _spell=spell, _fn=handler, **_):
                _fn(session, _spell, op)

            if self._bind(bus, spell.component, _h, sym):
                count += 1

        # ── spell-on-item (Plank Make) ────────────────────────────
        plank_spell = self._resolve(registry, by_sym, "86_plank_make")
        if plank_spell is not None:
            inv_items = getattr(self.server.dumps_loader,
                                "component_ids", {}).get(
                                    _INV_ITEMS_COMPONENT)
            if inv_items is not None:
                inv_packed = (inv_items[0] << 16) | inv_items[1]

                def _plank(session, op=1, sub=-1,
                           _spell=plank_spell, **_):
                    self._cast_plank_make(session, _spell, op, sub)

                if self._bind_t(bus, plank_spell.component,
                                inv_packed, _plank, "86_plank_make"):
                    count += 1

        # ── farming-dependent stubs ───────────────────────────────
        for sym, msg in (
            ("66_cure_plant",
             "Cure Plant requires the farming system to target "
             "diseased patches."),
            ("83_treat_soil",
             "Fertile Soil requires the farming system to target "
             "patches."),
        ):
            spell = self._resolve(registry, by_sym, sym)
            if spell is None:
                continue

            def _stub(session, op=1, _spell=spell, _msg=msg, **_):
                if op != 1:
                    return
                self._cast_stub_with_fx(session, _spell, _msg)

            if self._bind(bus, spell.component, _stub, sym):
                count += 1

        logger.info(f"magic: {count} lunar production spells "
                    f"registered")

    # ── Defence-40 gate (Zenyte MagicSpell.hasDefenceRequirement) ─
    @staticmethod
    def _check_lunar_def(session):
        """Returns True if Defence >= 40. Enforced for M5 targeted
        spells. M4 production spells do NOT call this gate."""
        from api.stats.stats import STAT_DEFENCE
        if session.stats[STAT_DEFENCE][0] < 40:
            mes(session, "You need a Defence level of at least "
                         "40 to cast lunar spells.")
            return False
        return True
        #     return False
        # return True

    # ── Humidify ──────────────────────────────────────────────────

    def _cast_humidify(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        inv = _get_inv(session)
        has_vessel = any(
            slot is not None and slot[0] in ld.HUMIDIFY_VESSELS
            for slot in inv)
        if not has_vessel:
            mes(session, "You have no items capable of being "
                         "filled in your inventory.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        for i, slot in enumerate(inv):
            if slot is None:
                continue
            filled = ld.HUMIDIFY_VESSELS.get(slot[0])
            if filled is not None:
                inv[i] = (filled, slot[1])
        _send_inv(session, INV_INVENTORY, inv)
        _play_player_anim(session, st, ld.HUMIDIFY_ANIM, prio=0)
        _send_player_spotanim(session, ld.HUMIDIFY_GFX,
                              height=ld.HUMIDIFY_GFX_HEIGHT)
        _synth_sound(session, ld.HUMIDIFY_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, "Moisture fills your inventory.")
        st.action_delay = tick + 5

    # ── Recharge Dragonstone ──────────────────────────────────────

    def _cast_recharge_ds(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        inv = _get_inv(session)
        has_item = any(
            slot is not None and slot[0] in ld.RECHARGE_DS_TABLE
            for slot in inv)
        if not has_item:
            mes(session, "You have no dragonstone items capable "
                         "of being charged.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        for i, slot in enumerate(inv):
            if slot is None:
                continue
            full = ld.RECHARGE_DS_TABLE.get(slot[0])
            if full is not None:
                inv[i] = (full, slot[1])
        _send_inv(session, INV_INVENTORY, inv)
        _play_player_anim(session, st, ld.RECHARGE_DS_ANIM, prio=0)
        _send_player_spotanim(session, ld.RECHARGE_DS_GFX,
                              height=ld.RECHARGE_DS_GFX_HEIGHT)
        _synth_sound(session, ld.RECHARGE_DS_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, "You recharge all your dragonstone jewellery.")
        st.action_delay = tick + 3

    # ── Tan Leather ───────────────────────────────────────────────

    def _cast_tan_leather(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        inv = _get_inv(session)
        has_hide = any(
            slot is not None and slot[0] in ld.TAN_LEATHER_TABLE
            for slot in inv)
        if not has_hide:
            mes(session, "You do not have any leather that could "
                         "be tanned.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        tanned = 0
        for i, slot in enumerate(inv):
            if slot is None:
                continue
            product = ld.TAN_LEATHER_TABLE.get(slot[0])
            if product is not None:
                inv[i] = (product, slot[1])
                tanned += 1
                if tanned >= ld.TAN_LEATHER_MAX:
                    break
        _send_inv(session, INV_INVENTORY, inv)
        _play_player_anim(session, st, ld.TAN_LEATHER_ANIM, prio=0)
        _send_player_spotanim(session, ld.TAN_LEATHER_GFX,
                              height=ld.TAN_LEATHER_GFX_HEIGHT)
        _synth_sound(session, ld.TAN_LEATHER_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        st.action_delay = tick + 3

    # ── Spin Flax ─────────────────────────────────────────────────

    def _cast_spin_flax(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        inv = _get_inv(session)
        if not inv_has(inv, ld.SPIN_FLAX_FLAX):
            mes(session, "You have no flax to turn to bow strings.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        spun = 0
        for i, slot in enumerate(inv):
            if slot is None:
                continue
            if slot[0] == ld.SPIN_FLAX_FLAX:
                inv[i] = (ld.SPIN_FLAX_STRING, slot[1])
                spun += 1
                if spun >= ld.SPIN_FLAX_MAX:
                    break
        _send_inv(session, INV_INVENTORY, inv)
        _play_player_anim(session, st, ld.SPIN_FLAX_ANIM, prio=0)
        _send_player_spotanim(session, ld.SPIN_FLAX_GFX,
                              height=ld.SPIN_FLAX_GFX_HEIGHT)
        _synth_sound(session, ld.SPIN_FLAX_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        _add_xp(session, STAT_CRAFTING, spun * 15 * 100)
        st.action_delay = tick + 3

    # ── Superglass Make ───────────────────────────────────────────

    def _cast_superglass(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        inv = _get_inv(session)
        if not inv_has(inv, ld.SUPERGLASS_SAND):
            mes(session, "You need some sand to cast this spell.")
            return
        has_src = any(
            slot is not None and slot[0] in (s[0] for s in ld.SUPERGLASS_SOURCES)
            for slot in inv)
        if not has_src:
            mes(session, "You need either some soda ash or seaweed "
                         "to cast this spell.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        import random
        sand_left = inv_count(inv, ld.SUPERGLASS_SAND)
        craft_xp_centi = 0
        for i, slot in enumerate(inv):
            if slot is None or sand_left <= 0:
                continue
            for src_id, sand_per, glass_base in ld.SUPERGLASS_SOURCES:
                if slot[0] != src_id:
                    continue
                if sand_left < sand_per:
                    break
                inv[i] = None
                inv_remove(inv, ld.SUPERGLASS_SAND, sand_per)
                sand_left -= sand_per
                produced = glass_base
                for _ in range(glass_base):
                    if random.randint(0, 2) != 0:
                        produced += 1
                inv_add(inv, self.server, ld.SUPERGLASS_GLASS,
                        produced)
                craft_xp_centi += 10 * glass_base * 100
                break
        if craft_xp_centi > 130 * 100:
            craft_xp_centi = 130 * 100
        _send_inv(session, INV_INVENTORY, inv)
        _play_player_anim(session, st, ld.SUPERGLASS_ANIM, prio=0)
        _send_player_spotanim(session, ld.SUPERGLASS_GFX,
                              height=ld.SUPERGLASS_GFX_HEIGHT)
        _synth_sound(session, ld.SUPERGLASS_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        _add_xp(session, STAT_CRAFTING, craft_xp_centi)
        st.action_delay = tick + 3

    # ── Magic Imbue ───────────────────────────────────────────────

    def _cast_magic_imbue(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        imbue_until = getattr(session, "magic_imbue_until", 0)
        if imbue_until > tick:
            mes(session, "You've already cast a magic imbue!")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        session.magic_imbue_until = tick + ld.MAGIC_IMBUE_TICKS
        session.varps.set_varbit(ld.MAGIC_IMBUE_VARBIT, 1)
        _play_player_anim(session, st, ld.MAGIC_IMBUE_ANIM, prio=0)
        _send_player_spotanim(session, ld.MAGIC_IMBUE_GFX,
                              height=ld.MAGIC_IMBUE_GFX_HEIGHT)
        _synth_sound(session, ld.MAGIC_IMBUE_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, "You are charged to combine runes!")
        st.action_delay = tick + 3

    # ── Hunter Kit ────────────────────────────────────────────────

    def _cast_hunter_kit(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        inv = _get_inv(session)
        if inv_has(inv, ld.HUNTER_KIT_ID):
            mes(session, "You can only carry one Hunter Kit "
                         "at a time.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        inv_add(inv, self.server, ld.HUNTER_KIT_ID, 1)
        _send_inv(session, INV_INVENTORY, inv)
        _play_player_anim(session, st, ld.HUNTER_KIT_ANIM, prio=0)
        _send_player_spotanim(session, ld.HUNTER_KIT_GFX,
                              height=ld.HUNTER_KIT_GFX_HEIGHT)
        _synth_sound(session, ld.HUNTER_KIT_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, "A hunter kit was added to your inventory.")
        st.action_delay = tick + 5

    # ── Geomancy (stub — farming interface deferred) ──────────────

    def _cast_geomancy(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        _play_player_anim(session, st, ld.GEOMANCY_ANIM, prio=0)
        _send_player_spotanim(session, ld.GEOMANCY_GFX,
                              height=ld.GEOMANCY_GFX_HEIGHT)
        _synth_sound(session, ld.GEOMANCY_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, "The farming overview interface requires the "
                     "farming system to display patch status.")
        st.action_delay = tick + 5

    # ── Dream ─────────────────────────────────────────────────────

    def _cast_dream(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        hp = session.stats[3][1]     # STAT_HITPOINTS current
        max_hp = session.stats[3][0]  # STAT_HITPOINTS base
        if hp >= max_hp:
            mes(session, "You have no need to cast this spell "
                         "since your hitpoints are already full.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        session.dream_state = {
            "start_tick": tick,
            "heal_counter": 0,
            "gfx_counter": 0,
        }
        _play_player_anim(session, st, ld.DREAM_SLEEP_ANIM, prio=0)
        st.action_delay = tick + 999

    # ── Bake Pie (repeating queued cast) ──────────────────────────

    def _cast_bake_pie(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        inv = _get_inv(session)
        cooking_lvl = session.stats[STAT_COOKING][0]
        has_pie = False
        for raw_id, cooked_id, req_lvl, xp in ld.BAKE_PIE_TABLE:
            if req_lvl > cooking_lvl:
                continue
            if inv_has(inv, raw_id):
                has_pie = True
                break
        if not has_pie:
            mes(session, "You have no pies for which you have a "
                         "level to cook.")
            return
        session.interaction = None
        cancel(session)

        from api.skills.production_task import cancel_others
        cancel_others(session, keep="magic_task")

        def step(s, _spell=spell):
            return self._bake_pie_step(s, _spell)

        session.magic_task = _MagicTask(
            count=28, step=step,
            anim=ld.BAKE_PIE_ANIM, gfx=ld.BAKE_PIE_GFX,
            cycle=ld.BAKE_PIE_CYCLE,
            anchor=(session.cur_x, session.cur_z),
            guard=lambda s: self._has_bakeable_pie(s))

    def _has_bakeable_pie(self, session):
        ld = lunar_defs
        inv = _get_inv(session)
        cooking_lvl = session.stats[STAT_COOKING][0]
        for raw_id, cooked_id, req_lvl, xp in ld.BAKE_PIE_TABLE:
            if req_lvl > cooking_lvl:
                continue
            if inv_has(inv, raw_id):
                return True
        return False

    def _bake_pie_step(self, session, spell):
        ld = lunar_defs
        inv = _get_inv(session)
        cooking_lvl = session.stats[STAT_COOKING][0]
        if self.runes.attempt_cast(session, spell).is_failure:
            return False
        for raw_id, cooked_id, req_lvl, xp in ld.BAKE_PIE_TABLE:
            if req_lvl > cooking_lvl:
                continue
            for i, slot in enumerate(inv):
                if slot is not None and slot[0] == raw_id:
                    inv[i] = (cooked_id, slot[1])
                    _send_inv(session, INV_INVENTORY, inv)
                    _add_xp(session, STAT_MAGIC,
                            int(round(spell.cast_xp * 100)))
                    _add_xp(session, STAT_COOKING, int(xp * 100))
                    return True
        return False

    # ── String Jewellery (repeating queued cast) ──────────────────

    def _cast_string_jewel(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        inv = _get_inv(session)
        has_item = any(
            slot is not None and slot[0] in ld.STRING_JEWEL_TABLE
            for slot in inv)
        if not has_item:
            mes(session, "You have no unstrung amulets left "
                         "to string.")
            return
        session.interaction = None
        cancel(session)

        from api.skills.production_task import cancel_others
        cancel_others(session, keep="magic_task")

        def step(s, _spell=spell):
            return self._string_jewel_step(s, _spell)

        session.magic_task = _MagicTask(
            count=28, step=step,
            anim=ld.STRING_JEWEL_ANIM, gfx=ld.STRING_JEWEL_GFX,
            cycle=ld.STRING_JEWEL_CYCLE,
            anchor=(session.cur_x, session.cur_z),
            guard=lambda s: any(
                slot is not None
                and slot[0] in lunar_defs.STRING_JEWEL_TABLE
                for slot in _get_inv(s)))

    def _string_jewel_step(self, session, spell):
        ld = lunar_defs
        inv = _get_inv(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return False
        for i, slot in enumerate(inv):
            if slot is None:
                continue
            strung = ld.STRING_JEWEL_TABLE.get(slot[0])
            if strung is not None:
                inv[i] = (strung, slot[1])
                _send_inv(session, INV_INVENTORY, inv)
                _add_xp(session, STAT_MAGIC,
                        int(round(spell.cast_xp * 100)))
                _add_xp(session, STAT_CRAFTING, 4 * 100)
                return True
        return False

    # ── Plank Make (spell-on-item) ────────────────────────────────

    def _cast_plank_make(self, session, spell, op, sub):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        inv = _get_inv(session)
        slot = sub
        if not (0 <= slot < len(inv)) or inv[slot] is None:
            return
        log_id = inv[slot][0]
        entry = ld.PLANK_MAKE_TABLE.get(log_id)
        if entry is None:
            mes(session, "You can only cast plank make on logs, "
                         "oak logs, teak logs or mahogany logs.")
            run_client_script(session, CS2_TOPLEVEL_SIDEBUTTON_SWITCH,
                              SPELLBOOK_SIDE_TAB)
            return
        plank_id, cost = entry
        coin_count = inv_count(inv, ld.PLANK_MAKE_COINS)
        if coin_count < cost:
            mes(session, f"You need at least {cost} coins to "
                         f"convert that.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        inv[slot] = (plank_id, 1)
        inv_remove(inv, ld.PLANK_MAKE_COINS, cost)
        _send_inv(session, INV_INVENTORY, inv)
        _play_player_anim(session, st, ld.PLANK_MAKE_ANIM, prio=0)
        _send_player_spotanim(session, ld.PLANK_MAKE_GFX,
                              height=ld.PLANK_MAKE_GFX_HEIGHT)
        _synth_sound(session, ld.PLANK_MAKE_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        run_client_script(session, CS2_TOPLEVEL_SIDEBUTTON_SWITCH,
                          SPELLBOOK_SIDE_TAB)
        st.action_delay = tick + 3

    # ── stub with fx (farming-dependent spells) ───────────────────

    def _cast_stub_with_fx(self, session, spell, msg):
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        _play_player_anim(session, st, lunar_defs.FX.anim, prio=0)
        _send_player_spotanim(session, lunar_defs.FX.spotanim,
                              height=lunar_defs.FX.spotanim_height)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, msg)
        st.action_delay = tick + 5

# ════════════════════════════════════════════════════════════════
    # Sitting M5 — Lunar targeted + utility spells
    # ════════════════════════════════════════════════════════════════

    def _register_m5_lunar(self, bus, registry, by_sym):
        ld = lunar_defs
        count = 0

        # ── self-cast spells (if_button) ──────────────────────────
        for sym, handler_name in (
            ("94_vengeance", "_cast_vengeance"),
            ("71_cure_me", "_cast_cure_me"),
            ("74_cure_group", "_cast_cure_group"),
            ("95_heal_group", "_cast_heal_group"),
            ("67_npc_contact", "_cast_npc_contact"),
            ("96_spellbook_swap", "_cast_spellbook_swap"),
        ):
            spell = self._resolve(registry, by_sym, sym)
            if spell is None:
                continue
            handler = getattr(self, handler_name)

            def _h(session, op=1, _spell=spell, _fn=handler, **_):
                _fn(session, _spell, op)

            if self._bind(bus, spell.component, _h, sym):
                count += 1

        # ── player-targeted spells (player_t / OPPLAYERT) ────────
        for sym, handler_name in (
            ("93_vengeance_other", "_cast_veng_other"),
            ("68_cure_other", "_cast_cure_other"),
            ("92_heal_other", "_cast_heal_other"),
            ("91_energy_transfer", "_cast_energy_transfer"),
            ("75_stat_spy", "_cast_stat_spy"),
        ):
            spell = self._resolve(registry, by_sym, sym)
            if spell is None:
                continue
            handler = getattr(self, handler_name)

            def _pt(session, target=None, info=None,
                    _spell=spell, _fn=handler, **_):
                _fn(session, target, _spell)

            try:
                bus.subscribe("player_t", spell.component, _pt)
                count += 1
            except ValueError:
                logger.warning(f"magic: player_t key taken — "
                               f"{sym} off")

        # ── NPC-targeted (monster examine via OPNPCT) ─────────────
        # Monster Examine is already in the OPNPCT combat handlers
        # from the all-spellbook fix (it's type Combat in the cache).
        # We need a non-combat handler for it. Register on npc_t.
        me_spell = self._resolve(registry, by_sym,
                                 "66_monster_examine")
        if me_spell is not None:

            def _me(session, npc=None, info=None,
                    _spell=me_spell, **_):
                self._cast_monster_examine(session, npc, _spell)

            try:
                bus.subscribe("npc_t", me_spell.component, _me)
                count += 1
            except ValueError:
                # Combat handler already there from allspells fix —
                # Monster Examine will route through combat and hit
                # "unregistered spell" gracefully. Log and move on.
                logger.info("magic: monster_examine npc_t already "
                            "registered (combat handler)")

        # ── spell-on-item (potion share) ──────────────────────────
        inv_items = getattr(self.server.dumps_loader,
                            "component_ids", {}).get(
                                _INV_ITEMS_COMPONENT)
        if inv_items is not None:
            inv_packed = (inv_items[0] << 16) | inv_items[1]
            for sym, handler_name in (
                ("84_statboost_pot_share",
                 "_cast_boost_pot_share"),
                ("81_res_pot_share",
                 "_cast_restore_pot_share"),
            ):
                spell = self._resolve(registry, by_sym, sym)
                if spell is None:
                    continue
                handler = getattr(self, handler_name)

                def _bt(session, op=1, sub=-1,
                        _spell=spell, _fn=handler, **_):
                    _fn(session, _spell, op, sub)

                if self._bind_t(bus, spell.component,
                                inv_packed, _bt, sym):
                    count += 1

        logger.info(f"magic: {count} lunar targeted spells "
                    f"registered")

    # ── Vengeance (self) ──────────────────────────────────────────

    def _cast_vengeance(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        if not self._check_lunar_def(session):
            return
        veng_until = getattr(session, "vengeance_cooldown", 0)
        if veng_until > tick:
            remaining = max(1, int((veng_until - tick) * 0.6))
            s = "" if remaining == 1 else "s"
            mes(session, f"You need to wait another {remaining} "
                         f"second{s} to cast a vengeance.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        session.vengeance_active = True
        session.vengeance_cooldown = tick + ld.VENG_COOLDOWN_TICKS
        session.varps.set_varbit(ld.VENG_COOLDOWN_VARBIT, 1)
        _play_player_anim(session, st, ld.VENG_ANIM, prio=0)
        _send_player_spotanim(session, ld.VENG_GFX,
                              height=ld.VENG_GFX_HEIGHT)
        _synth_sound(session, ld.VENG_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        st.action_delay = tick + 3

    # ── Vengeance Other (player_t) ────────────────────────────────

    def _cast_veng_other(self, session, target, spell):
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        if not self._check_lunar_def(session):
            return
        veng_until = getattr(session, "vengeance_cooldown", 0)
        if veng_until > tick:
            remaining = max(1, int((veng_until - tick) * 0.6))
            s = "" if remaining == 1 else "s"
            mes(session, f"You need to wait another {remaining} "
                         f"second{s} to cast a vengeance.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        target.vengeance_active = True
        session.vengeance_cooldown = tick + ld.VENG_COOLDOWN_TICKS
        session.varps.set_varbit(ld.VENG_COOLDOWN_VARBIT, 1)
        _play_player_anim(session, st, ld.VENG_OTHER_ANIM, prio=0)
        _send_player_spotanim(target, ld.VENG_OTHER_GFX,
                              height=ld.VENG_OTHER_GFX_HEIGHT)
        _synth_sound(target, ld.VENG_OTHER_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(target, "You have the power of vengeance!")
        st.action_delay = tick + 5

    # ── Cure Me ───────────────────────────────────────────────────

    def _cast_cure_me(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if not self._check_lunar_def(session):
            return
        ld = lunar_defs
        from api.mechanics.toxins.player_poison import is_poisoned
        if not is_poisoned(session):
            mes(session, "You aren't poisoned.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        from api.mechanics.toxins.player_poison import cure_poison
        cure_poison(session)
        _play_player_anim(session, st, ld.CURE_ME_ANIM, prio=0)
        _send_player_spotanim(session, ld.CURE_ME_GFX,
                              height=ld.CURE_ME_GFX_HEIGHT)
        _synth_sound(session, ld.CURE_ME_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        st.action_delay = tick + 3

    # ── Cure Other (player_t) ─────────────────────────────────────

    def _cast_cure_other(self, session, target, spell):
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if not self._check_lunar_def(session):
            return
        ld = lunar_defs
        from api.mechanics.toxins.player_poison import (
            is_poisoned, cure_poison)
        if not is_poisoned(target):
            mes(session, f"{target.username} is not poisoned.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        cure_poison(target)
        _play_player_anim(session, st, ld.CURE_OTHER_ANIM, prio=0)
        _send_player_spotanim(target, ld.CURE_OTHER_GFX,
                              height=ld.CURE_OTHER_GFX_HEIGHT)
        _synth_sound(session, ld.CURE_OTHER_CAST_SOUND)
        _synth_sound(target, ld.CURE_OTHER_AREA_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(target, f"Your afflictions have been cured by "
                    f"{session.username}.")
        mes(session, f"You have cured the afflictions of "
                     f"{target.username}.")
        st.action_delay = tick + 5

    # ── Cure Group ────────────────────────────────────────────────

    def _cast_cure_group(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if not self._check_lunar_def(session):
            return
        ld = lunar_defs
        from api.mechanics.toxins.player_poison import (
            is_poisoned, cure_poison)
        nearby = self._nearby_players(session, radius=1)
        targets = [p for p in nearby if is_poisoned(p)]
        if not targets:
            mes(session, "There are no players around you whom "
                         "you can cure.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        for p in targets:
            cure_poison(p)
            _send_player_spotanim(p, ld.CURE_GROUP_GFX,
                                  height=ld.CURE_GROUP_GFX_HEIGHT)
            _synth_sound(p, ld.CURE_GROUP_AREA_SOUND)
            mes(p, "You have been cured of all illnesses!")
        _play_player_anim(session, st, ld.CURE_GROUP_ANIM, prio=0)
        _synth_sound(session, ld.CURE_GROUP_CAST_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, f"The spell affected {len(targets)} nearby "
                     f"people.")
        st.action_delay = tick + 5

    # ── Heal Other (player_t) ─────────────────────────────────────

    def _cast_heal_other(self, session, target, spell):
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if not self._check_lunar_def(session):
            return
        ld = lunar_defs
        import math
        min_hp = int(math.ceil(session.max_hp * 0.11))
        if session.hp <= min_hp:
            mes(session, "You need more hitpoints to cast this "
                         "spell.")
            return
        if target.hp >= target.max_hp:
            mes(session, "The other player doesn't need healing.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        missing = target.max_hp - target.hp
        transfer = int(session.hp * 0.75)
        amount = min(missing, transfer)
        session.hp -= amount
        from api.stats.stats import _send_stat, STAT_HITPOINTS
        _send_stat(session, STAT_HITPOINTS, session.hp,
                   session.stats[STAT_HITPOINTS][1] // 100)
        target.hp = min(target.max_hp, target.hp + amount)
        _send_stat(target, STAT_HITPOINTS, target.hp,
                   target.stats[STAT_HITPOINTS][1] // 100)
        _play_player_anim(session, st, ld.HEAL_OTHER_ANIM, prio=0)
        _send_player_spotanim(target, ld.HEAL_OTHER_GFX,
                              height=ld.HEAL_OTHER_GFX_HEIGHT)
        _synth_sound(session, ld.HEAL_OTHER_PLAYER_SOUND)
        _synth_sound(target, ld.HEAL_OTHER_TARGET_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, f"You transfer some of your health to "
                     f"{target.username}.")
        mes(target, f"{session.username} has transferred some of "
                    f"their health to you.")
        st.action_delay = tick + 5

    # ── Heal Group ────────────────────────────────────────────────

    def _cast_heal_group(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if not self._check_lunar_def(session):
            return
        ld = lunar_defs
        import math
        min_hp = int(math.ceil(session.max_hp * 0.11))
        if session.hp <= min_hp:
            mes(session, "You need more hitpoints to cast this "
                         "spell.")
            return
        nearby = self._nearby_players(session, radius=1)
        targets = [p for p in nearby if p.hp < p.max_hp]
        if not targets:
            mes(session, "There are no players around you with "
                         "whom you can share health.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        total_missing = sum(p.max_hp - p.hp for p in targets)
        transfer = int(session.hp * 0.75)
        amount = min(total_missing, transfer)
        session.hp -= amount
        from api.stats.stats import _send_stat, STAT_HITPOINTS
        _send_stat(session, STAT_HITPOINTS, session.hp,
                   session.stats[STAT_HITPOINTS][1] // 100)
        heal_per = amount // len(targets)
        for p in targets:
            p.hp = min(p.max_hp, p.hp + heal_per)
            _send_stat(p, STAT_HITPOINTS, p.hp,
                       p.stats[STAT_HITPOINTS][1] // 100)
            _send_player_spotanim(p, ld.HEAL_GROUP_GFX,
                                  height=ld.HEAL_GROUP_GFX_HEIGHT)
            _synth_sound(p, ld.HEAL_GROUP_TARGET_SOUND)
            mes(p, f"{session.username} has transferred some of "
                   f"their health to you.")
        _play_player_anim(session, st, ld.HEAL_GROUP_ANIM, prio=0)
        _synth_sound(session, ld.HEAL_GROUP_CAST_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, f"The spell affected {len(targets)} nearby "
                     f"people.")
        st.action_delay = tick + 7

    # ── Energy Transfer (player_t) ────────────────────────────────

    def _cast_energy_transfer(self, session, target, spell):
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if not self._check_lunar_def(session):
            return
        ld = lunar_defs
        if session.hp <= 10:
            mes(session, "You need more hitpoints to cast this "
                         "spell.")
            return
        if special_energy(session) < MAX_ENERGY:
            mes(session, "You need 100% special energy to cast "
                         "this spell.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        session.hp -= 10
        take_special_energy(session, MAX_ENERGY)
        from api.stats.stats import _send_stat, STAT_HITPOINTS
        _send_stat(session, STAT_HITPOINTS, session.hp,
                   session.stats[STAT_HITPOINTS][1] // 100)
        add_special_energy(target, MAX_ENERGY)
        target.run_energy = 100
        _play_player_anim(session, st, ld.ENERGY_TRANS_ANIM, prio=0)
        _send_player_spotanim(target, ld.ENERGY_TRANS_GFX,
                              height=ld.ENERGY_TRANS_GFX_HEIGHT)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, f"You transfer your energy to "
                     f"{target.username}.")
        mes(target, f"{session.username} has transferred their "
                    f"energy to you.")
        st.action_delay = tick + 5

    # ── NPC Contact (stub — opens interface 75) ───────────────────

    def _cast_npc_contact(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if not self._check_lunar_def(session):
            return
        ld = lunar_defs
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        _play_player_anim(session, st, ld.NPC_CONTACT_ANIM, prio=0)
        _send_player_spotanim(session, ld.NPC_CONTACT_GFX,
                              height=ld.NPC_CONTACT_GFX_HEIGHT)
        _synth_sound(session, ld.NPC_CONTACT_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, "NPC Contact dialog is not yet implemented.")
        st.action_delay = tick + 10

    # ── Monster Examine (npc_t) ───────────────────────────────────

    def _cast_monster_examine(self, session, npc, spell):
        if npc is None or getattr(npc, "dead", False):
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if not self._check_lunar_def(session):
            return
        ld = lunar_defs
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        _play_player_anim(session, st, ld.MONSTER_EXAMINE_ANIM,
                          prio=0)
        _send_player_spotanim(session,
                              ld.MONSTER_EXAMINE_PLAYER_GFX,
                              height=ld.MONSTER_EXAMINE_PLAYER_GFX_HEIGHT)
        _send_player_spotanim(npc, ld.MONSTER_EXAMINE_NPC_GFX)
        _synth_sound(session, ld.MONSTER_EXAMINE_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        hp_text = f"{npc.hp}/{npc.max_hp}" if hasattr(npc, "hp") \
            else "unknown"
        mes(session, f"Monster: {npc.name} — HP: {hp_text}, "
                     f"Combat level: {getattr(npc, 'combat_level', '?')}")
        st.action_delay = tick + 8

    # ── Stat Spy (player_t) ───────────────────────────────────────

    def _cast_stat_spy(self, session, target, spell):
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ld = lunar_defs
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        _play_player_anim(session, st, ld.STAT_SPY_ANIM, prio=0)
        _send_player_spotanim(session, ld.STAT_SPY_PLAYER_GFX,
                              height=ld.STAT_SPY_PLAYER_GFX_HEIGHT)
        _send_player_spotanim(target, ld.STAT_SPY_TARGET_GFX,
                              height=ld.STAT_SPY_TARGET_GFX_HEIGHT)
        _synth_sound(session, ld.STAT_SPY_PLAYER_SOUND)
        _synth_sound(target, ld.STAT_SPY_TARGET_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(target, f"{session.username} is spying upon your "
                    f"stats...")
        # Build a compact stat summary instead of opening an
        # interface — the stat spy interface (523) needs component
        # text writes that may not be wired yet.
        stats = target.stats
        names = ("Atk", "Def", "Str", "HP", "Rng", "Pray", "Mag")
        vals = [str(stats[i][0]) for i in (0, 1, 2, 3, 4, 5, 6)]
        mes(session, f"{target.username}'s stats: "
                     + " / ".join(f"{n}:{v}"
                                  for n, v in zip(names, vals)))
        st.action_delay = tick + 5

    # ── Spellbook Swap ────────────────────────────────────────────

    def _cast_spellbook_swap(self, session, spell, op):
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if not self._check_lunar_def(session):
            return
        ld = lunar_defs
        if op == 1:
            # Main click — show dialog
            session.interaction = None
            cancel(session)
            mes(session, "Select a spellbook: op2=Standard, "
                         "op3=Ancient, op4=Arceuus")
            return
        # Op 2=Standard(0), Op 3=Ancient(1), Op 4=Arceuus(3)
        book_map = {2: 0, 3: 1, 4: 3}
        book_id = book_map.get(op)
        if book_id is None:
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        _play_player_anim(session, st, ld.SPELLBOOK_SWAP_ANIM,
                          prio=0)
        _send_player_spotanim(session, ld.SPELLBOOK_SWAP_GFX,
                              height=ld.SPELLBOOK_SWAP_GFX_HEIGHT)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        session.varps.set_varbit(ld.SPELLBOOK_SWAP_VARBIT, book_id)
        session.spellbook_swap_revert = tick + ld.SPELLBOOK_SWAP_DURATION
        mes(session, "You have 2 minutes before your spellbook "
                     "changes back!")
        st.action_delay = tick + 10

    # ── Boost Potion Share (spell-on-item) ────────────────────────

    def _cast_boost_pot_share(self, session, spell, op, sub):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if not self._check_lunar_def(session):
            return
        ld = lunar_defs
        inv = _get_inv(session)
        if not (0 <= sub < len(inv)) or inv[sub] is None:
            return
        # Potion share is complex (needs the consumable system).
        # Stub with fx + message until consumable potion effects are
        # refactored to support sharing.
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        _play_player_anim(session, st, ld.BOOST_SHARE_ANIM, prio=0)
        _send_player_spotanim(session, ld.BOOST_SHARE_GFX,
                              height=ld.BOOST_SHARE_GFX_HEIGHT)
        _synth_sound(session, ld.BOOST_SHARE_PLAYER_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, "Potion sharing requires the consumable "
                     "system integration.")
        st.action_delay = tick + 5

    # ── Stat Restore Pot Share (spell-on-item) ────────────────────

    def _cast_restore_pot_share(self, session, spell, op, sub):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        if not self._check_lunar_def(session):
            return
        ld = lunar_defs
        inv = _get_inv(session)
        if not (0 <= sub < len(inv)) or inv[sub] is None:
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        _play_player_anim(session, st, ld.RESTORE_SHARE_ANIM, prio=0)
        _send_player_spotanim(session, ld.RESTORE_SHARE_GFX,
                              height=ld.RESTORE_SHARE_GFX_HEIGHT)
        _synth_sound(session, ld.RESTORE_SHARE_PLAYER_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, "Potion sharing requires the consumable "
                     "system integration.")
        st.action_delay = tick + 5

    # ── Spellbook Swap revert timer ───────────────────────────────

    def _tick_spellbook_swap(self, session):
        revert = getattr(session, "spellbook_swap_revert", 0)
        if revert <= 0:
            return
        if self.server.tick >= revert:
            session.spellbook_swap_revert = 0
            session.varps.set_varbit(
                lunar_defs.SPELLBOOK_SWAP_VARBIT, 2)  # lunar = 2
            mes(session, "Your spellbook has been reset to lunars.")

    # ── Helper: find nearby players within tile radius ────────────

    def _nearby_players(self, session, radius=1):
        """Find other players within `radius` tiles (Chebyshev)."""
        result = []
        players = getattr(self.server, "_players", None)
        if not players:
            return result
        sx, sz, sl = session.cur_x, session.cur_z, session.cur_level
        for s in players.values():
            if s is session:
                continue
            if getattr(s, "cur_level", -1) != sl:
                continue
            dx = abs(getattr(s, "cur_x", 0) - sx)
            dz = abs(getattr(s, "cur_z", 0) - sz)
            if max(dx, dz) <= radius:
                result.append(s)
        return result

# ════════════════════════════════════════════════════════════════
    # Sitting M6 — Arceuus utility spells
    # ════════════════════════════════════════════════════════════════

    def _register_arceuus(self, bus, registry, by_sym):
        ad = arceuus_defs
        count = 0

        for sym, handler_name in (
            ("placeholder_skillpethunter_gold", "_cast_demonic_offering"),
            ("poh_temp_limestonebrick", "_cast_sinister_offering"),
            ("placeholder_skillpethunter_black", "_cast_degrime"),
            ("placeholder_snakepet_blue", "_cast_vile_vigour"),
            ("placeholder_skillpethunter_grey", "_cast_shadow_veil"),
            ("placeholder_skillcape_ardy_hood_firecape",
             "_cast_ward_of_arceuus"),
            ("zanarischoir_dummy", "_cast_lesser_corruption"),
            ("skillcape_ardy_hood_firecape", "_cast_greater_corruption"),
            ("placeholder_vetion_pet2", "_cast_death_charge"),
        ):
            spell = self._resolve(registry, by_sym, sym)
            if spell is None:
                continue
            handler = getattr(self, handler_name)

            def _h(session, op=1, _spell=spell, _fn=handler, **_):
                _fn(session, _spell, op)

            if self._bind(bus, spell.component, _h, sym):
                count += 1

        # ── farming-dependent stub ────────────────────────────────
        rc_spell = self._resolve(registry, by_sym, "br_swordfish")
        if rc_spell is not None:

            def _stub(session, op=1, _spell=rc_spell, **_):
                if op != 1:
                    return
                self._cast_stub_with_fx(
                    session, _spell,
                    "Resurrect Crops requires the farming system "
                    "to target dead patches.")

            if self._bind(bus, rc_spell.component, _stub,
                          "br_swordfish"):
                count += 1

        # ── combat spell stubs (Dark Lure, Mark of Darkness) ─────
        # Already registered by the allspells fix as combat-type
        # OPNPCT handlers. Their actual spell effects (aggro lure,
        # mark buff) need the SpellEffect combat integration from M7.

        logger.info(f"magic: {count} arceuus utility spells "
                    f"registered")

    # ── Demonic Offering ──────────────────────────────────────────

    def _cast_demonic_offering(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ad = arceuus_defs
        if session.varps.get_varbit(ad.OFFERING_COOLDOWN_VARBIT):
            mes(session, "You can only cast offering spells every "
                         "5 seconds.")
            return
        from content.skills.prayer.prayer_defs import ASH_DEFS
        inv = _get_inv(session)
        ash_ids = {a.obj_id: a for a in ASH_DEFS}
        has_ash = any(s is not None and s[0] in ash_ids
                      for s in inv)
        if not has_ash:
            mes(session, "You aren't holding any demonic ashes.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        consumed = 0
        prayer_restore = 0
        prayer_xp = 0.0
        for i, slot in enumerate(inv):
            if slot is None:
                continue
            ash = ash_ids.get(slot[0])
            if ash is None:
                continue
            inv[i] = None
            prayer_xp += ash.xp * 3
            prayer_restore += 2 if ash.xp >= 100 else 1
            consumed += 1
            if consumed >= 3:
                break
        _send_inv(session, INV_INVENTORY, inv)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        from api.stats.stats import STAT_PRAYER
        _add_xp(session, STAT_PRAYER, int(round(prayer_xp * 100)))
        session.varps.set_varbit(ad.OFFERING_COOLDOWN_VARBIT, 1)
        self._schedule_varbit_clear(
            session, ad.OFFERING_COOLDOWN_VARBIT,
            ad.OFFERING_COOLDOWN_TICKS)
        _play_player_anim(session, st, ad.DEMONIC_OFFERING_ANIM,
                          prio=0)
        _send_player_spotanim(session, ad.DEMONIC_OFFERING_GFX)
        _synth_sound(session, ad.DEMONIC_OFFERING_SOUND)
        st.action_delay = tick + 3

    # ── Sinister Offering ─────────────────────────────────────────

    def _cast_sinister_offering(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ad = arceuus_defs
        if session.varps.get_varbit(ad.OFFERING_COOLDOWN_VARBIT):
            mes(session, "You can only cast offering spells every "
                         "5 seconds.")
            return
        from content.skills.prayer.prayer_defs import BONE_DEFS
        inv = _get_inv(session)
        bone_ids = {b.obj_id: b for b in BONE_DEFS if not b.is_ash}
        has_bone = any(s is not None and s[0] in bone_ids
                       for s in inv)
        if not has_bone:
            mes(session, "You aren't holding any suitable bones.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        consumed = 0
        prayer_restore = 0
        prayer_xp = 0.0
        for i, slot in enumerate(inv):
            if slot is None:
                continue
            bone = bone_ids.get(slot[0])
            if bone is None:
                continue
            inv[i] = None
            prayer_xp += bone.xp * 3
            prayer_restore += 2 if bone.xp >= 50 else 1
            consumed += 1
            if consumed >= 3:
                break
        _send_inv(session, INV_INVENTORY, inv)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        from api.stats.stats import STAT_PRAYER
        _add_xp(session, STAT_PRAYER, int(round(prayer_xp * 100)))
        session.varps.set_varbit(ad.OFFERING_COOLDOWN_VARBIT, 1)
        self._schedule_varbit_clear(
            session, ad.OFFERING_COOLDOWN_VARBIT,
            ad.OFFERING_COOLDOWN_TICKS)
        _play_player_anim(session, st, ad.SINISTER_OFFERING_ANIM,
                          prio=0)
        _send_player_spotanim(session, ad.SINISTER_OFFERING_GFX)
        _synth_sound(session, ad.SINISTER_OFFERING_SOUND)
        st.action_delay = tick + 3

    # ── Degrime ───────────────────────────────────────────────────

    def _cast_degrime(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ad = arceuus_defs
        from content.skills.herblore.herblore_defs import CLEAN_BY_GRIMY
        inv = _get_inv(session)
        has_grimy = any(s is not None and s[0] in CLEAN_BY_GRIMY
                        for s in inv)
        if not has_grimy:
            mes(session, "You don't have any suitable herbs to "
                         "clean.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        _play_player_anim(session, st, ad.DEGRIME_PREPARE_ANIM,
                          prio=0)
        st.action_delay = tick + ad.DEGRIME_PREPARE_TICKS + 3

        def _finish(s=session, sp=spell):
            self._degrime_finish(s, sp)

        session.degrime_pending = tick + ad.DEGRIME_PREPARE_TICKS

    def _degrime_finish(self, session, spell):
        ad = arceuus_defs
        from content.skills.herblore.herblore_defs import CLEAN_BY_GRIMY
        inv = _get_inv(session)
        herb_xp = 0.0
        for i, slot in enumerate(inv):
            if slot is None:
                continue
            herb = CLEAN_BY_GRIMY.get(slot[0])
            if herb is not None:
                inv[i] = (herb.clean, slot[1])
                herb_xp += herb.xp / 2.0
        _send_inv(session, INV_INVENTORY, inv)
        st = session.combat
        _play_player_anim(session, st, ad.DEGRIME_CAST_ANIM, prio=0)
        _send_player_spotanim(session, ad.DEGRIME_GFX)
        _synth_sound(session, ad.DEGRIME_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        from api.stats.stats import STAT_HERBLORE
        _add_xp(session, STAT_HERBLORE, int(round(herb_xp * 100)))

    # ── Vile Vigour ───────────────────────────────────────────────

    def _cast_vile_vigour(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ad = arceuus_defs
        if session.varps.get_varbit(ad.VILE_VIGOUR_COOLDOWN_VARBIT):
            mes(session, "You can only cast Vile Vigour every "
                         "10 seconds.")
            return
        run = getattr(session, "run_energy", 100)
        if run >= 100:
            mes(session, "You're already at maximum run energy.")
            return
        prayer_pts = getattr(session, "prayer_points", 0)
        if prayer_pts <= 0:
            mes(session, "You don't have enough prayer points to "
                         "cast that spell.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        drain = min(prayer_pts, 100 - int(run))
        session.prayer_points = prayer_pts - drain
        session.run_energy = min(100, run + drain)
        session.varps.set_varbit(ad.VILE_VIGOUR_COOLDOWN_VARBIT, 1)
        self._schedule_varbit_clear(
            session, ad.VILE_VIGOUR_COOLDOWN_VARBIT,
            ad.VILE_VIGOUR_COOLDOWN_TICKS)
        _play_player_anim(session, st, ad.VILE_VIGOUR_ANIM, prio=0)
        _send_player_spotanim(session, ad.VILE_VIGOUR_GFX)
        _synth_sound(session, ad.VILE_VIGOUR_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        st.action_delay = tick + 3

    # ── Shadow Veil ───────────────────────────────────────────────

    def _cast_shadow_veil(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ad = arceuus_defs
        if session.varps.get_varbit(ad.SHADOW_VEIL_COOLDOWN_VARBIT):
            mes(session, "You can only cast Shadow Veil every "
                         "30 seconds.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        magic_lvl = session.stats[STAT_MAGIC][0]
        session.shadow_veil_until = tick + magic_lvl
        session.varps.set_varbit(ad.SHADOW_VEIL_COOLDOWN_VARBIT, 1)
        session.varps.set_varbit(ad.SHADOW_VEIL_ACTIVE_VARBIT, 1)
        self._schedule_varbit_clear(
            session, ad.SHADOW_VEIL_COOLDOWN_VARBIT,
            ad.SHADOW_VEIL_COOLDOWN_TICKS)
        _play_player_anim(session, st, ad.SHADOW_VEIL_ANIM, prio=0)
        _send_player_spotanim(session, ad.SHADOW_VEIL_GFX)
        _synth_sound(session, ad.SHADOW_VEIL_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, "<col=a53fff>Your thieving abilities have "
                     "been enhanced.</col>")
        st.action_delay = tick + 3

    # ── Ward of Arceuus ───────────────────────────────────────────

    def _cast_ward_of_arceuus(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ad = arceuus_defs
        if session.varps.get_varbit(ad.WARD_COOLDOWN_VARBIT):
            mes(session, "You can only cast Ward of Arceuus every "
                         "30 seconds.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        magic_lvl = session.stats[STAT_MAGIC][0]
        session.ward_of_arceuus_until = tick + magic_lvl
        session.varps.set_varbit(ad.WARD_COOLDOWN_VARBIT, 1)
        self._schedule_varbit_clear(
            session, ad.WARD_COOLDOWN_VARBIT,
            ad.WARD_COOLDOWN_TICKS)
        _play_player_anim(session, st, ad.WARD_ANIM, prio=0)
        _send_player_spotanim(session, ad.WARD_GFX)
        _synth_sound(session, ad.WARD_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, "<col=3366ff>Your defence against Arceuus "
                     "magic has been strengthened.</col>")
        st.action_delay = tick + 3

    # ── Lesser Corruption ─────────────────────────────────────────

    def _cast_lesser_corruption(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ad = arceuus_defs
        if session.varps.get_varbit(ad.CORRUPTION_COOLDOWN_VARBIT):
            mes(session, "You can only cast corruption spells "
                         "every 30 seconds.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        session.corruption_type = 1
        session.varps.set_varbit(ad.CORRUPTION_COOLDOWN_VARBIT, 1)
        session.varps.set_varbit(ad.CORRUPTION_TYPE_VARBIT, 1)
        self._schedule_varbit_clear(
            session, ad.CORRUPTION_COOLDOWN_VARBIT,
            ad.CORRUPTION_COOLDOWN_TICKS)
        _play_player_anim(session, st, ad.LESSER_CORR_ANIM, prio=0)
        _send_player_spotanim(session, ad.LESSER_CORR_GFX)
        _synth_sound(session, ad.LESSER_CORR_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        st.action_delay = tick + 3

    # ── Greater Corruption ────────────────────────────────────────

    def _cast_greater_corruption(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ad = arceuus_defs
        if session.varps.get_varbit(ad.CORRUPTION_COOLDOWN_VARBIT):
            mes(session, "You can only cast corruption spells "
                         "every 30 seconds.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        session.corruption_type = 2
        session.varps.set_varbit(ad.CORRUPTION_COOLDOWN_VARBIT, 1)
        session.varps.set_varbit(ad.CORRUPTION_TYPE_VARBIT, 2)
        self._schedule_varbit_clear(
            session, ad.CORRUPTION_COOLDOWN_VARBIT,
            ad.CORRUPTION_COOLDOWN_TICKS)
        _play_player_anim(session, st, ad.GREATER_CORR_ANIM, prio=0)
        _send_player_spotanim(session, ad.GREATER_CORR_GFX)
        _synth_sound(session, ad.GREATER_CORR_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        st.action_delay = tick + 3

    # ── Death Charge ──────────────────────────────────────────────

    def _cast_death_charge(self, session, spell, op):
        if op != 1:
            return
        st = session.combat
        tick = self.server.tick
        if st.action_delay > tick:
            return
        ad = arceuus_defs
        if getattr(session, "death_charge_active", False):
            mes(session, "You already have a Death Charge pending "
                         "on you.")
            return
        if session.varps.get_varbit(ad.DEATH_CHARGE_COOLDOWN_VARBIT):
            mes(session, "Death Charge is still on cooldown.")
            return
        session.interaction = None
        cancel(session)
        if self.runes.attempt_cast(session, spell).is_failure:
            return
        upgraded = bool(session.varps.get_varbit(refs.varbits.death_charge_scroll_used))
        session.death_charge_upgraded = upgraded
        session.death_charge_charges = 2 if upgraded else 1
        session.death_charge_active = True
        session.death_charge_until = tick + ad.DEATH_CHARGE_COOLDOWN_TICKS
        session.varps.set_varbit(
            ad.DEATH_CHARGE_COOLDOWN_VARBIT, 1)
        session.varps.set_varbit(
            ad.DEATH_CHARGE_ACTIVE_VARBIT, 1)
        self._schedule_varbit_clear(
            session, ad.DEATH_CHARGE_COOLDOWN_VARBIT,
            ad.DEATH_CHARGE_COOLDOWN_TICKS)
        _play_player_anim(session, st, ad.DEATH_CHARGE_ANIM, prio=0)
        _send_player_spotanim(session, ad.DEATH_CHARGE_UPGRADED_GFX if upgraded else ad.DEATH_CHARGE_GFX)
        _synth_sound(session, ad.DEATH_CHARGE_SOUND)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))
        mes(session, "<col=a53fff>Upon the death of your next foe, "
                     "some of your special attack energy will be "
                     "restored.</col>")
        st.action_delay = tick + 3

    # ── Varbit cooldown scheduler ─────────────────────────────────

    def _schedule_varbit_clear(self, session, varbit_id, ticks):
        """Schedule a varbit to be cleared after `ticks` ticks.
        Uses a dict on the session to track pending clears."""
        clears = getattr(session, "_varbit_clears", None)
        if clears is None:
            session._varbit_clears = {}
            clears = session._varbit_clears
        clears[varbit_id] = self.server.tick + ticks

    def _tick_arceuus_timers(self, session):
        """Per-tick processor for arceuus cooldown varbits and
        timed buffs (Shadow Veil, Ward of Arceuus, Death Charge)."""
        tick = self.server.tick
        ad = arceuus_defs

        # ── varbit cooldown clears ────────────────────────────────
        clears = getattr(session, "_varbit_clears", None)
        if clears:
            expired = [vb for vb, t in clears.items() if tick >= t]
            for vb in expired:
                session.varps.set_varbit(vb, 0)
                del clears[vb]

        # ── degrime delayed finish ────────────────────────────────
        pending = getattr(session, "degrime_pending", 0)
        if pending and tick >= pending:
            session.degrime_pending = 0
            # Find the spell for xp
            registry = self.server.magic_spell_registry
            by_sym = getattr(self.server, "_obj_by_sym", {})
            spell = self._resolve(
                registry, by_sym,
                "placeholder_skillpethunter_black")
            if spell is not None:
                self._degrime_finish(session, spell)

        # ── Shadow Veil expiry ────────────────────────────────────
        sv_until = getattr(session, "shadow_veil_until", 0)
        if sv_until and tick >= sv_until:
            session.shadow_veil_until = 0
            session.varps.set_varbit(
                ad.SHADOW_VEIL_ACTIVE_VARBIT, 0)
            mes(session, "<col=a53fff>Your Shadow Veil has faded "
                         "away.</col>")

        # ── Ward of Arceuus expiry ────────────────────────────────
        ward_until = getattr(session, "ward_of_arceuus_until", 0)
        if ward_until and tick >= ward_until:
            session.ward_of_arceuus_until = 0
            mes(session, "<col=3366ff>Your Ward of Arceuus has "
                         "expired.</col>")

        # ── Death Charge expiry ───────────────────────────────────
        dc_until = getattr(session, "death_charge_until", 0)
        if dc_until and tick >= dc_until:
            session.death_charge_until = 0
            session.death_charge_charges = 0
            _synth_sound(session, ad.DEATH_CHARGE_FADE_SOUND)
            session.death_charge_active = False
            session.varps.set_varbit(
                ad.DEATH_CHARGE_ACTIVE_VARBIT, 0)
            mes(session, "<col=a53fff>Your Death Charge has faded "
                         "away.</col>")