# Revision 243 Cache and Definition Reader Migration

**rev243_pure_python · Stage 0 audited · Stage 1 next · No implementation started**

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

**Stage 1 · Disk cache and sector chains.** Start with
[CacheStore.read_group](../../api/cache/cache_store.py) and the
[Stage 0 evidence](../evidence/cache-readers.md). Use the verified D2
[client paths](../evidence/cache-readers.md#client-evidence) and cache
2796. Recheck identities if any input changes. Stage 0 changed no runtime
behaviour. The decisions below require separate implementation and verification.

1. Characterise the false miss on **24/19** first. Compare the six-byte
   index and the final 280 bytes of DAT2 with ArchiveDisk.read
   (`vn.ao(II)[B`). Require all 272 disk bytes, the 270-byte container
   and the [recorded JS5 frame](../evidence/cache-readers.md#ownership-delivery-and-cleanup).
   Add the [fresh-store controls](../evidence/cache-readers.md#fresh-store-controls)
   on both sides of 65535. Include sparse/short indexes, zero and out-of-range
   pointers, wrong identities, early termination, cycles, short payloads and
   a complete final sector with an in-range nonzero link.
2. Repair only the disk read and its necessary callers. Bound reads by the
   header plus required payload. Validate the entire chain before cache
   admission. Preserve legitimate holes, immutable bytes, the admission
   budget, lazy handles and coordinator-only reads. Check disk limits,
   I/O failure contracts, constructor and start failure, cancellation and close.
3. Reproduce the [full snapshot](../evidence/cache-readers.md#complete-snapshot)
   independently. Require all 23 references and 121,759 groups, unchanged
   bytes on existing successes and exactly one recovered group. Exercise
   discovery, native requests and browser group and range delivery separately.
   Apply the shared-change checks below and stop for the Stage 1 decision.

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
| 1 | Disk cache and sector chains. Verify six-byte indexes, 520-byte sectors, IDs 65535 and 65536, partial reads, failures, admission and cleanup. | Keep one validated disk path for group reads. Compare bytes read, repeated I/O and admission costs. Preserve lazy handles and range delivery. |
| 2 | Binary and smart readers. Check widths, signs, byte order, offsets, sentinels, strings, smart boundaries, truncation, nullable sprites, sparse NPC icons and signed CP1252 bytes. | Merge only equivalent operations. Check cursor movement and temporary slices. Protect the optimised map loops. |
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
