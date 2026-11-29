"""
interaction_dispatcher.py — decode + route OPNPC/OPLOC/OPOBJ packets.

Wire formats: every decoder below is transcribed field-by-field from the
rsprot osrs-239 desktop codecs (protocol/osrs-239/.../incoming/codec/
{npcs,locs,objs}/). Each op has its OWN field order and alt encodings —
they are not interchangeable. `subop` is the nested right-click
sub-operation (0 = plain click).

Opcode → decoder mapping uses ClientProt from protocol_defs_r239:
    OPNPC1_V2..OPNPC5_V2 (4 bytes)   npc world-slot INDEX + subop + ctrl
    OPNPC6 (2 bytes)                 npc TYPE id (examine)
    OPLOC1_V2..OPLOC5_V2 (8 bytes)   loc id + world x,z + subop + ctrl
    OPLOC6 (2 bytes)                 loc TYPE id (examine)
    OPOBJ1_V2..OPOBJ5_V2 (8 bytes)   ground item id + world x,z + subop + ctrl
    OPOBJ6 (6 bytes)                 item id + x,z (examine)

Dispatch behaviour:
  1. Named logging   — "OPNPC1 Hans (npc 3105) — Talk-to @ (3221,3218)"
  2. Walk-to         — sets the session's existing click-walk target to a
                       tile adjacent to the entity (players path with the
                       same movement.py pipeline as map clicks)
  3. Examine (op 6)  — replies MESSAGE_GAME with entity_defs examine text
  4. Event bus       — keyed dispatch: npc_op{N} by type_id, then
                       npc_op{N}_text by op-text hash; loc/obj same
                       pattern. Unhandled clicks log and walk-to only.

Handler kwargs: session=, npc=/info=/dispatcher= depending on event type.
Handlers absorb extras with **_ for forward compatibility.
"""

import logging

from net.protocol_defs_r239 import JagBuf, ClientProt
from net.protocol_defs_r243 import ClientProt as ClientProt243

logger = logging.getLogger("rsprox.interact")


# ---------------------------------------------------------------------------
# Packet decoders — field order per rsprot osrs-239, do not "simplify"
# ---------------------------------------------------------------------------

def decode_opnpc(op, payload):
    """OPNPC1_V2..OPNPC5_V2 → {index, subop, ctrl}."""
    b = JagBuf(data=payload)
    if op == 1:                                   # OpNpc1V2Decoder
        index = b.g2_alt1(); subop = b.g1_alt2(); ctrl = b.g1_alt3() == 1
    elif op == 2:                                 # OpNpc2V2Decoder
        index = b.g2_alt3(); subop = b.g1_alt2(); ctrl = b.g1_alt3() == 1
    elif op == 3:                                 # OpNpc3V2Decoder
        ctrl = b.g1_alt2() == 1; subop = b.g1_alt3(); index = b.g2_alt2()
    elif op == 4:                                 # OpNpc4V2Decoder
        subop = b.g1_alt1(); index = b.g2(); ctrl = b.g1_alt2() == 1
    elif op == 5:                                 # OpNpc5V2Decoder
        subop = b.g1_alt1(); ctrl = b.g1_alt2() == 1; index = b.g2_alt2()
    else:
        raise ValueError(f"OPNPC op {op}")
    return {"index": index, "subop": subop, "ctrl": ctrl, "op": op}


def decode_opnpc6(payload):
    """OPNPC6 (examine) → {type_id}. NOTE: type id, not world index."""
    b = JagBuf(data=payload)
    return {"type_id": b.g2()}


def decode_opnpct(payload):
    """OPNPCT (86, 11B) → {index, ctrl, component, sub, obj} — a
    targetable interface component (spell, use-item, ...) clicked onto
    an NPC. Field order transcribed from rsprot osrs-239
    OpNpcTDecoder.kt: g1Alt2(controlKey) + g2(selectedSub) +
    g2Alt2(index) + g2(selectedObj) + gCombinedId (4 bytes,
    (interface << 16) | component)."""
    b = JagBuf(data=payload)
    ctrl = b.g1_alt2() == 1
    sub = b.g2()
    index = b.g2_alt2()
    obj = b.g2()
    combined = b.g4()
    return {"index": index, "ctrl": ctrl, "component": combined,
            "sub": sub, "obj": obj}


def decode_oploc(op, payload):
    """OPLOC1_V2..OPLOC5_V2 → {id, x, z, subop, ctrl}."""
    b = JagBuf(data=payload)
    if op == 1:                                   # OpLoc1V2Decoder
        z = b.g2_alt2(); x = b.g2_alt1()
        ctrl = b.g1_alt1() == 1; subop = b.g1_alt1(); loc_id = b.g2()
    elif op == 2:                                 # OpLoc2V2Decoder
        z = b.g2_alt3(); loc_id = b.g2_alt3(); x = b.g2()
        subop = b.g1_alt2(); ctrl = b.g1() == 1
    elif op == 3:                                 # OpLoc3V2Decoder
        loc_id = b.g2_alt2(); subop = b.g1_alt3(); ctrl = b.g1() == 1
        z = b.g2_alt3(); x = b.g2_alt2()
    elif op == 4:                                 # OpLoc4V2Decoder
        ctrl = b.g1_alt1() == 1; x = b.g2_alt1(); loc_id = b.g2_alt3()
        subop = b.g1_alt2(); z = b.g2()
    elif op == 5:                                 # OpLoc5V2Decoder
        z = b.g2_alt3(); x = b.g2_alt1(); ctrl = b.g1_alt1() == 1
        subop = b.g1_alt2(); loc_id = b.g2()
    else:
        raise ValueError(f"OPLOC op {op}")
    return {"id": loc_id, "x": x, "z": z, "subop": subop, "ctrl": ctrl,
            "op": op}


def decode_oploc1_v3(payload):
    """Decode the revision 243 location option with a 24-bit type ID."""
    buf = JagBuf(data=payload)
    subop = buf.g1_alt3()
    x = buf.g2()
    loc_id = int.from_bytes(payload[buf.pos:buf.pos + 3], "big")
    buf.pos += 3
    ctrl = buf.g1() == 1
    z = buf.g2_alt3()
    return {"id": loc_id, "x": x, "z": z, "subop": subop, "ctrl": ctrl, "op": 1}


def decode_oploc6(payload):
    """OPLOC6 (examine) → {type_id}."""
    b = JagBuf(data=payload)
    return {"type_id": b.g2_alt1()}


def decode_oploct(payload):
    """OPLOCT (62, 15B) → {id, x, z, ctrl, component, sub, obj} — a
    targetable interface component (a "Use"-selected inventory item,
    or a spell) clicked onto a loc. Since rev 204 this is THE
    item-on-loc packet; OPLOCU (52) is deprecated and never sent.
    Field order transcribed from rsprot osrs-239 OpLocTDecoder.kt:
        g1Alt2(controlKey) + g2Alt2(selectedSub) + g2Alt1(id) +
        gCombinedIdAlt1 (g4Alt1 LE int: (interface << 16) | component)
        + g2Alt3(z) + g2Alt1(x) + g2Alt1(selectedObj).
    `subop` is included as 0 so the shared _handle_locobj log line
    that reads info["subop"] needs no change. For an inventory item
    the component is 149:0 and `sub` is the backpack slot; `obj` is
    CLIENT-SUPPLIED — handlers re-check the inventory before
    consuming."""
    b = JagBuf(data=payload)
    ctrl = b.g1_alt2() == 1
    sub = b.g2_alt2()
    loc_id = b.g2_alt1()
    combined = b.g4_alt1()
    z = b.g2_alt3()
    x = b.g2_alt1()
    obj = b.g2_alt1()
    return {"id": loc_id, "x": x, "z": z, "ctrl": ctrl,
            "component": combined, "sub": sub, "obj": obj,
            "subop": 0, "op": "t"}


def decode_opobjt(payload):
    """OPOBJT (76, 15B) → {id, x, z, ctrl, component, sub, obj} — a
    targetable interface component (a spell, or a "Use"-selected
    item) clicked onto a GROUND item. Field order transcribed from
    rsprot osrs-239 OpObjTDecoder.kt:
        g2Alt1(selectedObj) + g2Alt2(id) + g2(x) +
        gCombinedIdAlt2 (g4Alt2: (interface << 16) | component) +
        g1(controlKey) + g2Alt1(selectedSub) + g2(z).
    For a spell the component is the spellbook button and `obj`/`sub`
    are -1/65535 markers; `id` is the ground item's obj type at
    (x, z) — the handler re-resolves it against the ground registry
    (visibility + race) before acting."""
    b = JagBuf(data=payload)
    sel_obj = b.g2_alt1()
    obj_id = b.g2_alt2()
    x = b.g2()
    combined = b.g4_alt2()
    ctrl = b.g1() == 1
    sub = b.g2_alt1()
    z = b.g2()
    return {"id": obj_id, "x": x, "z": z, "ctrl": ctrl,
            "component": combined, "sub": sub, "obj": sel_obj}


def decode_opplayert(payload):
    """OPPLAYERT (79, 11B) → {index, ctrl, component, sub, obj} — a
    targetable interface component clicked onto another PLAYER.
    Field order transcribed from rsprot osrs-239 OpPlayerTDecoder.kt:
        g2Alt2(selectedSub) + g1Alt1(controlKey) +
        g2Alt3(selectedObj) + gCombinedIdAlt2 (g4Alt2) + g2(index).
    `index` is the target's GPI slot — the same value the server
    assigned as session.player_index."""
    b = JagBuf(data=payload)
    sub = b.g2_alt2()
    ctrl = b.g1_alt1() == 1
    sel_obj = b.g2_alt3()
    combined = b.g4_alt2()
    index = b.g2()
    return {"index": index, "ctrl": ctrl, "component": combined,
            "sub": sub, "obj": sel_obj}


def decode_opobj(op, payload):
    """OPOBJ1_V2..OPOBJ5_V2 (ground items) → {id, x, z, subop, ctrl}."""
    b = JagBuf(data=payload)
    if op == 1:                                   # OpObj1V2Decoder
        obj_id = b.g2_alt2(); subop = b.g1_alt3(); z = b.g2_alt2()
        ctrl = b.g1_alt3() == 1; x = b.g2()
    elif op == 2:                                 # OpObj2V2Decoder
        ctrl = b.g1_alt1() == 1; subop = b.g1_alt3(); z = b.g2()
        obj_id = b.g2_alt1(); x = b.g2_alt3()
    elif op == 3:                                 # OpObj3V2Decoder
        ctrl = b.g1_alt1() == 1; x = b.g2_alt1(); obj_id = b.g2_alt3()
        subop = b.g1_alt1(); z = b.g2_alt2()
    elif op == 4:                                 # OpObj4V2Decoder
        subop = b.g1_alt3(); obj_id = b.g2(); x = b.g2()
        z = b.g2_alt1(); ctrl = b.g1_alt2() == 1
    elif op == 5:                                 # OpObj5V2Decoder
        subop = b.g1_alt2(); x = b.g2_alt2(); obj_id = b.g2()
        z = b.g2_alt3(); ctrl = b.g1_alt1() == 1
    else:
        raise ValueError(f"OPOBJ op {op}")
    return {"id": obj_id, "x": x, "z": z, "subop": subop, "ctrl": ctrl,
            "op": op}


def decode_opobj6(payload):
    """OPOBJ6 (examine ground item) → {type_id, x, z}."""
    b = JagBuf(data=payload)
    z = b.g2_alt2(); obj_id = b.g2_alt1(); x = b.g2_alt1()
    return {"type_id": obj_id, "x": x, "z": z}


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------


class InteractionDispatcher:
    def __init__(self, entity_defs, npc_world, send_message=None,
                 players=None):
        """
        entity_defs  — EntityDefs (names, ops, examine text)
        npc_world    — NpcWorld (index → live NPC)
        send_message — fn(session, text) that sends MESSAGE_GAME
        """
        self.defs = entity_defs
        self.npc_world = npc_world
        self.send_message = send_message or (lambda s, t: None)
        self.players = players   # {player_index: session} — OPPLAYERT
        self.bus = None  # set by GameServer after construction
        # opcode → (kind, op) routing table built from ClientProt
        self._routes = {}
        for op in range(1, 6):
            self._routes[getattr(ClientProt, f"OPNPC{op}_V2")[0]] = ("npc", op)
            self._routes[getattr(ClientProt, f"OPLOC{op}_V2")[0]] = ("loc", op)
            self._routes[getattr(ClientProt, f"OPOBJ{op}_V2")[0]] = ("obj", op)
        self._examine_routes = {
            ClientProt.OPNPC6[0]: "npc",
            ClientProt.OPLOC6[0]: "loc",
            ClientProt.OPOBJ6[0]: "obj",
        }
        # Multiloc resolution table — built at startup by
        # build_multiloc_table(). Maps base loc_id → resolution info.
        # {base_loc_id: ("varbit"|"varp", var_id, {value: resolved_loc_id}, default_loc|None)}
        self._multiloc_table = {}

    def _resolve_multiloc(self, session, loc_id):
        """Resolve a multiloc base to its current variant for this player.

        Returns the resolved loc_id, or None if the var value has no
        mapping (loc is invisible / not interactable at this state).
        """
        entry = self._multiloc_table.get(loc_id)
        if entry is None:
            return None
        var_kind, var_id, locs, default_loc = entry
        if var_kind == "varbit":
            value = session.varps.get_varbit(var_id)
        else:
            value = session.varps.get_varp(var_id)
        resolved = locs.get(value, default_loc)
        if resolved is not None:
            logger.debug(
                f"multiloc {loc_id} → {resolved} "
                f"({var_kind} {var_id} = {value})")
        return resolved

    def handles(self, opcode):
        return (opcode in self._routes or opcode in self._examine_routes
                or opcode == ClientProt.OPNPCT[0]
                or opcode == ClientProt.OPLOCT[0]
                or opcode == ClientProt.OPOBJT[0]
                or opcode == ClientProt.OPPLAYERT[0])

    # ------------------------------------------------------------------
    def handle(self, session, opcode, payload, *, revision=239):
        """Route one client packet. Returns True if it was ours."""
        from engine.game.player_queue import is_delayed
        if is_delayed(session):
            # rsmod: Op* clicks are not launched while the player is
            # delayed (agility obstacles etc.).  Consume the packet so
            # it doesn't fall through as unhandled.
            return True
        if revision == 243 and opcode == ClientProt243.OPLOC1_V3[0]:
            self._handle_locobj(session, "loc", 1, decode_oploc1_v3(payload))
            return True
        if opcode == ClientProt.OPNPCT[0]:
            info = decode_opnpct(payload)
            npc = self.npc_world.get(info["index"])
            if npc is None:
                logger.info(f"[{session.username}] OPNPCT index="
                            f"{info['index']} — no such NPC")
                return True
            info["npc"] = npc
            logger.info(
                f"[{session.username}] OPNPCT {npc.name} "
                f"(npc {npc.type_id}, slot {npc.index}) — component "
                f"{info['component'] >> 16}:{info['component'] & 0xFFFF}")
            handled = False
            if self.bus is not None:
                comp_packed = info["component"]
                # 1. NPC-specific handler: (npc_type, component)
                from engine.events.event_bus import EventBus
                handled = self.bus.publish(
                    "npc_t_specific",
                    EventBus.compose_key(npc.type_id, comp_packed),
                    session=session, npc=npc, info=info)
                # 2. Default handler for this component (any NPC)
                if not handled:
                    handled = self.bus.publish(
                        "npc_t", comp_packed,
                        session=session, npc=npc, info=info)
            if not handled:
                logger.info(
                    f"[{session.username}]   ↳ unhandled OPNPCT: "
                    f"component {info['component'] >> 16}:"
                    f"{info['component'] & 0xFFFF} on npc "
                    f"{npc.type_id}")
            return True
        if opcode == ClientProt.OPLOCT[0]:
            # Item-on-loc rides the full loc-click body: multiloc
            # resolution, walk-to, face, InteractionState — the
            # handler fires on arrival like any op click. op="t" is
            # deliberate: nothing consumes InteractionState.op as an
            # int, and the string keeps OPLOCT out of the 1-5 spaces.
            self._handle_locobj(session, "loc", "t", decode_oploct(payload))
            return True
        if opcode == ClientProt.OPOBJT[0]:
            # Spell / use-item on a GROUND item. OPNPCT shape:
            # immediate publish keyed by the packed component — range,
            # pursuit, and ground-registry resolution (visibility +
            # click race) are the handler's job. The classic consumer
            # is Telekinetic Grab, which casts from up to 10 tiles.
            info = decode_opobjt(payload)
            logger.info(
                f"[{session.username}] OPOBJT obj {info['id']} @ "
                f"({info['x']},{info['z']}) — component "
                f"{info['component'] >> 16}:{info['component'] & 0xFFFF}")
            handled = False
            if self.bus is not None:
                handled = self.bus.publish(
                    "obj_t", info["component"],
                    session=session, info=info)
            if not handled:
                logger.info(
                    f"[{session.username}]   ↳ unhandled OPOBJT: "
                    f"component {info['component'] >> 16}:"
                    f"{info['component'] & 0xFFFF}")
            return True
        if opcode == ClientProt.OPPLAYERT[0]:
            # Spell / use-item on another PLAYER (rsmod
            # OpPlayerTHandler: resolve target by GPI index, hand the
            # interaction to content). Target session resolved here so
            # every handler shares one stale-index guard.
            info = decode_opplayert(payload)
            target = (self.players or {}).get(info["index"])
            if target is None or target is session:
                logger.info(f"[{session.username}] OPPLAYERT index="
                            f"{info['index']} — no such player")
                return True
            logger.info(
                f"[{session.username}] OPPLAYERT {target.username} "
                f"(index {info['index']}) — component "
                f"{info['component'] >> 16}:{info['component'] & 0xFFFF}")
            handled = False
            if self.bus is not None:
                handled = self.bus.publish(
                    "player_t", info["component"],
                    session=session, target=target, info=info)
            if not handled:
                logger.info(
                    f"[{session.username}]   ↳ unhandled OPPLAYERT: "
                    f"component {info['component'] >> 16}:"
                    f"{info['component'] & 0xFFFF}")
            return True
        if opcode in self._examine_routes:
            kind = self._examine_routes[opcode]
            info = {"npc": decode_opnpc6, "loc": decode_oploc6,
                    "obj": decode_opobj6}[kind](payload)
            text = self.defs.get_examine(kind, info["type_id"])
            logger.info(f"[{session.username}] OP{kind.upper()}6 "
                        f"{self.defs.fmt(kind, info['type_id'])} → \"{text}\"")
            self.send_message(session, text)
            return True

        route = self._routes.get(opcode)
        if route is None:
            return False
        kind, op = route
        if kind == "npc":
            self._handle_npc(session, op, decode_opnpc(op, payload))
        elif kind == "loc":
            self._handle_locobj(session, "loc", op, decode_oploc(op, payload))
        else:
            self._handle_locobj(session, "obj", op, decode_opobj(op, payload))
        return True

    # ------------------------------------------------------------------

    def _handle_npc(self, session, op, info):
        """Store interaction intent — OpenRune OpNpcHandler.

        Does NOT fire the handler.  The interaction processor
        (process_interaction, called from PlayerMainProcess) checks
        range, moves, and fires the handler when in range."""
        from engine.interact.interaction_state import InteractionState

        npc = self.npc_world.get(info["index"])
        if npc is None:
            logger.info(f"[{session.username}] OPNPC{op} index={info['index']}"
                        f" — no such NPC (stale click?)")
            return
        op_text = (npc.defn.ops.get(op) if npc.defn else None) or f"op{op}"
        logger.info(
            f"[{session.username}] OPNPC{op} {npc.name} "
            f"(npc {npc.type_id}, slot {npc.index}) — {op_text} "
            f"@ ({npc.cur_x},{npc.cur_z})"
            + (f" subop={info['subop']}" if info["subop"] else "")
        )

        # ── Clear previous interaction (OpenRune clearPendingAction) ──
        from api.player_output.ui_api import clear_pending_action
        clear_pending_action(session, self.bus)
        from api.combat.combat_commons import cancel
        cancel(session)

        info["npc"] = npc

        # ── Resolve bus event — shared with programmatic attacks
        #    (engine/interact/interaction_ops.py), so the packet path
        #    and script path (retaliate/aggro/bosses) cannot drift. ──
        from engine.interact.interaction_ops import resolve_npc_op_event
        bus_event, bus_key = resolve_npc_op_event(
            self.bus, npc.type_id, op, op_text)

        if bus_event is None:
            # No handler — walk-to only (unchanged behavior)
            self._walk_adjacent(session, npc.cur_x, npc.cur_z)
            logger.info(f"[{session.username}]   ↳ unhandled "
                        f"(walk-to only): npc {npc.type_id} '{op_text}'")
            return

        # Attack ops have both op (melee/adjacent) and ap (ranged/magic)
        # triggers; everything else (Talk-to, Pickpocket, ...) is op-only.
        is_attack = op_text.lower() == "attack"

        # ── Store interaction (OpenRune: player.interaction = ...) ──
        interaction = InteractionState(
            kind="npc",
            op=op,
            bus_event=bus_event,
            bus_key=bus_key,
            bus_kwargs={"npc": npc, "info": info},
            is_pathing=True,
            target_npc=npc,
            target_x=npc.cur_x,
            target_z=npc.cur_z,
            target_w=npc.size,
            target_l=npc.size,
            has_op_trigger=True,
            has_ap_trigger=is_attack,
        )
        session.interaction = interaction

        # ── Route request: walk toward the NPC immediately ──
        # Use the NPC's SW corner as destination; the BFS terminates
        # via ReachStrategy exclusive-rectangle (loc_shape=-2).
        from engine.game.movement import set_route
        set_route(session, npc.cur_x, npc.cur_z, npc.size, npc.size,
                  shape=-2)

        # ── Face lock (OpenRune: player.faceNpc) ──
        session.player_info_state.set_face_entity(npc.index)
        logger.info(f"[{session.username}]   ↳ interaction stored "
                    f"(pathing, {bus_event}, ap={is_attack})")

    def _handle_locobj(self, session, kind, op, info):
        # ── Multiloc resolution ───────────────────────────────
        # Client sends the base loc id (e.g. 5492 ham_multi_trapdoor).
        # Resolve to the variant the player currently sees (e.g. 5490
        # osf_trapdoor_closed) so ops, name, and handler lookup all
        # use the correct definition.  base_id preserves the physical
        # loc for shape lookup and loc_del in the door system.
        if kind == "loc" and info["id"] in self._multiloc_table:
            resolved = self._resolve_multiloc(session, info["id"])
            if resolved is not None:
                info["base_id"] = info["id"]
                info["id"] = resolved
            else:
                logger.info(
                    f"[{session.username}] OPLOC{op} multiloc "
                    f"{info['id']} — no variant for current var value")
                return
        elif kind == "loc":
            # The door system opens multiloc trapdoors by loc_add-ing
            # the RESOLVED variant (e.g. 5491) into the scene, so the
            # client sends the variant id directly on later clicks.
            # Restore the physical base id (e.g. 5492) — transport
            # data, shape lookup, and anything else identity-based
            # keys on the base the way a varbit-driven client would.
            rb = getattr(self, "_resolved_to_base", None)
            if rb is None:
                rb = {}
                for _bid, (_vk, _vi, _locs, _def) in self._multiloc_table.items():
                    for _idx, _rid in _locs.items():
                        rb[_rid] = _bid
                    if _def is not None:
                        rb[_def] = _bid
                self._resolved_to_base = rb
            base = rb.get(info["id"])
            if base is not None:
                info["base_id"] = base
        defn = getattr(self.defs, kind + "s").get(info["id"])
        name = defn.name if defn else f"{kind}_{info['id']}"
        op_text = (defn.ops.get(op) if defn else None) \
            or ("Take" if kind == "obj" and op == 3 else None) \
            or f"op{op}"
        if op == "t":
            # Cosmetic: the log reads "Use Raw shrimps ->" instead of
            # "opt". Never used for routing (the use path below keys
            # on ids, not op text).
            _udefn = self.defs.objs.get(info.get("obj"))
            op_text = (f"Use {_udefn.name if _udefn else 'obj_' + str(info.get('obj'))}"
                       f" ->")
        # obj op3 default: the client ObjType initializes ground ops
        # to {null, null, "Take", null, null} before decode; the dump
        # omits non-decoded fields, so default-Take items carry no
        # op3= line. NPC/loc ops have no client defaults — unchanged.
        logger.info(
            f"[{session.username}] OP{kind.upper()}{op} {name} "
            f"({kind} {info['id']}) — {op_text} @ ({info['x']},{info['z']})"
            + (f" subop={info['subop']}" if info["subop"] else "")
        )
        # Dimensions + access flags come from the PLACED BASE loc, not
        # the multiloc-resolved variant (rsmod OpLocHandler:
        # BoundLocInfo/RouteRequestLoc use locTypes[message.id] — the
        # client-sent base; only op dispatch uses the resolved type).
        # The ToA Bank Camel is the proving case: base 46223 is a
        # blocking 2x2, variant 46075 is 1x1 — variant dims made reach
        # test a 1x1 whose cardinal tiles sit INSIDE the base's own
        # blocked footprint, so an in-range player was "I can't reach
        # that!". For non-multiloc locs (and objs, which never carry
        # base_id) base_id == id and nothing changes.
        _bid = info.get("base_id", info["id"])
        _bdefn = (getattr(self.defs, kind + "s").get(_bid)
                  if _bid != info["id"] else defn)
        _tw = _bdefn.get_int("width", 1) if _bdefn else 1
        _tl = _bdefn.get_int("length", 1) if _bdefn else 1
        # Look up placed shape/angle and type's forceApproachFlags.
        # _lookup_loc, not loc_angles.get: the dynamic layer answers
        # first, so locs the door system loc_add-ed into the scene
        # (opened doors/gates — present in _changes, absent from the
        # static loc_angles index) resolve their REAL shape/angle.
        # This matters post-#17: _in_op_range trusts these values for
        # ReachStrategy, and a defaulted shape 10 on what is actually
        # a shape-0 wall makes the loc unreachable from the tile its
        # own wall flag blocks (the legacy DETECT clamp masked this).
        # Lookup keys on base_id — the physical loc placed in the
        # world (multiloc base), same rule as handle_door_open.
        # kind=="obj" keeps the defaults: ground items are 1x1
        # rectangle targets and obj ids must not key loc tables.
        _loc_shape = 10  # default: centrepiece rectangle strategy
        _loc_angle = 0
        _block_access = 0
        if (kind == "loc" and hasattr(self, 'loc_world')
                and self.loc_world is not None):
            from engine.game.loc_world import _lookup_loc
            _s, _a = _lookup_loc(
                self.loc_world, info["x"], info["z"],
                session.cur_level, info.get("base_id", info["id"]))
            if _s is not None:
                _loc_shape, _loc_angle = _s, _a
            _lt = self.loc_world.loc_types.get(_bid)
            if _lt is not None:
                _tw = _lt.get("width", _tw)
                _tl = _lt.get("length", _tl)
                _block_access = _lt.get("force_approach_flags", 0)
        # ── Custom approach goal (Zenyte RouteEvent) ──
        # Content-registered locs (agility stepping stones etc.) that
        # the ReachStrategy cannot approach route to an exact tile
        # chosen by the owning plugin instead of the loc footprint.
        _goal = None
        if kind == "loc":
            from engine.interact.loc_route_goals import route_goal_for
            _goal = route_goal_for(session, info["id"],
                                   info["x"], info["z"])
        if _goal is not None:
            from engine.game.movement import set_route
            set_route(session, _goal[0], _goal[1])
        else:
            self._walk_to_loc(
                session, info["x"], info["z"], _tw, _tl,
                _loc_shape, _loc_angle, _block_access)
        # ── clearPendingAction (OpenRune OpLocHandler) ──────────
        # Close modals, cancel dialogs, clear interaction. If a handler
        # is bound below, the fresh InteractionState replaces this;
        # unhandled clicks stay walk-to only.
        from api.player_output.ui_api import clear_pending_action
        clear_pending_action(session, self.bus)
        st = getattr(session, "combat", None)
        if st is not None:
            st.target_index = None
            st.player_retaliate_queue = []
        # Reset face-lock ONLY when an entity face is actually held
        # (the gap this guards: start_npc_attack sets face_entity
        # without target_index). The old unconditional -1 was a
        # regression — it occupied the single FACE ext-info slot
        # every click and evicted the faceLoc angle set just below,
        # silently breaking loc facing.
        _pis = session.player_info_state
        if _pis._known_face_entity not in (None, -1):
            _pis.pending_face_entity = -1
        info["defn"] = defn
        info["loc_shape"] = _loc_shape
        info["loc_angle"] = _loc_angle
        # ── Face the loc (OpenRune OpLocHandler: player.faceLoc) ──
        # Skip only when the player is actually IN instance space —
        # root-world coords produce garbage facing there. Aboard
        # handlers (sail set/unset, charting, trim) manage their own
        # face direction. worldentity_ride alone is not "aboard":
        # shipyard preview borrows it while standing at root coords.
        from api.instances.instance_region import in_instance_area
        if getattr(session, "worldentity_ride", None) is None \
                or not in_instance_area(session.cur_x):
            session.player_info_state.set_face_square(
                info["x"], info["z"], _tw, _tl)
        # Event bus dispatch — check for a handler (specific by id,
        # then generic by op_text hash).
        bus_event = None
        bus_key = None
        if self.bus is not None and op == "t":
            # Item-on-loc routing. Specific first: a handler keyed on
            # the USED obj id ("use raw shark on ..." — the cooking
            # shape, where the plugin owns the item and checks the loc
            # itself). Then by target loc id ("use anything on this
            # altar"). Unhandled falls to the engine default so the
            # player still walks over and gets the classic line —
            # subscribed lazily because self.bus lands after
            # construction; subscribe_if_absent keeps it idempotent.
            if self.bus.contains("loc_u", info["id"]):
                bus_event, bus_key = "loc_u", info["id"]
            elif self.bus.contains("loc_u_obj", info["obj"]):
                bus_event, bus_key = "loc_u_obj", info["obj"]
            else:
                self.bus.subscribe_if_absent(
                    "loc_u_default", 0,
                    lambda session=None, dispatcher=None, **_:
                        dispatcher.send_message(
                            session, "Nothing interesting happens."))
                bus_event, bus_key = "loc_u_default", 0
        elif self.bus is not None:
            ev = f"{kind}_op{op}"
            if self.bus.contains(ev, info["id"]):
                bus_event, bus_key = ev, info["id"]
            else:
                ev_text = f"{kind}_op{op}_text"
                text_key = hash(op_text.lower())
                if self.bus.contains(ev_text, text_key):
                    bus_event, bus_key = ev_text, text_key
        if bus_event is not None:
            # ── Store interaction (OpenRune: player.interaction) ──
            # Static target: the interaction processor fires the op
            # trigger on the first non-moving tick within ReachStrategy
            # range (rsmod lateStep !hasMoved gate). bus_kwargs carries
            # dispatcher+info so existing handler signatures survive
            # unchanged; _publish adds session/tick/interaction on top
            # and every loc/obj handler absorbs extras via **_.
            from engine.interact.interaction_state import InteractionState
            session.interaction = InteractionState(
                kind=kind,
                op=op,
                bus_event=bus_event,
                bus_key=bus_key,
                bus_kwargs={"dispatcher": self, "info": info},
                is_pathing=False,
                target_x=info["x"],
                target_z=info["z"],
                target_w=_tw,
                target_l=_tl,
                loc_shape=_loc_shape,
                loc_angle=_loc_angle,
                block_access_flags=_block_access,
                exact_goal=_goal,
                has_op_trigger=True,
                has_ap_trigger=False,
            )
            logger.info(f"[{session.username}]   ↳ interaction stored "
                        f"(static, {bus_event}) @ ({info['x']},{info['z']}) "
                        f"size={_tw}x{_tl}")
        else:
            logger.info(f"[{session.username}]   ↳ unhandled "
                        f"(walk-to only): {kind} {info['id']} '{op_text}'")

    # ------------------------------------------------------------------
    @staticmethod
    def _walk_to_loc(session, tx, tz, tw=1, tl=1,
                     loc_shape=10, loc_angle=0, block_access=0):
        """Set a route to a loc, using ReachStrategy for BFS termination.

        Instead of pre-computing one adjacent tile, sets the loc's SW
        corner as the pathfinding destination and stores its shape/angle/
        access flags so find_route() can use ReachStrategy.reached() to
        find ANY valid approach tile.

        Returns True if the player is already within reach (no walk needed).
        """
        from engine.routefinder.reach_strategy import reached as _reached
        from engine.game.movement import clear_route, set_route
        # Check if already in reach (uses the same strategy as the BFS)
        collision = getattr(session, '_collision_ref', None)
        if collision is not None:
            if _reached(collision, session.cur_level,
                        session.cur_x, session.cur_z, tx, tz,
                        tw, tl, src_size=1,
                        loc_angle=loc_angle, loc_shape=loc_shape,
                        block_access_flags=block_access):
                clear_route(session)
                return True
            # NO adjacency fallback here (rsmod parity: RouteFactory
            # goes straight to BFS). The old Chebyshev shortcut cited
            # the legacy DETECT phase, deleted in the pipeline
            # unification; post-unification it cleared the route
            # while the strict processor check still failed, turning
            # every adjacent-but-blocked click (wall between, wrong
            # approach side) into an instant "I can't reach that!"
            # with zero routing. Not reached -> set the route and let
            # ReachStrategy-terminated BFS find the valid approach
            # tile.
        else:
            # Boot-edge only (§60): no collision ref yet, so
            # ReachStrategy can't speak. Chebyshev stand-in; never
            # runs once the region's collision map is attached.
            nx = max(tx, min(session.cur_x, tx + tw - 1))
            nz = max(tz, min(session.cur_z, tz + tl - 1))
            if max(abs(session.cur_x - nx), abs(session.cur_z - nz)) <= 1:
                clear_route(session)
                return True

        # Set the loc's SW corner as destination — the pathfinder
        # uses ReachStrategy to terminate at the right tile.
        set_route(session, tx, tz, tw, tl, shape=loc_shape,
                  angle=loc_angle, access=block_access)
        return False

    @staticmethod
    def _walk_adjacent(session, tx, tz, tw=1, tl=1):
        """Legacy walk-adjacent for NPC routing — delegates to _walk_to_loc
        with NPC exclusive rectangle strategy (loc_shape=-2)."""
        return InteractionDispatcher._walk_to_loc(
            session, tx, tz, tw, tl,
            loc_shape=-2, loc_angle=0, block_access=0)
