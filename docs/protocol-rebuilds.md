# Phase 5 — login and rebuilds

Baseline 48dbe7dd on rev243_WebGL_Protocol. Revision 243, cache 2796.
The session handshake, JS5 and observer masks remain separate.

## Ownership and order

GameServer sends the login rebuild after saved position selection and before
IF_OPENTOP. PlayerBuildAreaProcessor still decides when to rebuild and which
zone provider to use. A normal teleport resets zone and NPC tracking and loads
collision. An instance uses the region manager's zone copies. A ride freezes
the ordinary edge check. Login, visibility and post-tick preparation share
root_position so deck-local coordinates never replace the boat's root origin.
A mid-sail recentre stays between the root switch and NPC origin.

net/rebuild.py selects packets. net/rebuild_r243.py owns GPI, the zone bit
stream, the static footer and NPC base decoding. Boat and shipyard callers
prepare the deck payload once for reuse. The native client consumes the
login prefix and the browser bridge routes later rebuilds by active world.

| Packet | Wire |
| --- | --- |
| REBUILD_NORMAL_V3 (25) | Login prefixes 4,608 GPI bytes to the six-byte normal rebuild. Local position uses 30 bits. The other 2,046 slots use 18 bits each, skipping slot zero and self. |
| REBUILD_REGION_V2 (99) | Reload, zone centre, distinct source map-square count, then 4 × 13 × 13 zone templates. |
| REBUILD_WORLDENTITY_V2 (20) | Tile origin, distinct count, then four planes of templates sized by the world entity. |

Both template paths iterate plane, X, Z. A missing zone takes one zero bit.
A present zone takes a one bit followed by 26 bits including source plane
and rotation. The browser derives unique map squares in first-seen order.
Revision 243 ends at byte alignment. The previous instance encoder appended
16 bytes per map square. GameMapLoader.load_square still looks up cache
decryption keys by source X and Z. No key list is sent. Update the server
and browser together.

## Evidence

- OpenRune 599c8b77, api/net RspCycle.queueRebuildLogin, rebuildArea and flush.
  Python_RS retains its existing world area 0 and capture-based sailing order.
- RsProt e780c513, osrs-243 RebuildLoginV2, RebuildNormalV3Encoder,
  RebuildRegionV2Encoder, RebuildWorldEntityV2Encoder and encodeRegionV2.
  rsprox ff7f31d0 GameServerProt and RebuildRegionV2Decoder agree. All 83
  checked outbound names, IDs and sizes match both tables.
- TSPS 71d83f660199e1159454e4405ad0af3d6d1f9e1b, client/network/packet/ServerBinaryDecoder.ts
  and client/game/OsrsClient.ts. Its instance renderer consumes templates and
  the centre. Python_RS uses native 243 framing.
- Seed 243 comparisons across 50 cases per rebuild type matched all 200
  baseline payloads at extraction. After correction only the trailing instance
  key words were removed for these samples.
- Run `python -m unittest discover -s tests -p 'test_protocol*.py'` for 57
  passing tests. test_protocol_rebuild covers login registry packing, first
  observer order with a simulated boarding hook, teleport, mid-sail, sparse
  and empty templates, signed cache keys, rectangular decks and Node decoding.
  All 14 browser tick tests passed. Full discovery ran 273 tests with the
  same 13 CacheScenes.cache_metadata errors and nine skips as the baseline.
  Live DAT2 login, sailing and capture replay remain unverified.

## Next

Phase 6 begins with observer ownership in net/player_info.py, api/npc/npc_info.py
and net/worldentity_info.py. Compare two observers before extracting a mask.
Preserve per-observer visibility, pending updates and cleanup after all sends.
