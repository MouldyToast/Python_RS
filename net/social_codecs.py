"""Revision 243 friends, ignores, chat filters and private messages."""
from api.cache.text import decode_cp1252, encode_string, read_string, replace_supplementary
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ServerProt


def decode_name(payload):
    # Friend and ignore requests also accept the whole payload without a NUL.
    try:
        name, _ = read_string(payload, 0)
    except ValueError:
        name = decode_cp1252(payload)
    return name.strip()


def decode_private(payload):
    name, end = read_string(payload, 0)
    return name, bytes(payload[end:])


def valid_filters(modes):
    return modes is not None and len(modes) == 3 and all(
        type(mode) is int and 0 <= mode <= limit
        for mode, limit in zip(modes, (4, 2, 2))
    )


def decode_filters(payload):
    return tuple(payload) if len(payload) == 3 else None


def loaded():
    return ServerProt.FRIENDLIST_LOADED, b""


def filters(public, trade):
    buf = JagBuf(capacity=2)
    buf.p1_alt2(public)
    buf.p1(trade)
    return ServerProt.CHAT_FILTER_SETTINGS, buf.to_bytes()


def private_filter(mode):
    return ServerProt.CHAT_FILTER_SETTINGS_PRIVATECHAT, bytes([mode & 255])


def friends(names, world_id=0, world_name="", platform=0, *, added=False):
    data = bytearray()
    for name in names:
        data.append(int(added))
        data.extend(encode_string(name))
        data.append(0)  # Previous name
        data.extend(world_id.to_bytes(2, "big"))
        data.extend(b"\0\0")  # Rank and properties
        if world_id > 0:
            data.extend(encode_string(world_name))
            data.append(platform)
            data.extend(bytes(4))  # World flags
        data.append(0)  # Notes
    return ServerProt.UPDATE_FRIENDLIST, bytes(data)


def ignores(names):
    # The existing plugin always sends a complete snapshot.
    return ServerProt.UPDATE_IGNORELIST, b"".join(b"\0" + encode_string(name) + b"\0\0" for name in names)


def private(sender, world_id, counter, crown, text, codec):
    header = (encode_string(sender) + world_id.to_bytes(2, "big")
              + (counter & 0xffffff).to_bytes(3, "big") + bytes([crown & 255]))
    return ServerProt.MESSAGE_PRIVATE, header + (codec.encode(text) if codec is not None else b"")


def echo(recipient, text, codec):
    data = encode_string(recipient) + (codec.encode(text) if codec is not None else b"")
    return ServerProt.MESSAGE_PRIVATE_ECHO, data


def game_message(msg, msg_type=0, name=None):
    buf = JagBuf(capacity=256)
    buf.p_smart_1or2(msg_type)
    buf.p1(1 if name else 0)
    if name:
        buf.pjstr(name)
    buf.pjstr(msg)
    return ServerProt.MESSAGE_GAME, buf.to_bytes()


def game_message_packets(text):
    """Keep the existing 200-character word splits within the VAR_BYTE limit."""
    text = replace_supplementary(str(text))
    while len(text) > 200:
        cut = text.rfind(" ", 100, 200)     # prefer a word boundary
        if cut == -1:
            cut = 200
        yield game_message(text[:cut])
        text = text[cut:].lstrip()
    yield game_message(text)
