# Phase 6 — observer updates

Baseline 854d035c on rev243_WebGL_Protocol. Revision 243, cache 2796.
This slice covers player and NPC combat masks, NPC packets and world entities.

## Ownership

| Owner | State and timing |
| --- | --- |
| engine/game/npc_world.py | NpcUpdateSnapshot freezes zone membership, movement and one-shot blocks before live NPC cleanup. All observers read the same snapshot. |
| api/npc/npc_info.py | Each NpcInfoState chooses visible slots, walk directions, removals, teleport re-adds and combat target changes. Commit slot order and targets after successful encoding. |
| net/npc_codecs.py | Select small or large from add deltas. Write movement bits, variable-width type IDs, terminator, mask extensions and ordered blocks. Deck HP NPCs use entity-local large adds. |
| net/actor_codecs.py | Share hitmark fields and static bar fields. NPCs use raw counts and hits first. Players use p1Alt3 counts and bars first. |
| net/player_info.py | Each observer owns resolution and stationary passes. Each actor prepares tick, persistent and first-add buffers. Clear pending data after all observers, with the initial login tick handled separately. |
| net/worldentity_info.py | Per-session membership, prior positions, rebuilt slots and pending selection. A successful encoding commits the new baseline. Rider and observer deck sections retain their original order. |
| net/worldentity_codecs.py | WORLDENTITY_INFO_V7 movement and addition bytes, plus membership and deck dimensions for the browser bridge. |

Two failure tests reproduced premature state changes. An invalid smart value
left an NPC marked as added. A failed world packet consumed a pending add
or advanced its pose. Retrying the individual encoder now uses the prior
baseline. This does not roll back a whole tick or a failed socket write.

## Evidence

- OpenRune 599c8b77 RspCycle, RspAvatarSync and RspNpcInfo. Python_RS retains
  its existing hit tuples and static bars. Source-specific hit variants and
  interpolated headbars are outside this extraction.
- RsProt e780c513 PlayerHitEncoder, PlayerHeadbarEncoder, NpcHitmarkEncoder,
  NpcHeadbarEncoder, NpcInfo and WorldEntityInfo. rsprox ff7f31d0 NpcInfoClient
  and GameServerProt. Opcode 32 is PLAYER_INFO_V2. All 88 checked definitions
  agree on name, opcode and size. No size table changes.
- TSPS 71d83f660199e1159454e4405ad0af3d6d1f9e1b client/game/sync/NpcUpdateDecoder.ts
  is the browser behavior reference. Native masks follow revision 243.
  Browser behavior is unchanged. Existing Node tests cover two observers,
  prepared snapshots after cleanup, slot reuse, exact movement and deck isolation.
- Seed 243, two observers across 500 ticks. All 1,000 NPC payloads, packet
  choices, slot lists and combat target maps matched the baseline.
  The new test_protocol_observers exercises three- and four-byte extension
  flags, smart boundaries, empty updates, cleanup, retries and boat re-entry.
- 62 protocol tests passed. Full discovery ran 278 with the same 13
  CacheScenes.cache_metadata errors and nine cache-dependent skips.
  Live cache gameplay and capture replay remain unverified.

## Continue Phase 6

Next extract the remaining player masks one family at a time. Compare local,
first-add and ongoing observer buffers. Then cover all four resolution passes,
player slot reuse and failure during player encoding before moving the writer.
Check world reallocation within a single tick and downstream failure after
individual packets have succeeded. Keep cleanup and cipher ordering explicit.
