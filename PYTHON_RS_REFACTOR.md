# Python_RS refactor

[AGENTS.md](AGENTS.md#eight-objectives) defines the eight objectives.
This file holds the scope, reference pin and next action.

## Current checkpoint

Full refactor of `api/instances/` and related API and engine responsibilities.
Complete. All three steps implemented and verified.
Raid features remain paused. Reviewed Python_RS `e84b7508cedacd96a1b3b47976fd638aa2f395d7`
against the verified OpenRune pin below. Mapping and comparison complete before
implementation. All 15 package files covered including the empty initializer.

### Ownership map and comparison at the reviewed revision

- Discovery and entry. GameServer initializes regions, NpcWorld and the manager
  before plugin startup. InstanceScript binds loc operations through EventBus.
  KBD uses public entry, peek and instance_menus dialogue (create, edit, name,
  code, rejoin). Jad and ToA select private or party entry, Vorkath waits for
  interruptible movement and Zulrah starts after movement. All converge on
  complete_instance_entry, telejump then finalize_entry and the join event.
  Like KingBlackDragonInstance and AraxxorInstance using InstanceScript,
  keep content transitions separate. Keep dialogue validation, inventory
  recheck after start, delayed charge and rollback on slot or funds failure.
  Unlike other plugins KBD embeds its settings in instance_settings. Move
  the row to its script and keep the common registry, no DB or second menu.
- Session and controller. InstanceManager owns allocation, access, owner and
  player indexes, start/join/leave/end events and due work. InstanceSession
  owns ACTIVE, empty reclaim, grace and public reset. Controller main drains
  after NPC simulation before player main, then reconciles bounds, warns
  and expires. Keep that order over OpenRune InstanceTickScript late cycle.
  Logout saves exit coordinates, login guards abandoned space. Vorkath uses
  death removal, ToA overrides death, other exits reconcile after movement.
  Preserve those differences from InstanceDeathCleanupHook. Leave also
  reaches consumables and raid HUD. Keep scoped callbacks, including Jad
  wave invalidation and ToA room checks, distinct from encounter close.
- Regions. instance_region owns reservation, square and rotated zoned copies,
  collision, map indexes, LocWorld events, rollback and release. Session.region
  already identifies a copy. OpenRune InstanceManager supports reverse region
  queries that have no Python caller. Python duplicates both directions on
  allocate, swap and destroy. RegionRegistry unregister validates identity
  and clears zones. Python ground_obj.clear_area covers live and delayed drops
  but only Vorkath and boat teardown call it. Other slots can inherit loot.
  Retain separate copy algorithms (raw flags versus rebuilt directional locs).
  Keep zone_copy_at for build area and inverse area lookup, multiway and
  combat checks, climb links, world map and rider interaction/browser guards.
  Debug inst/free, construction and sailing allocate outside boss sessions.
- Independent scenes. Construction and boat_scene allocate zoned copies,
  shipyard previews replace/free them. Retain placement_edit optimistic
  identity and value checks, world_entity_scene type/layout checks for live,
  static, deck entry and preview, and zone_snapshot grouping for boat and
  preview rebuilds. OpenRune world entity registration shares region lifetime,
  no need to import its slot classes or change packet producers or clients.
- NPCs. InstanceNpcs owns membership and slot plus object identity across
  transformations, as in OpenRune InstanceManager.attachNpc/detachNpc.
  NpcWorld owns indices, zone registration, despawn, queued respawn, life
  generation and deletion. npc_death preserves ownership through kill hooks
  and death events, then removes non-returning lives. KBD respawns, Jad
  splits, Vorkath replaces forms, Zulrah InstanceEncounter drives phases
  and adds. ToA uses direct groups for waves, locked groups with retries for
  Wardens/Osmumten and room_npc for Het and inherited CrondisPalm. The latter
  repeats life lookup and liveness checks. Share resolution, keep per-life
  callbacks and region invalidation. Keep configured replacement (old roster
  survives failure) distinct from explicit room reset (remove before retry).
- Damage and timing. npc_hit_processor, burns and combat formulas feed or
  consult instance state. damage_contributions and instance_kill_timer use
  contributor identity, private eligibility and respawn ticks. instance_timing
  drives separate active/grace warnings. Retain these equivalents of
  InstanceNpcDamageContributor, InstanceBossDeathHook, InstanceKillTimer and
  InstanceSession. Zulrah's persisted records and raid timers have separate
  eligibility and start points. No changes to saves or content mechanics.

### Ordered plan and acceptance criteria

1. Make region release clear drops for all allocations, retire Vorkath and
   boat copies. Remove redundant manager region maps, migrate ToA and Zulrah
   to session identity and captured region. Test rollback, swaps, stale free,
   slot reuse, adjacent drops, housing and boats.
2. Consolidate NPC group resolution in InstanceNpcs for single and multiple
   actors. Preserve stale life, reset, retry and timer guarantees. Verify
   with real palm, seal, Wardens, KBD, Jad, Zulrah and Vorkath callers.
3. Move KBD configuration to discovery, consolidate entry validation and
   protect creation from failed start callbacks. Verify discovery, delay,
   full/grace, payment, logout, leave, reclaim and controller order.

Coverage anchors are test_instance_region, test_instance_menus,
test_boss_content_discovery, test_food, test_zulrah_encounter,
test_cycle_clock_and_logout, test_npc_damage_credit, construction, sailing,
placement, snapshot, scene, interaction, observer and login tests.
No unresolved production caller. Run full suites for shared changes.

### Verification and next action

Step 1 implemented. Session.region is the only session allocation reference.
Joins and swaps check live handles. ToA resolves the session, Zulrah guards
the captured region and placement, and Vorkath and boat disposal now rely on
region release. A failing reuse test reproduced the stale drop at (6432, 32).
The fix clears live and scheduled items on all planes while preserving
neighbours and protecting replacement allocations from stale frees.

Step 2 implemented. InstanceNpcs.is_live checks session, ownership, death
and world slot identity. Group reuse, RoomNpc, InstanceEncounter, Vorkath,
raid travel and grace checks use it. RoomNpc retains the captured region,
life and per-life setup used by the seal and palm. It has no independent
roster or spawn mechanism. Death events still resolve membership while
a return is pending. Partial group failures and exceptions now unwind the
new actors and restore the prior fight timer.

Step 3 implemented. KBD registers settings through its discovered content
module. InstanceManager checks room availability at join and immediately
before the transition jumps. Failed start listeners release new allocations
and cannot charge the owner. Combat formulas now use session_for_player.
CrondisSpears uses LocWorld's existing loc index. Neither caller reaches
through private instance storage.

Baseline 46 focused tests passed. Step 1 full run passed 1,877 Python and
323 Node tests with no skips, including live native server and Chromium
login on cache 2796. The second batch reproduced partial spawn, failed
start cleanup and late entry problems before fixes. Then 266 focused
checks passed. Final full run on cache 2796 passed 1,883 Python and 323 Node
tests with zero skips, including native server and live Chromium integration.
No manual gameplay checks. No outstanding implementation or automated checks.

Next action is to await a new target. Do not restart this area on Continue.

## Start or continue

Reusable prompt, active only when sent by the user. Choose the area and
mode on first use.

> Continue MouldyToast/Python_RS on `rev243_refactor`. Read AGENTS.md and
> PYTHON_RS_REFACTOR.md in full. Resume the checkpoint. Only if idle,
> start a review only of `api/instances/`. Push verified work to this branch.

**Review only** is the default. Map the entire area, compare it with
OpenRune and plan the work. Stop before implementation. **Full refactor**
adds implementation and verification, one responsibility at a time.
**Continue** preserves the saved mode and scope. Mark finished work complete.
Repeating the prompt cannot restart it or expand a review into implementation.

Update the checkpoint in place. Track modules reviewed and outstanding.
For each responsibility note the current owner, caller, reference, overlap
or gap and decision. For changes name the intended owner, migrations,
retired path and acceptance checks. Recheck affected evidence against
HEAD, local edits and new callers on resume. Rebuild inventories from
source. Keep history in Git and unrelated discoveries out of the queue.

## Setup and reference

Reuse the checkout, dependencies and references. Prefer `/workspace/Python_RS`,
then search the workspace. Clone the target branch from
[Python_RS](https://github.com/MouldyToast/Python_RS) only if missing.
Check origin, branch and working tree. Fetch `origin rev243_refactor`,
compare heads and fast-forward when safe. Preserve concurrent work.
Do not add worktrees or rewrite history.

Verify [OpenRune](https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338)
at `8151c2e9709c64511d3fbdf4f476b2b48786c338` before comparison.
Use `sh /workspace/references/sync-reference.sh openrune` when available
or verify directly upstream. Check the full HEAD and keep references
read-only during comparison. Use the same helper with `tsps` for browser work.

## Verification commands

Follow [the impact rules](AGENTS.md#verification-and-delivery). Reuse Python
3.12+, Node and cache 2796. Check project files and attachments before
requesting or downloading a missing cache. Set `OSRS_CACHE_2796` and
`PYTHON_RS_TEST_CACHE` to its extracted directory. Set `PYTHON_RS_CHROMIUM`
for system Chromium.

- Focused checks use `python -m unittest` with a dotted test name.
- Grouped checks use `python -m tools.verify` with test names or Node files.
- Full coverage uses `python -m tools.verify --full`. Keep Playwright
  isolated from CPU-heavy work.

## Deferred work

[Client checks](https://github.com/MouldyToast/Python_RS/blob/a40a1ddc3ec9d9e3dfe29c1628e702fc5cd7eda6/PYTHON_RS_REFACTOR.md#outstanding-client-and-interface-checks)
and [gameplay notes](https://github.com/MouldyToast/Python_RS/blob/a40a1ddc3ec9d9e3dfe29c1628e702fc5cd7eda6/PYTHON_RS_REFACTOR.md#deferred-gameplay)
are preserved in Git. Revalidate only when explicitly in scope.
