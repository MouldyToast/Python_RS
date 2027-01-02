# Sailing implementation and client acceptance

**Next · [0.1 Packed tables and columns](#0-investigate-sailing-before-implementation).**
Start at [load_sailing_content](../../api/sailing/sailing_content.py) and
follow its shared [DbRepository](../../api/cache/db_repository.py) back to
cache 2796. All six investigations are open. Complete and verify them
before resuming §1.4. Keep new Sailing features on hold through §1.

Keep the [catalogue, packed boundaries and server controls](../reference/sailing.md)
as the regression baseline. This plan covers sailing gameplay and cache readers. See [minimap and camera](../reference/minimap-camera.md) for navigation and [actor rendering](../reference/webgl-actors.md) for poses. The [scene plan](webgl-scene.md) owns WebGL architecture.

- Follow [project instructions](../../AGENTS.md) for branch selection and verification. Recheck the current gameplay paths before using earlier evidence.
- For this server gameplay comparison use [TSPS at `62775a1694d0c48baf44417f17206b018c784553`](https://github.com/RSPSApp/tsps/tree/62775a1694d0c48baf44417f17206b018c784553/server/plugins/skills/sailing). Keep this pin; do not substitute TSPS main, guess behavior, or follow a vaguely similar implementation. Trace the actual reference entry point, owner, data source, caller/callee and execution order.
- Revision **243 only**. Use [the configured OpenRS2 cache](../../README.md#game-cache) and the existing packed readers under `api/cache`. The packed game cache is the authoritative runtime source for shipped values. Keep the full revision-matched `data/osrs-dumps` for AI research and verification. Use its [symbols at runtime](cache-readers.md#runtime-boundary) for names, IDs, aliases and required symbol metadata. TSPS is the reference for architectural ownership, execution logic and verified supplemental data. If the pinned checkout, required reader or actual packed evidence is unavailable, report that blocker rather than guessing.

## Working contract — applies to every continuation

1. **[One responsibility at a time](../../AGENTS.md#one-responsibility-at-a-time).** Take the first unchecked executable item in order. If its implementation is already correct, prove that via the actual caller and tests, then remove its completed implementation task and any empty subsection. If blocked by client/capture evidence, mark the precise blocker and move only to the next executable item in that phase. Do not skip an implementation blocker or silently begin another system.
2. Before editing, identify the existing owner, packed table/column or definition (including absent fields), reference path/function, and runtime consumers. Search all imports, direct and dynamic registrations, startup attributes, persistence paths and callers. A module with no import is not automatically obsolete if it holds verified supplemental data for unfinished content.
3. Reuse and extend existing loaders and common mechanics. Use shared symbol lookups and verify their targets against packed definitions. Keep the existing readable names. Do not introduce runtime reads of dumped properties, decompiled scripts, generated dump pickles or fallback datasets. Keep authored server-only behavior/data separately with its pinned TSPS provenance. **No parallel readers, duplicate registries, compatibility facades, aliases to retired modules, fallback datasets, or new standalone sailing API modules during consolidation**. If a different module boundary is essential, stop and justify it to the user before creating it. Do not merely move an inline packed dataset to JSON or wrap it with another loader. Only data proved absent from the cache may remain supplemental; record its reference and uncertainty.
4. Consolidate meaningfully: one authoritative typed descriptor per domain, one interpretation of each packed reference, one saved selection policy, and one path used by all live consumers. A file move alone is not completion. Keep distinct responsibilities separate where the reference or established server architecture warrants it. Update **all** callers, tests and startup wiring and delete replaced code/data in the same commit.
5. Preserve saved boat slots/names/parts, ownership, location and riding state, task IDs versus DB-row IDs, cargo, completion bits and rewards, permissions, tick ordering, revision-243 packet compatibility and existing server architecture. Do not change capture-backed behavior during a structural refactor. Do not fabricate unavailable fields, placements or timing.
6. Verify against cache 2796 and normal runtime entry points, not merely a fixture or an import test. Run focused suites and the full Python suite for each verified implementation. State exact test counts, skips and cache coverage. Run applicable browser tests for packet/scene/UI changes. If full cache is unavailable, explicitly record which actual groups were used and leave the full-cache acceptance item open. A subset is not proof of a complete startup or client run. From the repository root run `OSRS_CACHE_2796=/path/to/extracted/cache python -m unittest discover -s tests` (use the real local cache path); select focused test files with `-p`. Set `PYTHON_RS_TEST_CACHE` to the same disk for the general cache-backed tests and `PYTHON_RS_CHROMIUM` if Playwright needs the system Chromium executable. Confirm the cache-dependent tests actually executed.
7. Follow the project delivery rules for the requested branch. Confirm the remote branch contains the tested tree. Never push a different branch or overwrite newer work. Update this file in the same commit, removing the finished implementation checkbox, keeping unresolved verification cases only. Do not append a historical changelog, broaden the plan, or count test quantity as feature completion.
8. At handover, report each responsibility's pushed commit, exact owner and files removed, runtime entry point exercised and test results. List remaining blockers and the next unchecked item. Do not report an audit alone as a completed implementation.

### Definition of done

- **Packed data ready:** actual bytes/schema verified, identities and references validated, existing shared reader used. This does not establish gameplay readiness.
- **Migration implemented:** the intended live consumer reads the authoritative descriptor, normal success/refusal/lifecycle paths are tested, superseded code/data removed, tested commit pushed. Shared symbol resolution remains supported. Reads of dumped definition values or script logic keep the migration open.
- **Feature accepted:** implementation is complete, persisted state and protocol behavior tested, and actual revision-243 client acceptance performed. If the client cannot be run, mark *implemented — acceptance pending*, not finished gameplay.
- **Unimplemented:** no runtime consumer, or incomplete execution. Do not upgrade this status for loading a reader, moving data, or adding tests of the reader alone.

## 0. Investigate Sailing before implementation

This phase covers existing, partial and planned Sailing systems. Investigate
and document only. Keep application code, tests, tracked data and other
roadmaps unchanged. Apply the working contract’s implementation steps when §1 resumes.
A blocked investigation stays open. Independent research may continue within
§0, but no later section can bypass an open investigation.

Verify the branch and the [revision 243 input pins](../evidence/cache-readers.md#inputs-and-reproduction)
for the work in scope. Use the matching client archive, cache 2796,
`osrs-dumps` tree and pinned TSPS checkout above. Reuse evidence that still
matches the inputs and callers. Where it is incomplete, record the exact
source, check and result needed to reproduce the finding.

**Permanent [symbol exception](../../AGENTS.md#revision-symbols).** Keep
the full revision-matched `osrs-dumps` in Git and use its names, ID mappings,
aliases and required symbol metadata at runtime, including long-varp markers.
Preserve unused names, both lookup directions, numeric inputs and ambiguity
handling. Follow the [runtime boundary](cache-readers.md#runtime-boundary)
for header-only names. Keep shipped properties and script logic separate
from names. Never replace readable names with hardcoded IDs or a copied
registry. Carry this exception into every continuation prompt.

- [ ] **0.1 Packed tables and columns.** Inventory every Sailing table and
  column in archive 2, groups 39 (schemas) and 38 (rows). Start with table
  166 and its [boat reader](../../api/sailing/boat_definitions.py). Use the
  39 `sailing_` table symbols as leads. Follow typed references, shared
  tables, script and widget uses, unnamed records and callers beyond that
  prefix, including port tasks 197 and board layout 198. Cover trials 143,
  combat 162/164/165, crew 173, hazards 200 and the other deferred systems.
  Reconcile IDs, tuple order, types, defaults, row counts, missing values,
  empty tables and joins against actual bytes. For each column identify
  its consumers or record that none were found. Separate loaded data from
  live gameplay. Revisit the inventory if later investigations expose new
  references.
- [ ] **0.2 Compiled client scripts.** Find every relevant archive 12 script
  through symbols, archive 3 listeners, call chains and data references.
  Include unnamed and shared procedures. Trace branches, defaults, switch
  targets, variable reads and writes, interface effects and packet requests.
  Start with [script 9078](../../tests/test_sailing_build_lifecycle.py)
  and reproduce all 28 row checks against 12 unlock varbits. Follow the
  shipyard, dock, repair, payment, charting and task flows. Compare packed
  instructions with the client interpreter and the live Python path. Record
  which decisions require server validation.
- [ ] **0.3 Variables and symbols.** Trace every associated varbit, varp
  and symbolic reference from scripts, widgets, registrations and
  [saved boat state](../../api/sailing/sailing_state.py). Include computed
  slot and hotspot IDs. Compare both symbol directions, aliases and types
  with the configured dump root. Check parent varps and inclusive ranges
  in 2/14, value widths, writers, synchronisation, login and save restoration.
  Flag collisions, missing names and unresolved links individually.
- [ ] **0.4 Original client behaviour.** Start in `named/src` and verify
  live owners, descriptors and execution order against mappings, direct
  sources and injected bytecode using the [client guide](../../AGENTS.md#client-and-rendering-references).
  Trace movement, steering, world-entity updates, interpolation, hulls,
  nested world views, coordinate transforms, boarding, interaction targets
  and teardown. Compare packet producers and both clients. Distinguish
  presentation from server decisions. Record differences and capture gaps.
- [ ] **0.5 Hardcoded data in Python_RS and TSPS.** Trace constants, tables,
  JSON, inline rules and duplicate readers in both projects to their actual
  consumers. Compare each candidate with the packed field, script or derived
  result across the full relevant population. Check units, defaults,
  ordering and exceptions. Identify the shared owner and affected callers
  for each proven replacement. Retain symbol lookups and record mismatches
  before proposing any removal.
- [ ] **0.6 Server-authored rules and data.** Review what remains after
  0.1–0.5. Check reward weights, XP, recovery fees and payment rules,
  crew assignment, combat, quest gates, placements and tick timing.
  Separate packed inputs from the decisions that use them. For example,
  table 166 column 18 supplies a retrieval cost. Trace when it is charged
  separately. Document the sources searched, pinned implementation or
  capture, Python owner and verification needed for each server rule.
  Keep unsupported assumptions explicitly unresolved.

**Completion and handover.** For each investigation keep reproducible
evidence with the [Sailing reference](../reference/sailing.md) or linked
project evidence. Record scope, coverage, discrepancies, exclusions and
the next check for each gap. Keep this plan as the single status owner.
Mark an investigation complete only when its scope has been checked and
its evidence verified. A missing source or an untraced dependency keeps
the affected check open. An investigated but unproven gameplay rule stays
blocked in its owning task. Preserve verified work across sessions.

After all six checks pass, reconcile the findings with §§1–5, identify
which values to read from cache, which symbols to retain and which rules
the server owns. Keep unverified features and client acceptance open.
Hand over to §1.4 first. Complete §1 before §2 and retain §3's existing
prerequisites.

## 1. Architecture consolidation (do not add gameplay features in this phase)

**Exit condition:** existing readers and live behavior are preserved; redundant ownership and imports are removed; startup has a single sailing-content owner; no duplicate packed or supplemental catalogs. A module-count target is guidance, not permission to erase distinct responsibilities or prepared evidence.

### 1.4 Migrate sailing definitions and retain symbols

**Owner decision.** Keep the complete dump tree committed. Resolve symbols on the server. Clients continue to receive packed assets and gameplay packets. Keep verified server supplements with their existing owners.

After §0, start at [load_sailing_schematics](../../api/sailing/facility_definitions.py).
Trace both `dumps_path` and the separate `_DUMPS` lookup for the wind mote.
Complete these scoped corrections before §2.2. Reuse the existing owners and shared readers; no feature-specific symbol loader, duplicated decoder or copied packed dataset.

- [ ] **Schematic/facility gates:** `facility_definitions.py` currently reads `[proc,sailing_customisation_return_unlocked].cs2` and `dbrow.sym` / `varbit.sym` / `obj.sym` at startup. Keep shared symbol lookups, including the wind mote under the configured root. Decode the actual compiled CS2 9078 (script archive 12) through the shared packed cache code; extract its switch/varbit gates, validating expected instruction shapes. Preserve exactly 28 gated rows and 12 learned varbits; identify schematic items and captured wind mote using verified revision-specific references and actual packed ObjTypes. The item-to-learned-bit association and authored text remain TSPS supplemental data if absent from cache; the row-to-gate mapping must come from packed script bytes, not a hand-maintained list, JSON export or runtime regex on the dump. Keep the existing shared descriptor and item/build behavior.
- [ ] **Port rewards and workbench:** `port_task_tables.py` and `workbench_definitions.py` currently call `load_sym_names` over dump symbols. Resolve packed bag identities and operations, recipe product level/skill, tool/loc/sequence/sound references using existing cache types and shared verified IDs. Resolve TSPS loot and recipe names through the matching dump symbols. Keep the original pinned supplemental source and validate all IDs. Preserve the 155 bag Open operations, 95 authored reward tables, supported workbench products, ingredient counts, XP, timing and retained tools. Do not derive authored weights or recipes from unrelated packed fields.
- [ ] **Sailing runtime consumers and startup:** audit `sailing_tasks.py`, `sailing_cargo_hold.py`, `sailing_shipyard.py` and all other callers of dump-backed `entity_defs` or dump loaders. Use the authoritative ObjType/NpcType/LocType repositories for shipped names, operations, stackability and other relevant fields. Preserve existing verified supplemental examine or gameplay information not present in packed types through its shared owner. Preserve the configured symbol root and eliminate superseded direct definition imports and reads after migrating all callers. If a shared reader is missing, extend its proper shared owner, not a sailing-specific alternative; leave unrelated global migration work explicitly identified rather than silently rewriting it in this phase.
- [ ] **Acceptance for this migration:** trace real sailing catalog initialization and gameplay with cache 2796, shared symbols and legitimate supplements. Fail on any direct or indirect sailing access to other dump data. Compare against the full tree with the same symbols. Repeat parity for previously verified gates, rewards, workbench, cargo and persistence. Run the normal full startup and regression tests. Track whole-server checks in the [cache migration](cache-readers.md#runtime-acceptance). Never hide a remaining dependency with a fallback or by merely prewarming the dump loader.

## 2. Finish existing live paths before opening new systems

Phase 1 must be implementation-complete. Follow the existing architecture and resolve one lifecycle at a time. Client checks are in section 5; if unavailable, leave those checks pending instead of looping on speculative visual fixes.

### 2.1 Courier controls

The [courier transaction](../reference/sailing.md#courier-tasks-and-rewards)
already handles multiple crates, cancellation, rewards and pending claims.
Keep section 5 open for real clients, ambiguous old saves and quest states.
Do not supply missing port, cargo or task 91 XP evidence by inference.

### 2.2 Existing boat/shipyard and dock behavior

Use [shipyard and boarding owners](../reference/sailing.md#boarding-services-and-teardown)
and [schematic rules](../reference/sailing.md#building-and-schematics).
Purchasing, warning and quote handling, stock changes, preview cleanup and
guest admission have live paths. Compare these before changing behaviour.
Check membership, introduction and quest-provided materials with the relevant
quest owner. Keep alternate coin assistance and boosted checks conditional
on evidence for scripts 8806/8807/9057 and 9022.

- [ ] Resolve repair-kit item semantics, traditional shop supply flows, base/boosted dock access, already-moored boarding/disembarking, guest/owner permissions and shipyard visit/exit. Compare `_supply_slot_op`, `_repair`, `_resolve_and_start_board` and `_leave_shipyard` against their refusal and cleanup paths. Verify real-client quantities, restock, note/examine, stale quote, bank/inventory ordering, selected-slot repair and damaged hull changes. Additional reference shipwrights are not all placed or do not expose the relevant packed ops (Junior Jim); no speculative placements. Packed table 194 quest references point to table 0, but TSPS has no generic dock quest gate and current login marks quests complete; do not introduce a guessed blanket gate.
- [ ] Trace [workbench payment](../../content/skills/sailing/sailing_shipyard_workbench.py) in `_prepare_craft`. Verify existing workbench recipes through the real client: categories (TSPS fixed lists versus capture-backed filtering), repair-kit set mode, tool/ingredient refusal, XP, timing, interruption and inventory space. Plank-sack storage and Carpenter outfit modifier belong to shared systems, not a workbench-only workaround.
- [ ] Trace `register_charting`, `_complete_chart_task`, `register_spyglass` and `_finish_spyglass` through cancellation and save. Verify chart-log/hint selection and existing tool-recovery/spyglass/log paths; packed tool slots/items, chart identities/completion bits and 57 spyglass views are already joined. Remaining chart quest unlocks, duplicate ownership checks, storage, duck/crowbar recovery and type-specific interaction/reward gaps belong to their actual owners, not additional readers. Keep individual authored chart levels (183 differ from primary sea level), targets and coordinates until requirements are verified. Resolve sea/group/ocean presentation, old-save reconciliation, aggregation and reward/bonus rules; 1 hint and 21 sea display values differ/miss legacy records. Table 201 has no rapid-presence field: no invented rapid unlock or tracking bonus.

- [ ] **Tool compartment.** Compare [the current collection handler](../../content/skills/sailing/sailing_cargo_hold.py)
  with pinned `CargoHold.Sailing.js` storage and reclaim. Check unlocks, duplicate
  ownership, partial diving gear, capacity, banking and persistence. Coordinate
  with chart recovery above and leave crew-assisted collection with §3.

## 3. Deferred runtime content (only after phase 2 implementation)

These are prepared/missing consumers, not additional cache-reader tasks. Do not implement a system merely because its reader is loaded. Follow the reference ownership and the established server architecture; start one system and finish its supported lifecycle before the next.

- [ ] **Retrieval/recovery:** table 166 column 18 is decoded but unused. Trace `Shipwright.Sailing.js`, `Sailing.recoverRefusal/recover`, `BoatParts.Sailing.js#recoveryFee`; distinguish elsewhere-docked, active at-sea and sunk/capsized saved states. Current Python_RS lacks distinct sunk state and cargo/task reconciliation; never treat reconnectable at-sea as sunk. Verify ownership/access, dock delivery, fee, bank-first payment, cargo warning/refusal and persistence before any loss. No Bank PIN consumer exists; honor shared authorisation if introduced.
- [ ] **Remaining dock access:** The Graveyard row 17362 has packed buoy/mooring but unverified shore landing/per-hull pose, and buoy docking lacks a live handler. Require actual placement/access/return-point evidence before enabling. Do not invent destinations.
- [ ] **Crew (173):** Compare `crew/Common.Crew.js` and its supplemental data. 10 packed rows with stat/NPC/sprite refs; no live recruitment/assignment consumer. Existing supplemental recruitment data and requirements are not all packed. Validate identity, eligibility, assignment, stats/slots, crew-assisted cargo lifecycle and persistence with actual consumers, then retire superseded data.
- [ ] **Bounty:** 197 NPC/item/count/rarity fields and per-creature XP are prepared; bounty execution, bounty counting/claim and crew cancellation remain unfinished; the shared courier reward/Port master and task cancellation paths exist. Verify creature/part and quantity matching, task isolation, persisted progress, crew/hold interactions and shared reward transaction. NPC 15220 rows 9170, 9233, 9239 lack reference XP; legacy row 9233 value 25135 is unverified, not a fallback. Leave unknown until sourced.
- [ ] **Hazards (200):** 11 packed hazard IDs/names, no live behavior. Verify selection, presentation, area/damage/timing rules and fitted brazier icy-seas resistance with and without protection; no inferred effects from IDs.
- [ ] **Other outstanding content:** missing schematic acquisition; salvage and loot; encounters, rapids, lightning, Barracuda Trials; sea combat/ammunition; remaining fixed-ship routes. The Zenith already has board and return handling. Check the [static ship cases](../../tests/test_sailing_static_ships.py), missing spawns, actual transfer, return after allocation reuse and logout before adding routes. Inspect existing implemented paths and actual reference sources before selecting a scoped consumer. Do not add a new catalog or new content in place of completing prior work.

## 4. Reader boundaries

Use the [packed data limits](../reference/sailing.md#packed-data-boundaries).
Keep the existing readers, authored supplements and client-owned layouts.
Cross-skill transaction review belongs to [D6](Python_RS-Skills-Refactor.md#d-skills-with-several-owners).

## 5. Client acceptance

Run after the relevant implementation item. Client-specific discrepancies are evidence blockers, not reasons to invent another reader. Mark a case complete only with actual observed results; if unavailable, retain only this acceptance case and proceed with executable work as allowed above.

- [ ] **Boat lifecycle:** each raft/skiff/sloop acquire/purchase, board, helm/move, dock, disembark, reconnect aboard, switch saved slots and guest-limit/refusal. Compare actual spawn/rebuild ordering, deck/helm alignment; fixed ship transfer/return must not leak personal boat options.
- [ ] **Interface verification.** Use the [WebGL interface cases](webgl-interfaces.md#sailing-interfaces) for shipyard customisation and, once playable, crew assignment and Barracuda Trials. Keep these checks separate from decoding the underlying rows.
- [ ] **Presentation and fitted parts:** live versus preview, default and upgraded hull/keel/mast/helm; cargo fitted/removed, sail pattern, trim/flag/brazier, empty slots, name rendering/rename including all-default/legacy words, relog and guests. Verify skiff/sloop supplemental defence (TSPS provides raft stats only), docking/shipyard offsets, HP NPC, repair-kit count, preload/synth/sequence timing and trim VFX. Sloop unresolved: 11 captured ambient locs vs TSPS 8, boarding local (4,10) vs (3,8), sidepanel event-end 52 vs 64. Verify rather than discard capture values. Tables 188–189, 167–172, 229 are client angle/tab/widget presentation; verify ranges under fitted/empty views, not another server renderer.
- [ ] **Facility placement:** raft placeholder 59663 versus TSPS 59661 have different packed collision flags; retain raft-specific choice until client evidence. TSPS first side field/explicit col 23 rotation differs from capture in 42 of 238 placements (subtypes 8, 11, 14), plus centre-line rotation; second side field has no verified consumer. Confirm two-update removal, identical fitted locs on different hotspots, stale click, collision and client option flags.
- [ ] **Services/build:** shipwright purchase/repair/retrieval, traditional shop, workbench/all categories, schematic obtain/read/build, locked/failed/refusal, base vs boosted levels and crystal saw, tool dialog/reopen, retained wind mote, packed variant limits, alternate paid assistance/intro quest gate, guest and reconnect. Client-only rules differing from pinned TSPS remain unimplemented pending authoritative evidence.
- [ ] **Tasks/cargo:** open/deposit-held all hold tiers, ledger all 30 docks and direct variants, Take-last/Take-any (including fallback), Deposit-all with and without worn cargo, pickup/multiple-crate progress/hold/delivery, cancellation, rewards/full inventory and reconnect; bounty/crew after implementation. Actual quests and existing saves; no claim of full parity for prepared fields.
- [ ] **Charting/hazards:** verify camera/tool/NPC paths, framing/fades; spyglass ID 285 lacks initial look-at in reference and ID 231 marker differs; retain existing interaction location until verified. Confirm sea/log/group presentation, task requirements, bonus/aggregation and applicable fitted hazard protection after implementation.
- [ ] **Final gate:** recheck cache 2796 startup, the full Python suite and the browser suite against the final tree. Finish all applicable client cases including failures and saved state. No open implementation tasks, no superseded data/readers, no sailing runtime dump reads beyond the symbol exception, and no unverified client acceptance marked finished. Keep the reference directory intact; report any unrelated repository-wide runtime dump dependencies separately.
