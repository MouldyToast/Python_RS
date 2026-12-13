# Phase 7 — revision 243 protocol boundary

Baseline fd819fb71b5552fc4318e8e4c0b3c7e82fd12bf5 on rev243_WebGL_Protocol.
The migration changes ownership. No game packet layout, opcode, cache symbol
or renderer behavior changed. A layout-only update now targets net and the
corresponding protocol fixtures. Zero gameplay files changed for a new layout.

## Audit

Run from the repository root. The first search returned 31 matching lines in
16 files at baseline, including one documentation example. Both searches now
return no matches. The AST check in tests/test_protocol_boundary.py enforces
the import and framing boundary for gameplay and the server.

```sh
git grep -nE 'from net.*_r243|from net.packet_(buffer|framing)|\.send_raw\(|\bJagBuf\(' -- api content engine game_server.py tools
git grep -nE '\b(build_if_[a-z_0-9]+|_build_update_stat|_build_runclientscript|_build_message_game)\b' -- '*.py'
python -m unittest discover -s tests -p 'test_protocol*.py'
python -m unittest discover -s tests -v
```

| Path | Owner and reason |
| --- | --- |
| Input | net/protocol.py binds streams, core input names and plugin decoders. The input queue retains bounded payloads until the input phase so handling sees the correct game state. Interaction, movement, interface, core and plugin precedence stays unchanged. |
| SET_HEADING | Client opcode 13, fixed one byte. net/input_codecs.py reads g1Alt3. The sailing handler rejects missing or out-of-range headings and checks helm and navigation state before applying the angle. |
| Output | net/session_output.py frames once through PacketWriter. The login process chooses an ordered byte accumulator or a streaming sink, including subscriber writes. Login and post-tick processes write complete actor batches and control commit timing. Bot output is a null sink. |
| Interfaces and scripts | Removed 25 build_if helpers, three output builders and redundant decoder exports. Tests and tools call active net bindings. InterfaceState still owns mount permissions and combined IDs for component lookups. |
| Sailing | net/worldentity_codecs.py builds rider and display ADDs with priority 2 and the explicit display removal. Gameplay supplies pose, type and size. net/worldentity_info.py owns observer slots and deltas. |
| Chat and diagnostics | net/social_codecs.py splits long messages. net/zone_codecs.py checks literal diagnostic SOUND_AREA bytes against the server catalogue and computes log windows. The command chooses the destination and reports errors. |

## Separate formats and exceptions

- game_server.py owns connection selection, JS5 archive/group requests, login
  and reconnect negotiation, seed exchange and login response fields. The
  game stream starts at net.protocol.game_streams. net/packet_framing.py
  owns game packet length classes, ISAAC progression and stream reassembly.
- api/cache/cache_store.py owns DAT2 and archive reads. engine/game NPC and
  object type decoders, varbits, npc_world spawn data and engine/map/map_loader.py
  own cache or spawn records. Password hashing uses random salt bytes.
- net/world_list.py uses PacketBuffer for the separate world-list response.
  net/native_client_r243.py and net/client_encoders.py own the native endpoint.
  net/browser_server.py translates native events. net/browser_gateway.py owns
  the separate binary WebSocket envelope. web/export_scene.py handles scene
  asset data. Browser tests and profilers can inspect payloads as consumers.
- Test fixtures deliberately use raw bytes and revision-specific codecs for
  independent vectors, malformed inputs and decoder checks. Production tools
  now use net/rebuild.py for normal and instance rebuilds.

## Evidence and limits

RSProt e780c51 and rsprox ff7f31d revision 243 SetHeadingDecoder both read
g1Alt3. OpenRune 599c8b7 MessageConsumerProvider is the dispatch reference.
TSPS 71d83f660199e1159454e4405ad0af3d6d1f9e1b HelmSteering and OsrsClient
call outgoing/movement.sendSetHeading. ClientBinaryEncoder.encodeSetHeading
writes a plain masked byte in that separate protocol. Python_RS has no
browser heading producer in this slice. Preserve the native transform.

82 protocol tests passed including heading vectors, duplicate registration,
fragmented input, buffered and immediate output, local boat vectors, sound
validation and word splitting. Full discovery ran 298 tests with the same
13 CacheScenes.cache_metadata errors and nine skips as the 292-test baseline.
Cache 2796 was unavailable for live gameplay and capture replay. The audit
does not establish coverage for unimplemented packets.
