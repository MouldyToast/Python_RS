# Phase 4 — ordinary messages

Continue only on rev243_WebGL_Protocol. Phase 3 baseline 69946de9. Revision
243, cache 2796, Python 3.12.16, Node 24.24.0. Local DAT2 unavailable.

## Verified families

| Owner | Wire responsibility | Gameplay responsibility |
|---|---|---|
| net/state_codecs.py | VARP_RESET, SMALL/LARGE and inventory full, partial, stop | PlayerVarps retains first-write order and latest values. Inv retains modified slots, resync and restart decisions. |
| net/effect_codecs.py | Synth sound, camera move, look, shake, reset, unlock, projectiles and map, NPC and player effects | Observer visibility, relative map coordinates, player and NPC slot selection stay with senders. |
| net/zone_codecs.py | Full, partial and enclosed headers, loc changes, delete, animation, map animation, area sound and ground item add/delete | Root and boat origins, zone grouping, replay, cleanup and observer order stay in the engine and sailing callers. |
| net/social_codecs.py and net/protocol.py | Friends, ignores, public/trade and private filters, private messages, echoes and game messages | Social state, persistence, online checks, ignore policy, counter and delivery order stay in content. |

Compared all 34 outbound and six inbound names, opcodes and sizes with
GameServerProt and GameClientProt in rsprox ff7f31d0ab2bb50f6d17955cbf714ef71923eafa
and RsProt e780c51395c4ef7dc648662b57507f72c87124d7. Eight renamed server
symbols include LOC_ADD_CHANGE_V3 (4, 16-bit IDs), LOC_ADD_CHANGE_V4 (43,
24-bit IDs), three zone headers with V2 suffixes, PROJANIM_SPECIFIC_V5 and
both actor spot animations with V2 suffixes. Server size table unchanged.
OpenRune 599c8b77b8c9ad8965535d91b90a00c35521a8e5 VarpSync and UpdateInventory
inform ownership. Full snapshots preserve Python_RS capacity.

## Browser correction and checks

TSPS main 96b345bed5c3f86cdd2b278d8abd5cacd8ceebed ServerBinaryDecoder →
OsrsClient → game/sync/InventoryStopTransmit. The bridge previously dropped
opcode 67. The JS decoder now reads the little-endian ID, clears the cached
slots in place, preserves capacity, discards stale backpack predictions and
selection, and marks the low 15-bit ID for widget notification even if unknown.
The existing ordered UI queue applies this before later snapshots.

test_protocol_state and test_protocol_social cover ten cases, including a
relay through Node, boundary counts, forced zero, repeated writes, camera order,
nested sound, ground items, entity zone grouping, social login and PM echo.
Private text uses a test codec. Seed 243 comparisons matched 4,000 baseline
results across varps, three inventory operations, two zone headers and two
social entry formats. Discovery ran 248 tests with the same 13 asset worker
CacheScenes.cache_metadata errors and nine cache-dependent skips. Live
gameplay and capture replay remain unverified.

## Next Phase 4 work

Audit remaining direct sends and registry inputs by family. Start with
UPDATE_STAT_V2, UPDATE_RUNENERGY, MIDI and interaction mode, then trading,
world map input, public chat and remaining interface and script helpers.
Review native browser coverage separately. Camera, enclosed area sound and
social lists/PMs lack complete browser handling. Preserve the distinction
between changing a wire layout and introducing new client behavior. Keep
login/rebuild and observer changes for their own phases.
