# Player Follow

## Checkpoints

- [x] **1. Movement history and player following.** Movement records the last
  vacated tile. Input freezes it before player main. `process_follow` replaces
  the click-time and per-tick rectangle chase with the
  [TSPS trail and free-side fallback](../reference/player-follow.md#comparisons-and-controls).
  The [three-player tests](../../tests/test_player_follow.py) agree in both
  orders and when order alternates. Spells, NPCs and scenery keep their own
  approach rules.
- [ ] **2. Player facing.** Carry the target kind and index through native
  and browser updates, including first appearance and reset.
- [ ] **3. Interaction lifecycle.** Compare Ctrl overrides, leader teleport
  cancellation, visibility, delay and action replacement with TSPS. Preserve
  identity, life, readiness, area and plane checks.

## Next checkpoint

Stage 2 is unstarted. Begin at [encode_face](../../net/player_masks.py).
Compare the NPC-only encoder with revision 243 ActorFacing.decode
(`br.at(ILzd;I)V`, player type 2) and the interaction target in
[TSPS MovementQueue](https://github.com/RSPSApp/tsps/blob/d31fb6caddb8518b9cc27f9db02ecddbb388ac49/server/src/main/typescript/elvarg/game/model/movement/MovementQueue.ts).
Trace the local, remote and first-add masks and
[browser rotation](../../web/game/movement/PlayerMovementSync.js).
Check a player and NPC sharing an index, late observers, replacement and
reset in both clients. Keep the Stage 1 movement controls green.
