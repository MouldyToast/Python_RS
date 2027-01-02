"""Local tsps WebSocket gateway for the revision-243 login scene."""

import argparse
import asyncio
from http import HTTPStatus
import json
import logging
from pathlib import Path
import re
import struct
import time

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from config import CURRENT_REVISION, RSPROX_HOME
from net.native_client_r243 import LoginRejected, NativeClientR243
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ServerProt
from net.session_codecs import LoginDisplay

logger = logging.getLogger(__name__)

# tsps ClientPackets.ts and ClientProtocol.ts. The browser sends each packet
# in its own WebSocket message (see ClientBinaryEncoder and connection/send).
HELLO, HANDSHAKE, LOGOUT, LOGIN = 200, 202, 203, 204
WELCOME, TICK, HANDSHAKE_RESPONSE, LOGIN_RESPONSE, LOGOUT_RESPONSE = 0, 1, 2, 3, 4
PLUGIN_MESSAGE, PLAYER_SYNC, WIDGET_SET_ROOT, REBUILD_NORMAL = 6, 20, 102, 141


def packet(opcode, payload, length_bytes=0):
    return bytes([opcode]) + (len(payload).to_bytes(length_bytes, "big") if length_bytes else b"") + payload


def timestamp():
    return (time.time_ns() // 1_000_000) & 0xFFFFFFFF


def jstring(value):
    return value.encode("latin-1") + b"\0"


def login_response(success, status=-1, error="", name=""):
    payload = struct.pack(">Bi", success, status) + jstring(error) + jstring(name) + b"\0"
    return packet(LOGIN_RESPONSE, payload, 1)


def decode_login(frame):
    if len(frame) < 3 or int.from_bytes(frame[1:3], "big") != len(frame) - 3:
        raise ValueError("Invalid LOGIN frame")
    username, password, trailer = frame[3:].split(b"\0", 2)
    if len(trailer) not in (4, 5):
        raise ValueError("Invalid LOGIN trailer")
    name = username.decode("latin-1").strip()
    if not re.fullmatch(r"[A-Za-z0-9 _-]{1,20}", name) or not any(c.isalnum() for c in name):
        raise ValueError("Invalid username")
    if int.from_bytes(trailer[:4], "big") != CURRENT_REVISION:
        raise LoginRejected(6)
    if len(trailer) == 5 and trailer[4] & 2:
        raise ValueError("Use a password for this endpoint")
    # Forward opaque credentials, including bytes with no CP1252 character.
    return name, password


def initial_player_sync(index, x, z, level):
    # Equivalent to tsps encodeInitialPlayerSync: one local teleport, then
    # skip the remaining empty slots in the fourth player update pass.
    bits = JagBuf()
    bits.init_bit_access()
    bits.p_bits(5, 0b10111)
    bits.p_bits(30, (level << 28) | (x << 14) | z)
    bits.finish_bit_access()
    bits.init_bit_access()
    bits.p_bits(3, 0b011)
    bits.p_bits(11, 2045)
    bits.finish_bit_access()
    sync = bits.to_bytes()
    header = struct.pack(">HHHiH", max(0, (x - 48) & ~7), max(0, (z - 48) & ~7), index, 0, len(sync))
    return packet(PLAYER_SYNC, header + sync, 2)


async def send_initial_scene(ws, native, name, position):
    x, z, level = position
    # No appearance or chat icons. The native appearance translation will
    # come from PLAYER_INFO once that packet is supported.
    handshake = struct.pack(">I", native.player_index) + jstring(name) + b"\0\0\0\0\x01"
    await ws.send(packet(HANDSHAKE_RESPONSE, handshake, 1))
    await ws.send(packet(REBUILD_NORMAL, struct.pack(">HHBH", x >> 3, z >> 3, 0, 0), 2))
    await ws.send(initial_player_sync(native.player_index, x, z, level))


async def forward_server_packets(ws, native):
    tick = 0
    while True:
        opcode, payload = await native.receive()
        if opcode == ServerProt.IF_OPENTOP[0]:
            root = JagBuf(payload).g2_alt3()
            await ws.send(packet(WIDGET_SET_ROOT, struct.pack(">H", root)))
        elif opcode == ServerProt.SERVER_TICK_END[0]:
            tick += 1
            await ws.send(packet(TICK, struct.pack(">II", tick, timestamp())))
        elif opcode == ServerProt.LOGOUT[0]:
            await ws.send(packet(LOGOUT_RESPONSE, b"\x01\0", 1))
            return


async def handle_browser(ws, upstream_port, modulus):
    native = None
    downstream = None
    try:
        greeting = json.dumps({"channel": "protocol:version", "data": {"version": 1}}).encode()
        await ws.send(packet(PLUGIN_MESSAGE, greeting, 2))
        await ws.send(packet(WELCOME, struct.pack(">II", 600, timestamp())))
        async for frame in ws:
            if not isinstance(frame, bytes) or not frame:
                await ws.close(1003, "Expected a binary tsps packet")
                return
            opcode = frame[0]
            if opcode == LOGIN and native is None:
                try:
                    name, password = decode_login(frame)
                    native = await NativeClientR243.connect(
                        "127.0.0.1", upstream_port, modulus, name, password, display=LoginDisplay.PREVIEW)
                    position = await asyncio.wait_for(native.initial_position(), 10)
                except LoginRejected as exc:
                    await ws.send(login_response(False, exc.code))
                    continue
                except ValueError:
                    await ws.send(login_response(False, 3, "Use a valid username and password."))
                    continue
                await ws.send(login_response(True, name=name))
            elif opcode == HANDSHAKE and native is not None and downstream is None:
                await send_initial_scene(ws, native, name, position)
                downstream = asyncio.create_task(forward_server_packets(ws, native))
                downstream.add_done_callback(lambda task: asyncio.create_task(close_after_upstream(ws, task)))
            elif opcode == LOGOUT:
                await ws.send(packet(LOGOUT_RESPONSE, b"\x01\0", 1))
                return
    except (OSError, EOFError, ConnectionClosed):
        logger.info("Browser or upstream connection closed")
    finally:
        if downstream is not None:
            downstream.cancel()
            await asyncio.gather(downstream, return_exceptions=True)
        if native is not None:
            await asyncio.gather(native.close(), return_exceptions=True)


async def close_after_upstream(ws, task):
    if not task.cancelled():
        if (error := task.exception()) is not None:
            logger.info("Native session ended: %s", error)
        await ws.close()


async def run(port, upstream_port, modulus, origins):
    async def handler(ws):
        await handle_browser(ws, upstream_port, modulus)

    def handle_http(connection, request):
        if request.headers.get("Upgrade", "").lower() == "websocket":
            return None
        response = connection.respond(HTTPStatus.NOT_FOUND, "This service provides the game WebSocket.\n")
        origin = request.headers.get("Origin")
        if origin in origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
        return response

    async with serve(handler, "127.0.0.1", port, origins=origins, max_size=4096,
                     process_request=handle_http):
        logger.info("Browser gateway listening on ws://127.0.0.1:%s", port)
        await asyncio.Future()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--upstream-port", type=int, default=43594)
    parser.add_argument("--modulus-file", type=Path, default=RSPROX_HOME / "modulus.txt")
    parser.add_argument("--origin", action="append", help="Allowed browser origin, repeatable")
    args = parser.parse_args()
    origins = args.origin or ["http://localhost:3000", "http://127.0.0.1:3000"]
    modulus = int(args.modulus_file.read_text().strip(), 16)
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(run(args.port, args.upstream_port, modulus, origins))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
