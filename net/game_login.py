import asyncio
import secrets
import struct

from api.account.character.password_hashing import hash_password, verify_password
from api.cache.cache_store import U32
from api.cache.text import read_string
from config import require_current_revision
from net.crypto import IsaacRandom, rsa_decrypt_raw, xtea_decrypt
from net.player_info import PlayerInfoState
from net.player_session import PlayerSession
from net.protocol import game_streams
from net.session_codecs import LoginDisplay


_LOGIN_HEADER = struct.Struct(">14xBH")  # Revision checked separately before reading the tail.


async def _reject(writer, code):
    writer.write(bytes([code]))
    await writer.drain()
    writer.close()


def _registered_hash(repository, username, existing):
    if existing is not None and existing.password_hash:
        return existing.password_hash
    return repository.load_password_hash(username)


async def _authenticate(stored, password):
    if stored:
        if await asyncio.to_thread(verify_password, stored, password):
            return stored
    elif password:
        return await asyncio.to_thread(hash_password, password)
    return None


def _login_ok(username, index):
    # Revision 243 advertises 37 bytes but reads 34 after the length byte.
    return struct.pack(
        ">BBBiBBHBQQQ", 2, 37, 0, 0, 2, 0, index, 1,
        hash(username) & 0x7FFFFFFFFFFFFFFF,
        abs(hash(username + "uid")) & 0x7FFFFFFFFFFFFFFF,
        abs(hash(username + "hash")) & 0x7FFFFFFFFFFFFFFF,
    )


async def handle_game_login(reader, writer, rsa_key, revision, login, repository):
    require_current_revision(revision)
    writer.write(b"\x00")
    await writer.drain()
    writer.write(struct.pack(">q", secrets.randbits(63)))
    await writer.drain()

    opcode, size = struct.unpack(">BH", await reader.readexactly(3))
    if opcode not in (16, 18):
        writer.close()
        return
    payload = await reader.readexactly(size)
    if opcode == 18:
        return await _reject(writer, 10)

    client_revision, = U32.unpack_from(payload)
    if client_revision != revision:
        return await _reject(writer, 6)

    # Only the local bridge uses the last byte before the block length.
    # This selects presentation only. It never authorises browser actions.
    hint, rsa_size = _LOGIN_HEADER.unpack_from(payload)
    display = LoginDisplay.NATIVE
    if hint and hint in LoginDisplay and writer.get_extra_info("peername")[0] == "127.0.0.1":
        display = LoginDisplay(hint)
    end = _LOGIN_HEADER.size + rsa_size
    credentials = rsa_decrypt_raw(payload[_LOGIN_HEADER.size:end], rsa_key)
    if credentials[0] != 1:
        writer.close()
        return

    seeds = list(struct.unpack_from(">4I", credentials, 1))
    identity = xtea_decrypt(payload[end:], seeds)
    username, _ = read_string(identity, 0)
    existing = login.find_player(username)
    if existing is not None and existing.logged_in:
        return await _reject(writer, 5)

    # Magic, four seeds, session id and five OTP bytes precede the auth type.
    auth_offset = struct.calcsize(">B4IQ5x")
    password = ""
    if credentials[auth_offset:auth_offset + 1] == b"\x00":
        value, terminator, _ = credentials[auth_offset + 1:].partition(b"\x00")
        if terminator:
            # Preserve the one-to-one wire byte mapping used by existing password hashes.
            # Display text replacement would collapse distinct credential bytes.
            password = value.decode("latin-1")
    stored = _registered_hash(repository, username, existing)
    password_hash = await _authenticate(stored, password)
    if not password_hash:
        return await _reject(writer, 3)

    existing = login.find_player(username)
    if existing is not None and existing.logged_in:
        return await _reject(writer, 5)
    if not stored and _registered_hash(repository, username, existing):
        return await _reject(writer, 5)
    index = login.allocate_player_index()
    if index is None:
        return await _reject(writer, 7)

    encode = IsaacRandom([(seed + 50) & 0xFFFFFFFF for seed in seeds], label=f"{username}:encode")
    decode = IsaacRandom(seeds, label=f"{username}:decode")
    packet_reader, packet_writer = game_streams(decode, encode)
    session = PlayerSession(
        username, index, encode, decode, reader, writer,
        packet_reader=packet_reader, packet_writer=packet_writer,
        player_info_state=PlayerInfoState(index, username=username, registry=login.player_registry),
        password_hash=password_hash, login_display=display,
        login_ready=asyncio.Event() if display in (LoginDisplay.WEB, LoginDisplay.MOBILE) else None,
    )
    # Reserve the name and slot before yielding. The rebuild drains both writes.
    writer.write(_login_ok(username, index))
    try:
        await login.add_player(session)
    finally:
        if session.login_ready is not None:
            session.login_ready.set()
