"""Revision 243 session boundaries and active world selection."""
from struct import Struct

from net.protocol_defs_r243 import ServerProt

_ACTIVE_WORLD = Struct(">HB")
_ROOT_WORLD = 0


def logout():
    return ServerProt.LOGOUT, b""


def server_tick_end():
    return ServerProt.SERVER_TICK_END, b""


def set_active_world(index, level):
    return ServerProt.SET_ACTIVE_WORLD_V2, _ACTIVE_WORLD.pack(index, level & 0xff)


def root_world(level):
    return set_active_world(_ROOT_WORLD, level)


def decode_active_world(payload):
    return _ACTIVE_WORLD.unpack(payload)
