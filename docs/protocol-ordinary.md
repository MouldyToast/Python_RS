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

## Player output and music

Starting at 72dec188, net/player_codecs.py owns stat updates, run energy
and weight, player options, world interaction modes, operation visibility,
minimap state, hint arrow and animation resets, map flag reset and exchange
slots. net/effect_codecs.py owns song, stop and jingle payloads. Callers
retain XP conversion, energy clamping, login order, offer state, world
selection and music repeat suppression.

All 51 outbound definitions across the five codec modules match both
references above. UPDATE_RUNENERGY_V2 (14) and UPDATE_STOCKMARKET_SLOT
(56) now use the reference names. The opcode size table is unchanged.
OpenRune 599c8b77 and TSPS 96b345bed5c3f86cdd2b278d8abd5cacd8ceebed
were the reference snapshots. Browser handling is unchanged. The binary
decoder handles stats, player options and selected visibility flags.
Energy, music and exchange behavior still need browser coverage.

Five synthetic tests in test_protocol_player_output cover packet bytes and
caller behavior. All 37 focused protocol tests passed. Discovery ran 253
tests with the same 13 asset-worker errors and nine skips as the baseline.
No live cache session or capture replay was available.

## Map, public chat and command inputs

From 4ebb91ad, net/input_codecs.py decodes CLICKWORLDMAP (8, 4),
TELEPORT (35, 9), MESSAGE_PUBLIC (20, variable byte) and CLIENT_CHEAT
(91, variable byte). Names and sizes match the same RsProt and rsprox
snapshots above. The map plugin receives decoded messages through the
registry. Bounds, plane selection, repeat suppression and the teleport
switch stay in content. Python_RS retains packet levels by default where
OpenRune uses the current level for map clicks.

Chat decoding separates the optional colour pattern and clan trailer from
Huffman text. Incomplete headers and missing compressed text are ignored.
The input phase still echoes through PLAYER_INFO and skips autocomplete.
The browser relay and native producer are unchanged (TSPS 96b345be).
The browser sends public type 0 only. Clan trailer coverage is synthetic.

Five tests exercise the registry, native producer and input dispatcher
using an eight-bit test Huffman table. All 42 protocol tests passed.
Full discovery ran 258 tests with the same 13 asset-worker errors and nine skips.

## Interface output and client scripts

Baseline e5da4bd1. Compared the revision 243 RsProt outgoing/codec/interfaces
encoders and misc/player/RunClientScriptEncoder with the Python builders.
All 77 outbound names, opcodes and sizes checked across the migrated families
match the rsprox and RsProt snapshots above. This includes all 24 IF packets,
TRIGGER_ONDIALOGABORT and RUNCLIENTSCRIPT.

The 22 remaining IF builders and dialog abort now belong to net/interface_output.py.
Open-sub and event masks retain the Phase 2 bindings. InterfaceState, modal
order and event grants remain with the API. Gameplay, login and content send
packet pairs. The old payload helpers delegate for tools and tests.
Seed 243 comparisons of 100 samples per moved builder matched before the
layout corrections. After correction, differences were confined to active
NPC heads, model V2, colour, angle, scroll position, rotation speed, inventory
clear and all four player model setters. Resync also accepts unsigned mask
halves and combined IDs with bit 31 set.

net/script_codecs.py writes the descriptor in argument order and values in
reverse. Use ScriptLong for signed 64-bit arguments and ScriptStrings() for
an empty string array. Empty lists default to integer arrays. W uses signed
zigzag elements and X uses terminated strings. The existing scalar format
matched 1,000 seeded comparisons. TSPS 96b345bed5c3f86cdd2b278d8abd5cacd8ceebed
client/network/packet/ServerBinaryDecoder.ts readScriptArg supplies the value
semantics. Python_RS decodes native 243 descriptors into bigint and JS arrays
for OsrsClient.runClientScript and Cs2Vm. The existing script allowlist and
browser relay coverage remain unchanged. Only top, open/close sub, text and
events are currently relayed as IF packets. Further widget behavior is open.

test_protocol_interface_output checks all IF layouts and dialog abort.
test_protocol_scripts covers signed boundaries, malformed arguments, arrays
and a Node decoder round trip. All 46 protocol tests passed. Full discovery
ran 262 tests with the same 13 CacheScenes.cache_metadata errors and nine
skips. A live cache session and capture replay remain unverified.

## Logout, tick end and sailing context

Baseline fd952af6. net/session_codecs.py owns LOGOUT (85, empty),
SERVER_TICK_END (23, empty) and SET_ACTIVE_WORLD_V2 (116, big-endian
unsigned world index and one level byte). Root is index zero. All 80
migrated outbound definitions checked against both snapshots above match.
See RsProt outgoing/codec LogoutEncoder, ServerTickEndEncoder and
SetActiveWorldV2Encoder, and WorldEntityInfo.ROOT_WORLD.

The logout tab retains the two button handlers, 16-tick combat check and
send-before-queue order. TSPS 96b345bed5c3f86cdd2b278d8abd5cacd8ceebed
Player.ts uses the same threshold. PlayerPostTickProcess ends live ticks
after zone output. Standalone batches still default to a trailing tick end.
boat_scene restores the ride's root level after deck updates. player_info
retains one-shot embark and observer ordering, including a single final
root restore across chained observer events. browser_server uses the shared
world decoder. Its tick and logout handling and browser_gateway are unchanged.

Four test_protocol_session cases passed before and after extraction.
Seed 243 comparisons against fd952af6 matched all 1,000 synthetic framed
tick batches and pending state using paired continuous ISAAC streams.
Cases covered root, embark, observer sections and events with and without
tick end. All 50 focused tests passed. Discovery ran 266 tests with the
same 13 CacheScenes.cache_metadata errors and nine skips, including passing
browser deck isolation, root NPC origin and live cycle order tests.
Live cache and capture replay remain unverified.

## Remaining review

The remaining direct ServerProt references in api, content and engine are
build-area rebuilds (Phase 5) and NPC info (Phase 6). Review browser gaps for
camera, enclosed area sound, social lists, PMs and interface updates separately.
