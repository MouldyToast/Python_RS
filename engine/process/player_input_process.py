"""Client input — OpenRune PlayerInputProcess.kt.

Phase 4 of the game_server.py decomposition (decomposition_plan_v3.md).
Owns the client->server side: the per-session async read loop, packet
dispatch, and the packet handlers (if_button/if_buttont/held_u/
resume_countdialog/public_chat/client_cheat), all moved verbatim from
GameServer. Disconnects route through PlayerLogoutProcess (Phase 3).

``process(session)`` is the per-tick preTick step: the previousCoords
snapshot (position BEFORE game logic moves the player), moved here
from GameCycle — its OpenRune home.

``send_message_game`` is module-level: it has no state, GameServer's
__init__ hands it to InteractionDispatcher before this process is
constructed, and the held_u handler calls it directly.

IF_SUBOP is decoded, logged, and consumed by _handle_if_subop as a
deliberate no-op — rsmod registers no IfSubOp listener
(MessageConsumerProvider.kt), and routing submenu clicks into the
if_button event would mis-fire base-op handlers. See micro-patch 3.
"""
import asyncio
import logging

from net.protocol_defs_r239 import ServerProt, ClientProt
from net.protocol_defs_r243 import ClientProt as ClientProt243, normalize_client_packet
from api.player_output.output import _build_message_game, _flush_varps
from api.player_output.interfaces import (
    pack_combined, unpack_combined,
    decode_if_button, decode_if_buttonx, decode_if_subop,
    decode_if_buttond, decode_if_buttont,
)
logger = logging.getLogger("rsprox.input")


def send_message_game(session, text):
    """Send a MESSAGE_GAME chatbox line (used by examine responses)."""
    payload = _build_message_game(text)
    pkt = session.packet_writer.send_raw(
        ServerProt.MESSAGE_GAME, payload, context="MESSAGE_GAME")
    session.writer.write(pkt)


class PlayerInputProcess:
    """Constructed with the collaborators the handlers touch.
    Collaborator names match the GameServer attribute names so the
    moved bodies stay byte-identical."""

    def __init__(self, comp_names, interactions, bus, dumps_loader,
                 logout_process, players_dict=None, packet_registry=None,
                 game=None):
        # `game` — the owning GameServer, handed to command dispatch so
        # ::commands see the real server (npc_world, entity_defs, ...).
        # The input process only carries dumps_loader/interactions/bus,
        # which made ::npc ("NPC world not loaded") and ::npcattrs fail
        # while sym-based commands worked by coincidence. None keeps
        # offline harnesses working (dispatch falls back to self).
        self.game = game
        self.comp_names = comp_names
        self._players_dict = players_dict if players_dict is not None else {}
        self.interactions = interactions
        self.bus = bus
        self.dumps_loader = dumps_loader
        self.logout_process = logout_process
        self.packet_registry = packet_registry  # PacketHandlerRegistry | None

    # ------------------------------------------------------------------
    # Per-tick preTick step (called by GameCycle before player logic)
    # ------------------------------------------------------------------

    def process(self, session):
        """previousCoords (OpenRune PlayerInputProcess): snapshot
        position BEFORE game logic moves the player, so any system can
        compute this tick's movement delta."""
        session.prev_x = session.cur_x
        session.prev_z = session.cur_z

    # ------------------------------------------------------------------
    # Async read loop + packet handlers (moved verbatim)
    # ------------------------------------------------------------------

    async def _read_client_packets(self, session):  # session: game_server.PlayerSession
        """Read and decode client→server packets using ClientProt table."""
        disconnect_reason = "clean_close"
        logger.info(f"[{session.username}] Read loop started, waiting for client data...")
        try:
            while session.logged_in:
                data = await session.reader.read(4096)
                if not data:
                    disconnect_reason = "empty_read (client closed connection)"
                    break
                logger.debug(
                    f"[{session.username}] Received {len(data)}B: {data[:32].hex()}"
                    + ("..." if len(data) > 32 else "")
                )
                packets = session.packet_reader.decode_all(data)
                if not packets:
                    logger.debug(
                        f"[{session.username}] No valid packets decoded "
                        f"(ISAAC desync or unknown opcode?)"
                    )
                for opcode, payload in packets:
                    self._handle_client_packet(session, opcode, payload)
        except (ConnectionResetError, BrokenPipeError) as e:
            disconnect_reason = f"connection_reset ({type(e).__name__})"
        except asyncio.IncompleteReadError as e:
            disconnect_reason = f"incomplete_read (partial={len(e.partial)}B)"
        except Exception as e:
            disconnect_reason = f"exception: {e}"
            import traceback
            traceback.print_exc()
        finally:
            logger.info(
                f"Player '{session.username}' disconnected: {disconnect_reason} "
                f"(ticks_sent={session.ticks_sent})"
            )
            # Removal + registry unregister + writer close happen at
            # the top of the next preTick (PlayerLogoutProcess).
            self.logout_process.queue_logout(session, reason=disconnect_reason)

    def _handle_client_packet(self, session, opcode, payload):
        """Handle a single decoded client packet."""
        if getattr(self.game, "revision", 239) == 243:
            if opcode == ClientProt243.OPLOC1_V3[0]:
                self.interactions.handle(session, opcode, payload, revision=243)
                return
            packet = normalize_client_packet(opcode, payload)
            if packet is None:
                logger.debug("Unported revision 243 client packet %s", opcode)
                return
            opcode, payload = packet
        if self.interactions.handles(opcode):
            self.interactions.handle(session, opcode, payload)
            return
        if opcode == ClientProt.MAP_BUILD_COMPLETE[0]:
            logger.debug(f"[{session.username}] Map build complete")
            # Map-load handshake for content that gates on the client
            # finishing a rebuild (POH loading screen).  Fires for
            # every rebuild; subscribers filter on their own state.
            self.bus.publish_unbound("map_build_complete",
                                     session=session)
        elif opcode in (ClientProt.EVENT_MOUSE_CLICK_V2[0], ClientProt.EVENT_MOUSE_MOVE[0]):
            pass  # Mouse telemetry has no gameplay consumer.
        elif opcode == ClientProt.IDLE[0]:
            pass  # silent keepalive
        elif opcode == ClientProt.NO_TIMEOUT[0]:
            pass  # silent keepalive
        elif opcode == ClientProt.WINDOW_STATUS[0]:
            logger.debug(f"[{session.username}] Window status")
        elif opcode == ClientProt.CLOSE_MODAL[0]:
            # Sent by the client's `if_close` op — the standard steelborder
            # X button (equipment stats, deathkeep, price checker, XP
            # setup, ...) and the Esc key. rsmod CloseModalHandler calls
            # ifClose — cancel dialogs, clear weak queues, close modals.
            from api.player_output.ui_api import if_close
            logger.info(f"[{session.username}] CLOSE_MODAL")
            if_close(session, self.bus)
            _flush_varps(session)
        elif opcode in (ClientProt.MOVE_GAMECLICK[0], ClientProt.MOVE_MINIMAPCLICK[0]):
            from engine.game.player_queue import is_delayed
            _boat = getattr(session, "sailing_boat", None)
            if is_delayed(session) or (_boat is not None and _boat.at_helm):
                # rsmod MoveGameClickHandler: walk clicks are dropped
                # while the player is delayed (agility obstacles etc.)
                # and the minimap flag is cleared. SL3 deck-walk gate:
                # the same drop while at the helm — the rider stays
                # planted (matches live); world clicks arrive as
                # SET_HEADING instead (heading tile mode), and any
                # minimap click that slips through must not move the
                # player or leave a stuck flag.
                from api.player_output.output import clear_map_flag
                clear_map_flag(session)
            elif len(payload) >= 5:
                # g2Alt1 = little-endian u16, g1Alt3 = (128 - byte) & 0xFF
                dest_x = payload[0] | (payload[1] << 8)
                dest_z = payload[2] | (payload[3] << 8)
                key_combo = (128 - payload[4]) & 0xFF
                # ── clearPendingAction (OpenRune MoveGameClickHandler) ──
                # Close modals, cancel dialogs, clear interaction.
                from api.player_output.ui_api import clear_pending_action
                clear_pending_action(session, self.bus)
                # Combat-specific cleanup (queued hits still land).
                from api.combat.combat_commons import cancel
                cancel(session)
                # Clear retaliate queue + face-lock. cancel() only
                # resets face_entity when target_index is set, but
                # start_npc_attack (auto-retaliate) sets face_entity
                # before the interaction processor assigns target_index.
                st = getattr(session, "combat", None)
                if st is not None:
                    st.player_retaliate_queue = []
                session.player_info_state.pending_face_entity = -1
                # set_route with plain-walk defaults — folds the
                # walk_click_stale_route_patch_v1 inline resets into
                # the route-write API (audit v4 move #24): the walk
                # click was the one producer that leaked stale
                # strategy fields; the API sets all fields atomically
                # and nulls _path/_route for the recompute.
                from engine.game.movement import set_route
                set_route(session, dest_x, dest_z)
                # ctrl-click (key_combo=1) temporarily inverts run mode
                # for this movement only. session.running is the
                # persistent orb toggle — don't overwrite it. Must come
                # AFTER set_route, which consumes ctrl_run to None (the
                # no-ctrl case needs no else branch for that reason).
                if key_combo == 1:
                    session.ctrl_run = not session.running
                logger.debug(
                    f"[{session.username}] Move click → ({dest_x},{dest_z}) "
                    f"key={key_combo} run_mode={'RUN' if session.running else 'WALK'}"
                    f"{' (ctrl→' + ('RUN' if session.ctrl_run else 'WALK') + ')' if session.ctrl_run is not None else ''}"
                    f" cur=({session.cur_x},{session.cur_z})"
                )
        elif opcode == ClientProt.IF_BUTTON[0]:
            info = decode_if_button(payload)
            name = self.comp_names.fmt(info['interface_id'], info['component_id'])
            logger.debug(f"[{session.username}] IF_BUTTON: {name}")
            self._handle_if_button(session, info['interface_id'], info['component_id'], 1)
        elif opcode == ClientProt.IF_BUTTONX[0]:
            info = decode_if_buttonx(payload)
            name = self.comp_names.fmt(info['interface_id'], info['component_id'])
            logger.debug(
                f"[{session.username}] IF_BUTTONX: {name} "
                f"sub={info['sub']} obj={info['obj']} op={info['op']}"
            )
            self._handle_if_button(session, info['interface_id'], info['component_id'], info.get('op', 1), sub=info.get('sub', -1))
            # All button handling (including music, dropdowns, and
            # auto-generated toggles) routes through the event bus.
        elif opcode == ClientProt.MESSAGE_PUBLIC[0]:
            self._handle_public_chat(session, payload)
        elif opcode == ClientProt.CLIENT_CHEAT[0]:
            self._handle_client_cheat(session, payload)
        elif opcode == ClientProt.IF_SUBOP[0]:
            info = decode_if_subop(payload)
            logger.debug(
                f"[{session.username}] IF_SUBOP: {info['interface_id']}:{info['component_id']} "
                f"sub={info['sub']} obj={info['obj']} op={info['op']} subop={info['subop']}"
            )
            self._handle_if_subop(session, info)
        elif opcode == ClientProt.IF_BUTTOND[0]:
            info = decode_if_buttond(payload)
            logger.debug(
                f"[{session.username}] IF_BUTTOND: sel={info['sel_interface']}:{info['sel_component']} "
                f"-> tgt={info['tgt_interface']}:{info['tgt_component']}"
            )
            self._handle_if_buttond(session, info)
        elif opcode == ClientProt.IF_BUTTONT[0]:
            info = decode_if_buttont(payload)
            logger.debug(
                f"[{session.username}] IF_BUTTONT: sel={info['sel_interface']}:{info['sel_component']} "
                f"-> tgt={info['tgt_interface']}:{info['tgt_component']}"
            )
            self._handle_if_buttont(session, info)
        elif opcode == ClientProt.RESUME_P_COUNTDIALOG[0]:
            # rsprot ResumePCountDialogDecoder (@Consistent): g4(count)
            count = int.from_bytes(payload[:4], "big", signed=True)
            logger.info(f"[{session.username}] RESUME_P_COUNTDIALOG: "
                        f"{count}")
            self._handle_resume_countdialog(session, count)
        else:
            # Registry fallback — feature packets registered during
            # PluginScript.startup() (engine/packet_handler_registry.py).
            # OpenRune: MessageConsumerProvider dispatch table. The
            # elif chain above keeps core packets; this covers the rest.
            handler = (self.packet_registry.get(opcode)
                       if self.packet_registry is not None else None)
            if handler is not None:
                logger.debug(f"[{session.username}] PKT_REGISTRY: opcode={opcode} len={len(payload)} → {getattr(handler, '__name__', handler)}")
                handler(session, payload, self._players_dict)
                return
            # Look up the name from ClientProt for better logging
            name = "?"
            for attr in dir(ClientProt):
                val = getattr(ClientProt, attr)
                if isinstance(val, tuple) and len(val) == 2 and val[0] == opcode:
                    name = attr
                    break
            logger.debug(f"[{session.username}] Pkt {name} opcode={opcode} len={len(payload)}")

    def _handle_if_button(self, session, interface_id, component_id, op, sub=-1):
        """Route interface button clicks via the event bus."""
        packed = (interface_id << 16) | component_id
        self.bus.publish("if_button", packed,
                         session=session, op=op, sub=sub)
        # Flush any varp changes back to the client.
        _flush_varps(session)

    def _handle_if_subop(self, session, info):
        """IF_SUBOP — submenu option click (rsprot IfSubOp: interface/
        component/sub/obj/op + subop).

        Dispatches to the "if_subop" bus event keyed on (obj, iop).
        The packet's ``op`` field uses button-op numbering (same as
        IF_BUTTONX), not iop numbering.  Convert via
        BUTTON_OP_TO_HELD_OP so handlers always see iop numbers.

        Content plugins (e.g. skillcapes.py) register handlers via
        on_if_subop(bus, obj_id, iop, handler) which receive the
        subop index to determine which submenu entry was clicked.
        """
        from api.combat.combat_weapon.combat_equipment import BUTTON_OP_TO_HELD_OP
        from engine.events.event_bus import EventBus
        obj_id = info.get("obj", -1)
        button_op = info.get("op", -1)
        if obj_id < 0 or button_op < 0:
            return
        iop = BUTTON_OP_TO_HELD_OP.get(button_op, -1)
        if iop < 0:
            return
        self.bus.publish(
            "if_subop", EventBus.compose_key(obj_id, iop),
            session=session, obj=obj_id, op=iop,
            subop=info.get("subop", -1) + 1, sub=info.get("sub", -1))

    def _handle_if_buttond(self, session, info):
        """Inventory drag reorder (rsmod IfButtonD -> InvButtonDrag).

        Keyed "if_drag" subscribers get first refusal (content plugins
        register their own component pairs — e.g. equipment_side:items
        in content/equipment_tab.py). The inventory:items path below is
        the fallback; any other unregistered component pair stays
        decode-log-only, same policy as IF_SUBOP.
        Swap semantics: inv 93 has no insert mode. The resend keeps
        the server authoritative if the client's optimistic move
        raced a server-side inventory change. Slot-content
        verification against sel_obj/tgt_obj is skipped (rsmod
        verifies; offline single-writer makes it redundant)."""
        from engine.events.event_bus import EventBus
        sel_packed = (info["sel_interface"] << 16) | info["sel_component"]
        tgt_packed = (info["tgt_interface"] << 16) | info["tgt_component"]
        if self.bus.publish(
                "if_drag", EventBus.compose_key(sel_packed, tgt_packed),
                session=session,
                sel_comp=sel_packed, tgt_comp=tgt_packed,
                sel_sub=info["sel_sub"], sel_obj=info["sel_obj"],
                tgt_sub=info["tgt_sub"], tgt_obj=info["tgt_obj"]):
            # Flush varp changes the same way _handle_if_button and
            # _handle_if_buttont do — a bank drag moves tab sizes.
            _flush_varps(session)
            return

        inv_items = None
        if self.dumps_loader is not None:
            inv_items = self.dumps_loader.component_ids.get(
                "inventory:items")
        if inv_items is None:
            inv_items = (149, 0)
        if ((info["sel_interface"], info["sel_component"]) != inv_items
                or (info["tgt_interface"], info["tgt_component"])
                != inv_items):
            return
        from engine.game.inv import INV_INVENTORY, _get_inv
        from api.player_output.output import _send_inv
        inv = _get_inv(session)
        sel, tgt = info["sel_sub"], info["tgt_sub"]
        if not (0 <= sel < len(inv) and 0 <= tgt < len(inv)) \
                or sel == tgt:
            return
        inv[sel], inv[tgt] = inv[tgt], inv[sel]
        _send_inv(session, INV_INVENTORY, inv)
        logger.debug(f"[{session.username}] inv drag: "
                     f"slot {sel} <-> {tgt}")

    def _handle_if_buttont(self, session, info):
        """Route IF_BUTTONT (use component on component — spell/item
        targeting) via the event bus.

        Key mirrors OpenRune IfButtonTHandler.kt → IfOverlayButtonT:
        composeLongKey(selectedComponent.packed, targetComponent.packed).
        No modal/overlay split or IfEvent target verification yet —
        rsprox interfaces are all overlay-path. Unkeyed pairs stay
        logged-only (the log line above this dispatch)."""
        from engine.events.event_bus import EventBus
        sel_packed = (info["sel_interface"] << 16) | info["sel_component"]
        tgt_packed = (info["tgt_interface"] << 16) | info["tgt_component"]
        handled = self.bus.publish(
            "if_button_t", EventBus.compose_key(sel_packed, tgt_packed),
            session=session,
            sel_comp=sel_packed, tgt_comp=tgt_packed,
            sel_sub=info["sel_sub"], sel_obj=info["sel_obj"],
            tgt_sub=info["tgt_sub"], tgt_obj=info["tgt_obj"])
        if not handled:
            handled = self._handle_held_u(session, info,
                                          sel_packed, tgt_packed)
        if not handled:
            return
        # Flush any varp changes back to the client (rune pouch
        # varbits from attempt_cast, etc.) — same as _handle_if_button.
        _flush_varps(session)

    def _handle_held_u(self, session, info, sel_packed, tgt_packed):
        """Use inventory item on inventory item (OpenRune opHeldU).
        Both IF_BUTTONT components are inventory:items; the bus event
        is keyed by the OBJ pair. Mirrors rsmod HeldUInteractions:
        verify both slots, then try (selected, target) and
        (target, selected) orientations — first registered handler
        wins; neither -> the engine default message."""
        from engine.events.event_bus import EventBus
        inv_items = None
        if self.dumps_loader is not None:
            inv_items = self.dumps_loader.component_ids.get(
                "inventory:items")
        if inv_items is None:
            inv_items = (149, 0)
        inv_packed = (inv_items[0] << 16) | inv_items[1]
        if sel_packed != inv_packed or tgt_packed != inv_packed:
            return False
        sel_slot, tgt_slot = info["sel_sub"], info["tgt_sub"]
        sel_obj, tgt_obj = info["sel_obj"], info["tgt_obj"]
        if min(sel_slot, tgt_slot, sel_obj, tgt_obj) < 0:
            return False
        if sel_slot == tgt_slot:
            return False
        # objectVerify: the claimed objs must still be in those slots.
        from engine.game.inv import _get_inv
        inv = _get_inv(session)
        for slot, obj in ((sel_slot, sel_obj), (tgt_slot, tgt_obj)):
            if not (0 <= slot < len(inv)) or inv[slot] is None \
                    or inv[slot][0] != obj:
                return False
        for first, fslot, second, sslot in (
                (sel_obj, sel_slot, tgt_obj, tgt_slot),
                (tgt_obj, tgt_slot, sel_obj, sel_slot)):
            if self.bus.publish(
                    "held_u", EventBus.compose_key(first, second),
                    session=session,
                    first_obj=first, first_slot=fslot,
                    second_obj=second, second_slot=sslot):
                return True
        send_message_game(session, "Nothing interesting happens.")
        return True

    def _handle_resume_countdialog(self, session, count):
        """Invoke the pending count_dialog callback (ui_api.
        count_dialog); OpenRune resumes with count.absoluteValue."""
        callback = getattr(session, "pending_count_input", None)
        session.pending_count_input = None
        if callback is None:
            return
        try:
            callback(abs(count))
        except Exception:
            logger.exception(
                f"[{session.username}] count-dialog callback failed")
        _flush_varps(session)

    def _handle_public_chat(self, session, payload):
        """MESSAGE_PUBLIC (opcode 69, VAR_BYTE) — player typed public chat.

        Wire (rev-239 rsprot MessagePublicDecoder.kt):
            g1(type) + g1(colour) + g1(effect)
            + [pattern: (colour-12) bytes, only when colour in 13..20]
            + huffman(message)
            + [g1(clanType) trailing byte, only when type == 3 clan-main]

        Echo path: the server mirrors the message back through the
        PLAYER_INFO CHAT extended-info block on the local player — the
        client renders both the overhead text and the chatbox line from
        that one block (rsmod MessagePublicHandler → publicMessage).
        """
        from net.player_info import PlayerInfoState
        if len(payload) < 3:
            return
        msg_type, colour, effect = payload[0], payload[1], payload[2]
        pos = 3
        pattern = None
        if 13 <= colour <= 20:
            n = colour - 12
            pattern = bytes(payload[pos:pos + n])
            pos += n
        end = len(payload) - (1 if msg_type == 3 else 0)  # clan trailing byte
        codec = PlayerInfoState.huffman
        if codec is None:
            logger.warning("public chat received but huffman codec not loaded")
            return
        try:
            text = codec.decode(bytes(payload[pos:end]))
        except Exception as e:
            logger.warning(f"[{session.username}] chat huffman decode failed: {e}")
            return
        session.player_info_state.set_chat(text, colour, effect, pattern)
        logger.info(f"[{session.username}] public chat: {text!r} "
                    f"(type={msg_type} colour={colour} effect={effect})")

    def _handle_client_cheat(self, session, payload):
        """CLIENT_CHEAT (opcode 34, VAR_BYTE) — a '::command' console entry.

        Wire: gjstr(command) — the text after '::', null-terminated.
        All command logic lives in commands.py (registry + dispatcher);
        add new commands there with the @command decorator.
        """
        cmd = payload.split(b"\x00", 1)[0].decode("latin-1", "replace").strip()
        logger.info(f"[{session.username}] ::{cmd}")
        from api.cheat.commands import dispatch
        dispatch(session, self.game or self, cmd)
