"""Revision 243 world-entity interaction and membership codecs."""
from struct import Struct

from net.packet_framing import JagBuf, byte_sub
from net.protocol_defs_r243 import ClientProt


# Appended option 6 is Examine by config ID in revision 243. The five
# interaction choices address a live entity index.
_OPTIONS = {
    1: (ClientProt.OPWORLDENTITY1, ("index", "alt1"), ("ctrl", "")),
    2: (ClientProt.OPWORLDENTITY2, ("index", "alt2"), ("ctrl", "alt2")),
    3: (ClientProt.OPWORLDENTITY3, ("index", ""), ("ctrl", "")),
    4: (ClientProt.OPWORLDENTITY4, ("index", "alt1"), ("ctrl", "alt3")),
    5: (ClientProt.OPWORLDENTITY5, ("ctrl", "alt2"), ("index", "alt1")),
}
WORLD_ENTITY_OPTIONS = tuple(prot for prot, *_ in _OPTIONS.values())


def encode_world_entity_option(op, index):
    prot, *fields = _OPTIONS[op]
    buf = JagBuf(capacity=3)
    for name, transform in fields:
        method = "p2" if name == "index" else "p1"
        getattr(buf, f"{method}_{transform}" if transform else method)(index if name == "index" else 0)
    return prot, buf.to_bytes()


def decode_world_entity_option(op, payload):
    if len(payload) != 3:
        return None
    _, *fields = _OPTIONS[op]
    buf = JagBuf(payload)
    for name, transform in fields:
        method = "g2" if name == "index" else "g1"
        value = getattr(buf, f"{method}_{transform}" if transform else method)()
        if name == "index":
            index = value
    return index


def _run_length_width(value):
    if value == 0:
        return 0
    if -128 <= value <= 127:
        return 1
    if -32768 <= value <= 32767:
        return 2
    return 3


def _p_angled_coord_fine(buf, x, y, z, angle):
    """Port of rsprot encodeAngledCoordFine."""
    wx = _run_length_width(x); wy = _run_length_width(y)
    wz = _run_length_width(z); wa = _run_length_width(angle)
    buf.p1(wx | (wy << 2) | (wz << 4) | (wa << 6))
    for w, v in ((wx, x), (wy, y), (wz, z), (wa, angle)):
        if w == 1:
            buf.p1(v & 0xFF)
        elif w == 2:
            buf.p2(v & 0xFFFF)
        elif w == 3:
            buf.p4(v)


def encode_worldentity_info(highres, adds, build_zone_x, build_zone_z):
    """WORLDENTITY_INFO_V7 payload.

    highres: tracked entities, each {"op": 1|2|3, "dx","dy","dz","dangle"}.
    adds: new entities, each {"index","type_id","size_x","size_z",
          "priority","fine_x","fine_z","level","angle"}.
    build_zone_x/z: observer's build-area zone origin.
    """
    buf = JagBuf(capacity=64 + 24 * (len(highres) + len(adds)))
    buf.p1(len(highres))
    for e in highres:
        op = e["op"]
        buf.p1(op)
        if op == 0:
            # Removal — rsprot processHighResolution writes the bare
            # opcode byte ONLY: no coords, no ext-info flag. (SL1
            # removes via count-trim — transmitting count < what the
            # client knows drops the tail — but keep op-0 correct for
            # future mid-list removals.)
            continue
        if op != 1:
            _p_angled_coord_fine(buf, e.get("dx", 0), e.get("dy", 0),
                                 e.get("dz", 0), e.get("dangle", 0))
        buf.p1(0)  # ext-info flag: none
    fx_off = build_zone_x << 10
    fz_off = build_zone_z << 10
    for a in adds:
        buf.p2(a["index"])
        packed_size = ((a["size_x"] & 0xF) << 4) | (a["size_z"] & 0xF)
        buf.p1(a["priority"])
        buf.p1_alt3(0)  # extended info flags
        buf.p2(a["type_id"])
        buf.p1_alt3(packed_size)
        # Second component = FINE HEIGHT (vestigial since rev 226 —
        # the client uses ground height), NOT the plane: rsprot
        # passes currentCoordFine.y, which updateCoord() pins to 0.
        # The level is never in this packet. a["level"] is always 0
        # for the raft, so bytes are identical; never pass a nonzero
        # plane here.
        _p_angled_coord_fine(buf, a["fine_x"] - fx_off, a["level"],
                             a["fine_z"] - fz_off, a["angle"])
    return buf.to_bytes()


# WorldView.updateWorldEntities (ix.ao) reads an unsigned view, skips
# priority here, then reads transformed flags, signed config and packed size.
_VIEW_ADD = Struct(">HxBhB")


def _after_coord(payload, pos):
    widths = payload[pos]
    return pos + 1 + sum((0, 1, 2, 4)[(widths >> shift) & 3]
                         for shift in (0, 2, 4, 6))


def _after_extensions(payload, pos, flags):
    if flags & ~3:
        raise ValueError("Unsupported world entity extended update")
    # Bit 0 carries a transformed byte. Bit 1 carries a short and byte.
    end = pos + (flags & 1) + (3 if flags & 2 else 0)
    if end > len(payload):
        raise ValueError("Truncated WORLDENTITY_INFO")
    return end


def tracked_world_views(payload, previous):
    """Read membership, boat types and deck dimensions from WORLDENTITY_INFO_V7."""
    count = payload[0]
    if count > len(previous):
        raise ValueError("WORLDENTITY_INFO high-resolution count exceeds tracked views")
    retained = {}
    pos = 1
    for view, deck in list(previous.items())[:count]:
        op = payload[pos]
        pos += 1
        if op == 0:
            continue
        if op != 1:
            pos = _after_coord(payload, pos)
        pos = _after_extensions(payload, pos + 1, payload[pos])
        retained[view] = deck
    while pos < len(payload):
        if pos + _VIEW_ADD.size > len(payload):
            raise IndexError("Truncated WORLDENTITY_INFO add")
        view, flags, type_id, packed_size = _VIEW_ADD.unpack_from(payload, pos)
        size = byte_sub(packed_size)
        pos = _after_coord(payload, pos + _VIEW_ADD.size)
        pos = _after_extensions(payload, pos, byte_sub(flags))
        retained[view] = (type_id, size >> 4, size & 15)
    return retained


def add_local_boat(index, type_id, size_x, size_z, fine_x, fine_z, level, angle,
                   center_x, center_z):
    """Rider and shipyard ADDs share priority and build-zone offsets."""
    entry = dict(index=index, type_id=type_id, size_x=size_x, size_z=size_z,
                 priority=2, fine_x=fine_x, fine_z=fine_z, level=level, angle=angle)
    return encode_worldentity_info([], [entry], (center_x >> 3) - 6, (center_z >> 3) - 6)


def remove_shipyard_boat():
    """Explicit removal of the single display slot."""
    return encode_worldentity_info([{"op": 0}], [], 0, 0)
