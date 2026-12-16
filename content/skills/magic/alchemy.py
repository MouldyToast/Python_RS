"""
content/skills/magic/alchemy.py — Low/High Level Alchemy (Phase 5c of magic port).

Mirrors OpenRune content/skills/magic/alchemy/AlchemyScript.kt: one
IF_BUTTONT handler per alch spell keyed on
composeLongKey(spell.component, inventory:items), a full-revalidation
cast pipeline (slot -> alchable -> coin-fit dry run -> rune access ->
target-survives -> attemptCast -> coin-replace commit -> delay/fx/xp),
and the queued-cast mechanic that makes alch spam-clickable at the
correct rate (a click while action-delayed queues one cast that fires
when the delay expires).

Grounded ids (osrs-dumps unless noted):
  obj.sym    21_low_alchemy=3284, 55_high_alchemy=3303, coins=995
  component  magic_spellbook:low_alchemy=218:24, :high_alchemy=218:47
             (resolved at startup from spell.component / component.sym)
  seq.sym    712 human_castlowlvlalchemy, 713 human_casthighlvlalchemy
  graphic    112/113 (magicoff,47/48) — AlchemySpell enum values
  synth      98 (low) / 97 (high) — AlchemySpell enum values
  param      295 no_alchemy (OpenRune .data/gamevals/param.rscm)
  cs2        915 toplevel_sidebutton_switch, arg 6 = spellbook side tab
Coin values: highAlch = cost*60/100, lowAlch = cost*40/100 (OpenRune
ItemServerType.kt) — integer division on dump.obj `cost`.

Adaptation notes (engine differences, per module convention):
  - No ProtectedAccess coroutines: the isDelayed / isAccessProtected
    gates have no rsprox counterpart and are omitted. The
    actionDelay > mapClock gate IS ported (CombatState.action_delay vs
    server.tick) — it is the rate limiter that matters.
  - clearPendingAction(eventBus) + resetFaceEntity() ->
    session.interaction = None + combat_core.cancel(session)
    (cancel drops the combat target, clears cast_spell, and resets
    face entity — casting alch interrupts attacking, as on the real
    game where combat is itself the pending interaction).
  - onPlayerQueueWithArgs(AlchemyQueue): rsprox has no player queue
    engine. The plugin keeps ONE pending cast per session
    (session.alchemy_pending) drained from the "player_tick" unbound
    event, which game_server publishes at the queue slot of the tick
    (before movement — rsmod PlayerMainProcess ordering:
    processQueues() runs before processInteractions()).
    clearQueue + queue == replace the pending entry; the drained cast
    re-enters cast_alchemy, which revalidates everything and may
    re-queue, exactly like OpenRune's processQueuedAlchemy ->
    castAlchemy loop.
  - resendSlot(inv, 0) -> full UPDATE_INV_FULL resync via
    commands._send_inv (no per-slot inv packet helper yet).
  - invTransaction(autoCommit=false/true) -> _replace_with_coins(
    commit=False/True). Both calls recompute from the live inventory,
    matching OpenRune running the transaction twice (the rune
    consumption between dry run and commit changes the inventory).
"""

__all__ = ["AlchemyPlugin"]

import logging

from api.combat.combat_commons import cancel
from api.player_output.output import (
    _play_player_anim, _send_player_spotanim, _synth_sound,
)
from api.stats.stats import STAT_MAGIC, _add_xp
from engine.game.inv import INV_INVENTORY, _get_inv
from api.player_output.output import _send_inv
from engine.events.event_bus import EventBus
from engine.plugin.scripts.plugin_script import PluginScript
from api.spells_runes.magic_runes import Source, Validation
from api.player_output.ui_api import mes, run_client_script

logger = logging.getLogger("rsprox.magic")

_COINS_SYM = "coins"                    # obj 995
_INV_ITEMS_COMPONENT = "inventory:items"  # 149:0
_PARAM_NO_ALCHEMY = 295
_INT_MAX = 2 ** 31 - 1                  # OpenRune Int.MAX_VALUE stack cap

# AlchemyScript.kt companion constants
_TOPLEVEL_SIDEBUTTON_SWITCH = 915       # clientscript
_SPELLBOOK_SIDE_TAB = 6
_ALCHEMY_SOUND_DELAY = 7
_ALCHEMY_SPOTANIM_HEIGHT = 92

_MSG_NOT_ALCHABLE = "You can not cast alchemy on that."
_MSG_NO_SPACE = "You don't have enough inventory space to do that."
_MSG_NO_RUNES = "You do not have enough runes to cast this spell."


class _AlchemySpell:
    """AlchemyScript.kt enum AlchemySpell (Low / High)."""

    __slots__ = ("key", "spell_obj", "high", "cast_delay",
                 "casting_anim", "casting_spotanim", "sound")

    def __init__(self, key, spell_obj, high, cast_delay,
                 casting_anim, casting_spotanim, sound):
        self.key = key
        self.spell_obj = spell_obj
        self.high = high
        self.cast_delay = cast_delay
        self.casting_anim = casting_anim
        self.casting_spotanim = casting_spotanim
        self.sound = sound

    def coin_value(self, obj_def):
        """OpenRune ItemServerType.highAlch/lowAlch: cost*60/100 or
        cost*40/100 (integer division)."""
        cost = obj_def.get_int("cost", 0)
        return cost * 60 // 100 if self.high else cost * 40 // 100


_ALCHEMY_SPELLS = (
    _AlchemySpell("low", "21_low_alchemy", high=False, cast_delay=3,
                  casting_anim=712, casting_spotanim=112, sound=98),
    _AlchemySpell("high", "55_high_alchemy", high=True, cast_delay=5,
                  casting_anim=713, casting_spotanim=113, sound=97),
)


class AlchemyPlugin(PluginScript):
    def __init__(self):
        self.server = None
        self.runes = None
        self.coins = None
        self.resolved = {}   # {key: (_AlchemySpell, MagicSpell)}

    def startup(self, context, server):
        bus = context.event_bus
        registry = getattr(server, "magic_spell_registry", None)
        runes = getattr(server, "magic_rune_manager", None)
        loader = getattr(server, "dumps_loader", None)
        defs = getattr(server, "entity_defs", None)
        if None in (registry, runes, loader, defs):
            logger.warning("alchemy: magic services/dumps missing — "
                           "disabled")
            return
        self.server = server
        self.runes = runes

        by_sym = getattr(defs, "objs_by_sym", {}) or {}
        coins_def = by_sym.get(_COINS_SYM)
        self.coins = coins_def.id if coins_def is not None else None
        inv_items = (getattr(loader, "component_ids", {}) or {}).get(
            _INV_ITEMS_COMPONENT)
        if self.coins is None or inv_items is None:
            logger.warning("alchemy: coins obj / inventory:items "
                           "component unresolved — disabled")
            return
        inv_items_packed = (inv_items[0] << 16) | inv_items[1]

        # AlchemyScript.startup: for each AlchemySpell, resolveSpell()
        # ?: continue, then onEvent<IfOverlayButtonT>(composeLongKey(
        # spell.component, InventoryItemsComponent)).
        for alch in _ALCHEMY_SPELLS:
            obj_def = by_sym.get(alch.spell_obj)
            spell = (registry.get_obj_spell(obj_def.id)
                     if obj_def is not None else None)
            if spell is None:
                logger.warning(f"alchemy: no spell for "
                               f"{alch.spell_obj!r} — skipped")
                continue
            self.resolved[alch.key] = (alch, spell)
            key = EventBus.compose_long_key(spell.component, inv_items_packed)

            def handler(session, alch=alch, spell=spell, **kw):
                self._op_alchemy(session, spell, alch, **kw)

            bus.subscribe_keyed("if_button_t", key, handler)

        if self.resolved:
            bus.subscribe_unbound("player_tick", self._process_queue)
        logger.info(f"alchemy: {len(self.resolved)} spell(s) registered")

    # ── click entry (AlchemyScript.opAlchemy + Player.opAlchemy) ────

    def _op_alchemy(self, session, spell, alch, tgt_sub=-1, tgt_obj=-1,
                    **_):
        if tgt_obj is None or tgt_obj < 0 or tgt_sub is None or tgt_sub < 0:
            # opAlchemy: targetObj ?: return resendSlot(player.inv, 0)
            self._resend_inv(session)
            return
        # clearPendingAction(eventBus) + resetFaceEntity()
        session.interaction = None
        cancel(session)
        self._cast_alchemy(session, spell, alch, tgt_sub, tgt_obj)

    # ── cast pipeline (ProtectedAccess.castAlchemy, 1:1 order) ──────

    def _cast_alchemy(self, session, spell, alch, slot, obj_id):
        st = session.combat
        tick = self.server.tick

        if st.action_delay > tick:
            self._queue_alchemy(session, alch, slot, obj_id, tick,
                                st.action_delay)
            return

        inv = _get_inv(session)
        if not (0 <= slot < len(inv)):
            self._resend_inv(session)
            return

        inv_obj = inv[slot]
        if inv_obj is None or inv_obj[0] != obj_id:
            # !invObj.isType(targetObj) — the slot changed under us.
            self._resend_inv(session)
            return

        obj_def = self.server.entity_defs.objs.get(obj_id)
        if obj_def is None:
            self._resend_inv(session)
            return

        if obj_def.param_int(_PARAM_NO_ALCHEMY) != 0:
            mes(session, _MSG_NOT_ALCHABLE)
            return

        coins = alch.coin_value(obj_def)
        if not self._replace_with_coins(session, slot, obj_id, coins,
                                        commit=False):
            mes(session, _MSG_NO_SPACE)
            return

        if not self.runes.can_cast_spell(session, spell):
            # canCastSpell sends its own level/spellbook/rune message.
            return

        if not self._target_survives_rune_consumption(
                session, spell, slot, obj_id, inv_obj[1]):
            mes(session, _MSG_NO_RUNES)
            return

        result = self.runes.attempt_cast(session, spell)
        if result.is_failure:
            return

        if not self._replace_with_coins(session, slot, obj_id, coins,
                                        commit=True):
            logger.warning(
                f"Alchemy replacement failed after rune consumption: "
                f"player={session.username}, target={obj_id}, "
                f"slot={slot}, coins={coins}")
            self._resend_inv(session)
            return

        st.action_delay = tick + alch.cast_delay
        _play_player_anim(session, st, alch.casting_anim, prio=0)
        _send_player_spotanim(session, alch.casting_spotanim,
                              height=_ALCHEMY_SPOTANIM_HEIGHT)
        _synth_sound(session, alch.sound, delay=_ALCHEMY_SOUND_DELAY)
        run_client_script(session, _TOPLEVEL_SIDEBUTTON_SWITCH,
                          _SPELLBOOK_SIDE_TAB)
        _add_xp(session, STAT_MAGIC, int(round(spell.cast_xp * 100)))

    # ── queue (queueAlchemy / processQueuedAlchemy) ──────────────────

    def _queue_alchemy(self, session, alch, slot, obj_id, tick,
                       action_delay):
        # delay = (actionDelay - mapClock).coerceAtLeast(1);
        # clearQueue(AlchemyQueue) + queue(...) — one pending entry,
        # a new click replaces it.
        fire_tick = max(tick + 1, action_delay)
        session.alchemy_pending = (fire_tick, alch.key, slot, obj_id)

    def _process_queue(self, session, tick=0, **_):
        pending = getattr(session, "alchemy_pending", None)
        if pending is None:
            return
        fire_tick, key, slot, obj_id = pending
        if tick < fire_tick:
            return
        session.alchemy_pending = None
        resolved = self.resolved.get(key)
        if resolved is None:
            return
        alch, spell = resolved
        self._cast_alchemy(session, spell, alch, slot, obj_id)

    # ── coin transaction (ProtectedAccess.replaceWithCoins) ──────────

    def _replace_with_coins(self, session, slot, obj_id, coins, commit):
        """delete{strictCount=1, strictSlot} + insert{coins} as one
        all-or-nothing transaction. commit=False is the dry run
        (autoCommit=false); both calls recompute from the live inv."""
        inv = _get_inv(session)
        cur = inv[slot] if 0 <= slot < len(inv) else None
        if cur is None or cur[0] != obj_id or cur[1] < 1:
            return False

        # Work on a shadow copy; write back only on commit success.
        work = list(inv)
        work[slot] = (obj_id, cur[1] - 1) if cur[1] > 1 else None

        if coins > 0:
            coin_slot = next((i for i, s in enumerate(work)
                              if s is not None and s[0] == self.coins),
                             None)
            if coin_slot is not None:
                have = work[coin_slot][1]
                if have + coins > _INT_MAX:
                    return False   # stack overflow fails the transaction
                work[coin_slot] = (self.coins, have + coins)
            else:
                free = next((i for i, s in enumerate(work) if s is None),
                            None)
                if free is None:
                    return False
                work[free] = (self.coins, coins)

        if commit:
            inv[:] = work
            _send_inv(session, INV_INVENTORY, inv)
        return True

    # ── rune/target overlap (targetSurvivesRuneConsumption) ──────────

    def _target_survives_rune_consumption(self, session, spell, slot,
                                          obj_id, target_count):
        """The alch target must outlive the rune cost — e.g. alching a
        nature rune stack that is also this cast's nature rune."""
        consumed = 0
        for v in self.runes.validate_spell(session, spell):
            if not isinstance(v, Validation.Valid.HasEnough):
                continue
            for s in v.sources:
                if (isinstance(s, Source.InvSource)
                        and s.obj == obj_id and s.slot == slot):
                    consumed += s.count
        return target_count > consumed

    # ── plumbing ──────────────────────────────────────────────────────

    @staticmethod
    def _resend_inv(session):
        """resendSlot(inv, 0) equivalent — full inv resync unlocks the
        client's 'use spell on item' selection state."""
        _send_inv(session, INV_INVENTORY, _get_inv(session))
