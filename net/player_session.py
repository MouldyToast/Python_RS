import asyncio
from dataclasses import dataclass, field

from api.player.player import Player
from net.crypto import IsaacRandom
from net.session_codecs import LoginDisplay


@dataclass(eq=False, repr=False)
class PlayerSession(Player):
    username: str = field()
    player_index: int = field()
    encode_cipher: IsaacRandom
    decode_cipher: IsaacRandom
    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter
    logged_in: bool = True
    packet_writer: object = None
    packet_reader: object = None
    player_info_state: object = None
    rebuild_sent: bool = False
    fully_ready: bool = False
    ticks_sent: int = 0
    ui: object = None
    npc_info_state: object = None
    password_hash: str | None = None
    login_display: LoginDisplay = LoginDisplay.NATIVE
    login_ready: asyncio.Event | None = None
    welcome_return_root: int | None = None

    def __hash__(self):
        return id(self)
