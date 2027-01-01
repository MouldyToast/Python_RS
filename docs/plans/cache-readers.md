# Revision 243 Cache and Definition Reader Migration

**rev243_pure_python · Stage 0 next · No migration approved yet**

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

**Stage 0 · Audit only.** Start at [CacheStore.read_group](../../api/cache/cache_store.py)
and trace [OsrsServer and GameServer](../../game_server.py) through startup,
shared reads, error handling and close. Follow raw groups to [JS5](../../net/js5.py)
and [browser transport](../../web/cache_transport.py), and decoded data to
[map loading](../../engine/map/map_loader.py), definitions and gameplay.
Follow [DumpsLoader](../../api/parsers/dumps_loader.py) and independent
readers in the opposite direction from their consumers.

1. Record the checkout SHA, cache identity, available client builds and
   verification limits. Follow the [source rules](../../AGENTS.md#client-and-rendering-references)
   and [archive checks](../reference/revision-upgrade.md#client-archive).
   Use readable names to locate code. Verify the original owner, member,
   descriptor and live call path against the matching mappings, direct
   sources and injected bytecode. Exclude decoys. Mark unresolved paths
   explicitly when only named sources are available.
2. Inventory each reader and independent equivalent. Record its owner,
   live callers, archive/group or dump path, fields and defaults, lifetime,
   failure behaviour, tests and consumers of symbolic names. Include
   indirect imports, generated caches, workers, offline tools and tests.
3. Reproduce the leads below with read-only probes outside Git. Record
   commands, input hashes, counts, mismatched IDs and first differing
   fields. Distinguish a shared unpacker's output from independent evidence
   that the unpacker itself is correct.
4. Publish the inventory and controls in `docs/evidence/cache-readers.md`.
   Classify each path as retain, repair, consolidate, replace or unresolved.
   Give a reason and a decisive test for each proposed change. Link the
   evidence here and in the [index](../README.md). Update the checkpoint
   with the first justified implementation task and any missing evidence.

Stage 0 may change documentation only. Keep unresolved checks open.
Stop before Stage 1. Do not commit extracted sources, cache files or probes.

## Leads to reproduce

The preliminary comparison used the standalone `named.zip` with SHA-256
`d9a12288618f6f85ec33425057015f17d837805a2efb54ff4f680439eaf64082`.
Treat the following as leads until reproduced against the pinned inputs.

- **Disk sectors.** Compare `ArchiveDisk.read` (`vn.ao(II)[B`) with
  `CacheStore.read_group`. Synthetic sectors with a wrong group, chunk,
  archive or out-of-range next pointer returned payload bytes in Python.
  Check the accepted final-sector length and distinguish a valid end from
  a broken chain. Use fresh stores so a cache hit cannot hide bad input.
- **JS5.** Compare `IndexDataBase.decodeIndex` (`vs.nz(Lvs;[BB)V`) and
  `IndexDataBase.buildFilesInternal` (`vs.pj(Lvs;I[II)Z`) with
  `ArchiveIndex.parse` and `split_group_files`. Verify flags, sparse IDs,
  signed length deltas, multiple stripes and short or malformed trailers.
- **Varbits.** A direct decode following `VarbitComposition`
  (`pr.<init>(Lze;)V`) matched all 19,926 dump tuples. Compare all IDs,
  parent varps and inclusive bit ranges across that decode, the existing
  [VarbitStore](../../engine/game/varbits.py) for archive 2 group 14 and
  `DumpsLoader._load_varbit_defs`. Trace names, long varps and the
  [offline dump comparison](../../tools/cache_diff.py) before proposing
  a single runtime source.
- **Inventory and enums.** The [capacity reader](../../api/cache/inv_type.py)
  accepted 1,037 records in 2/5. A scan of 5,993 records in 2/8 found no
  long-valued enums. Check parameter opcode 249, enum types, defaults,
  long values and [packed](../../api/cache/enum_type.py) versus symbolic
  keys separately. A successful scan does not establish full field parity.

## Delivery order

Each row is a decision point. A verified existing implementation can
satisfy a row without a rewrite. Keep one responsibility active at a time.

| Stage | Scope | Evidence needed to close |
|---|---|---|
| 0 | Reader and caller audit | Reproducible inventory, source confidence, gaps and disposition for each path. |
| 1 | Disk cache and sector chains | Same bytes for valid groups. Check six-byte indexes, 520-byte sectors, IDs 65535 and 65536, chain failures, partial reads, cache admission and cleanup. |
| 2 | Binary and smart readers | Verify widths, signs, byte order, offsets, sentinels, strings, smart boundaries and truncation. Share only equivalent operations. |
| 3 | JS5 tables, containers and group splitting | Match reference tables, CRC and version boundaries, decompression and every file ID and byte in affected groups. Preserve raw transport bytes and standard-library codecs. |
| 4 | Varbits and inventories | Reconcile packed and dump values, names, capacities, parameters and missing IDs across runtime and tools. |
| 5 | Enums, structs and parameters | Preserve key and value types, defaults, symbolic lookups and consumer-specific missing-value behaviour. |
| 6 | Items, NPCs and scenery | Compare each family separately, including transforms, actions, collision and definition consumers. Preserve server-owned gameplay data. |
| 7 | Animation and model data | Verify Python consumers, references, frame and model IDs and decoded fields. Leave client-only formats with their existing owners. |
| 8 | Interfaces and CS2 scripts | Check packed interfaces and scripts against dump consumers, component IDs, operands, jumps, switches and symbolic references. Preserve execution behaviour. |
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
