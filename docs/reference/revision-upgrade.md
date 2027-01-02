# Revision upgrade and protocol comparison

Keep the current build usable until both clients and their data agree.
Start with [project rules](../../AGENTS.md#client-and-rendering-references).
Use the exact reference SHA for each input. Keep all research trees outside Git.

## Client archive

1. Use the latest complete owner-supplied revision 243 archive. Check the
   root `handoff_rev243_deob.md` and `named/README.md` when available.
   For the [current D2 archive](../evidence/cache-readers.md#inputs-and-reproduction)
   use `tools/d2/README.md` and the matching embedded mapping files.
   The older client archive checks used the `af462cc9` build
   (archive SHA-256 `b26c14efbceeac0edca68ef03e3b9558e842578f29e9207c9784859d279e6e4d`).
   For each build, record its digest, use its matching mappings and run
   `python tools/verify_bundle.py` from an untouched extraction.
   The injected 1.13.10 input is SHA-256
   `61a4e006b3f830073fd4a5830faa7f430cc1d8bba4ea4b40e9822cb105c22a94`.
   Confirm revision 243 in `Client.init` (`direct/client.java`) →
   `GameEngine.startThread` (`uu.ahb(IIIIB)V`). Check the stored value via `Client.getRevision`.
2. Preserve input, output, tools, source, patches, logs, indexes, manifests
   and the entire named tree, including all ten 1.13.1–10 JARs, r241 snapshot
   and original members, libraries, manual decisions, matcher and work files.
   Prepare the next build separately with its own versions, counts and hashes.
3. For the core trees use Python 3.10+ and JDK 21 with
   `python tools/rebuild.py ../rebuilt` into an unused destination.
   See `source/REBUILD.md` for the standalone tool.
   For readable output use a working copy under `named/` and follow
   `tool/setup.sh`, `tool/match.sh`, `tool/build.sh`, `tool/check.sh` in order.
   The full package can reuse `work/r241src/` and compiled classes.
   Check the setup script in older packages for an external r241 checkout.
   Recompiling r241 requires JDK 17 and Gradle cache dependencies.
   Keep each build with its matching TSVs. The matcher check uses core verification.
4. Recheck raw constructors, overloads and static owners before comparing
   methods. Verify numeric behaviour against the injected JAR with
   `javap -p -s -c -classpath input/injected-client-1.13.10.jar da` or equivalent.
   In the package with digest `a3824230270b3a37e7de3e5349a029a289a8e752524440666eae8b1884459af4`,
   the cleaned actor-size calculation is unreliable. The original
   `Actor.getSize` (`da.ge(Lda;B)I`) returns 1 for the default actor and
   `Actor.resetIfOutOfBounds` (`da.kq(Ldf;Lda;)V`) scales by 64.
   In `Client.doCycleLoggedIn` (`client.in(I)V`) the crosshair advances by 20 toward 400. Check units,
   signed overflow and active uses before porting any inferred expression.
5. Match the GPU plugin release and verify its checksums. Update client,
   GPU and cache pins together after verifying the target. Check revision-specific
   masks, transformed fields and all affected senders and receivers, including
   native login, browser relay, widgets, world entities and rebuilds.

For game text, recheck Buffer.readStringCp1252NullTerminated
(`ze.dr(B)Ljava/lang/String;`), Cp1252Extension.decodeStringCp1252
(`go.ac([BIIB)Ljava/lang/String;`) and StringUtils.hashString
(`jb.ak(Ljava/lang/CharSequence;B)I`) against the target injected client.
[Python game text](../../api/cache/text.py) serves both definitions and
packets. Counted Huffman text omits zero bytes, terminated text stops at
the first zero and group hashes add signed bytes. Preserve the separate
[credential and browser boundaries](../evidence/cache-readers.md#runtime-and-wire-ownership).
Repeat the [character controls](../evidence/cache-readers.md#character-and-cursor-controls)
when changing encoders or upgrading the cache.

## Cache snapshot

Recheck [JS5 delivery](../evidence/cache-readers.md#stage-3-verification)
against IndexDataBase.decodeIndex (`vs.nz(Lvs;[BB)V`) and buildFilesInternal
(`vs.pj(Lvs;I[II)Z`). Confirm protocols, flags, signed names, lengths,
CRC coverage, disk trailers and every file in stripe order. The world
store shares the admitted config reference only during construction.
Use a fresh store for each snapshot. Recheck both master and raw ranges.

For [packed chat](../evidence/cache-readers.md#packed-chat-ownership)
follow Client.runLoadingStages (`an.av(I)V`) through the named group
and empty file lookup. Verify the archive, file order, 256 bytes and
injected wire vectors before replacing the revision pin in
[load_huffman](../../net/huffman.py). Each world's player registry owns
one codec. Test public, private and browser delivery with the tracked
binary absent. Keep the binary for independent offline comparisons.

When upgrading revisions, compare RuneLite’s latest [regions.txt](https://github.com/runelite/runelite/blob/master/runelite-client/src/main/resources/net/runelite/client/plugins/gpu/regions/regions.txt) with the importer’s pin. Review the changes, update the [importer pin](../../web/scripts/runelite/import-map-areas.mjs) and [BSD notice](../../web/render/LICENSE-mapAreas.txt) together, then run `node web/scripts/runelite/import-map-areas.mjs` from the repository root. Repeat with `--check` to compare against the pin.
Extract the new disk cache and generate the replacement JSON from the repository root.

```powershell
python -m web.cache_transport --cache "C:\path\to\new-cache" --cache-id <OPENRS2_ID> --revision <REVISION>
```

Save the output to `web/game-cache.json` and refresh `data/osrs-dumps` and the snapshot-specific catalogues in `data/definitions` to match the archive.
The command defaults to the active client revision. A new protocol revision also requires
porting and verifying packet and cache formats.

Compare the generated manifest against [game-cache.json](../../web/game-cache.json).
The 2796 hashes cover indexes 2, 5, 7, 8 and 9. Verify separate archives
such as interfaces (3) and scripts (12) from their bytes. Repeat the
[full and integration checks](../../AGENTS.md#verification-and-delivery)
with the target cache before retiring the baseline.

## Revision symbols

Commit the complete matching [osrs-dumps](../../data/osrs-dumps) snapshot
with each revision. Record its source revision and Git tree ID alongside the
cache pin. The server uses these [symbols](../../AGENTS.md#revision-symbols)
directly. Keep the full tree searchable for developers and AI sessions.

Compare the old and new name-to-ID and ID-to-name mappings by namespace,
including aliases, unused entries and type annotations. Review added,
removed, renamed, reassigned and conflicting entries against their callers
and the target cache where applicable. Check long-varp membership by ID,
registration order, commands, login and save compatibility. Recheck any
names sourced from headers when a symbol file becomes available. Report
unresolved cases explicitly. Never guess a replacement from display text,
reuse an old ID on name loss or copy a stale mapping into the new revision.

Use the [cache audit](#include-cache-references-in-the-same-report) for
declared references and compare the full symbol sets separately. Repeat
the [runtime checks](../plans/cache-readers.md#runtime-acceptance) for
migrated readers with the new snapshot and clean process state.

For [player variables](../evidence/cache-readers.md#stage-4-verification),
compare every 2/14 tuple with VarbitComposition (`pr.<init>(Lze;)V`).
Check 2/16 parent IDs and both symbol maps before starting a world.
Preserve `varp.sym` long markers even when the packed type is empty.
Recheck signed reads, wire widths, first-write order, reset and save
filters. Use a new world per snapshot. The offline audit reads
`dump.varbit` independently of the runtime projection.

For [inventory capacities](../evidence/cache-readers.md#packed-inventory-capacities),
compare every 2/5 record with the target InvDefinition and every
`inv.sym` row in both directions. Check the full runtime `INV_SIZES`
table, including cargo holds, against packed sizes. The static audit
reads the hold range from the selected Git revision without importing
its code. Review any new declaration form before extending the scan.
Startup rejects a mismatch before character loading. Investigate the affected saves
and plan any conversion before changing a declaration. Recheck the
unknown-ID fallback, preview layout, shared shop and temporary exchange
storage separately. Keep `dump.inv` available for offline comparisons.

For [packed enums](../evidence/cache-readers.md#stage-5-verification), replay
2/8 in order with EnumComposition (`os.<init>(Lze;)V`). Check both type
bytes, defaults and duplicate positions, then compare first matches and
explicit last-write maps separately. Check enum.sym and every typed key
and value against the matching namespace, including quoted object tokens,
components and the spot label exception. Exercise both tournament lists,
spellbooks, staff affinities, recipes, slot maps, emotes and settings.
The world supplies packed data even on a warm interface/script load.

For [parameters and structs](../evidence/cache-readers.md#packed-structs-and-parameters),
compare param.sym and struct.sym in both directions, including aliases
and parameter annotations. Use ParamDefinition (`ps.<init>(Lze;I)V`) on
2/11 for types, defaults and membership. Recheck the type dispatch
length and long IDs separately from DB string handling. Replay
StructComposition (`pd.<init>(Lze;I)V`) on 2/34 and InvDefinition
(`ok.<init>(Lze;)V`) on 2/5. Check the first occurrence across repeated
249 blocks, signed long and string values, and item, NPC and scenery
alignment. Verify all settings rows in order, their symbolic parameter
keys, server missing values and the browser-only dialogue override.
[World-local settings](../evidence/cache-readers.md#settings-catalogue-ownership)
must use the current packed groups even on a warm start.

For [DB rows and schemas](../evidence/cache-readers.md#db-rows-and-schemas)
replay 2/38 and 2/39 with DBRowConfig and DbTableType. Compare every
type dispatch slot, ordered tuple, schema default and absent column.
Recheck dbrow.sym and dbtable.sym both ways and the composite paths and
annotations in dbcolumn.sym. Compare catalogue and sailing indexes with
the old snapshot before releasing the repository. Validate type 42
independently in each client. Recheck [browser types](../../web/rs/config/db/ScriptVarType.js)
before accepting any new wire type.

Replay [world entity records](../evidence/cache-readers.md#world-entity-records)
with the current constructor and verify ship layouts independently.
Check opcode 28 in both clients before adopting any record that sets it.
For [music](../evidence/cache-readers.md#packed-music), compare table 44
and archive 21 indexes, MIDI availability in archive 6, dbrow.sym,
midi.sym and musicmulti varps. Preserve all aliases, region indices
including hidden rows, visible slot order and server defaults. Account
for the 15 out-of-range region slots before changing their treatment.
Verify fresh and warm startup without dump.dbrow.

## Compare pinned protocol revisions

Run `tools.protocol_diff` from Python_RS with a local rsprox checkout. Both revisions can come from the same rsprox commit when it contains both trees. Use a full Python_RS history for the pinned historical test.

```powershell
git clone https://github.com/blurite/rsprox.git ../rsprox
git fetch origin rev239:refs/remotes/origin/rev239
$pin = "ff7f31d0ab2bb50f6d17955cbf714ef71923eafa"
$comparison = @("--rsprox", "../rsprox", "--old-ref", $pin, "--old-revision", "239", "--target-ref", $pin, "--target-revision", "243")
python -m tools.protocol_diff @comparison --python-ref f6e9696b33bddc6a264f03b75ad388309abc9c6e --python-catalogue net/protocol_defs_r239.py > protocol-239.md
python -m tools.protocol_diff @comparison --python-ref dd50802067b285bfec8a12da4ea2d00a4ae06300 --python-catalogue net/protocol_defs_r243.py > protocol-243.md
$env:PYTHON_RS_RSPROX_CHECKOUT = "../rsprox"
python -m unittest discover -s tests -p "test_protocol_diff.py" -v
```

Use `--format json` for scripting. Both formats identify the exact commits, show old and target rsprox declarations alongside Python_RS, and list codec evidence and actions. Negative catalogue IDs are sentinel values for packets without a standalone opcode. Duplicate nonnegative opcodes and declarations the parser cannot resolve appear in diagnostics.

A review can supply `--alias server_to_client NPC_INFO_SMALL_V5 NPC_INFO_SMALL_V6` after confirming the relationship. Unmatched names remain visible individually until a mapping is supplied. Use `--unsupported` with a direction and packet name for an intentionally unsupported packet. A missing Python declaration requires review of support and naming.

The current probes compare five packet layouts. The Python source probes and frozen vectors cover movement, opening a sub-interface, setting event ranges and large varps. A Python source refactor or a new decoder layout can require another probe. The minimap probe verifies Python's movement prefix, and its additional telemetry remains for review. All other codec rows point to a likely decoder or its directory for manual review. A catalogue match alone leaves those rows open. Review those cases with pinned rsprox and RsProt before changing production bindings.

For manual revision 243 client checks, search the current archive’s
`named/src/` first. Follow the [client reference guide](../../AGENTS.md#client-and-rendering-references)
to verify field order, widths, byte order, transforms and masks in the live
encoder or decoder. The archive's `named/changes.tsv` compares 241 with 243.
Even a `same` row can hide a layout change. Use the pinned probes for 239 → 243.

The pinned 239 audit identifies the old layout for all five probes, while the pinned 243 audit identifies the target layout. In the offline regression a seven-byte IF_OPENSUB with opcode 1 and the old transform order is still flagged for a codec port.

### Packet reader boundaries

For the [D2 revision 243 replay](../evidence/cache-readers.md#stage-2e-verification),
compare the injected catalogue and actual field operations separately.
Client frames arriving at [PacketReader](../../net/packet_framing.py)
use one ISAAC byte. Native server reception uses a smart opcode with a
second word only for a wide header. Lengths remain clear. Keep fragmented
input state per connection. [Interface dispatch](../../net/interface_codecs.py)
requires exactly two bytes for an object selection before resuming a prompt.

WorldView.updateWorldEntities (`ix.ao(Ldf;Lzd;I)V`) reads an unsigned
view index and signed config ID on ADD. [Membership tracking](../../net/worldentity_codecs.py)
keeps dimensions in chunks. Consume the transformed flag byte before the
config on ADD and the plain flag byte after any coordinates on retained
views. Both paths place optional fields after the coordinate section,
one byte for bit 0 then three for bit 1. The observer rejects unknown
bits and computes the full replacement before relay drops stale views.
Current server writers emit zero flags.

### Include cache references in the same report

Supply two decoded `osrs-dumps` directories to include the cache audit. Keep the selected dump snapshots with the upstream pins for the upgrade. For the historical 239 → 243 rehearsal, export `data/osrs-dumps` from the pinned `rev239` tree into a separate directory and use the current revision-243 dump as the target.

```powershell
python -m tools.protocol_diff @comparison --python-ref HEAD --python-catalogue net/protocol_defs_r243.py --old-dumps ../rev239-dump/data/osrs-dumps --target-dumps data/osrs-dumps > upgrade-audit.md
python -m tools.cache_diff --python-ref HEAD --old-dumps ../rev239-dump/data/osrs-dumps --target-dumps data/osrs-dumps --format json
```

The audit follows OpenRune's approach of checking project references against a target snapshot and reporting the files that use them. Python_RS reads declarations, aliases and common import-based usages from the pinned Git tree without executing that tree's Python. It reuses the dump readers for interfaces, varbits, client scripts and inventories. It reports missing and unassigned symbols, mismatched declarations, and changes such as an unchanged varbit ID with a different parent or range. JSON includes every audited declaration. Markdown lists differences and items needing review. [OpenRune GamevalChecker](https://github.com/OpenRune/OpenRune-Server/blob/599c8b77b8c9ad8965535d91b90a00c35521a8e5/or-cache/src/main/kotlin/dev/openrune/tools/GamevalChecker.kt)

This audit covers the shared declarations in `api/config/refs.py` and inventory capacities in `engine/game/inv.py`. Caller locations are a static index of common imports and attribute references. Hardcoded IDs, runtime lookups, definition formats, and packed cache verification need separate evidence. Verify the revision and provenance of both decoded dumps when supplying them. For a future revision upgrade, keep changed definitions in the review even when Python already declares the target ID.
