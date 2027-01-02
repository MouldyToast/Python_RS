# Revision 243 Cache and Definition Reader Migration

**rev243_pure_python · Stage 4 verified · Stage 5 next**

**Goal · Packed definitions with revision-matched symbols.** Keep the full
[`data/osrs-dumps`](../../data/osrs-dumps) snapshot in Git on every revision
for runtime name resolution, AI research, manual checks and optional tools.
Use packed OpenRS2 cache 2796 for shipped data and the verified revision 243
client for decoding and behaviour. Preserve proven Python optimisations.

This plan runs independently of benchmarking and WebGL. It introduces
no prerequisite for either roadmap and changes neither one's status.
Limit work to Python readers and their callers. Preserve both clients,
cache discovery, revision pins, saves and gameplay. Leave rendering,
benchmark tools, protocol redesign and revision upgrades outside this plan.

## Current checkpoint

**Next · Stage 5, enums.** Start at
[load_enum](../../api/cache/enum_type.py) and the tournament catalogue.
Reconcile ordered entries, defaults and first-match lookups with
[client and dump controls](../evidence/cache-readers.md#enums-structs-and-parameters)
before migrating typed consumers. Then verify structs and parameters
separately. Repeat the [combined checks](../evidence/cache-readers.md#combined-regression-checks)
and [matched trials](../evidence/cache-readers.md#stage-4-cost-controls).
Keep the [symbol exception](#runtime-boundary) in every handover.

### Stage 5 continuation prompt

```text
Begin Stage 5 of the Revision 243 Cache and Definition Reader Migration
on rev243_pure_python. Follow AGENTS.md, including incremental server
improvements. Read docs/README.md, docs/plans/cache-readers.md,
docs/evidence/cache-readers.md and docs/reference/revision-upgrade.md
in full. Verify the remote branch, locate the verified Stage 4 commits
and preserve subsequent work. Authenticate the latest complete r243.zip,
named.zip, cache 2796 and matching osrs-dumps tree against the evidence.
Confirm Stages 1, 2A–2E, 3 and both parts of Stage 4 remain intact.
Preserve the exception established at 7ef6e808ef87b9325f3108102916427704009fe8.

Keep osrs-dumps in Git for every revision. Its symbolic names, ID
mappings, aliases and necessary symbol metadata are the sole permanent
runtime exception. Preserve all names, including unused entries, both
lookup directions, numeric inputs and all long markers. Do not replace
names with numeric IDs or generate a replacement registry. Keep the
matching dump symbols available at startup and during gameplay.
Use packed definitions for properties. Retire only proven duplicates.
Independently verify any necessary non-symbol data absent from the
cache before retiring its existing source. Report unresolved cases.

Start at api/cache/enum_type.py load_enum. Trace the tournament
catalogue, DumpsLoader and every equivalent reader, alias, registration,
lookup, fallback, cache lifetime and offline consumer. Check failure,
retry, cancellation and cleanup. Start with named sources, then verify
owners, descriptors, arithmetic and execution order in mappings, direct
sources and injected bytecode. Execute originals independently where
possible. For gameplay compare actual pinned OpenRune callers.

Reconcile all 5,993 enums and 47,682 ordered pairs in 2/8, including
14 enums with repeats. Verify first-match lookup, independent server
map semantics, defaults, absent IDs, signed widths, type tags, long
fixtures, quoted symbols, malformed data and missing terminators.
Check both keys and values in their typed namespaces, all symbolic
joins and downstream settings, combat, magic, smithing and emote paths.
Preserve catalogue order, gaps, fallbacks and disabled beta behaviour.

Then reconcile all 4,051 structs in 2/34 and 2,784 parameter definitions
in 2/11. Verify typed values, references, null and numeric defaults,
membership, duplicate keys and 249 consumers including InvDefinition.
Build on Stage 2C widths and Stage 4 capacity handling. Use independent
fixtures for unobserved forms. Keep historical comparisons usable.
Avoid repeated full splits and cross-world or stale pickle state.

Reproduce discrepancies and measure matched performance and memory
before edits. Add independent fixtures. Consolidate equivalent readers,
compare every affected mapping and repeat combined populations, prior
regressions and measurements. Account for Stage 2E, 3 and 4 timing
and four-worker variation. Preserve optimised terrain, scenery, collision,
bulk reads, scoped config reuse, packed Huffman and world preparation.

Run all project and roadmap checks including full Python and Node
suites, pinned protocol comparison, sequential and parallel worlds,
startup, interruption, cancellation, rollback, cleanup, native and
browser integrations and the separate complete four-login sequence.
Investigate every failure, skip and unexpected change. Never weaken
assertions, coverage or timeouts. Leave unrelated migrations, WebGL
and benchmarking code and roadmaps untouched.

Update this checkpoint, evidence and relevant references. Leave gaps
open. Push each verified responsibility separately to rev243_pure_python.
Verify each remote commit, parent, tree and changed file. Report client
evidence, corrections, consolidation, retained symbols and exceptions,
population differences, matched costs, checks, failures, skips, per-file
changes and separate production, test, documentation and data totals.
Give the exact next action and a copyable prompt retaining the symbol
exception. Stop before Stage 5A.
```

## Runtime boundary

- **One permanent exception.** Use the matching [symbol files](../../data/osrs-dumps/symbols)
  for exact names, IDs, aliases and required type annotations. Keep all
  entries available, including unused names. Preserve named and numeric
  inputs, reverse lookups, namespace precedence, ambiguity handling,
  registration, diagnostics and save behaviour. Compare mappings by entry
  in both directions. Report missing, extra, changed or conflicting entries.
  A count or a matching display name cannot establish identity.
- Reuse [shared resolution](../../api/parsers/sym_resolve.py) and honour
  the configured root. If a symbol exists only in a dump header, document
  the file, consumer and permitted fields. For example, revision 243
  [spot labels](../evidence/cache-readers.md#sequence-model-and-chat-data)
  use the ID and name in `config/dump.spot`. No other fields qualify.
  Never generate a parallel registry, copy a dump or substitute unexplained
  numeric literals. Keep unresolved mappings open.
- Migrate all other runtime dump uses, including indirect imports, launchers,
  plugins, commands, lazy paths, fallbacks, saves and shutdown. Use packed
  data for definition properties, display text, capacities, scripts and
  binaries. Keep [server rules](../../data/definitions/README.md) separate.
  Check [unnamed scripts](../evidence/cache-readers.md#interfaces-scripts-and-symbols)
  and [long markers](../evidence/cache-readers.md#varbits-and-inventory).
  Preserve attribution. No required converter, dump pickle or repackaged
  definitions may stand in for a migrated reader.
- [Cache comparisons](../../tools/cache_diff.py), [revision audits](../../tools/protocol_diff.py),
  optional importers, research and offline fixtures may use the entire tree.
  Keep offline parsing out of the server import graph. Refresh the
  [revision snapshot](../reference/revision-upgrade.md#revision-symbols)
  on every upgrade. Keep launch instructions accurate throughout migration.

## Delivery order

Each row is a decision point. A verified existing implementation can
satisfy a row without a rewrite. Keep one responsibility active at a time.

| Stage | Scope and correctness checks | Consolidation and optimisation |
|---|---|---|
| 0 | Audit complete. [Inventory and controls](../evidence/cache-readers.md) establish the disk failure and classify later work. | [Startup observations](../evidence/cache-readers.md#observed-startup-reads) identify repeated work. No reader retired. |
| 1 | [Disk and sector chains verified](../evidence/cache-readers.md#stage-1-verification). CacheStore recovered 24/19 with every earlier success unchanged. | One validated walk covers both headers. Removed duplicate index counting and the unused master-slot wrapper. Raw HTTP ranges remain separate. Shutdown releases the world store. |
| 2A | [Large smarts verified](../evidence/cache-readers.md#stage-2a-verification). All packed indexes and affected NPC and world fields matched the injected client. Synthetic sparse, repeated and nullable slots corrected. | One read_smart2or4 replaces NPC and world arithmetic. Keep contextual errors and separate packet writers. |
| 2B | [Short and packed reads verified](../evidence/cache-readers.md#stage-2b-verification). Scenery rejects overflow and DB IDs preserve signed bits. All affected projections matched. | `cache_store` shares short smarts and bounded base-128 reads. JagBuf replaces duplicate script writes. Keep low-byte coordinates, checked bounds and separate cipher and bit state. |
| 2C | [Fixed widths and provider dispatch verified](../evidence/cache-readers.md#stage-2c-verification). 1,126 item weights and 201 normal-detail loc model lists corrected. All 160,509 records checked. | `cache_store` and `definition_reader` replace duplicate scalars, cursors, 249 and operation layouts. Preserve contextual errors, direct bytes, bulk reads, terrain and packet state. |
| 2D | [Text and signed hashes verified](../evidence/cache-readers.md#stage-2d-verification). Only hidden NPC and item ground slots changed in the packed replay. | `api.cache.text` and `definition_reader` replace duplicate scans, conversions and base action handling. Preserve counted chat, world and inventory rules, credential bytes and packet failures. |
| 2E | [Binary inventory verified](../evidence/cache-readers.md#stage-2e-verification). Direct object selection rejects bad widths. World membership reads signed types and both optional blocks. | Packet framing and callers share widths and transforms. Keep stream and error contracts, optimised maps, bulk and offline formats. Injected replay, combined populations and both clients passed. |
| 3 | [JS5 files](../evidence/cache-readers.md#stage-3-verification) and [packed chat](../evidence/cache-readers.md#packed-chat-ownership) verified. All ordered files matched the injected client. Each world uses 10/1/0 without the binary dump. | CacheStore shares one config decode during startup with private projections. Shared inflation and checked splits retire duplicate codecs and unused sizing. PlayerRegistry replaces global chat state. Keep raw delivery, optional CRCs and map profiling. |
| 4 | [Variables](../evidence/cache-readers.md#stage-4-verification) and [inventories](../evidence/cache-readers.md#packed-inventory-capacities) verified. All 19,926 tuples, 1,037 capacities, 27,237 names and 118 long markers matched. | Share packed tuples and fresh symbol maps. Check player sizes before registration, reuse 2/5 for the shipyard and share save bounds. Only offline comparisons read dump.varbit and dump.inv. General parameter values remain in Stage 5. |
| 5 | Enums, structs and parameters. Build on shared 249 widths. Check typed consumers and inventory parameters. Check struct and parameter defaults, quoted symbols, enum order, repeated keys and lookup semantics. | Replace dump value lookups. Keep symbol resolution. Share equivalent typed reads and avoid repeated full splits for single lookups. Preserve the first matching entry where the client uses it. |
| 5A | DB and world entities. Check schema defaults, unknown types, optional fields, sailing joins, music table 44 and all derived indexes. | Reuse verified projections before releasing DB state. Remove the runtime music text scan and duplicate indexes where equivalent. |
| 6 | Items, NPCs and scenery. Compare each family separately, including transforms, actions, examines, collision and server-owned overrides. | Migrate callers off parallel text definitions and fallback scans. Avoid duplicate entity graphs. Preserve terrain, scenery, collision and worker optimisations. |
| 7 | Animation and model data. Verify sequence delays and combat death timing, then frame, model and spot references. Leave client-only formats with their owners. | Replace runtime sequence text scans. Share derived delays and avoid loading full models for ID-only callers. |
| 8 | Interfaces and CS2. Separate IF1, IF3 and script group zero. Check the [four unread IF3 suffixes](../evidence/cache-readers.md#constructor-and-population-replay). Verify component IDs, listeners, operands, jumps, switches, symbols, execution, settings and sailing gates. | Replace runtime text parsing with verified packed semantics or explicit server rules. Remove retained source text and repeated scans. Check loading and index lifetimes. |
| 9 | Remaining runtime dependencies. Recheck every startup and lazy caller, including aliases, direct paths, plugins, commands and optional content. | Retire remaining server uses of mixed `DumpsLoader`, dump-backed `EntityDefs`, dump fallbacks and `.dumps_cache.pkl` after separating shared symbol resolution and its path handling. Isolate offline readers. |
| 10 | Final verification. Apply the [runtime acceptance checks](#runtime-acceptance) to both clients and every launch path. | Verify every retained symbol source and exclude all other dump dependencies. Compare startup work, retained and peak memory against the matched baseline. Record the purpose of each remaining offline reader. |

## Implementation rules after Stage 0

- Compare every affected record on the same cache before and after.
  Report missing, extra and changed IDs separately. Explain intentional
  corrections from verified client behaviour. Use independent fixtures for
  malformed, missing or unused formats. Never hide unknown data with defaults.
- **Consolidate at every stage.** Trace direct and indirect readers and
  independent equivalents. Preserve public contracts. Migrate affected
  runtime callers and remove superseded code, registrations, caches and
  fallbacks in the same verified change. Search again. Record why any
  paths remain separate and which dependencies belong to later stages.
  Stage 9 is a final sweep.
- **Optimise at every stage.** Establish a matched baseline before editing.
  Check cold and repeated work, I/O, parsing, allocations, startup time,
  peak and retained memory where affected. Compare the same inputs, Python
  build and worker settings. Report correctness costs separately from
  savings. Retain proven fast paths, isolated state, standard-library codecs
  and simple APIs. If an optimisation has no demonstrated benefit, record
  why the existing implementation stays. Avoid speculative caches and
  abstractions. Keep measurements local to this migration.
- Apply [project verification and delivery](../../AGENTS.md#verification-and-delivery)
  per change. Exercise cache discovery, native JS5 and browser delivery
  for shared reader changes. Run full Python and Node suites plus
  the separate four-login sequence for shared or compatibility changes.
  Keep results and open limitations in evidence. Verify the pushed commit
  and files on `rev243_pure_python` before advancing.

## Runtime acceptance

1. Repeat the [caller search](../evidence/cache-readers.md#caller-recheck).
   Classify each reference as a permitted symbol source, offline tool,
   comparison fixture, documentation or runtime blocker. Record allowed
   paths, fields and consumers. Close all blockers before final acceptance.
2. In a clean isolated export, supply only the matching symbol files and
   any documented ID/name headers under the dump root. Exclude other dump
   data, overrides, pickles and generated products. Leave Git data intact.
   Exercise fresh cache discovery and an existing installation. Run the
   native, browser and standalone entry points through world readiness.
   Check both clients, new and returning logins, representative gameplay,
   lazy plugins, settings, sailing, commands, saving, reload and cleanup.
3. Repeat with the complete matching tree and stale dump caches. Trace
   access before imports in both runs. Reject any other dump probes, reads,
   writes or fallback attempts even if caught. Compare resolutions in both
   directions, long markers, registrations, definitions, gameplay and errors.
   Test missing, malformed and conflicting symbols separately. Exercise
   overrides, restart and a second world to detect stale or mixed mappings.
   Verify that changing non-symbol fields cannot alter migrated behaviour.
4. Run the [project checks](../../AGENTS.md#verification-and-delivery)
   with reference files available to offline comparisons. Verify those tools
   still work independently. Record coverage, remaining gaps and matched
   costs in the evidence before closing the migration.
