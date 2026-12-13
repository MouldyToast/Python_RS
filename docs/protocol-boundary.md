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

## Cache-backed regression follow-up

Baseline deb0a069. The 13 asset-worker errors came from two test methods
(one with 12 retired paths) creating CacheScenes without its cache ID.
The fixture now uses web.cache_transport.CACHE_ID. The nine integration
tests require a local cache. See web/README.md for discovery and overrides.

TSPS main 71d83f660199e1159454e4405ad0af3d6d1f9e1b is the reference for
OsrsClient root setup, Cs2Vm.queueTriggerOp, ChatOps, ClientOps and WidgetOps.
The Python_RS fixture uses revision 243 and OpenRS2 cache 2796.

- IF_OPENTOP 161 runs toplevel_init (901) before RUNCLIENTSCRIPT 876.
  On first login and settings resync, client_setup_onlogin resets varc 171
  (toplevel_panel) after the panel is visible. Keep the selected tab in sync,
  including Combat tab 0. The combat test sends 876 with both tabs selected.
- The CS2 interpreter now handles the timestamp, minimap, menu, string vector,
  NPC menu slot and widget colour operations reached during setup. Script 7190
  accesses loottools 650 before mounting. Load it for lookup only. Loot counts
  and queries use the TSPS empty tracker behavior. This adds no tracker UI.
- A restored inventory can expose Shift-click Drop as client op 1. Script 6014
  resolves enum 4303 and calls CC_TRIGGEROP (1928). Dispatch through the
  widget router after script execution, retaining the item and permission
  checks. The live login test checks item 385 in slot 3, widget 149:0, op 7
  and the resulting server inventory change.
- Server startup also exposed an import-order error in Construction. Import
  refs before resolving POH varbits so plugin registration can complete.

Final verification with the configured 2796 reference hashes and Chrome for
Testing 151.0.7922.34 ran 300 tests in 184 seconds with zero failures, errors
or skips. Live coverage included first login, combat logout delay, returning
Play and Escape, mobile bypass, inventory actions and scenery transitions.
That run exposed the inventory, equipment and consumable definitions
corrected below.

## Revision 243 startup definition fixes

TSPS main `71d83f660199e1159454e4405ad0af3d6d1f9e1b` was the code
reference. Runtime records were verified against OpenRS2 cache 2796.

- TSPS `OsrsClient` passes the inventory type loader to CS2. `ClientOps.INV_SIZE`
  uses the live container capacity when present and otherwise reads
  `InvType.size`. The packed records for 518–523, 539 and 540 all decode
  opcode 2 as size three. TSPS `GrandExchange.plugin.js` calls
  `refreshCollectionBox` from `openCollectionBox` and passes two payout
  positions to script 788. Python_RS now creates the three-slot containers
  through `get_inv` and uses the two payout positions for individual collect
  actions. Character slot rows still enforce bounds. Exchange-owned
  storage round-trips all three slots and accepts older two-slot records.
- TSPS `EquipmentStats.plugin.js` calls `update` after opening group 84.
  `render` writes attack speeds to children 52 and 53. The packed IF3
  widgets and `component.sym` confirm both targets. Script 7067 receives
  the tooltip layer at child 51. Child 54 belongs to the next-page control.
- TSPS `Food.plugin.js` handles item actions for configured food.
  `Cooking.plugin.js` uses the recipe that maps raw mystery meat (24782)
  to cooked mystery meat (24785). The Golem quest handles black mushroom
  (4620) as a quest item. The packed raw meat and mushroom records have
  no consume action. Removed both invalid food entries and retained the
  cooked item's existing Eat action and five-point heal.
