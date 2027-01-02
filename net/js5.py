import asyncio
import logging

from api.cache.cache_store import CacheStore, U32, container_size
from api.cache.definition_reader import read_u24
from config import CURRENT_REVISION, require_current_revision

logger = logging.getLogger("rsprox.gameserver.js5")


def encode_js5_response(archive: int, group: int, data: bytes, revision: int = CURRENT_REVISION) -> bytes:
    """Frame a JS5 container with block separators and a three-byte group ID."""
    require_current_revision(revision)
    if len(data) < 5:
        return b""

    # Disk groups can carry a version trailer beyond the declared container.
    # The client reads only the container and treats any extra bytes as the next frame.
    data = memoryview(data)[:container_size(data)]
    prefix = bytes((archive,)) + group.to_bytes(3, "big")
    first_block_size = 512 - len(prefix)
    response = bytearray(prefix)
    response.extend(data[:first_block_size])
    for offset in range(first_block_size, len(data), 511):
        response.append(0xFF)
        response.extend(data[offset:offset + 511])
    return bytes(response)


async def handle_js5(reader: asyncio.StreamReader, writer: asyncio.StreamWriter,
                     cache: CacheStore, revision: int):
    require_current_revision(revision)
    client_revision = U32.unpack(await reader.readexactly(4))[0]
    if client_revision != revision:
        writer.write(bytes([6]))
        await writer.drain()
        writer.close()
        return

    await reader.readexactly(16)
    writer.write(bytes([0]))
    await writer.drain()

    xor_key = 0
    try:
        while True:
            priority = (await reader.readexactly(1))[0]
            if priority in (6, 7):
                await reader.readexactly(3)
                continue

            body = await reader.readexactly(4)
            if priority >= 2:
                if priority == 4:
                    xor_key = body[0]
                continue

            archive = body[0]
            group = read_u24(body, 1)
            if archive == 255 and group == 255:
                data = cache.build_master_index()
            else:
                data = cache.read_group(archive, group)
            if data is None:
                logger.warning("Missing JS5 archive=%s group=%s", archive, group)
                continue

            response = encode_js5_response(archive, group, data, revision)
            if xor_key:
                response = bytes(byte ^ xor_key for byte in response)
            writer.write(response)
            await writer.drain()
            logger.debug("Served archive=%s group=%s (%sB)", archive, group, len(response))
    finally:
        writer.close()
        await writer.wait_closed()
