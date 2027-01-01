# Revision 243 Cache and Definition Reader Migration

**rev243_pure_python · Stage 0 audited · Stage 1 next · No implementation started**

Use the revision 243 client to verify how Python_RS reads OpenRS2 cache
2796. Keep correct Python readers. Replace a reader or a dump dependency
only when the change fixes a demonstrated discrepancy or removes duplicate
work while preserving the data its callers need.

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

## Delivery order

Each row is a decision point. A verified existing implementation can
satisfy a row without a rewrite. Keep one responsibility active at a time.

| Stage | Scope | Evidence needed to close |
|---|---|---|
| 0 | Audit complete | [Inventory and controls](../evidence/cache-readers.md) establish the disk failure and classify later work. No reader or dump retired. |
| 1 | Disk cache and sector chains | Same bytes for valid groups. Check six-byte indexes, 520-byte sectors, IDs 65535 and 65536, chain failures, partial reads, cache admission and cleanup. |
| 2 | Binary and smart readers | Verify widths, signs, byte order, offsets, sentinels, strings, smart boundaries and truncation. Distinguish nullable sprites, sparse NPC icon slots and signed CP1252 bytes. Share only equivalent operations. |
| 3 | JS5 tables, containers and group splitting | Match reference tables, CRC and version boundaries, decompression and every file ID and byte in affected groups. Preserve raw transport bytes and standard-library codecs. Validate totals before removing the unused length pass. Compare the 10/1 Huffman table and chat consumers separately. |
| 4 | Varbits and inventories | Reconcile packed and dump values, names, capacities and missing IDs across runtime and tools. Keep long-varp markers, save constraints and offline snapshots. Defer general inventory parameters to Stage 5. |
| 5 | Enums, structs and parameters | Start with typed 249 lists including longs and inventory parameters. Preserve enum order, repeated keys, defaults, quoted symbols and consumer-specific lookups. Check structs and parameter defaults separately. |
| 5A | DB and world-entity consumers | Retain the verified projections. Check schema defaults, unknown types, optional fields and sailing joins. Compare music table 44 and all derived indexes before retiring its duplicate text scan. |
| 6 | Items, NPCs and scenery | Compare each family separately, including transforms, actions, collision and definition consumers. Preserve server-owned gameplay data. |
| 7 | Animation and model data | Check sequence delays and death timing first, then frame, model and spot references. Leave client-only formats with their existing owners. |
| 8 | Interfaces and CS2 scripts | Check packed interfaces and scripts against dump consumers, component IDs, operands, jumps, switches and symbolic references. Distinguish IF1, IF3 and script group zero. Preserve settings and sailing source-dependent logic and execution behaviour. |
| 9 | Remaining dump dependencies | Prove each retirement safe across startup, offline tools and fresh installs. Record retained names, annotations and server-only data with their callers. |
| 10 | Final verification | Reproduce valid and failure controls on a clean install and an existing cache. Confirm both clients, startup cost, retained memory and remaining exceptions. |

## Implementation rules after Stage 0

- Compare every affected record on the same cache before and after.
  Report missing, extra and changed IDs separately. Explain intentional
  corrections from verified client behaviour. Use independent fixtures for
  malformed, missing or unused formats. Never hide unknown data with defaults.
- Preserve existing public contracts, isolated state and useful optimisations.
  Reuse the standard library and current APIs. Keep game rules and
  [server-owned definitions](../../data/definitions/README.md) separate
  from binary decoding. Retain required symbols and attribution.
- Migrate all affected callers and retire superseded code in the same
  verified change. Stage 9 checks remaining dependencies. Do not leave
  two production implementations running until then.
- Apply [project verification and delivery](../../AGENTS.md#verification-and-delivery)
  per change. Check cold and repeated reads, startup and memory on matched
  inputs where affected. Exercise cache discovery, native JS5 and browser
  delivery for shared reader changes. Run full Python and Node suites plus
  the separate four-login sequence for shared or compatibility changes.
  Keep results and open limitations in evidence. Verify the pushed commit
  and files on `rev243_pure_python` before advancing.
