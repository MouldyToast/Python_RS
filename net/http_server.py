"""
Local HTTP server that serves jav_config.ws, worldlist.ws, and worlds.js
to the RuneLite client for the offline game server.
"""
import json
import asyncio
import logging
from typing import Optional

from config import JavConfig
from config import DATA_DIR, RUNELITE_HOME
import os

logger = logging.getLogger("rsprox.http")


class HttpServer:
    """
    Lightweight HTTP server using raw asyncio (no external deps).
    Serves:
      /javconfig.ws   → patched jav_config text
      /worldlist.ws   → binary world list with localhost addresses
      /worlds.js      → JSON world list for RuneLite
      /gamepack_*.jar → gamepack JAR for RuneLite
    """

    def __init__(
        self,
        jav_config: JavConfig,
        world_list_provider,
        host: str = "127.0.0.1",
        port: int = 43600,
        *,
        localize_worlds: bool = True,
    ):
        self.jav_config = jav_config
        self.world_list_provider = world_list_provider
        self.host = host
        self.port = port
        self.localize_worlds = localize_worlds
        self._server: Optional[asyncio.AbstractServer] = None

    async def start(self):
        self._server = await asyncio.start_server(
            self._handle_connection, self.host, self.port,
        )
        logger.info(f"HTTP server listening on {self.host}:{self.port}")

    async def stop(self):
        if self._server:
            self._server.close()
            await self._server.wait_closed()

    async def _handle_connection(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ):
        try:
            request_line = await asyncio.wait_for(reader.readline(), timeout=10)
            if not request_line:
                writer.close()
                return
            request_str = request_line.decode("latin-1", errors="replace").strip()
            # Read remaining headers (we don't need them, just consume)
            while True:
                line = await asyncio.wait_for(reader.readline(), timeout=5)
                if line in (b"\r\n", b"\n", b""):
                    break

            # Parse the request path
            parts = request_str.split()
            if len(parts) < 2:
                await self._send_response(writer, 400, b"Bad Request", "text/plain")
                return
            path = parts[1]

            logger.info(f"HTTP {parts[0]} {path}")

            if path == "/javconfig.ws" or path.endswith("jav_config.ws"):
                body = self.jav_config.raw_text.encode("latin-1")
                logger.info(f"  → serving jav_config ({len(body)}B)")
                await self._send_response(writer, 200, body, "text/plain; charset=ISO-8859-1")

            elif path == "/worldlist.ws":
                wl = self.world_list_provider.get()
                body = wl.encode(localize=self.localize_worlds)
                logger.info(f"  → serving worldlist.ws ({len(body)}B, {len(wl.worlds)} worlds)")
                for w in wl.worlds:
                    host = w.localhost_address if self.localize_worlds else w.host
                    logger.info(f"     world {w.id}: host={host} activity={w.activity}")
                await self._send_response(writer, 200, body, "application/octet-stream")

            elif path == "/worlds.js" or path == "/rl-api/worlds.js":
                wl = self.world_list_provider.get()
                body = json.dumps(wl.to_runelite_json()).encode("utf-8")
                logger.info(f"  → serving worlds.js ({len(body)}B, {len(wl.worlds)} worlds)")
                await self._send_response(writer, 200, body, "application/json")

            elif path == "/config.json":
                # RuntimeConfigLoader expects a JSON object
                await self._send_response(writer, 200, b"{}", "application/json")

            else:
                # Try serving static data files from the offline data dir
                body = self._serve_data_file(path)
                if body is not None:
                    content_type = "application/json"
                    logger.info(f"  → serving data file ({len(body)}B)")
                    await self._send_response(writer, 200, body, content_type)
                else:
                    logger.warning(f"  → 404 Not Found: {path}")
                    await self._send_response(writer, 404, b"Not Found", "text/plain")

        except asyncio.TimeoutError:
            pass
        except Exception as e:
            logger.error(f"HTTP handler error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    # --- Static data file serving ---
    # Maps request paths to files in ~/.runelite-offline/data/
    _DATA_FILE_ROUTES = {
        "/rl-api/item/prices.js": "prices.js",
        "/item/stats.ids.min.json": "stats.ids.min.json",
        "/npcs/npcs.min.json": "npcs.min.json",
    }
    _data_cache: dict[str, bytes] = {}

    def _serve_data_file(self, path: str) -> bytes | None:
        """Serve a static RuneLite data file if it exists on disk."""
        filename = self._DATA_FILE_ROUTES.get(path)
        if filename is None:
            return None

        # Check cache first
        if filename in self._data_cache:
            return self._data_cache[filename]

        # Load from disk — check project-local data/ first, then legacy path
        candidates = [
            os.path.join(str(DATA_DIR), filename),
            os.path.join(str(RUNELITE_HOME), "data", filename),
        ]
        filepath = next((p for p in candidates if os.path.exists(p)), None)
        if filepath is None:
            return None

        with open(filepath, "rb") as f:
            data = f.read()
        self._data_cache[filename] = data
        logger.info(f"  Loaded data file: {filename} ({len(data)}B)")
        return data

    @staticmethod
    async def _send_response(
        writer: asyncio.StreamWriter,
        status: int,
        body: bytes,
        content_type: str,
    ):
        status_text = {200: "OK", 400: "Bad Request", 404: "Not Found"}.get(status, "Error")
        header = (
            f"HTTP/1.1 {status} {status_text}\r\n"
            f"Content-Type: {content_type}\r\n"
            f"Content-Length: {len(body)}\r\n"
            f"Connection: close\r\n"
            f"\r\n"
        )
        writer.write(header.encode("latin-1"))
        writer.write(body)
        await writer.drain()
