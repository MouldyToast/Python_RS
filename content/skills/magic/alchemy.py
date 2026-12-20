__all__ = ["AlchemyPlugin"]

import logging

from api.player.actions import cancel_target
from api.player_output.output import (
    _play_player_anim, _send_player_spotanim, _synth_sound,
)
from api.stats.stats import STAT_MAGIC, _add_xp
from engine.game.inv import INV_INVENTORY, _get_inv
from api.player_output.output import _send_inv
from engine.events.event_bus import EventBus, PluginScript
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

    def startup(self, bus, server):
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
            key = EventBus.compose_key(spell.component, inv_items_packed)

            def handler(session, alch=alch, spell=spell, **kw):
                self._op_alchemy(session, spell, alch, **kw)

            bus.subscribe("if_button_t", key, handler)

        if self.resolved:
            bus.subscribe_unbound("player_tick", self._process_queue)
        logger.info(f"alchemy: {len(self.resolved)} spell(s) registered")

    def _op_alchemy(self, session, spell, alch, tgt_sub=-1, tgt_obj=-1,
                    **_):
        if tgt_obj is None or tgt_obj < 0 or tgt_sub is None or tgt_sub < 0:
            self._resend_inv(session)
            return
        cancel_target(session)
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
