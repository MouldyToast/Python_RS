"""Revision 243 world map, chat and command inputs."""
from api.cache.text import read_string
from net.messages import ClickWorldMap, Teleport, MessagePublic, ClientCheat
from net.packet_framing import JagBuf


def decode_click_worldmap(payload):
    if payload is None or len(payload) < 4:
        return None
    packed = JagBuf(payload).g4_alt3()
    return ClickWorldMap((packed >> 14) & 0x3fff, packed & 0x3fff, (packed >> 28) & 3)


def decode_teleport(payload):
    if payload is None or len(payload) < 9:
        return None
    buf = JagBuf(payload)
    return Teleport(buf.g2_alt3(), buf.g2_alt1(), buf.g4(), buf.g1())


def decode_message_public(payload, huffman):
    if len(payload) < 3:
        return None
    kind, colour, effect = payload[:3]
    start = 3 + (colour - 12 if 13 <= colour <= 20 else 0)
    end = len(payload) - (1 if kind == 3 else 0)
    if end <= start:  # Huffman text needs at least a length prefix.
        return None
    pattern = bytes(payload[3:start]) or None
    text = huffman.decode(bytes(payload[start:end]))
    return MessagePublic(kind, colour, effect, text, pattern, payload[-1] if kind == 3 else None)


def decode_client_cheat(payload):
    try:
        command, end = read_string(payload, 0)
    except ValueError:
        return None
    # Existing clients may omit the final autocomplete byte.
    return ClientCheat(command, end < len(payload) and payload[end] == 1)


def decode_set_heading(payload):
    """SET_HEADING carries one transformed byte. The helm checks direction range."""
    return JagBuf(payload).g1_alt3() if len(payload) == 1 else None
