"""Active protocol bindings for game streams, incoming dispatch and outbound messages."""
from net import input_codecs, interface_codecs, social_codecs
from net.interaction_codecs_r243 import INTERACTIONS
from net.messages import MoveGameClick, MoveMinimapClick
from net.packet_framing import JagBuf, PacketReader, PacketWriter
from net.protocol_defs_r243 import ClientProt, ServerProt
from net.state_codecs import (
    encode_inv_full, encode_inv_partial, encode_inv_stop, encode_varp, encode_varp_reset,
)


def game_streams(decode_cipher, encode_cipher):
    """Attach the active catalogue once the session handshake has completed."""
    return PacketReader(decode_cipher, ClientProt), PacketWriter(encode_cipher)


def _movement_bindings():
    bindings = {}
    for name, packet, message in (
        ("MOVE_GAMECLICK", ClientProt.MOVE_GAMECLICK, MoveGameClick),
        ("MOVE_MINIMAPCLICK", ClientProt.MOVE_MINIMAPCLICK, MoveMinimapClick),
    ):
        opcode = packet[0]
        if opcode in bindings or opcode in INTERACTIONS:
            raise ValueError(f"Duplicate movement opcode {opcode}")
        bindings[opcode] = (name, message)
    return bindings


_MOVEMENT = _movement_bindings()


def movement_binding(opcode):
    return _MOVEMENT.get(opcode)


def decode_movement(message_type, payload: bytes) -> MoveGameClick | MoveMinimapClick | None:
    # Accept prefix-only packets and ignore optional minimap telemetry as before.
    if len(payload) < 5:
        return None
    buf = JagBuf(payload)
    return message_type(buf.g2(), buf.g2_alt3(), buf.g1_alt1())


def _movement_prefix(message: MoveGameClick | MoveMinimapClick):
    buf = JagBuf(capacity=5)
    buf.p2(message.x)
    buf.p2_alt3(message.z)
    buf.p1_alt1(message.key_combination)
    return buf.to_bytes()


def encode_game_click(message: MoveGameClick):
    return ClientProt.MOVE_GAMECLICK, _movement_prefix(message)


def encode_minimap_click(message: MoveMinimapClick, dx, dy, yaw, fine_x, fine_y):
    # Revision 243 movement prefix, followed by the 13-byte minimap report.
    tail = JagBuf(capacity=13)
    tail.p1(dx & 255)
    tail.p1(dy & 255)
    tail.p2(yaw)
    tail.p4(0x39000059)
    tail.p2(fine_x)
    tail.p2(fine_y)
    tail.p1(63)
    return ClientProt.MOVE_MINIMAPCLICK, _movement_prefix(message) + tail.to_bytes()


def encode_if_open_sub(interface_id: int, dest_interface: int, dest_component: int, sub_type: int):
    return ServerProt.IF_OPENSUB, interface_codecs.open_sub(
        interface_id, dest_interface, dest_component, sub_type
    )


def encode_if_set_events(interface_id: int, component_id: int, start: int, end: int, mask: int):
    return ServerProt.IF_SETEVENTS_V2, interface_codecs.set_events(
        interface_id, component_id, start, end, mask
    )


# Registry-owned inputs are decoded only when their plugin has registered.
_CORE_INTERFACES = (
    ("IF_SCRIPT_TRIGGER", interface_codecs.decode_if_script_trigger),
    ("IF_BUTTON", interface_codecs.decode_if_button),
    ("IF_BUTTONX", interface_codecs.decode_if_buttonx),
    ("IF_SUBOP", interface_codecs.decode_if_subop),
    ("IF_BUTTOND", interface_codecs.decode_if_buttond),
    ("IF_BUTTONT", interface_codecs.decode_if_buttont),
    ("RESUME_P_COUNTDIALOG", interface_codecs.decode_count_dialog),
    ("CLOSE_MODAL", lambda payload: None),
)
_PLUGIN_INTERFACES = {
    "RESUME_PAUSEBUTTON": interface_codecs.decode_pause_button,
    "RESUME_P_NAMEDIALOG": interface_codecs.decode_string_dialog,
    "RESUME_P_STRINGDIALOG": interface_codecs.decode_string_dialog,
    "RESUME_P_OBJDIALOG": interface_codecs.decode_obj_dialog,
}


def _interface_bindings():
    bindings = {}
    for name, decode in _CORE_INTERFACES:
        opcode = getattr(ClientProt, name)[0]
        if opcode in bindings or opcode in _MOVEMENT or opcode in INTERACTIONS:
            raise ValueError(f"Duplicate interface opcode {opcode}")
        bindings[opcode] = (name, decode)
    return bindings


_INTERFACES = _interface_bindings()


def interface_binding(opcode):
    return _INTERFACES.get(opcode)


def interaction_binding(opcode):
    return INTERACTIONS.get(opcode)


_WORLD_MAP = {
    "CLICKWORLDMAP": input_codecs.decode_click_worldmap,
    "TELEPORT": input_codecs.decode_teleport,
}


def register_world_map_handler(registry, name, handler):
    _register_decoded(registry, name, _WORLD_MAP[name], handler)


_SOCIAL = {
    "FRIENDLIST_ADD": social_codecs.decode_name,
    "FRIENDLIST_DEL": social_codecs.decode_name,
    "IGNORELIST_ADD": social_codecs.decode_name,
    "IGNORELIST_DEL": social_codecs.decode_name,
    "MESSAGE_PRIVATE": social_codecs.decode_private,
    "SET_CHATFILTERSETTINGS": social_codecs.decode_filters,
}


def register_social_handler(registry, name, handler):
    _register_decoded(registry, name, _SOCIAL[name], handler)


def register_interface_handler(registry, name, handler):
    _register_decoded(registry, name, _PLUGIN_INTERFACES[name], handler)


def register_heading_handler(registry, handler):
    _register_decoded(registry, "SET_HEADING", input_codecs.decode_set_heading, handler)


def register_world_entity_option_handler(registry, handler):
    from net.worldentity_codecs import WORLD_ENTITY_OPTIONS, decode_world_entity_option
    for op, (opcode, _) in enumerate(WORLD_ENTITY_OPTIONS, 1):
        def receive(session, payload, players, option=op):
            index = decode_world_entity_option(option, payload)
            if index is not None:
                handler(session, index, option)
        registry.register(opcode, receive)


def _core_inputs():
    bindings = {}
    for name in ("MAP_BUILD_COMPLETE", "EVENT_MOUSE_CLICK_V2", "EVENT_MOUSE_MOVE",
                 "IDLE", "NO_TIMEOUT", "WINDOW_STATUS", "MESSAGE_PUBLIC", "CLIENT_CHEAT"):
        opcode = getattr(ClientProt, name)[0]
        if opcode in bindings or opcode in _MOVEMENT or opcode in _INTERFACES or opcode in INTERACTIONS:
            raise ValueError(f"Duplicate core opcode {opcode}")
        bindings[opcode] = name
    return bindings


_CORE_INPUTS = _core_inputs()


def core_input_name(opcode):
    return _CORE_INPUTS.get(opcode)


def _register_decoded(registry, name, decode, handler):
    """Adapt a decoded consumer to the existing raw plugin registry."""
    opcode = getattr(ClientProt, name)[0]
    if opcode in _CORE_INPUTS or opcode in _MOVEMENT or opcode in _INTERFACES or opcode in INTERACTIONS:
        raise ValueError(f"Client opcode {opcode} already handled by core")

    def receive(session, payload, players):
        return handler(session, decode(payload), players)

    receive.__name__ = getattr(handler, "__name__", name)
    registry.register(opcode, receive)
