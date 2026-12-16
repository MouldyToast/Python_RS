"""
content/skills/thieving/thieving.py — Thieving.

Two plugins in one module (load_plugins instantiates both):

  ThievingStallsPlugin      loc  op2  "Steal-from" (3 verb spellings)
  ThievingPickpocketPlugin  npc  ops 1/3/4  "Pickpocket"
                            + held ops 1/2 on the 19 coin pouches

Ported from offline_play_skills_v4 skill_archive/thieving/
(StallThieving.java + Pickpocket.java + CoinPouch.java, Zenyte-based).
Mechanics kept verbatim where the archive is internally consistent;
divergences are marked DELIBERATE at the site. The one systemic
divergence: the archive's Action delay(n) loop is re-expressed as the
framework's action_delay tick shape (same one gathering_loc uses), so
stalls pay out 2 ticks after the anim starts and pickpockets resolve 1
tick after the attempt line — the archive's own timings.

Verb coverage (rev-239 dump.loc / dump.npc, machine-verified):
  * Stalls: op2 with THREE spellings — "Steal-from" (most),
    "Steal from" (Ape Atoll + seed stall), "Steal-From"
    (rag_market_stall). All three are claimed; a miss on any spelling
    would silently kill a whole town's stalls.
  * Pickpocket: 475 NPC defs carry the op — op3 on 463, op1 on 11,
    op4 on 1 — so ops (1, 3, 4) are all bound.

DEFERRED (each tagged where it bites):
  TODO(thieving-stun-gate)  st.thief_stun_until only gates THIS
      plugin's dispatches. There is no engine-level player stun
      (movement/other actions continue) — same gap as frozen_until.
  TODO(thieving-dodgy)      Dodgy necklace 25% stun-save — needs
      obj_charges wiring + worn-slot removal on crumble.
  TODO(thieving-clues)      H.A.M. 1/50 easy clue — no clue system.
  TODO(thieving-overflow)   Archive addOrDrop drops overflow loot to
      the floor; we skip the item (ground-drop API follow-up).
  TODO(thieving-formula)    Success uses the archive's linear formula;
      migrating to wiki low/high pairs on success_rate.py is the
      flagged fidelity upgrade for the whole framework.
  Stripped entirely (systems don't exist): diary/perk/boon modifiers,
  shadow veil, Ape Atoll greegree check, under-combat gate.
"""

__all__ = ["ThievingPickpocketPlugin", "ThievingStallsPlugin"]

from engine.routefinder.loc.loc_layer_constants import LocLayerConstants
import logging
from dataclasses import dataclass

from api.combat.combat_commons import (ANIM_PRIO_ATTACK, HitType,
                                       IncomingHit)
from api.player_output.output import (_play_npc_anim, _play_player_anim,
                                      _send_player_spotanim,
                                      _synth_sound)
from api.player_output.ui_api import mes
from api.skills.skill_plugin import SkillPlugin
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_THIEVING
from engine.game.inv import (_get_inv, inv_add, inv_count,
                             inv_has_space, inv_remove, inv_send)
from engine.routefinder.line_validator import has_line_of_sight

from content.skills.thieving.thieving_defs import (
    COIN_POUCHES, MAX_POUCHES_PER_STACK, PICKPOCKETS,
    ROGUE_FIND_DENOM, ROGUE_PIECES, STALLS)

logger = logging.getLogger("rsprox.skills")

ANIM_PICKPOCKET = 881       # seq.sym: human_pickpocket (stalls too)
ANIM_NPC_PUNCH = 422        # seq.sym: human_unarmedpunch
ANIM_PLAYER_BLOCK = 424     # seq.sym: human_unarmedblock
SPOT_STUNNED = 80           # spotanim.sym: stunned (the birdies)
SPOT_STUNNED_HEIGHT = 60    # archive Graphics(80, 5, 60)
SYNTH_INV_FULL = 2277       # pillory_wrong — same cue as WC/Mining

STALL_CYCLE = 2             # StallThieving delay(2)
PICKPOCKET_CYCLE = 1        # Pickpocket delay(1)

GUARD_RANGE = 5             # StallThieving.checkGuards radius
GUARD_SHOUT = "Hey! Get your hands off there!"
GUARD_SHOUT_DOG = "Woof! Woof! Woof!"


def _stunned(st, tick):
    """The pickpocket-failure stun. Plugin-local gate — see
    TODO(thieving-stun-gate) in the header."""
    return getattr(st, "thief_stun_until", 0) > tick


# ══════════════════════════════════════════════════════════════════
# Stalls
# ══════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class _ResolvedStall:
    node: object            # the StallNode (for kind metadata)
    loc_id: int
    empty_id: int
    items: tuple            # ((obj_id, lo, hi, weight), ...)
    respawn: int            # ticks — max(1, kind.time // 5)


class ThievingStallsPlugin(SkillPlugin):
    STAT = STAT_THIEVING
    TABLE_KIND = "loc"
    OPS = (2,)
    # All three cache spellings — see the module header.
    OP_TEXT = ("Steal-from", "Steal from", "Steal-From")
    NODES = STALLS

    EMPTY_MSG = "There is nothing on this stall to steal."
    LEVEL_MSG = ("You need a Thieving level of at least {level} to "
                 "steal from this stall.")
    FULL_MSG = ("You need some free inventory slots to steal from "
                "this stall.")

    # ── startup ─────────────────────────────────────────────────

    def _resolve_nodes(self, server):
        nodes = {}
        items_by_kind = {}      # id(StallKind) -> resolved items
        empties = set()
        for node in self.NODES:
            loc_id = self.resolve(server, node.loc, "loc")
            if loc_id in nodes:
                raise ValueError(
                    f"thieving stalls: duplicate loc {node.loc}")
            empty_id = self.resolve(server, node.empty, "loc")
            items = items_by_kind.get(id(node.kind))
            if items is None:
                items = tuple(
                    (self.resolve(server, obj, "obj"), lo, hi, w)
                    for obj, lo, hi, w in node.kind.items)
                items_by_kind[id(node.kind)] = items
            nodes[loc_id] = _ResolvedStall(
                node=node, loc_id=loc_id, empty_id=empty_id,
                items=items,
                respawn=max(1, node.kind.time // 5))
            empties.add(empty_id)
        # Empty counterparts are recognised-but-no-op. (Most carry no
        # Steal op in the cache and never route here; registering them
        # anyway keeps any op-carrying variant out of ::skillgaps.)
        self._empty_ids = sorted(empties - set(nodes))
        return nodes

    def _register_hooks(self, bus, server):
        for op in self.OPS:
            for verb in self.OP_TEXT:
                self.registry.bind_verb(bus, self.TABLE_KIND, op,
                                        verb, self)
        if self._empty_ids:
            self.registry.register_inert(
                self.TABLE_KIND, self._empty_ids, plugin=self)

    # ── routing ─────────────────────────────────────────────────

    def dispatch(self, session=None, type_id=None, node=None,
                 dispatcher=None, info=None, interaction=None, **_):
        self._steal(session, info, node, interaction)

    def dispatch_unknown(self, session=None, type_id=None, verb=None,
                         kind=None, **_):
        if self.registry.is_inert(kind, type_id):
            mes(session, self.EMPTY_MSG)
            return
        self.registry.note_unresolved(kind, type_id, verb)
        mes(session, self.EMPTY_MSG)

    # ── the loop ────────────────────────────────────────────────

    def _steal(self, session, info, entry, interaction=None):
        kind = entry.node.kind
        st = session.combat
        tick = self.server.tick

        # Stale-node guard — someone emptied this stall under us (or
        # the click raced the revert). Same idiom as gathering_loc.
        shape, _angle = self._placed(
            info["x"], info["z"], session.cur_level, entry)
        if shape is None:
            mes(session, self.EMPTY_MSG)
            return

        if _stunned(st, tick):
            return

        level = session.stats[self.STAT][0]
        if level < kind.level:
            mes(session, self.LEVEL_MSG.format(level=kind.level))
            return

        inv = _get_inv(session)
        if inv.free_space() <= 0:
            mes(session, self.FULL_MSG)
            _synth_sound(session, SYNTH_INV_FULL)
            return

        # First click starts the cycle: anim now, payout in 2 ticks.
        if st.action_delay < tick:
            st.action_delay = tick + STALL_CYCLE
            _play_player_anim(session, st, ANIM_PICKPOCKET, prio=0)
            if interaction is not None:
                interaction.keep_alive()
            return

        if st.action_delay > tick:
            if interaction is not None:
                interaction.keep_alive()
            return

        # Payout tick. Archive order: xp, loot, guards, empty stall.
        stat_advance(session, self.STAT, kind.xp)
        from content.pets.pet import try_skilling_pet
        try_skilling_pet(session, self.server, self.STAT,
                         kind.name.replace("'", "") + "_stall")
        picked = self._roll_loot(entry)
        if picked is not None:
            obj_id, amount = picked
            if inv_add(inv, self.server, obj_id, amount) > 0:
                mes(session, f"You steal "
                             f"{self._obj_name(obj_id)}.")
                inv_send(session, inv)
        self._check_guards(session, st, tick)
        self._deplete(session, info, entry)
        # No keep_alive: the stall is now empty; the interaction ends.

    # ── mechanics ───────────────────────────────────────────────

    def _roll_loot(self, entry):
        """One (obj_id, amount), or None for an empty table.

        Two algorithms, both the archive's own (see the defs header):
        randomize -> uniform row pick; weighted -> uniform 0..100
        accumulated over the rows in REVERSE."""
        items = entry.items
        if not items:
            return None
        kind = entry.node.kind
        if kind.randomize:
            obj_id, lo, hi, _w = self.rng.choice(items)
            return obj_id, self.rng.randint(lo, hi)
        roll = self.rng.random() * 100.0
        acc = 0.0
        for obj_id, lo, hi, w in reversed(items):
            acc += w
            if acc >= roll:
                return obj_id, self.rng.randint(lo, hi)
        return None

    def _check_guards(self, session, st, tick):
        """StallThieving.checkGuards: the nearest guard within 5 tiles
        with an Attack op and line of sight shouts and engages.

        Engagement is the retaliate idiom (the exact triple the hit
        path uses — see attack_manager.queue_magic_hit): queue entry +
        engaged_npcs + aggressive_player, and process_retaliates does
        the rest next tick."""
        world = self.server.npc_world
        collision = world.collision
        for npc in world.npcs_in_range(session.cur_x, session.cur_z,
                                       session.cur_level,
                                       distance=GUARD_RANGE):
            if npc.dead:
                continue
            name = (npc.name or "").lower()
            if "guard" not in name and "tzhaar-ket" not in name:
                continue
            ops = npc.defn.ops if npc.defn is not None else {}
            if not any(v == "Attack" for v in ops.values()):
                continue
            if collision is not None and not has_line_of_sight(
                    collision, session.cur_level,
                    npc.cur_x, npc.cur_z,
                    session.cur_x, session.cur_z,
                    npc.size, npc.size, 1, 1):
                continue
            npc.aggressive_player = session.slot_id
            npc.retaliate_queue.append(
                (session.slot_id, tick + 1))
            st.engaged_npcs.add(npc.slot_id)
            npc.say_text = (GUARD_SHOUT_DOG if "dog" in name
                            else GUARD_SHOUT)
            return

    def _deplete(self, session, info, entry):
        """Swap to the empty stall, world-visible, timed revert.
        Verbatim gathering_loc._deplete minus the tuple-respawn case.
        IDEMPOTENT: a same-tick second thief finds the loc already
        swapped and no-ops."""
        x, z = info["x"], info["z"]
        level = session.cur_level
        lworld = self.server.loc_world

        shape, angle = self._placed(x, z, level, entry)
        if shape is None:
            return

        lworld.swap_loc(x, z, level, entry.loc_id, shape, angle,
                        entry.empty_id)
        layer = LocLayerConstants.of(shape)
        key = (x, z, level, layer, entry.empty_id, angle)

        def _revert(_all_sessions):
            e = lworld.spawned_at(x, z, level, layer)
            if e is None or e.id != entry.empty_id:
                return              # changed since — validator no-op
            lworld.swap_loc(x, z, level, entry.empty_id, shape,
                            angle, entry.loc_id)

        lworld.schedule_revert(key, _revert, ticks=entry.respawn)

    # ── helpers ─────────────────────────────────────────────────

    def _placed(self, x, z, level, entry):
        """(shape, angle) if the LIVE loc here is still our stall,
        else (None, None). live_loc_is, never _lookup_loc — see the
        gathering_loc docstring for the trap."""
        return self.server.loc_world.live_loc_is(
            x, z, level, entry.loc_id)

    def _obj_name(self, obj_id):
        d = self.server.entity_defs.objs.get(obj_id)
        name = (d.name if d is not None and d.name else "something")
        return name.lower()


# ══════════════════════════════════════════════════════════════════
# Pickpocketing
# ══════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class _ResolvedPocket:
    node: object            # the PocketNode
    pouch_id: int           # or None
    loot: tuple             # ((obj_id, lo, hi, weight), ...)
    total_weight: int       # weighted tables only
    pre_rolls: tuple        # ((denominator, obj_id, amount), ...)


class ThievingPickpocketPlugin(SkillPlugin):
    STAT = STAT_THIEVING
    TABLE_KIND = "npc"
    OPS = (1, 3, 4)         # 11 / 463 / 1 defs — see module header
    OP_TEXT = ("Pickpocket",)
    NODES = PICKPOCKETS

    UNKNOWN_MSG = "You can't pick that pocket."
    LEVEL_MSG = ("You need a Thieving level of at least {level} to "
                 "pickpocket the {name}.")
    FULL_MSG = ("You need some free inventory space to pickpocket "
                "the {name}.")
    POUCH_CAP_MSG = ("You need to empty your coin pouches before you "
                     "can continue pickpocketing.")
    POCKETS_FULL_MSG = ("You should empty your pockets before trying "
                        "to thieve any more loot.")

    # ── startup ─────────────────────────────────────────────────

    def _resolve_nodes(self, server):
        # Shared plumbing first — the loot roller and the pouch-open
        # handlers all need these.
        self._coins_id = self.resolve(server, "coins", "obj")
        self._pouches = {
            self.resolve(server, sym, "obj"): rng
            for sym, rng in COIN_POUCHES.items()}
        self._rogue_pieces = tuple(
            (self.resolve(server, sym, "obj"), label)
            for sym, label in ROGUE_PIECES)
        self._rogue_worn = frozenset(
            pid for pid, _label in self._rogue_pieces)

        resolved = []
        for node in self.NODES:
            loot = tuple(
                (self.resolve(server, obj, "obj"), lo, hi, w)
                for obj, lo, hi, w in node.loot)
            resolved.append(_ResolvedPocket(
                node=node,
                pouch_id=(self.resolve(server, node.pouch, "obj")
                          if node.pouch else None),
                loot=loot,
                total_weight=int(sum(e[3] for e in loot)),
                pre_rolls=tuple(
                    (denom, self.resolve(server, obj, "obj"), amt)
                    for denom, obj, amt in node.pre_rolls)))

        # Pass 1 — explicit npc ids pin their archetype (the four
        # bandit families all display "Bandit"; ids disambiguate).
        nodes = {}
        claimed_by = {}
        for rp in resolved:
            for nid in rp.node.npc_ids:
                if nid in nodes:
                    raise ValueError(
                        f"thieving: npc id {nid} claimed by both "
                        f"{claimed_by[nid]} and {rp.node.key}")
                nodes[nid] = rp
                claimed_by[nid] = rp.node.key

        # Pass 2 — every rev-239 def carrying a Pickpocket op joins by
        # exact display-name match. Cache-driven: the 92 Guard and 19
        # Man variants route with no id lists to maintain.
        by_name = {}
        for rp in resolved:
            for nm in rp.node.names:
                k = nm.casefold()
                if k in by_name:
                    raise ValueError(
                        f"thieving: name {nm!r} in two archetypes")
                by_name[k] = rp
        matched = set()
        for type_id, d in server.entity_defs.npcs.items():
            if type_id in nodes:
                continue
            ops = getattr(d, "ops", None) or {}
            if not any(v == "Pickpocket" for v in ops.values()):
                continue
            k = (d.name or "").casefold()
            rp = by_name.get(k)
            if rp is None:
                continue        # unmapped def -> dispatch_unknown
            nodes[type_id] = rp
            matched.add(k)
        # A table name that matched nothing is a stale row — warn, do
        # not brick the skill over it (the scan is best-effort by
        # design; wrong SYMS above still raise).
        unmatched = set(by_name) - matched
        if unmatched:
            logger.warning(
                f"thieving: {len(unmatched)} pickpocket name(s) "
                f"matched no rev-239 def: "
                f"{', '.join(sorted(unmatched))}")
        return nodes

    def _register_hooks(self, bus, server):
        for op in self.OPS:
            for verb in self.OP_TEXT:
                self.registry.bind_verb(bus, self.TABLE_KIND, op,
                                        verb, self)
        # Coin pouches: iop1=Open-all, iop2=Open (dump.obj). Bus-first
        # held routing — combat_equipment_ops defers to us, and the
        # pouches aren't equipable so no opHeld2 clash.
        from api.script.script_dsl import on_op_held
        for pid in self._pouches:
            on_op_held(bus, 1, pid, self._held_open_all)
            on_op_held(bus, 2, pid, self._held_open_one)

    # ── routing ─────────────────────────────────────────────────

    def dispatch(self, session=None, type_id=None, node=None,
                 npc=None, info=None, interaction=None, **_):
        self._pickpocket(session, npc, node, interaction)

    def dispatch_unknown(self, session=None, type_id=None, verb=None,
                         kind=None, **_):
        self.registry.note_unresolved(kind, type_id, verb)
        mes(session, self.UNKNOWN_MSG)

    # ── the loop ────────────────────────────────────────────────

    def _pickpocket(self, session, npc, rp, interaction=None):
        if npc is None or npc.dead:
            return
        pocket = rp.node
        st = session.combat
        tick = self.server.tick

        if _stunned(st, tick):
            return

        name = (npc.name or "someone").lower()
        level = session.stats[self.STAT][0]
        if level < pocket.level:
            mes(session, self.LEVEL_MSG.format(
                level=pocket.level, name=name))
            return

        inv = _get_inv(session)
        # CoinPouch.MAX_POUCHES_PER_STACK: at 28 pouches the game
        # forces you to open them before thieving on.
        if (rp.pouch_id is not None
                and inv_count(inv, rp.pouch_id)
                >= MAX_POUCHES_PER_STACK):
            mes(session, self.POUCH_CAP_MSG)
            return
        if inv.free_space() <= 0 and not self._stack_fits(inv, rp):
            mes(session, self.FULL_MSG.format(name=name))
            _synth_sound(session, SYNTH_INV_FULL)
            return

        # One click = one attempt (the archive repeats only with a
        # Sleight of Hand boon we don't port).
        if st.action_delay < tick:
            st.action_delay = tick + PICKPOCKET_CYCLE
            _play_player_anim(session, st, ANIM_PICKPOCKET, prio=0)
            mes(session, f"You attempt to pick the {name}'s pocket.")
            if interaction is not None:
                interaction.keep_alive()
            return
        if st.action_delay > tick:
            if interaction is not None:
                interaction.keep_alive()
            return

        # Resolve tick.
        if self._success(level, pocket.success_level, session):
            self._succeed(session, st, inv, npc, rp, name)
        else:
            self._fail(session, st, tick, npc, rp, name)
        # No keep_alive either way — the attempt is over.

    # ── mechanics ───────────────────────────────────────────────

    def _success(self, level, success_level, session=None):
        """Thieving.success() verbatim (perk terms stripped):
        chance = 5/833*level + 0.49 - success_level*0.0032 - 0.02.
        Negative success_level (Man: -40) RAISES the floor.
        TODO(thieving-formula) — see the module header."""
        chance = ((5.0 / 833.0) * level + 0.49
                  - success_level * 0.0032 - 0.02)
        # Thieving cape: +10% additive success chance.
        if session is not None:
            from content.items.skillcapes import is_wearing_cape
            if is_wearing_cape(session, "thieving"):
                chance += 0.10
        return self.rng.random() < chance

    def _succeed(self, session, st, inv, npc, rp, name):
        pocket = rp.node
        mes(session, f"You pick the {name}'s pocket.")
        stat_advance(session, self.STAT, pocket.xp)
        if self.rng.randint(1, ROGUE_FIND_DENOM) == 1:
            self._rogue_find(session, inv)
        double = self._double_loot(session)
        for obj_id, amount in self._roll_loot(rp, double):
            if inv_add(inv, self.server, obj_id, amount) <= 0:
                # TODO(thieving-overflow): archive drops to the floor.
                break
        inv_send(session, inv)
        if ((rp.pouch_id is not None
                and inv_count(inv, rp.pouch_id)
                >= MAX_POUCHES_PER_STACK)
                or inv.free_space() <= 0):
            mes(session, self.POCKETS_FULL_MSG)

    def _fail(self, session, st, tick, npc, rp, name):
        """Pickpocket.java failure: the mark clobbers you.
        TODO(thieving-dodgy): the 25% necklace save slots in here."""
        pocket = rp.node
        mes(session, f"You fail to pick the {name}'s pocket.")
        _play_npc_anim(st, npc, ANIM_NPC_PUNCH, ANIM_PRIO_ATTACK)
        npc.face_index = session.slot_id
        npc.say_text = self.rng.choice(pocket.say)
        _play_player_anim(session, st, ANIM_PLAYER_BLOCK, prio=0)
        _send_player_spotanim(session, SPOT_STUNNED,
                              height=SPOT_STUNNED_HEIGHT)
        mes(session, "You have been stunned.")
        st.thief_stun_until = tick + pocket.stun_ticks
        # Typeless: bypasses protection prayers, lands next apply pass
        # with the npc as the hitsplat source — Zenyte Hit(npc, dmg,
        # REGULAR) close enough for a self-inflicted penalty.
        st.incoming_hits.append(IncomingHit(
            source_index=npc.slot_id,
            damage=self.rng.randint(*pocket.dmg),
            land_tick=tick + 1, hit_type=HitType.TYPELESS))

    def _roll_loot(self, rp, double):
        """[(obj_id, amount), ...] for one success.

        Order is the archive's: pre-rolls (1-in-N specials) short-
        circuit the table; then uniform pick or the FORWARD-accumulate
        integer-weighted roll. Double loot doubles a non-pouch amount;
        a doubled pouch instead adds bonus coins equal to one pouch
        opening. DELIBERATE OMISSION: PocketData's x5 multiplier for
        raw-coin rows in weighted tables is dead code there (no
        weighted table contains obj 995) and is not ported."""
        for denom, obj_id, amount in rp.pre_rolls:
            if self.rng.randint(1, denom) == 1:
                return [(obj_id, amount * (2 if double else 1))]
        if not rp.loot:
            return []
        if rp.node.randomize:
            entry = self.rng.choice(rp.loot)
        else:
            roll = self.rng.randint(0, rp.total_weight)
            acc = 0
            entry = None
            for e in rp.loot:
                acc += int(e[3])
                if acc >= roll:
                    entry = e
                    break
            if entry is None:
                return []
        obj_id, lo, hi, _w = entry
        amount = self.rng.randint(lo, hi)
        is_pouch = obj_id in self._pouches
        out = [(obj_id, amount * (2 if double and not is_pouch
                                  else 1))]
        if is_pouch and double:
            plo, phi = self._pouches[obj_id]
            out.append((self._coins_id, self.rng.randint(plo, phi)))
        return out

    def _double_loot(self, session):
        """Rogue outfit: +20% double-loot chance per worn piece
        (random(0..99) <= pieces*20 — the archive's roll verbatim,
        including its 1% base at zero pieces and guarantee at five)."""
        worn = {e[0] for e in (getattr(session, "worn", None) or [])
                if e is not None}
        pieces = len(worn & self._rogue_worn)
        return self.rng.randint(0, 99) <= pieces * 20

    def _rogue_find(self, session, inv):
        """1-in-201 per success: the next outfit piece you don't own
        (inv+worn; the archive also checks the bank), in the archive's
        order boots -> gloves -> mask -> trousers -> top. FIXED here:
        the archive counts pieces BEFORE adding, so its first find
        says 0/5 — the message now shows the post-add count."""
        owned = {s[0] for s in inv if s is not None}
        owned |= {e[0] for e in (getattr(session, "worn", None) or [])
                  if e is not None}
        for obj_id, label in self._rogue_pieces:
            if obj_id in owned:
                continue
            if inv_add(inv, self.server, obj_id, 1) <= 0:
                return          # no room — the find is simply missed
            have = 1 + sum(
                1 for pid, _l in self._rogue_pieces if pid in owned)
            mes(session, f"You managed to find {label}. You have "
                         f"collected {have}/5 pieces of the outfit.")
            return

    def _stack_fits(self, inv, rp):
        """Full-inventory exemption: when the archetype's only loot is
        its coin pouch and a stack of that pouch is already held, the
        loot still fits (pouches are stackable)."""
        if rp.pouch_id is None or len(rp.loot) != 1:
            return False
        if rp.loot[0][0] != rp.pouch_id:
            return False
        return inv_count(inv, rp.pouch_id) > 0

    # ── coin pouches (held ops) ─────────────────────────────────

    def _held_open_all(self, session=None, obj_id=None, **_):
        return self._open_pouches(session, obj_id, open_all=True)

    def _held_open_one(self, session=None, obj_id=None, **_):
        return self._open_pouches(session, obj_id, open_all=False)

    def _open_pouches(self, session, obj_id, open_all):
        """CoinPouch.open: each pouch rolls its own coin amount.
        Opening the whole stack frees its slot for the coins; a
        partial open must fit the coins beforehand."""
        inv = _get_inv(session)
        have = inv_count(inv, obj_id)
        if have <= 0:
            return True
        n = have if open_all else 1
        lo, hi = self._pouches[obj_id]
        coins = sum(self.rng.randint(lo, hi) for _ in range(n))
        if n < have and not inv_has_space(inv, self.server,
                                          self._coins_id):
            mes(session, "You don't have enough inventory space to "
                         "do that.")
            return True
        inv_remove(inv, obj_id, n)
        if inv_add(inv, self.server, self._coins_id, coins) <= 0:
            inv_add(inv, self.server, obj_id, n)    # restore
            mes(session, "You don't have enough inventory space to "
                         "do that.")
        elif n > 1:
            mes(session, f"You open {n} coin pouches and take out "
                         f"{coins} coins.")
        else:
            mes(session, "You open the coin pouch and take out the "
                         "coins.")
        inv_send(session, inv)
        return True
