"""Active protocol bindings for incoming movement and outbound messages."""
from net import interface_codecs
from net.messages import MoveGameClick, MoveMinimapClick
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt, ServerProt


def _movement_bindings():
    bindings = {}
    for name, packet, message in (
        ("MOVE_GAMECLICK", ClientProt.MOVE_GAMECLICK, MoveGameClick),
        ("MOVE_MINIMAPCLICK", ClientProt.MOVE_MINIMAPCLICK, MoveMinimapClick),
    ):
        opcode = packet[0]
        if opcode in bindings:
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


def encode_game_click(message: MoveGameClick):
    buf = JagBuf(capacity=5)
    buf.p2(message.x)
    buf.p2_alt3(message.z)
    buf.p1_alt1(message.key_combination)
    return ClientProt.MOVE_GAMECLICK, buf.to_bytes()


def encode_if_open_sub(interface_id: int, dest_interface: int, dest_component: int, sub_type: int):
    return ServerProt.IF_OPENSUB, interface_codecs.open_sub(
        interface_id, dest_interface, dest_component, sub_type
    )


def encode_if_set_events(interface_id: int, component_id: int, start: int, end: int, mask: int):
    return ServerProt.IF_SETEVENTS_V2, interface_codecs.set_events(
        interface_id, component_id, start, end, mask
    )
