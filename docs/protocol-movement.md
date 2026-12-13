# Movement input boundary

Baseline a53483839f21a0ab53ffb1f7bb7ef8ee707ba651 on rev243_WebGL, Python 3.12.16,
unittest, cryptography 50.0.0, numpy 2.3.5, Pillow 13.0.0. web/game-cache.json
selects 243/2796. No local DAT2 or live capture. Baseline discovery ran 216
tests with nine skips and 13 test_web_asset_workers errors (CacheScenes.cache_metadata).
All five test_protocol_movement cases passed before extraction.

## Incoming packets

| rsprox name | opcode | length | producer | acceptance |
|---|---|---|---|---|
| MOVE_GAMECLICK | 47 | VAR_BYTE | web/network/serverConnection/outgoing/movement.js walk JSON via net/browser_server.py to NativeClientR243.move_gameclick and PacketWriter | first five bytes, ignore extras |
| MOVE_MINIMAPCLICK | 100 | VAR_BYTE | external native input only, no separate browser encoder found | same prefix, ignore even malformed telemetry |

game_server.py installs PacketReader. PlayerInputProcess queues decoded frames
and checks interaction ownership first. A delay or helm clears the flag even
on empty input. Otherwise short payloads do nothing. Valid clicks clear pending
action, cancel combat, empty retaliation, reset face, set a client route and
invert running only for key 1. The next route resets the override. Log the
original packet identity. Preserve this order during extraction.

Synthetic vectors use GameClientProtId, variable sizes and MoveGameClickDecoder
and MoveMinimapClickDecoder in RsProt e780c51395c4ef7dc648662b57507f72c87124d7
and rsprox ff7f31d0ab2bb50f6d17955cbf714ef71923eafa (243). Read g2, g2Alt3,
g1Alt1. The full minimap example adds dimensions, angle, 57/0/0/89,
fine X/Z and 63. RsProt validates checkpoints. Python_RS intentionally retains
its existing tolerance pending native captures. OpenRune 599c8b77b8c9ad8965535d91b90a00c35521a8e5
MessageConsumerProvider registers separate handlers consuming x/z/keyCombination.
TSPS main 96b345bed5c3f86cdd2b278d8abd5cacd8ceebed OsrsClient creates
and queues a seven-byte opcode 16 via ClientPacketId. Its layout differs from 243.

## Remaining inventory

Keep stream and cipher ownership in packet_framing. Follow player_output
interfaces and ui_api next, then interaction_dispatcher and packet_handler_registry.
Direct sends remain in content, zones, stats and sailing. Login, instance and
build-area processing use rebuilds. player_info, npc_info and worldentity_info
own observer data. Review browser_server and native_client_r243 for each family.
Exclude cache_store, map decoding and non-game transport from game packet work.

## Extraction result

net/protocol.py now owns both bindings, prefix decoding and game-click encoding.
net/messages.py supplies immutable values. PlayerInputProcess keeps the gate
and gameplay effects. NativeClientR243 keeps coordinate validation and writes.
Seven focused tests passed. Simulating key-first input required zero gameplay
file edits. Discovery ran 223 tests with the same error cases, causes and skips.
Live browser verification and independent captured traffic remain open.
The outbound interface slice is recorded in [protocol-interfaces.md](protocol-interfaces.md).
