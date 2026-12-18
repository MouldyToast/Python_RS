"""Frame gameplay packets on arrival and dispatch them in the input phase."""
import asyncio
import logging
from collections import deque

from net import input_codecs, protocol
from net.messages import MoveGameClick, MoveMinimapClick
from net.social_codecs import game_message
from net.session_output import send as send_packet
from api.config.gameframe_loader import TAB_OVERLAYS
from api.player_output.output import _flush_varps
from engine.events.event_bus import EventBus
logger = logging.getLogger("rsprox.input")

TAB_GROUPS = frozenset(group for group, _, _ in TAB_OVERLAYS)
MAX_PACKETS_PER_CYCLE = 100
MAX_PENDING_PACKETS = 1024


def send_message_game(session, text):
    """Send a MESSAGE_GAME chatbox line (used by examine responses)."""
    send_packet(session, *game_message(text), "MESSAGE_GAME")


class PlayerInputProcess:
    def __init__(self, comp_names, interactions, bus, dumps_loader,
                 logout_process, players_dict=None, packet_registry=None,
                 game=None):
        self.game = game
        self.comp_names = comp_names
        self._players_dict = players_dict if players_dict is not None else {}
        self.interactions = interactions
        self.bus = bus
        self.dumps_loader = dumps_loader
        self.logout_process = logout_process
        self.packet_registry = packet_registry  # PacketHandlerRegistry | None

    def process(self, session):
        """Snapshot previous coordinates and process this cycle's input in order."""
        session.prev_x = session.cur_x
        session.prev_z = session.cur_z

        pending = getattr(session, "incoming_packets", None)
        if pending is None:
            return
        for _ in range(min(len(pending), MAX_PACKETS_PER_CYCLE)):
            if not session.logged_in:
                break
            opcode, payload = pending.popleft()
            try:
                self._handle_client_packet(session, opcode, payload)
            except Exception:
                logger.exception("Input error for %s (opcode %s)",
                                 session.username, opcode)
                self.logout_process.queue_logout(session, reason="input_error")
                break

    async def _read_client_packets(self, session):  # session: game_server.PlayerSession
        """Read and decode client→server packets using ClientProt table."""
        pending = session.incoming_packets = deque()
        disconnect_reason = "clean_close"
        logger.info(f"[{session.username}] Read loop started, waiting for client data...")
        try:
            while session.logged_in:
                data = await session.reader.read(4096)
                if not session.logged_in:
                    break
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
                if len(pending) + len(packets) > MAX_PENDING_PACKETS:
                    disconnect_reason = "input_queue_full"
                    break
                pending.extend(packets)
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
            # the cycle’s player logout phase (PlayerLogoutProcess).
            self.logout_process.queue_logout(session, reason=disconnect_reason)

    def _handle_client_packet(self, session, opcode, payload):
        """Handle a single decoded client packet."""
        if self.interactions.handles(opcode):
            self.interactions.handle(session, opcode, payload)
            return
        binding = protocol.movement_binding(opcode)
        if binding is not None:
            self._handle_move_click(session, payload, *binding)
            return
        interface = protocol.interface_binding(opcode)
        if interface is not None:
            name, decode = interface
            self._handle_interface_input(session, name, decode(payload))
            return
        name = protocol.core_input_name(opcode)
        if name == "MAP_BUILD_COMPLETE":
            logger.debug("[%s] MAP_BUILD_COMPLETE", session.username)
            # Map-load handshake for content that gates on the client
            # finishing a rebuild (POH loading screen).  Fires for
            # every rebuild; subscribers filter on their own state.
            self.bus.publish_unbound("map_build_complete",
                                     session=session)
        elif name in ("EVENT_MOUSE_CLICK_V2", "EVENT_MOUSE_MOVE", "IDLE", "NO_TIMEOUT"):
            return
        elif name == "WINDOW_STATUS":
            logger.debug("[%s] WINDOW_STATUS", session.username)
        elif name == "MESSAGE_PUBLIC":
            from net.player_info import PlayerInfoState
            codec = PlayerInfoState.huffman
            if codec is None:
                logger.warning("public chat received but huffman codec not loaded")
                return
            try:
                message = input_codecs.decode_message_public(payload, codec)
            except Exception as exc:
                logger.warning("[%s] chat huffman decode failed: %s", session.username, exc)
                return
            if message is not None:
                self._handle_public_chat(session, message)
        elif name == "CLIENT_CHEAT":
            message = input_codecs.decode_client_cheat(payload)
            if message is not None and not message.autocomplete:
                self._handle_client_cheat(session, message)
        else:
            handler = self.packet_registry.get(opcode) if self.packet_registry is not None else None
            if handler is None:
                logger.debug("Unported revision 243 client packet %s", opcode)
                return
            logger.debug(
                "[%s] PKT_REGISTRY: opcode=%s len=%s → %s",
                session.username, opcode, len(payload), getattr(handler, "__name__", handler),
            )
            handler(session, payload, self._players_dict)

    def _handle_interface_input(self, session, name, info):
        ui = getattr(session, "ui", None)
        if isinstance(info, dict) and ui is not None:
            for key in ("interface_id", "sel_interface", "tgt_interface"):
                group = info.get(key)
                if group in TAB_GROUPS and ui.top_level != -1 and not ui.contains_overlay(group):
                    return

        if name == "IF_BUTTON":
            component = self.comp_names.fmt(info['interface_id'], info['component_id'])
            logger.debug(f"[{session.username}] IF_BUTTON: {component}")
            self._handle_if_button(session, info['interface_id'], info['component_id'], 1)
        elif name == "IF_BUTTONX":
            component = self.comp_names.fmt(info['interface_id'], info['component_id'])
            logger.debug(
                f"[{session.username}] IF_BUTTONX: {component} "
                f"sub={info['sub']} obj={info['obj']} op={info['op']}"
            )
            self._handle_if_button(
                session, info['interface_id'], info['component_id'], info['op'], sub=info['sub'], obj=info['obj'],
            )
        elif name == "IF_SCRIPT_TRIGGER":
            if info is None or info["obj"] != -1:
                return
            packed = info["interface_id"] << 16 | info["component_id"]
            if self.bus.publish("if_script_trigger", packed, session=session, sub=info["sub"],
                                crc=info["crc"], args=info["args"]):
                _flush_varps(session)
        elif name == "IF_SUBOP":
            packed = (info["interface_id"] << 16) | info["component_id"]
            if 0 <= info["subop"] < 20 and self.bus.publish(
                    "if_subop", packed, session=session, op=info["op"], sub=info["sub"],
                    obj=info["obj"], subop=info["subop"] + 1):
                _flush_varps(session)
        elif name in ("IF_BUTTOND", "IF_BUTTONT"):
            event = "if_drag" if name == "IF_BUTTOND" else "if_button_t"
            self._handle_component_pair(session, info, event)
        elif name == "RESUME_P_COUNTDIALOG":
            count = info
            logger.info("[%s] RESUME_P_COUNTDIALOG: %s", session.username, count)
            self._handle_resume_countdialog(session, count)
        elif name == "CLOSE_MODAL":
            from api.player_output.ui_api import if_close
            logger.info(f"[{session.username}] CLOSE_MODAL")
            if_close(session, self.bus)
            _flush_varps(session)

    def _handle_move_click(self, session, payload, packet_name, message_type):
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
            return
        message = protocol.decode_movement(message_type, payload)
        if message is not None:
            self._apply_move_click(session, message, packet_name)

    def _apply_move_click(self, session, message: MoveGameClick | MoveMinimapClick, packet_name):
        dest_x, dest_z = message.x, message.z
        key_combo = message.key_combination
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
        set_route(session, dest_x, dest_z, client_request=True)
        # ctrl-click (key_combo=1) temporarily inverts run mode
        # for this movement only. session.running is the
        # persistent orb toggle — don't overwrite it. Must come
        # AFTER set_route, which consumes ctrl_run to None (the
        # no-ctrl case needs no else branch for that reason).
        if key_combo == 1:
            session.ctrl_run = not session.running
        logger.debug(
            f"[{session.username}] {packet_name} → ({dest_x},{dest_z}) "
            f"key={key_combo} run_mode={'RUN' if session.running else 'WALK'}"
            f"{' (ctrl→' + ('RUN' if session.ctrl_run else 'WALK') + ')' if session.ctrl_run is not None else ''}"
            f" cur=({session.cur_x},{session.cur_z})"
        )

    def _handle_if_button(self, session, interface_id, component_id, op, sub=-1, obj=None):
        """Route interface button clicks via the event bus."""
        from content.interfaces import welcome_screen

        if interface_id == welcome_screen.ROOT:
            if not welcome_screen.play(session, component_id, op, sub):
                return
            component_id = welcome_screen.PLAY
            self.bus.publish_unbound("gameframe_ready", session=session)
        packed = (interface_id << 16) | component_id
        view = getattr(session, "main_modal_data", None)
        if (view is not None and session.open_modal_ifaces == [interface_id]
                and self.bus.contains("configured_button", packed)):
            self.bus.publish("configured_button", packed, session=session, view=view,
                             op=op, sub=sub, obj=obj)
        elif obj is None or not self.bus.publish_claimable(
                "if_buttonx", packed, session=session, op=op, sub=sub, obj=obj):
            self.bus.publish("if_button", packed, session=session, op=op, sub=sub)
        _flush_varps(session)

    def _handle_component_pair(self, session, info, event):
        source = (info["sel_interface"] << 16) | info["sel_component"]
        target = (info["tgt_interface"] << 16) | info["tgt_component"]
        if self.bus.publish(
                event, EventBus.compose_key(source, target), session=session,
                sel_comp=source, tgt_comp=target,
                sel_sub=info["sel_sub"], sel_obj=info["sel_obj"],
                tgt_sub=info["tgt_sub"], tgt_obj=info["tgt_obj"]):
            _flush_varps(session)

    def _handle_resume_countdialog(self, session, count):
        callback = getattr(session, "pending_count_input", None)
        if callback is None:
            return
        try:
            callback(abs(count))
        except Exception:
            logger.exception(
                f"[{session.username}] count-dialog callback failed")
        _flush_varps(session)

    def _handle_public_chat(self, session, message):
        """Echo through the local PLAYER_INFO chat block."""
        session.player_info_state.set_chat(
            message.message, message.colour, message.effect, message.pattern)
        logger.info("[%s] public chat: %r (type=%s colour=%s effect=%s)",
                    session.username, message.message, message.type, message.colour, message.effect)

    def _handle_client_cheat(self, session, message):
        cmd = message.command.strip()
        logger.info(f"[{session.username}] ::{cmd}")
        from api.cheat.commands import dispatch
        dispatch(session, self.game or self, cmd)
