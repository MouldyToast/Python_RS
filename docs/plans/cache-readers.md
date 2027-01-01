# Revision 243 Cache and Definition Reader Migration

**rev243_pure_python · Stage 2B verified · Stage 2C next**

**End goal · Zero server dependency on `osrs-dumps`.** Keep
[`data/osrs-dumps`](../../data/osrs-dumps) in Git for AI tracing, manual
checks and optional one-off tools. Use packed OpenRS2 cache 2796 for game
data and the verified revision 243 client for decoding and behaviour.
Keep correct Python implementations and their proven optimisations.

This plan runs independently of benchmarking and WebGL. It introduces
no prerequisite for either roadmap and changes neither one's status.
Limit work to Python readers and their callers. Preserve both clients,
cache discovery, revision pins, saves and gameplay. Leave rendering,
benchmark tools, protocol redesign and revision upgrades outside this plan.

## Current checkpoint

**Stage 2C · Fixed-width integers and provider dispatch.** Start in
[obj_type_decoder.py](../../engine/game/obj_type_decoder.py) with
`_read_u16`, `_read_u32`, `_read_s8`, `_read_s16`, `_read_s32` and
`decode_obj`. Recheck [D2 and cache pins](../evidence/cache-readers.md#inputs-and-reproduction)
and retain the [large smart](../evidence/cache-readers.md#stage-2a-verification)
and [short and packed](../evidence/cache-readers.md#stage-2b-verification) contracts.

1. Trace fixed-width readers and independent equivalents from definition
   loading to runtime state and cleanup. Verify Buffer.readEncodedInt
   (`ze.dd(Lzi;B)I`) and each live provider against direct code, mappings
   and injected bytecode. Follow the revision selection before choosing
   a width or signedness.
2. Reproduce the [item and loc controls](../evidence/cache-readers.md#other-primitive-controls)
   and check signed limits, missing models, wear slots, transforms, skipped
   fields, truncation and cursor errors. Establish costs before edits.
3. Consolidate equivalent reads. Preserve packet transforms, bulk reads,
   one-byte scenery coordinates and optimised loaders. Replay every
   affected population and repeat the disk, world, startup, cost and
   compatibility checks below. Keep string and hash work in 2D.

## Runtime boundary

- Cover setup required to run the server, all launchers, imports, plugin
  discovery, world preparation, login, gameplay, commands, lazy lookups,
  fallback paths, saves, restart and shutdown. No server path may require
  a dump reader, probe the directory, read a symbol file from it or load
  its pickle. A required pre-launch converter or repackaged dump would
  keep the same dependency.
- Optional tools such as [cache comparisons](../../tools/cache_diff.py),
  [revision audits](../../tools/protocol_diff.py) and one-off importers
  may continue to read dumps directly. Keep their readers and comparison
  fixtures usable. Trace actual callers regardless of directory. Any helper
  the server needs to run falls inside the migration. Keep offline parsing
  out of the server import graph.
- For each name or annotation, trace its consumers. Use a verified ID or
  packed field where sufficient. For information absent from the cache,
  establish its meaning independently and retain only the necessary
  revision-specific declarations with provenance, validation and callers.
  Check the [118 long-varp markers](../evidence/cache-readers.md#varbits-and-inventory)
  and [unnamed scripts](../evidence/cache-readers.md#interfaces-scripts-and-symbols)
  explicitly. Preserve registration, ambiguity and save semantics. Leave
  an unresolved mapping open. Never infer a name from a matching count.
- Keep authored rules and [server definitions](../../data/definitions/README.md)
  separate from decoding. Preserve attribution. Update launch instructions
  when the last runtime dependency is gone. Keep offline reference guidance.

## Delivery order

Each row is a decision point. A verified existing implementation can
satisfy a row without a rewrite. Keep one responsibility active at a time.

| Stage | Scope and correctness checks | Consolidation and optimisation |
|---|---|---|
| 0 | Audit complete. [Inventory and controls](../evidence/cache-readers.md) establish the disk failure and classify later work. | [Startup observations](../evidence/cache-readers.md#observed-startup-reads) identify repeated work. No reader retired. |
| 1 | [Disk and sector chains verified](../evidence/cache-readers.md#stage-1-verification). CacheStore recovered 24/19 with every earlier success unchanged. | One validated walk covers both headers. Removed duplicate index counting and the unused master-slot wrapper. Raw HTTP ranges remain separate. Shutdown releases the world store. |
| 2A | [Large smarts verified](../evidence/cache-readers.md#stage-2a-verification). All packed indexes and affected NPC and world fields matched the injected client. Synthetic sparse, repeated and nullable slots corrected. | One read_smart2or4 replaces NPC and world arithmetic. Keep contextual errors and separate packet writers. |
| 2B | [Short and packed reads verified](../evidence/cache-readers.md#stage-2b-verification). Scenery rejects overflow and DB IDs preserve signed bits. All affected projections matched. | `cache_store` shares short smarts and bounded base-128 reads. JagBuf replaces duplicate script writes. Keep low-byte coordinates, checked bounds and separate cipher and bit state. |
| 2C | Fixed-width integers and provider dispatch. Check signed and unsigned bytes, shorts, mediums, ints and longs, model IDs, wear slots, transforms and every skipped field. | Consolidate equivalent scalar reads. Verify byte order, cursor bounds, truncation and signedness against every affected projection. Preserve bulk, terrain and collision paths. |
| 2D | NUL strings, signed CP1252 bytes and group hashing. Replay entities, enums, DB and chat, including malformed and absent terminators. | Consolidate equivalent scans and conversions. Check null, hidden, skipped and protocol strings separately. |
| 2E | Close the binary inventory. Verify protocol and offline exceptions, startup, both clients and the combined population and cost controls. | Repeat repository and alias searches. Resolve remaining equivalent readers and bypasses before Stage 3. |
| 3 | JS5 tables, containers and splitting. Verify CRCs, versions, decompression, every affected file ID and byte, raw transport and standard-library codecs. Move chat to packed Huffman 10/1 after table and codec checks. | Investigate eight config index parses at startup. Check lifetime and optional CRCs before sharing. Validate totals before removing the unused length pass. Retire the runtime Huffman file read. |
| 4 | Varbits and inventories. Reconcile all 19,926 tuples and 1,037 capacities, missing IDs, names, long markers and save bounds. Defer general inventory parameters to Stage 5. | Reuse the packed readers. Remove duplicate runtime tuples, symbol scans and dump size checks. Preserve offline snapshots. |
| 5 | Enums, structs and parameters. Start with typed 249 lists including longs and inventory parameters. Check struct and parameter defaults, quoted symbols, enum order, repeated keys and lookup semantics. | Replace runtime dump lookups. Share equivalent typed reads and avoid repeated full splits for single lookups. Preserve the first matching entry where the client uses it. |
| 5A | DB and world entities. Check schema defaults, unknown types, optional fields, sailing joins, music table 44 and all derived indexes. | Reuse verified projections before releasing DB state. Remove the runtime music text scan and duplicate indexes where equivalent. |
| 6 | Items, NPCs and scenery. Compare each family separately, including transforms, actions, examines, collision and server-owned overrides. | Migrate callers off parallel text definitions and fallback scans. Avoid duplicate entity graphs. Preserve terrain, scenery, collision and worker optimisations. |
| 7 | Animation and model data. Verify sequence delays and combat death timing, then frame, model and spot references. Leave client-only formats with their owners. | Replace runtime sequence text scans. Share derived delays and avoid loading full models for ID-only callers. |
| 8 | Interfaces and CS2. Separate IF1, IF3 and script group zero. Verify component IDs, listeners, operands, jumps, switches, symbols, execution, settings and sailing gates. | Replace runtime text parsing with verified packed semantics or explicit server rules. Remove retained source text and repeated scans. Check loading and index lifetimes. |
| 9 | Remaining runtime dependencies. Recheck every startup and lazy caller, including aliases, direct paths, plugins, commands and optional content. | Remove residual server uses of `DumpsLoader`, dump-backed `EntityDefs`, path resolution, symbol scans, fallbacks and `.dumps_cache.pkl`. Isolate readers used only offline. |
| 10 | Final verification. Apply the [runtime acceptance checks](#runtime-acceptance) to both clients and every launch path. | Confirm no duplicate runtime source remains. Compare startup work, retained and peak memory against the matched baseline. Record the purpose of each remaining offline reader. |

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
   Classify every remaining reference as documentation, offline tooling,
   comparison fixture or a runtime blocker. Cover indirect imports, path
   overrides, generated files and missing-data branches. Close all blockers.
2. Use an isolated export without the dump directory, external overrides,
   pickle or prebuilt dump products. Leave the tracked reference intact.
   Exercise fresh cache discovery and an existing installation. Run the
   native, browser and standalone entry points through world readiness.
   Check both clients, new and returning logins, representative gameplay,
   lazy plugins, settings, sailing, commands, saving, reload and cleanup.
3. Repeat with the reference present and stale dump caches in the isolated
   copy. Trace file access from before imports and fail on attempted runtime
   access even if caught. Compare resolved definitions, registrations,
   gameplay results and failure behaviour with the absent case. Require
   zero dump reads, writes, path probes or fallback dependence in either run.
4. Run the [project checks](../../AGENTS.md#verification-and-delivery)
   with reference files available to offline comparisons. Verify those tools
   still work independently. Record coverage, remaining gaps and matched
   costs in the evidence before closing the migration.
