"""
World list: encode and remap to localhost addresses for the offline server.
"""
import struct
from dataclasses import dataclass
from typing import Optional

from net.packet_buffer import PacketBuffer


# ---------------------------------------------------------------------------
# Localhost address mapping (replaces LocalHostAddress.kt)
# ---------------------------------------------------------------------------
LOCALHOST_GROUP_HEADER = 127
LOCALHOST_GROUP_SUFFIX = 2


def world_id_to_localhost(world_id: int, target_id: int = 0) -> str:
    """
    Map a world ID to a unique 127.x.y.z loopback address.
    This lets the proxy distinguish which world the client is connecting to.
    Windows accepts all 127.* addresses by default.

    Format: 127.<high_byte>.<low_byte>.<2 + target_id>
    e.g. world 301 with target 0 → 127.1.45.2
    """
    b = (world_id >> 8) & 0xFF
    c = world_id & 0xFF
    d = LOCALHOST_GROUP_SUFFIX + target_id
    return f"{LOCALHOST_GROUP_HEADER}.{b}.{c}.{d}"


# ---------------------------------------------------------------------------
# World flags (replaces WorldFlag.kt)
# ---------------------------------------------------------------------------
class WorldFlag:
    MEMBERS = 1
    PVP = 4
    BOUNTY = 32
    SKILL_TOTAL = 128
    HIGHRISK = 1024
    LAST_MAN_STANDING = 16384
    BETA_WORLD = 33554432
    DEADMAN = 536870912
    SEASONAL = 1073741824


# ---------------------------------------------------------------------------
# World data class (replaces World.kt)
# ---------------------------------------------------------------------------
@dataclass
class World:
    id: int
    properties: int  # bitfield of WorldFlag values
    host: str  # original hostname like "oldschool301.runescape.com"
    activity: str
    location: int  # 0=US, 1=UK, 7=AU
    population: int
    target_id: int = 0  # proxy target this world belongs to

    @property
    def localhost_address(self) -> str:
        return world_id_to_localhost(self.id, self.target_id)

    def has_flag(self, flag: int) -> bool:
        return (self.properties & flag) != 0


# ---------------------------------------------------------------------------
# World flag → RuneLite type string mapping
# ---------------------------------------------------------------------------
_FLAG_TO_TYPE_STRING = {
    WorldFlag.MEMBERS:            "MEMBERS",
    WorldFlag.PVP:                "PVP",
    WorldFlag.BOUNTY:             "BOUNTY",
    WorldFlag.SKILL_TOTAL:        "SKILL_TOTAL",
    WorldFlag.HIGHRISK:           "HIGH_RISK",
    WorldFlag.LAST_MAN_STANDING:  "LAST_MAN_STANDING",
    WorldFlag.BETA_WORLD:         "NOSAVE_MODE",
    WorldFlag.DEADMAN:            "DEADMAN",
    WorldFlag.SEASONAL:           "FRESH_START_WORLD",
}


def _properties_to_type_strings(properties: int) -> list[str]:
    """Convert a WorldFlag bitfield to the list of type strings RuneLite expects."""
    return [name for flag, name in _FLAG_TO_TYPE_STRING.items() if properties & flag]


# ---------------------------------------------------------------------------
# World list (replaces WorldList.kt)
# ---------------------------------------------------------------------------
class WorldList:
    """Fetches, parses, and re-encodes the RS world list."""

    def __init__(self, worlds: list[World]):
        self.worlds = worlds
        self._by_localhost: dict[str, World] = {
            w.localhost_address: w for w in worlds
        }

    def encode_localized(self) -> bytes:
        """
        Encode the world list with localhost addresses replacing real hosts.
        This is what gets served to the client so it connects to the proxy.
        """
        return self.encode(localize=True)

    def encode(self, *, localize: bool = False) -> bytes:
        buf = PacketBuffer()
        # Reserve space for payload size
        size_pos = 0
        buf.p4(0)  # placeholder
        buf.p2(len(self.worlds))
        for w in self.worlds:
            buf.p2(w.id)
            buf.p4u(w.properties)
            buf.pjstr(w.localhost_address if localize else w.host)
            buf.pjstr(w.activity)
            buf.p1(w.location)
            buf.p2(w.population & 0xFFFF)
        # Patch the payload size
        data = bytearray(buf.to_bytes())
        payload_size = len(data) - 4
        struct.pack_into(">I", data, 0, payload_size)
        return bytes(data)

    def get_world_by_id(self, world_id: int) -> Optional[World]:
        for w in self.worlds:
            if w.id == world_id:
                return w
        return None

    @classmethod
    def create_private_server(
        cls,
        server_host: str = "127.0.0.1",
        world_id: int = 1,
        target_id: int = 1,
        world_name: str = "Private Server",
    ) -> "WorldList":
        """
        Create a synthetic world list for a private server.
        Use this when your server doesn't serve its own world list.
        """
        world = World(
            id=world_id,
            properties=WorldFlag.MEMBERS,  # no special flags 0 = non-members
            host=server_host,
            activity=world_name,
            location=0,
            population=0,
            target_id=target_id,
        )
        return cls([world])

    def to_runelite_json(self) -> dict:
        """Convert to the JSON format RuneLite expects at /worlds.js.

        RuneLite deserializes this as WorldResult { worlds: [World, ...] }
        where each World.types is a list of enum name strings like ["MEMBERS"].
        """
        return {
            "worlds": [
                {
                    "id": w.id,
                    "types": _properties_to_type_strings(w.properties),
                    "address": w.localhost_address,
                    "activity": w.activity,
                    "location": w.location,
                    "players": w.population,
                }
                for w in self.worlds
            ]
        }
