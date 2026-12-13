# Phase 6 — observer updates

Baseline 854d035c on rev243_WebGL_Protocol. Revision 243, cache 2796.
This slice covers player and NPC combat masks, NPC packets and world entities.

## Ownership

| Owner | State and timing |
| --- | --- |
| engine/game/npc_world.py | NpcUpdateSnapshot freezes zone membership, movement and one-shot blocks before live NPC cleanup. All observers read the same snapshot. |
| api/npc/npc_info.py | Each NpcInfoState chooses visible slots, walk directions, removals, teleport re-adds and combat target changes. Commit slot order and targets after the actor batch write. |
| net/npc_codecs.py | Select small or large from add deltas. Write movement bits, variable-width type IDs, terminator, mask extensions and ordered blocks. Deck HP NPCs use entity-local large adds. |
| net/actor_codecs.py | Share hitmark fields and static bar fields. NPCs use raw counts and hits first. Players use p1Alt3 counts and bars first. |
| net/player_info.py | Each observer owns resolution and stationary passes. Each actor prepares tick, persistent and first-add buffers. Clear pending data after all observers, with the initial login tick handled separately. |
| net/worldentity_info.py | Per-session membership, prior positions, rebuilt slots and pending selection. The actor batch write commits the new baseline. Rider and observer deck sections retain their original order. |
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

## Phase 6 player updates

Compared against Python_RS 7f8c8f63, RSProt e780c513 revision 243
PlayerInfo and extended info encoders, and rsprox ff7f31d0 PlayerInfoClient.

- net/player_masks.py owns the supported appearance, facing, sequence, chat,
  speed, exact movement and combat block layout. Exact movement alone now
  triggers a local update. Cleanup retains only persistent first-add data.
- net/player_resolution.py stages high active, high stationary, low stationary
  and low active passes. Each pass ends on a byte boundary. Slot generations
  force removal of a replaced occupant before a fresh add on the next tick.
- Preparation restores the last snapshot on error. Live preparation errors
  queue logout and exclude that player from other observers. The tick builder
  validates all packet lengths before framing and commits player delivery
  state and deck queues after framing. A corrected batch can be rebuilt before
  framing starts. Never replay after cipher consumption or socket failure.
- Seed 243 across seven players and 100 ticks matched all 700 baseline frames,
  visibility sets, stationary flags and prepared mask buffers. Nine regression
  tests in test_protocol_players cover wire bytes, reuse and recovery.
  All 71 protocol tests passed. Full discovery ran 287 with the same 13
  CacheScenes.cache_metadata errors and nine skips. Live gameplay and capture
  replay remain unverified.

## Phase 6 world entity reuse and delivery

Compared with 10a04915. Each live boat has a unique allocation token. Replacing
a visible slot emits a removal in the original slot followed by a fresh ADD,
deck rebuild and snapshot. The new boat remains visible to passengers and
observers. Re-selection discards events from the old deck. Reboarding checks
the allocation before adopting an existing scene.

The login and cycle writers stage observer changes until writer.write accepts
the actor batch. NPC order and targets, world slots and poses, player state
and deck queues advance together. Standalone calls still commit immediately.
A bad size leaves the cipher untouched. The live failure path queues logout.
A socket failure after framing cannot rewind ISAAC. Zone output and the
tick marker follow the accepted actor batch. Failure there ends the session.
Acceptance by the transport does not confirm delivery to the client.

Five additional tests cover two observers, replacement during selection,
embark and count trim, late validation errors, broken pipes and zone failure.
Login-aboard coverage also checks the starting pose. All 76 protocol tests
passed. Full discovery ran 292 with the same 13 cache metadata errors and
nine skips. Live sailing and capture replay remain unverified.
