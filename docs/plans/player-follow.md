# Player Follow

## Checkpoints

- [x] **1. Movement history and player following.** Movement records the last
  vacated tile. Input freezes it before player main. `process_follow` replaces
  the click-time and per-tick rectangle chase with the
  [TSPS trail and free-side fallback](../reference/player-follow.md#comparisons-and-controls).
  The [three-player tests](../../tests/test_player_follow.py) agree in both
  orders and when order alternates. Spells, NPCs and scenery keep their own
  approach rules.
- [x] **2. Player facing.** [PlayerInfoState](../../net/player_info.py) retains
  the TSPS interaction index. Native FACE and browser rotation distinguish
  a player from an NPC sharing the slot. Shared cleanup replaces direct
  target clears. [Observer tests](../../tests/test_protocol_players.py)
  cover first appearance, replacement and release. Explicit NPC re-facing
  remains available. See [client controls](../reference/player-follow.md#player-facing).
- [ ] **3. Interaction lifecycle.** Compare Ctrl overrides, leader teleport
  cancellation, visibility, delay and action replacement with TSPS. Preserve
  identity, life, readiness, area and plane checks.

## Next checkpoint

Stage 3 is unstarted. Begin at
[InteractionDispatcher._handle_player](../../engine/interact/interaction_dispatcher.py)
and trace the decoded Ctrl flag through initial Follow and subsequent routes.
Compare [TSPS MovementQueue](https://github.com/RSPSApp/tsps/blob/d31fb6caddb8518b9cc27f9db02ecddbb388ac49/server/src/main/typescript/elvarg/game/model/movement/MovementQueue.ts)
and its [Follow tests](https://github.com/RSPSApp/tsps/blob/d31fb6caddb8518b9cc27f9db02ecddbb388ac49/server/tests/player-follow.test.cjs).
Check both run-toggle states, short same-plane leader jumps, range loss
versus logout, delayed movement and replacement by unavailable options.
Keep the initial visibility check separate from established Follow.
Recheck movement and facing together on both clients.
