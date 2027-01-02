# Revision 243 cache and definition readers

Controls for the [migration plan](../plans/cache-readers.md) on
`rev243_pure_python`. The [Stage 1 replay](#stage-1-verification)
supersedes the original disk findings. [Stage 2A](#stage-2a-verification)
supersedes the large smart and NPC icon findings. [Stage 2B](#stage-2b-verification)
supersedes the short smart, packed integer and chat prefix findings.
[Stage 2C](#stage-2c-verification) supersedes fixed-width and provider findings.
[Stage 2D](#stage-2d-verification) supersedes text, base action and hash findings.
[Stage 2E](#stage-2e-verification) covers the complete binary inventory and combined replay.
[Stage 3](#stage-3-verification) supersedes the JS5 file and chat source findings.
[Stage 4](#stage-4-verification) supersedes the variable and inventory reader findings.
[Stage 5](#stage-5-verification) supersedes the enum, struct and parameter findings.
[Stage 5A](#stage-5a-verification) supersedes the original DB, world entity and music findings.
Other definition comparisons come from the Stage 0 audit of
`ed7c04add5d256ae9dda3ef2cab7a28c0485560f`.
Migration of non-symbol dump reads remains open. The [runtime boundary](../plans/cache-readers.md#runtime-boundary)
retains revision-matched symbols by owner decision.

## Inputs and reproduction

Use CPython 3.12.16 with assertions on, OpenJDK 21 for inspection and a clean
export of the commit above. Keep archives, extracted files and diagnostic
programs outside Git. Use the owner's D2 handoff at `tools/d2/README.md`,
which supersedes the historical text in `handoff_rev243_deob.md` and
`named/README.md`. The older archive digest in the [upgrade notes](../reference/revision-upgrade.md#client-archive)
identifies a different build.

| Input | SHA-256 |
|---|---|
| D2 `r243.zip` | `b32fee1819ce00002c799ceaeaa5325f657f62f7a8be54afe97b00e6d32c4135` |
| `named.zip` | `d9a12288618f6f85ec33425057015f17d837805a2efb54ff4f680439eaf64082` |
| `input/injected-client-1.13.10.jar` | `61a4e006b3f830073fd4a5830faa7f430cc1d8bba4ea4b40e9822cb105c22a94` |
| `named/mapping/candidates.tsv` | `b07183af80ee4563852d1a97c62368ef3691d456358eed8f94ad5d223bc42d97` |
| `named/mapping/methods.tsv` | `e761f26316e95ac73c934c50fa0314f905679812baf4ceb04b17a7d84399e6b0` |
| `named/work/named.jar` | `157aa3593fc3cc241445761c551fa53aad64f42b40e41d66d194f640b0cb8818` |
| `b243-2026-12-09-12-15-05-openrs2#2796.zip` | `3d8b8dac51720cb1d1fa6252e9aa8106acbf42823e932e22f2959d33a9187680` |
| `cache/main_file_cache.dat2` (253,878,840 bytes) | `0518d2aa867f5b30e229737b3a19f185d9d07e5ca13bbf0b2d50108c1ae08582` |

The dump tree is Git object `00342ee959371f6bf50897652a868586bca5d446`.
Compare non-directory ZIP member sets under `named/` and uncompressed
contents by path. All 2,499 files match, with no missing or extra entries.
These are two copies of one source tree. D2 bundle verification passed
4,611 digests, 32 JARs, original and cleaned declarations, 14,184 current
links and both readable JARs. There are 744 class, 5,551 field and 8,633
method mappings, including 1,081 descriptive names across the three kinds.

From the repository root, set `D2` to the untouched extraction and
`OSRS_CACHE_2796` to the directory containing DAT2. Use a separate directory
for the dump snapshot if running against another checkout.

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHON_RS_TEST_CACHE="$OSRS_CACHE_2796"
git rev-parse HEAD HEAD:data/osrs-dumps
(cd "$D2" && python3 -B tools/verify_bundle.py)
python3 -m web.cache_transport --cache "$OSRS_CACHE_2796" --cache-id 2796 --revision 243 | diff - web/game-cache.json
git grep -nE 'CacheStore|open_cache|read_group|ArchiveIndex|split_group_files|main_file_cache|container_size' -- '*.py'
git grep -nE 'DumpsLoader|EntityDefs|dumps_loader|dumps_path|dump\.|\.sym|_sym\(|\.cs2|\.if3|\.pkl' -- '*.py'
git grep -nE 'struct\.|from_bytes|unpack_from|smart|JagBuf|PacketBuffer|decode_|read_bytes|json.load|\.read_text' -- '*.py'
```

The manifest diff was empty. Directory validation also passed. The five
pins cover 255/{2,5,7,8,9} only. Additional raw reference hashes measured
here are 3 `0972dc45b5d8c4a88082eb4445f158c1671822edc7a71a06ce2fac8ebc15cab3`,
10 `84fb04a2dc52f8abdfc9e3f33220f960c6554b36c1cb2fdb6e276b6e032bc266`
and 12 `1f88d76db13733f579f4942130d942c0475e55cd840e25cea53448a96155ef58`.
These identify this input, without adding new runtime pins.

## Client evidence

Start with `named/src`. Join `named/mapping/{classes,fields,methods}.tsv` by
**raw r243** including the descriptor, check `direct-methods.tsv` and the
actual call in `direct/<owner>.java`. Cross-check `audit/implementation-candidates.tsv`
against `audit/null-only.tsv`. Inspect the original class, including the caller,
using the bundled ASM printer. For example, from D2 run

```sh
java -cp named/lib/asm-all.jar:input/injected-client-1.13.10.jar org.objectweb.asm.util.Textifier vs | grep -v '@'
```

The following are static call and instruction checks. The original Stage 0 comparisons
used independent Python interpretations. Subsequent replays also execute
the injected classes as specified in each section. `Client.init` (`client.init()V`) passes 243 as the
third integer to `GameEngine.startThread` (`uu.ahb(IIIIB)V`). The write to
`acb.at` multiplies by 644387507 and `client.getRevision()I` reads with
1906994299, inverse modulo 2³². Check the named entry point explicitly
because the original has multiple similar calls.

| Readable operation | Live raw path or dispatch edge |
|---|---|
| ArchiveDisk.read | `qe.aj(ILvn;Lvv;B)V` and `vt.run()V` → `vn.ao(II)[B`, guard 1686008871. See `direct/vn.java` line 15. |
| Archive.load / write → IndexDataBase.decodeIndex | `vv.rd(Lvv;Lvn;I[BZI)V` → `vv.br([B)V` → `vs.nz(Lvs;[BB)V`, also `vv.lc(Lvv;I[BZZI)V` → `vs.nz`. Negative guards on both calls. |
| IndexDataBase.takeFile → buildFilesInternal | `vs.cl(III)[B` → `vs.cm(II[II)[B` → `vs.mo(I[I)Z` → `vs.pj(Lvs;I[II)Z`. Check `direct/vs.java` lines 37, 604, 2752 and 418. The injected wrapper can apply RuneLite overlays after reading. Compare the packed input before overlays. |
| Decompress and hash | `vs.nz` and `vs.pj` call `sc.br([BB)[B`. `StringUtils.hashString` is `jb.ak(Ljava/lang/CharSequence;B)I` → `an.ao(CB)B`. |
| VarpStorage.getVarbitValue / VarpDefinition | `gm.al(IB)I` → 2/14 → `pr.<init>(Lze;)V`, then `ln.ac[high-low]`. `hk.al(II)Lop;` → 2/16 → `op.<init>(Lze;)V`. |
| InvDefinition / EnumComposition | `jb.al(II)Lok;` → 2/5 → `ok.<init>(Lze;)V`. `dg.al(II)Los;` → 2/8 → `os.<init>(Lze;)V`. `ch.bk(ILbm;ZI)I` calls `os.aq(II)I` and `os.jr(Los;IS)Ljava/lang/String;`. |
| ParamDefinition / StructComposition | `mq.ao(II)Lps;` → 2/11 → `ps.<init>(Lze;I)V`. `dj.al(II)Lpd;` → 2/34 → `pd.<init>(Lze;I)V`. Shared parameter lists use `lv.ao(Lze;Lzc;B)Lzc;`. |
| DBRowConfig / DbTableType | `nh.al(II)Laaf;` → 2/38 → `aaf.<init>(Lze;II)V` → `hs.aj(Lze;[[Ljava/lang/Object;[[II)V`. `rn.al(IB)Laas;` → 2/39 → `aas.<init>(Lze;II)V`. Both reach `jp.ax(Lze;[II)[Ljava/lang/Object;`. |
| WorldEntityConfig | `jk.al(II)Loc;` → 2/72 → `oc.<init>(Lze;I)V`. `kr` is a type selector. |
| ItemComposition / NPCComposition / ObjectComposition | `gs.ax(II)Lor;` → 2/10 → `or.<init>(Lze;ILor;Lor;Z)V`. `mt.ax(II)Lpv;` → 2/9 → `pv.<init>(Lze;I)V`. `ik.al(IB)Loa;` → 2/6 → `oa.<init>(Lze;IZ)V`. Client ObjectComposition means scenery. |
| RuneLiteMapLoader | `rl4.rg()Z` → `rl4.to([BIIII[Lgj;)V` → `rl4.os(Lze;IIIIII)V` and `rl4.ru(Ldf;[BII[Lgj;)V` for region objects. Instance variants `bz` and `gl` are separate. |
| Animation / SpotAnimationDefinition | `dd.ao(II)Lod;` → 2/12 → `od.<init>(Lze;I)V`. `qi.al(II)Lol;` → 2/13 → `ol.<init>(Lze;I)V`. |
| Texture / ModelData | `ef.<init>(Lvs;Lvs;IDI)V` → `fo.<init>(Lze;)V`. `eb.<init>([B)V` dispatches to `eb.av([B)V`, `eb.ap([B)V`, `eb.ag([B)V` or `eb.iz(Leb;[B)V` by footer. |
| WidgetDefinition / Script | `lm.gc(Llm;II)Z` selects `lw.ax(Lze;I)V` or `lw.aj(Lze;B)V` and may call `lw.px(Llw;Lze;B)V` for metadata. `ai.ao(IB)Lbm;` → `xg.ax([BB)Lbm;`. |
| Huffman | `an.av(I)V` looks up `huffman` with an empty file name → `kw.<init>([B)V`. |

Excluded null-only bodies include `vs.co`, `vs.cj`, `vs.cc`, `vs.cy`, `vv.ab`,
`pr.al(IB)I` and `lm.at(II)Z`. A caller count alone would have admitted
several. For example, `vs.pj` calls `vs.cj` on its null branch. The ordinary
path uses signed reads in `vs.pj`. For the mask generator `ln.<clinit>()V`,
the decompiler shows a byte local. The injected loop doubles an integer
with `IADD` and `ISTORE`, without byte narrowing.

## Disk and transport controls

The following Stage 0 observations describe the original reader.
See [Stage 1](#stage-1-verification) for the corrected behaviour.

### Complete snapshot

Read the indexes independently of [CacheStore](../../api/cache/cache_store.py).
Use unsigned big-endian lengths and pointers. For each six-byte slot take
the first three bytes as length and the next three as sector. Skip the
all-zero holes. Read DAT2 by absolute offset `520 * sector`. Require the
group, ordinal starting at zero and archive in each header, and a pointer
in range. Copy only the remaining payload capped at 512 or 510. The header
is `group:u2 or u4, ordinal:u2, next:u3, archive:u1`, switching to u4 **above**
65535. Reject sector zero while data remains. Compare the result with
`read_group` with `group_cache_budget = 0`. For any difference, continue
downstream checks using the independently recovered group.

| Population | Result |
|---|---|
| 25 reference slots | 23 present, holes 16 and 23. All reference bytes matched. |
| 121,759 ordinary groups | 121,758 byte matches, one false miss, no other differences. No missing or extra populated IDs versus the reference tables. |
| 488,228 sectors | All standard headers, all final next pointers zero. Largest ordinary entry 827,278 bytes at 22/837. Largest reference 529,368 at 255/7. |
| Containers | Ordinary groups have two trailer bytes. 112,703 gzip, 4,625 bzip2, 4,431 raw. References have no trailers, respectively 15, 7 and 1. |
| Group contents | All 121,759 CRC32s, low 16 version bits and both length columns agree. All 779,097 file IDs and byte strings matched the Python split on independently supplied bytes. 4,309 multi-file groups use one stripe and 11,237 use three. |

For a deterministic cross-check, feed SHA-256 in ascending ordinary
`(archive, group)` order with `struct.pack(">BII", archive, group, len(raw))`
then the complete disk bytes including version. Expected
`748636d054a9a9bfd2fe69b330bf04baf669b71b4ceab5a59b9a3a519aa862c7`.
The synthesized 205-byte master hashes to
`dec93009064e0c02ec766690261fb014ba4259202b085b9fee81b85efdd39375`.

**First difference, 24/19.** Seek to byte 114 in idx24. Entry
`000110077324` points to sector 488228, the last 280 bytes of DAT2.
Header `0013000000000018` leaves exactly 272 bytes. SHA-256 of those bytes
is `7c95e76c782466e35e75d143e74ae44d2ebe765f3900898fa6730098ce6ce2a2`.
The first nine bytes are `0200000105000001d6`. CRC32 of the 270-byte
container is `ffa04e2a`, version `0001`. It inflates to 470 bytes and splits
into 26 files. Python demands another 240 bytes of padding. The client
requests header plus required payload. This is a disk read failure before
decompression. No claim is made that a normal session requests this group.

To inspect the failing group directly on Linux, run

```sh
(cd "$OSRS_CACHE_2796" && dd if=main_file_cache.idx24 bs=6 skip=19 count=1 status=none | od -An -tx1)
tail -c 280 "$OSRS_CACHE_2796/main_file_cache.dat2" | head -c 8 | od -An -tx1
tail -c 272 "$OSRS_CACHE_2796/main_file_cache.dat2" | sha256sum
```

### Fresh-store controls

Use a temporary directory per case, archive 2 and both group IDs 65535
and 65536. Write zero sector 0, then sector 1 with the matching header,
ordinal zero, next zero and `abc`. Pad to 520 unless stated. Write `6*g`
zero index bytes then `000003000001`. Read twice and close. Check counters,
cache contents and handle state. Change one input at a time.

| Case | Observed Python | Client rule or required outcome |
|---|---|---|
| Padded, exact unpadded, one byte short | `abc`, `None`, `None` | Accept both complete cases. Reject actual truncation. |
| Change group to g−1, ordinal to 1, archive to 3 or next to 99 | Each returns `abc` twice, one hit and three bytes admitted | Reject each, including an out-of-range final pointer. |
| Final next points to sector 1 with payload complete | `abc` | Client range checks but does not follow it. Preserve this distinction. |
| Length capacity + 3, full first payload of `x`, next 2 and padded ordinal 1 containing `abc` | Correct 515 or 513 bytes | Preserve both layouts. |
| Same length, first sector `abc` plus zeros, next 0 or 1, no second sector | Reads reserved block zero or repeats `abc` and caches the result | Fail early end or repeated ordinal. Size bounds the loop but does not validate it. |
| Next 2 with no sector 2 | `None`, zero hits and zero admitted bytes | Retain. |

Handles closed in these controls. `vn.ao` bounds the initial and subsequent
pointers by floor(file length / 520), checks a configured maximum and
converts I/O failure to null. Python checks short index reads, zero size and
initial zero, ignores the parsed header identities and can propagate OS
errors. Keep sparse holes absent. Test an explicitly allocated zero-length
entry separately from a hole. Check caller expectations for invalid arguments
and I/O exceptions before changing them. The client constructs ordinary disks
with 1,000,000 and the master disk with 750,000 as limits. Do not apply the
constructor's initial 65,000 to all groups.

### Ownership, delivery and cleanup

| Path | Current behaviour and decision |
|---|---|
| [Discovery](../../config.py) and [installer](../../api/cache/cache_installer.py) | Retain explicit path validation without installation, then the default search of project cache and DATA_DIR/cache. Only a missing default downloads. Preserve bounded download, member allowlist, exclusive staging files, temporary cleanup, validation and index publication before DAT2. `validate_cache_directory` uses a closing store, the five digest checks and a nonempty index for every present reference. It can pass with the 24/19 fault. Adding a mandatory full scan to every boot is unwarranted. |
| [Native launcher](../../main.py), [browser launcher](../../web/__main__.py), standalone [server](../../game_server.py) | `start.py` reaches the browser launcher. Both main paths prepare the cache before `main.start_server`. Standalone CLI also prepares before `run_server`. `OsrsServer` owns one store through GameServer construction, listener and tick lifetime. Constructor failure closes the store. Stop closes listeners, stops ticking, cancels and gathers handlers, shuts down sessions and bots and closes the store in the final block. Test bind/tick-start failure before return to the launcher and stop failure before that block. Neither is covered by the constructor catch. |
| Shared store | Retain lazy index handles and immutable read-through bytes keyed by archive and group. The 256 MiB admission ceiling stops new entries without evicting old ones. Zero disables admission. Counters count lookup attempts. `close` closes handles, without clearing cached bytes or preventing warm hits. Avoid sharing seek cursors between workers. Verify failed reads never enter the cache, repeated close, budget boundaries and release of the owning world. |
| [Native JS5](../../net/js5.py) | `_on_connect` → `handle_js5`. 255/255 calls `build_master_index` with zero pairs for holes and CRC32 over each container plus reference version. `read_master_index` has no tracked caller and addresses a different disk slot. Remove only after checking external use. `encode_js5_response` strips trailers, prefixes u1/u3, sends 508 bytes then 511 per continuation after ff. Preserve XOR, drains and writer cleanup. |
| [Browser bridge](../../net/browser_server.py) | `serve_browser` → `CacheScenes` validates with a temporary store, reuses prepared scenery selectors or loads 2/6 standalone, and closes after manifest construction. The curated group route omits archive 24 and filters 2. It returns full disk bytes using a fresh store per uncached group, finally closed. Missing routes yield 404, indexed read failure 500. Retain one manifest, 128 group LRU entries, shielded in-flight tasks, semaphore and executor shutdown. |
| [File transport](../../web/cache_transport.py) | `respond_cache_file` independently serves complete indexes and a single DAT2 range up to 16 MiB. `read_cache_file` uses a scoped handle, length and before/after ETag checks. This bypasses sector decoding. Preserve range status and bytes separately from group responses. The module CLI generates reference hashes and closes even on failure. |

To replay the native failure, feed an asyncio reader revision 243 as u4,
16 zero bytes, then hex `01180000130102000005` and EOF. Collect writer
calls until `IncompleteReadError`. Observed acknowledgement `00` then
796 bytes starting `02000005`, with a missing-group warning for 24/19.
Passing the independently recovered group to the framer produces 274
bytes starting `18000013`, SHA-256
`29707d3eca7a888e91cd0c2fbc689ff9c9af77e81a68716fbff371f5ef861542`.
This is an in-memory handler check, without a live client.

## Stage 1 verification

**Disk result.** The D2 ZIP, injected JAR, mapping and named JAR pins,
standalone names ZIP, cache ZIP, DAT2 and Git dump tree matched the
[Stage 0 inputs](#inputs-and-reproduction). D2 bundle verification passed
again. The standalone tree had the same 2,499 unique files and identical
contents. The manifest diff was empty before and after. The three additional
reference hashes above also matched.

### Client and server boundaries

Start in the named JS5 package. Verify the original descriptors in the
mapping and direct indexes. Follow the non-null paths in direct sources
and inspect Textifier output from the injected JAR.

- Archive.loadIndex (`vv.ac(III)V`) and Archive.loadGroup (`vv.ax(II)V`)
  reach ArchiveDiskActionHandler.readArchiveDiskData (`qe.aj(ILvn;Lvv;B)V`).
  A queued write can supply the bytes first. Archive.loadAllLocalInternal
  (`vv.ag(B)V`) queues reads via `aae.ax(ILvn;Lvv;I)V` and `vz.ab(I)V`.
  The live runner is `vt.run()V`. Both disk calls pass 1686008871 to
  ArchiveDisk.read (`vn.ao(II)[B`). Exclude the null-only `qe.aj(I)Laar;`,
  `vv.aq(Lvn;I[BZI)V` and unrelated copies of the worker body.
- Client.setUp (`client.ip(I)V`) passes 750,000 for 255. Archive.createArchive
  (`br.ad(IZZZZB)Lvv;`) and Client.runLoadingStages (`an.av(I)V`) pass
  1,000,000. The constructor replaces its initial 65,000. The original
  read compares against 65535 before choosing a 510 or 512 byte payload.
  BufferedFile.read (`abm.ac([BIII)V`) throws on an incomplete request.
  The data monitor, write queue and client retry paths belong to the JVM.
- [CacheStore](../../api/cache/cache_store.py) owns the only Python sector
  walk. Both layouts unpack group, ordinal and a combined next/archive word.
  Bound the initial and every following pointer by the open snapshot's
  length divided by 520, rounded down. An in-range final link is ignored.
  Reject zero while bytes remain. A cycle fails its next ordinal check
  before any bytes reach the cache. The size limits prevent ordinal wrap.
  An allocated empty slot with a valid initial pointer yields empty bytes
  without admission. Empty references yield a zero master pair. Sparse
  slots and malformed reads yield None. Out-of-width IDs fail before seeking.
  The Python contract propagates OS failures to the owner so an unreadable
  disk cannot silently look like missing optional data. Use a new store
  for a changed snapshot.
- All existing callers already use this boundary. The synthesized master
  shares the index count operation. Removed unused fixed-layout constants
  and the uncalled disk-slot wrapper `read_master_index`. No tracked consumer
  used it, including historical Python searches. External scripts that need
  the literal slot can call `read_group(255, 255)`. Native requests use
  `build_master_index`. Keep version decoding and group splitting separate
  until Stage 3. No second server decoder or caller-specific padding remains.
- [Discovery and installation](../../api/cache/cache_installer.py), manifest
  generation, verification and browser setup open scoped stores. The world
  owns a store for the reference parser, DB and world entities, item,
  inventory and tournament enum splits, workbench checks, direct NPC,
  varbit and scenery reads, static maps and native requests. Offline probes,
  pose and terrain tools retain their scoped lifetimes. See the [caller
  inventory](#caller-recheck). The browser group LRU owns separate bytes.
  Raw file ranges, browser MemoryStore and the independent test assembler
  remain distinct. MemoryStore checks identities on intermediate sectors
  only. No browser implementation or runtime dump consumer changed.

### Replay and lifetime

Use the [complete snapshot procedure](#complete-snapshot) with the baseline
reader from `4d366fd62deee6d32ec3bac935125b578b065185` and the current
reader side by side. Disable admission, enumerate physical indexes and
independently parse the reference tables to exhaustion. Check every sector
against an absolute DAT2 slice, track unique sector IDs, compare both
readers directly with the reconstructed bytes, then verify trailers,
CRCs, sizes, inflation and [file splits](#reference-tables-compression-and-splitting).

- All 23 references and 121,759 ordinary groups matched. Zero missing, extra
  or changed successful IDs. All 63,452 ordinary holes and both reference
  holes stayed absent. All 488,228 sectors and 779,097 files checked.
  The ordinary stream and synthesized master retained the hashes above.
  The baseline missed only 24/19. The new reader returned its exact 272
  bytes. The earlier handler replay skipped it. The TCP regression now
  receives the pinned 274-byte response, then the 796-byte 2/5 response
  and the framed master without losing alignment.
- [Disk and lifecycle regressions](../../tests/test_cache_store.py) cover the
  fresh-store matrix above, fragmented and contiguous reads, both size
  limits, budget boundaries, retry after I/O failure, warm hits after close,
  failed bind, interrupted start and stop, and handle cleanup. Shutdown
  stops accepting, stops ticks, cancels and gathers handlers, drains world
  state, waits for listeners and closes the cache even on earlier failure.
  Standalone modulus publication is inside the cleanup scope.
- Additional synthetic replay with Python Random(243) shuffled sector
  positions for groups 0, 1, 65534, 65535, 65536, 65537, 0x10402 and
  0xffffff. For each ID use lengths 1, capacity minus one, capacity,
  capacity plus one, twice capacity, twice capacity plus one and eight
  random lengths through 40,000. All 112 matched. Flip one archive bit
  in a randomly selected header, reopen and reread. All 112 failed with
  no admission.
- Installed the actual archive in temporary storage with only the download
  stream substituted. Compared every installed file and verified offline
  reuse and explicit selection. With four world workers all 2,964 map reads
  ran on the coordinator. NativeClientR243 connected twice to a real world,
  reached readiness at (3222, 3218, 0), saved and disconnected with no
  additional map reads. HTTP checks covered warm group reuse, a DAT2 range
  clipped to the final 280 bytes, excluded 24/19 and 2/2 routes, indexed
  identity failure (500), retry, worker handle closure and executor join.
- A post-stop weak reference remained live after collection. The global
  command map held the house plugin, game and cache through a closure.
  [Construction](../../content/skills/construction/construction.py) now
  selects the plugin from the world passed by PlayerInputProcess through
  command dispatch. The [two-world regression](../../tests/test_construction.py)
  caught the wrong-world call before the fix. Repeating the native run
  released the store after collection. OpenRune at the [project pin](../../AGENTS.md#setup-and-reference)
  passes the active player from ClientCheatHandler to CheatCommandMap.execute.
  No matching house debug command was found. House rules are unchanged.

### Client checks

With both cache environment variables set to the extraction, run
`python -m tools.verify --full`. This run included the optional
[pinned protocol comparison](../reference/revision-upgrade.md#compare-pinned-protocol-revisions)
using PYTHON_RS_RSPROX_CHECKOUT. The system Chromium launcher lacked its
binary and the Playwright CDN was unavailable. The documented
`python -m tools.browser_test_config` fallback supplied Chromium 149.0.7827.0.
All 635 Node and 2,727 Python tests passed. The separate live test passed
all four logins on one account (first, Play, Escape and mobile). No failures,
errors or skips. The native check used the project's revision 243 protocol
client. The injected JAR comparison was static. No manual RuneLite or
Windows GPU acceptance is implied.

### Matched costs

Linux CPython 3.12.16, hash seed 42, local extracted cache, no OS page-cache
flush. Enumerate populated slots of index 255, then 0–24 in ascending order.
Time only the lookup loops. In a fresh process read all keys twice at zero
budget, then twice in a new default store. Repeat baseline, candidate,
candidate, baseline three times. These medians cover six processes per build.
The baseline tries 24/19 again on the warm pass.

| Measurement | Baseline | Stage 1 |
|---|---:|---:|
| First pass without admission | 371.26 ms | 321.39 ms |
| Repeated pass without admission | 351.29 ms | 310.29 ms |
| First pass with admission | 517.63 ms | 411.83 ms |
| Warm pass | 33.32 ms | 33.77 ms |
| Warm hits | 121,781 | 121,782 |
| Payload retained | 215,336,092 B | 215,336,364 B |
| Warm process RSS / peak RSS (KiB) | 255,712 / 255,508 | 255,690 / 255,490 |
| DAT2 bytes requested per fresh pass | 253,878,560 | 219,242,188 |
| DAT2 seek calls | 488,228 | 121,782 |

RSS uses Linux VmRSS and the independent ru_maxrss counter. Their small
differences, including occasional reversed ordering, do not establish a
memory improvement. The warm timing ranges overlap. Admission timings
varied between runs. Forwarding read and seek counters on DAT2 confirmed the
logical operation counts in a separate run. The warm pass went from one
failed reread to zero disk calls. Buffering affects physical I/O. All 366,446
intermediate links were adjacent. Seek again on a non-adjacent link.
69,279 one-sector entries avoid the accumulator and final conversion.
With 22/837 primed, admission off and tracemalloc started just before
rereading that group, peak traced bytes were 1,681,237 then 1,681,151.
Keep the existing 256 MiB payload budget and lazy indexes.

### Startup and release

Before editing, three fresh sequential [cold parse](#observed-startup-reads)
runs measured a median 23.870 s for GameServer and store construction.
For the final matched check use a Git export of the baseline, run both
versions from their own root with workers zero, a common empty bytecode
cache prefix and Python -B. Disable dump pickle load and save as above.
Give each run a fresh copy of the price file. After imports, time
OsrsServer construction with a prepared local key, without listeners
or ticks. Call stop, drop the owners, close the loop and collect twice.
Read VmRSS and VmHWM from /proc/self/status and check weak references to
the store and game. Run baseline, candidate, candidate, baseline, baseline,
candidate in separate processes. Every run recorded 2,975 misses, nine
hits and 13,621,858 admitted bytes.

| Median or count | Baseline | Stage 1 |
|---|---:|---:|
| Construction | 25.337 s | 24.022 s |
| Ready RSS | 999,532 KiB | 1,000,700 KiB |
| Peak at readiness | 1,001,844 KiB | 1,001,808 KiB |
| RSS after stop and collection | 999,540 KiB | 553,528 KiB |
| Game and store collectible | 0 of 3 | 3 of 3 |

Startup ranges overlapped (23.160–27.369 s and 23.510–24.794 s).
No isolated startup speedup is established. The 435.6 MiB lower median
after shutdown reflects release of the wider world graph. It is not a
saving during gameplay or a measurement of disk cache payload alone.

## Stage 2A verification

### Large smart dispatch

All [input pins](#inputs-and-reproduction), the Git dump tree, the three
extra references and the generated manifest matched again. The three
ZIPs had unique paths and passed CRC checks. D2 bundle verification passed
and the 2,499 named files matched by path and contents. Rechecked
Client.init, GameEngine.startThread and Client.getRevision against the
injected JAR. The third integer is 243. Use D2 for this replay. The upgrade notes
describe a historical build.

Follow the [client lookup procedure](#client-evidence). The raw descriptors
below match the declaration index and the injected classes. Inspect with
OpenJDK 21 javap -p -s -c or Textifier. For the live control use the
injected JAR with tools/runtime/*, compiling the small probes in the
default package so they can call the package-private constructors.
No remapping, overlays or client launch is required.

- IndexDataBase.decodeIndex (`vs.nz(Lvs;[BB)V`) runs on the non-null
  Archive.loadIndex (`vv.br([B)V`) and Archive.write
  (`vv.lc(Lvv;I[BZZI)V`) paths above. Exclude the null-only
  `vs.co` and `vv.ab`. At protocol 7 the order is group count, group
  deltas, intervening columns, all file counts, then file deltas reset
  per group. The four Buffer.readLargeSmart (`ze.dp(I)I`) calls pass
  1940228682. Bytecode offsets in execution order are 272, 1068, 770
  and 1195. The method's cleaned descriptor omits its argument.
- Buffer.readNullableLargeSmart (`ze.df(B)I`) and readLargeSmart peek
  the signed byte at `ze.ak * -836564043`. Negative selects readInt
  (`ze.cu(I)I`) masked with 0x7fffffff. Otherwise readUnsignedShort
  (`ze.ce(B)I`) returns the two bytes unsigned. Both reads are big-endian.
  Only the latter branch of df converts 32767 to −1. In particular,
  `80007fff` returns 32767 even for sprites. Width must survive until
  the sentinel check.
- NPCComposition.getNpcDefinition (`mt.ax(II)Lpv;`) takes 9/id, then
  `pv.<init>(Lze;I)V` case 102 reads the unsigned mask and replaces
  both arrays. Visit low bits first through the highest set bit. A gap
  writes −1 to both fields without reading bytes. A set bit calls df
  with −23 at 1301, then Buffer.readSmartMinusOne (`ze.dl(I)I`) with
  −2000755960 at 2215, followed by I2S. Its unsigned byte minus 1 or
  unsigned short minus 32769 equals Buffer.readUShortSmartAlias
  (`ze.dy(I)I`) minus 1 throughout −1…32766. The decompiled Object
  array casts are misleading. The stores are IASTORE and SASTORE.
- WorldEntityConfig.getWorldEntityConfig (`jk.al(II)Loc;`) takes 72/id.
  In `oc.<init>(Lze;I)V` case 26 the call at 535 passes −63 to df.
  Both df guards permit the sentinel path. Decode minimapSpriteId
  (`oc.bl`) with signed 32-bit multiplication by 104962519, the inverse
  of −1101829657 used by the constructor.
- On truncation an empty peek fails before advancing. After a successful
  peek the JVM updates its encoded cursor **before** loading the bytes.
  Thus `7f` fails at offset 2 and `80` fails at 4 for large smarts.
  Python returns a new offset only on success. Keep IndexError for absent
  peeks and struct.error for incomplete payloads. The world adapter
  raises ValueError with file and original offset. NPCs retain IndexError
  for incomplete short graphics and indices and struct.error for a
  truncated wide graphic. A negative offset previously let Python read
  from the end (`0013` at −2 returned 19/0). The JVM rejected it at −2.
  Reject it before indexing. No production caller supplies a negative cursor.

### Callers and limits

[CacheStore's module](../../api/cache/cache_store.py) owns one large
smart operation. ArchiveIndex keeps ordinary mode at all four call sites.
[World entities](../../api/cache/world_entity_repository.py) retain the
cursor and contextual failure adapter. [NPCs](../../engine/game/npc_type_decoder.py)
reuse the graphic and short readers and the existing pair list. The
empty projection covers both absent and explicitly empty arrays. No
Python consumer tests the distinction or indexes a compressed list.
The [browser NPC decoder](../../web/rs/config/npctype/NpcType.js) still
compacts holes in its own input. Its [buffer](../../web/rs/io/ByteBuffer.js)
does handle the nullable sentinel. Leave WebGL unchanged.

- Repeated the [caller searches](#caller-recheck), including imports,
  attributes, literals, 32769 and high-bit masks. ArchiveIndex supplies
  DB schemas/rows, inventory, tournament enums, workbench configs/sounds,
  world entities, varbits, NPCs, items, scenery, maps, the browser manifest
  and offline texture profiling. These retain their own missing-data,
  CRC and lifetime policies. No duplicate Python large-smart decoder,
  alias registration or icon fallback was found.
- GameServer validates sailing hulls before DB and map setup. A malformed
  world sprite aborts construction and the owner closes the store. Scene
  resolution feeds deck, gangplank, shipyard and static ships. NpcWorld
  receives definitions after map publication and before spawns and combat
  registration. A truncated icon aborts that record, the bulk loader logs
  and tries the next file. No changes to NPC movement, combat, sailing,
  transforms, browser snapshots, dump fallback, save policy or cleanup.
  Record-level missing terminators and unknown opcodes remain separate
  from truncated fields. The NPC loop can still accept an EOF prefix.
- Native JS5 framing and browser raw ranges do not decode these smarts.
  Face-target packet writers in player masks and NPC codecs choose a
  canonical width. Keep those, ISAAC opcodes, DB packed IDs, Huffman bit
  state, incremental loc deltas and the scenery one-byte path separate.
  Independent packet controls fed prefixes of `80123456789abcde` after
  one consumed byte through 17 JagBuf and 7 PacketBuffer numeric reads.
  All values and cursors agreed with the declared byte permutations and
  signs. JagBuf g3 variants consume partial bytes, other numeric reads
  commit only on success. BytesIO consumes the available prefix before
  BufferError. For missing NUL, JagBuf preserves its offset and PacketBuffer
  consumes to EOF. Both kept Latin-1 on `80819f00`.

### Population replay

Repeat the [sector walk](#complete-snapshot) on both versions with
admission off. Independently consume each reference to exhaustion using
u2 followed by another u2 when bit 15 is set. Record every start, value
and end and compare in order with the production reader in both CRC modes.
Check all group names, CRCs, versions, sizes and ordered IDs. Use the
[independent inflate and stripe procedure](#reference-tables-compression-and-splitting).
The optional file-name tail is consumed by the control only.

| Compared population | Missing | Extra | Changed |
|---|---:|---:|---:|
| 23 references, 1,022,633 short and 5 wide smart reads per mode | 0 | 0 | 0 |
| 121,759 ordinary groups, 488,228 unique sectors | 0 | 0 | 0 |
| 779,097 ordered files and bytes | 0 | 0 | 0 |
| 17,005 NPCs, 1,791,733 bytes | 0 | 0 | 0 |
| 14 world entities, 449 bytes | 0 | 0 | 0 |

Both reference holes and 63,452 ordinary holes stayed absent. The
ordinary stream and master retained the Stage 1 hashes. For every file
in archive/group/file order hash big-endian u1 archive, u4 group,
u4 file, u4 length and contents. SHA-256 was
`7b2358b40b835996ef630898756a4ccaeac3ab84c5571eae32d7314e90392ed0`.

Execute the actual injected decodeIndex on each raw reference with a
concrete empty subclass of vs calling super(false,false) and a negative
guard. Emit big-endian 32-bit archive, group, CRC, count and each file ID
from bu, bp, bx and be in group order. JVM and independent streams were
byte-identical, SHA-256
`e5154a6714c952c6c23d016dfdcf832da6e06767787d4a744b7fb7d577771d83`.
For every independently split record construct ze(byte[]) then pv or oc
with its ID. Compare final offset, headIconArchiveIds (`pv.em`),
headIconSpriteIndex (`pv.ey`) or minimapSpriteId. All matched. The 77
icon pairs still use 440 or 5529. World sprite IDs were −1 or 7288–7292.
On the Python side compare ordered bulk results, every dataclass field
and return-frame cursors against the baseline and singular decoders.
Both groups ended exactly and sailing boat validation passed. The JVM field comparison
is limited to the affected projections.

[Regression vectors](../../tests/test_cache_smarts.py) exercise both
widths, every truncated field prefix, all 256 masks, the following
opcode, bad-record isolation, protocol 7 counts and deltas and independent
packet writer bytes. Before editing, 247 masks lost holes. The injected
constructor confirmed `66027fff0100` gives [(-1,−1),(−1,0)] instead of
[(32767,0)], `6601000501660000` clears the pair instead of retaining it,
and `66010005016602000a0000` replaces the first list with [(-1,−1),(10,−1)].
These corrections affect synthetic inputs only in this comparison.
A second sweep executed all 256 masks through the injected constructor
with mixed widths. For slot j use vector (mask+j) modulo 9 in fixture
order, index ffff for odd slots and 00 for even, then opcode 12, size 3
and terminator. All pairs and cursors matched. Both Python modes also
passed all 32,768 possible short values and their wide encodings.

### Other primitive controls

These controls predate Stage 2B. See the
[remaining checkpoints](../plans/cache-readers.md#delivery-order).

- `ffff` alone gives 32767/2 for the ordinary short smart and fails for
  incremental. Appending 00 gives 32767/3. With 65,539 repeats of ffff
  and a final 00, Python gave 2147516413 and injected `ze.dq(B)I` gave
  −2147450883, both ending at 131079. The bytecode uses integer IINC,
  despite the decompiled short. See the [scenery decision](#short-values-and-scenery-overflow).
  Bare 80 gave struct.error in cache helpers, IndexError in Huffman and ValueError for the world sprite.
- Item `0d7f0e801bff00` gave 127, −128, −1. Item `2d800000000000`
  gave model 2147483648. Truncated loc `070180` produced model −128.
  See [constructor corrections](#constructor-controls-and-ownership).
  The Stage 0 long parameter fixture produced an empty string at key 1
  for both item and NPC. Stage 2C repairs the width. Stage 5 covers consumers.
- NPC `0280819f0000` gave euro, U+FFFD and Ÿ. World string `80819f00`
  gave three control characters. Individual hashes for €, Ÿ and é were
  8364, 376 and 233. See [the corrected controls](#character-and-cursor-controls).

### Matched large smart costs

Use the [Stage 1 environment](#matched-costs) with baseline
`261786de3cc1cfc6de7c5560a7c395c04cbc09c3`. After the initial pre-edit measurements, repeat baseline,
candidate, candidate, baseline in fresh processes against the same
extraction. Use a Git export of api and engine for the original modules.
Time all 25 reference slots with CRCs once on a fresh store, then seven
times warm. In each process take the median of seven timeit batches per
primitive, five for bulk NPCs. Report medians across processes in ms.

| Work per batch | Stage 1 | Stage 2A |
|---|---:|---:|
| Fresh index pass | 229.90 | 166.17 |
| Warm index pass | 156.18 | 151.38 |
| 1,000,000 short reads of 7ffe | 96.22 | 90.39 |
| 1,000,000 wide reads of 80007fff | 114.52 | 102.19 |
| World cursor over 100,000 alternating pairs | 41.20 | 25.59 |
| 50,000 NPCs with 660101b80100 | 107.16 | 107.76 |
| All NPCs including index and split | 196.27 | 201.11 |

Prebound Struct operations avoid per-call lookup and the world
reader’s temporary slices. A trial of indexing both bytes took
85.06 ms versus 84.24 ms for bound short unpack without the negative
offset check. Keep the checked bound version. The NPC timing includes
the cost of preserving slots. The two bulk candidate medians were
214.66 and 187.56 ms. Fresh baseline passes ranged from 169.82 to
289.98 ms. These small samples do not establish an integrated speedup
or sustained slowdown. After collection a further warm index pass
under tracemalloc left 6,224 bytes and peaked at 17,274,797 bytes in
both builds. No new data cache.

Repeat [startup and release](#startup-and-release) with three separate
sequential processes per build, original first, using -B, hash seed 42,
fresh price copies, prepared local key and disabled dump pickle load/save.
Time only OsrsServer construction. Both versions had 2,975 misses,
nine hits and 13,621,858 admitted bytes on every run.

| Median | Stage 1 | Stage 2A |
|---|---:|---:|
| Ready (seconds) | 23.673 | 24.109 |
| Ready VmRSS (KiB) | 1,000,388 | 1,000,360 |
| Ready VmHWM (KiB) | 1,001,608 | 1,001,580 |
| VmRSS after stop and two collections (KiB) | 550,232 | 550,192 |

Ranges overlapped (23.534–24.285 and 24.045–24.917 seconds). Game
and store weak references cleared in all six runs. No material memory
change or startup gain established.

### Integration checks

- With only the download stream substituted, first install matched all
  25 cache files. Default reuse and explicit selection required no further
  download. The focused disk, installation, smart, world entity, static
  and parallel suites passed 72 tests including cancellation and rollback.
- On cache 2796 the original sequential and final zero/four worker runs
  had identical gc_probe scenery, water and collision digests across
  256,587 zones. All 2,964 map reads were unique and on the coordinator
  in each run. One preparation each took 15.91, 17.36 and 19.55 seconds
  on this GIL build. Keep the existing worker policy.
- With four workers, ephemeral loopback port and isolated saves,
  NativeClientR243 reached (3222,3218,0) twice on the same account.
  After stop all handles closed and both owners were collectible.
- `python -m tools.verify --full` with the pinned rsprox comparison and
  cached Chromium 149.0.7827.0 passed 635 Node and 2,737 Python tests.
  The separate live first, Play, Escape and mobile sequence passed on
  one account. Zero failures, errors or skips. No manual RuneLite or
  hardware GPU acceptance is implied.

## Stage 2B verification

Reproduce on the [same inputs](#inputs-and-reproduction) and compare with
`d740272e894f4a9825ea43a8a7978f7699f987f6`. Its parent is Stage 1
`261786de3cc1cfc6de7c5560a7c395c04cbc09c3`. Rechecked ZIP hashes, unique
paths and CRCs, all 2,499 named entries against D2, packed files and the
tracked Huffman bytes. The bundle verifier checked 4,611 digests, 32 JARs,
14,184 current links and 744 class, 5,551 field and 8,633 method mappings.
Start with named sources. Check the raw descriptor in methods.tsv,
candidates, direct sources and injected javap -p -s -c output. Follow
live revision 243 dispatch. Null-only alternatives such as `ze.dz(I)I`,
`ze.cj(II)V` and `zd.ac/af/aa` do not establish the wire format.

### Short values and scenery overflow

Run a default-package Java probe against the injected JAR. Create a fresh
`ze(byte[])` per operation, record the return or exception and read
`ak * -836564043` as a Java int. Enumerate 00 through 7f and 8000 through
ffff. All 32,896 encodings matched the following values and widths.

| Operation and live dispatch | Result for low byte or big-endian high word |
|---|---|
| Buffer.readUShortSmartAlias (`ze.jb()I` → `ze.dy(I)I`, 79900994) | Peek unsigned. Consume one byte unchanged or two bytes minus 32768. Both widths represent 0 through 127. |
| Buffer.readShortSmartAlias (`ze.jx()I` → `ze.dv(I)I`, 1382382763) | Subtract 64 or 49152. Ranges −64…63 and −16384…16383. Client model and frame deltas use this variant. No Python consumer requires it. |
| Buffer.readSmartMinusOne (`ze.dl(I)I`, −2000755960) | Subtract 1 or 32769. Both 00 and 8000 give −1. NPCComposition (`pv`) opcode 102 reads a nullable large sprite then this index for each set bit. I2S at 2218 preserves the entire −1…32766 range. Keep [sparse slots](#population-replay) and subtract one at the caller. |
| Buffer.readVarShort (`ze.sq()I` → `ze.dq(B)I`, −11) | Repeat the unsigned read for every 32767 and include the final smaller value. Bare ffff requires another read. Bytecode at 11 increments an int by 32767 and at 7 adds the tail. There is no short narrowing. |

For example, ffff8000 yields 32767 at byte 4. On empty input, 80 and
ffff80 the injected incremental reader threw `acb` at 0, 2 and 4. The
peek leaves the cursor unchanged and a wide read advances before access.
Python returns the next position only on success. Reject negative offsets
that previously indexed from the end. Preserve IndexError at missing
bytes, struct.error on half words and caller-specific errors below.

| Repetitions of ffff | Tail | Previous Python | Injected int | End |
|---:|---|---:|---:|---:|
| 65,538 | 01 | 2147483647 | 2147483647 | 131077 |
| 65,538 | 02 | 2147483648 | −2147483648 | 131077 |
| 65,539 | 00 | 2147516413 | −2147450883 | 131079 |
| 131,076 | 04 | 4294967296 | 0 | 262153 |

Wrapping can terminate the whole group or select another valid ID.
Unbounded addition previously let even an overflowing empty run reach
world readiness in both worker modes because it required no definition.
[Read the complete delta](../../api/cache/cache_store.py) before rejecting
a value above INT_MAX. Truncation still wins. Independently check the
cumulative ID from −1 in [decode_locs](../../engine/map/map_loader.py).
Both errors identify the start of the offending delta. No saturation,
partial success or signed wrap. The [fixtures](../../tests/test_short_smarts.py)
cover the last valid ID, overflow to zero and a positive alias.

RuneLiteMapLoader.load (`rl4.rg()Z`) reaches model checks
(`rl4.zt([BII)Z`), region (`rl4.ru(Ldf;[BII[Lgj;)V`) and instance
(`rl4.gl(Ldf;[BIIIIIII[Lgj;)V`) reads. Each ID run resets the coordinate,
adds unsigned smart minus one until zero and consumes one shape/angle
byte per placement. Keep the inlined low byte and delegate high words.
The pinned [OpenRune decoder](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/or-cache/src/main/kotlin/dev/openrune/map/loc/MapLocListDecoder.kt)
also uses Int accumulation and readable-byte loops. Preserve Python's
empty-file case, explicit terminators for nonempty groups, bounds and
trailing-data checks. Apply bridge lowering before collision and indexing.
Single-square loading and preparation share the decoder. Preparation
owns reads and ordered publication, joins outstanding workers on failure
and withholds readiness. Discard a failed loader since terrain may have
already been applied. Startup unwinds resources on failure or cancellation.

### Packed fields and packet ownership

- DBRowConfig (`aaf.<init>(Lze;II)V`, file ID and −1) opcode 4 calls
  Buffer.readVarIntLeb128 (`ze.mc(Lze;I)I`, 2095719133) at 103. OR seven
  low bits at successive shifts of seven, least significant group first.
  The field multiplier 1451271059 and getter inverse −1978338661 preserve
  signed int bits. Constructor and getter returned −2147483648 for
  04808080800800 and −1 for 04ffffffff0f00, matching absence for the latter.
  Python previously returned 2147483648 and 4294967295. Keep unsigned bits
  in `read_uleb128` and convert at [_DbBuffer.packed_id](../../api/cache/db_repository.py).
  Non-minimal 8000 is zero. Java discards excess bits and masks shift counts,
  giving 0 for 8080808010 and 8 for 808080808001. Retain the server bound
  of five bytes with final byte at most 15. DB EOF consumes the available
  prefix. An invalid fifth consumes five and reports the start. DB short
  smarts report the field start and leave the cursor there on truncation.
- DBRowConfig.decodeColumnValues (`hs.aj(Lze;[[Ljava/lang/Object;[[II)V`,
  opcode 3) and DbTableType (`aas`, opcode 1, low seven column bits and
  high default bit) read smart types. DbTableType.decodeTypedValues
  (`jp.ax(Lze;[II)[Ljava/lang/Object;`) reads the smart tuple count before
  typed values. Preserve type validation, the 255 column stop, final opcode
  zero, row order and schema fallback. Row 03010001800080010000002aff040100
  produced table 1 and one integer 42 at byte 16.
- Buffer.readVarInt (`ze.di(I)I`, −818243789) consumes most significant
  groups first, giving 128 for 8100 where the little-endian read gives 1.
  Buffer.readVarIntZigZag (`ze.dn(I)I`, −1343843969) uses logical shift
  right one XOR the negated low bit. Client.processServerPackets
  (`client.jz(Ldo;B)Z`) uses the unsigned bits for script array counts and
  ZigZag for integer elements. Client.sendWidgetScriptAction
  (`df.fk(IIII[Ljava/lang/Object;B)V`) calls Buffer.writeVarIntZigZag
  (`ze.cq(II)V`) at 57 then Buffer.writeVarIntLeb128 (`ze.no(Lze;II)V`)
  with logical shifts. Typed widget strings and arrays have different
  formats. Python's registered triggers take scalar integers.
- [JagBuf](../../net/packet_framing.py) now owns the two script writes for
  [native triggers](../../net/client_encoders.py) and
  [script arrays](../../net/script_codecs.py). Reject out-of-range native
  arguments before emitting an invalid field. On the parent, 2147483648
  and −2147483649 emitted 8180808010 and 8080808010 respectively. Both
  packets failed the existing decoder. Browser validation remains
  separate. [IF_SCRIPT_TRIGGER](../../net/interface_codecs.py) reads from
  byte 12 without copying the suffix. Invalid or unfinished arguments
  discard the whole trigger. Keep opcode 52, VAR_SHORT, g2/g2Alt2,
  combined ID Alt3 and CRC Alt2. Pinned rsprox leaves the body opaque.
  Follow interface binding through PlayerInputProcess and
  `script_dsl.on_if_script_trigger` to CRC, arity and active interface
  checks, settings, click zones and shipyard actions. No callback moved.
  [Wire fixtures](../../tests/test_packed_ints.py) use the executed client
  field writers. Separately checked 10,000 seeded bit patterns through
  unsigned, signed DB, trigger and script conversions.
- Buffer.writeCompressedString (`gg.al(Lze;Ljava/lang/String;I)I`) writes
  the smart length then compresses. Execute with the pinned 256 code
  lengths in `kw` and read back via `sq.at(Lze;I)Ljava/lang/String;`
  (provisional label excluded). This reads the unsigned length before
  decompression and character conversion. Malformed input can return
  Cabbage in the client. Preserve IndexError in [HuffmanCodec](../../net/huffman.py)
  and the server's log-and-drop handling for public and private chat.
  The shared PlayerInfoState codec still comes from startup, with missing
  table handling unchanged. Keep the standalone prefix writer, packet
  smart writers with their own output buffers, public pattern trailer,
  private recipient, masks and browser path. Table acquisition stays in Stage 3.
- [Chat and framing fixtures](../../tests/test_smart_chat.py) check the
  injected bytes for hello (05838c70), CP1252, boundaries through 32767,
  truncated prefixes, bit order and fragmented reads. Independently ran
  injected packet peek, ISAAC byte consumption and bit access
  (`zd.ie(Lzd;I)Z`, `zd.ab(I)I`, `zd.tx(Lzd;I)V`, `zd.ap(IB)I` and
  `zd.en(Lzd;I)V`), plus 88 Python scalar and cursor cases covering
  17 JagBuf and seven PacketBuffer operations. Cipher state and bit
  positions remain local to the protocol.

### Stage 2B population and runtime checks

Repeat the [disk walk](#stage-1-verification) with an independent mmap
reader and zero group budget. Check both sector header widths, lengths,
next pointers, distinct sectors, CRCs, versions, independent inflation and
chunk splits. Repeat the [index comparison](#stage-2a-verification) with
CRCs on and off. Compare every smart start, value and end, group name hashes and
ordered file IDs. Consume optional file hashes in the independent reader.
Compare injected `vs.nz` group, CRC and file sequences.
All previous disk, file, master and injected index digests matched.

Feed each affected split file in index order to fresh injected constructors
and a separate BytesIO decoder. Compare each result with Python on the
parent and candidate. Require exact consumption for DB, NPC, world entity
and scenery files. Record the final cursor inside the Python decoder as
well as the constructor cursor. For maps, call the injected `sq/jb/pv`
readers in the verified loops and compare each delta, end position,
accumulated ID, coordinate and attribute before runtime filtering.
The comparison uses the client field readers, without a running game scene.

| Population and checks | Missing | Extra | Changed |
|---|---:|---:|---:|
| 23 references, 121,759 groups, 63,452 ordinary holes, two reference holes, 488,228 sectors and 779,097 files | 0 | 0 | 0 |
| 1,022,633 short and five wide large-smart reads per index pass | 0 | 0 | 0 |
| 2/9, all 17,005 NPCs and 77 icon slots against `pv`. 2/72, 14 entities against `oc` and sailing scene validation | 0 | 0 | 0 |
| 2/38, 17,249 rows in 269 populated tables. 2/39, 274 schemas. 99,425 tuples and 129,949 values | 0 | 0 | 0 |
| Catalogue and all 15 sailing content fields | 0 | 0 | 0 |
| 5, all 2,964 groups including auxiliary 25287 (38 three-byte files), 2,963 maps, 427 empty scenery files | 0 | 0 | 0 |
| 143,006 ID runs, 891 escapes and 5,069,551 ordered placements | 0 | 0 | 0 |
| 4,997,782 applied placements, 4,997,024 packed keys, 833,276 distinct wall keys and 1,662 water bitsets | 0 | 0 | 0 |
| 256,587 collision zones, 16,421,568 mask positions | 0 | 0 | 0 |
| 10/1 code lengths and nine independent compressed string vectors | 0 | 0 | 0 |

- Compare ordered columns and typed tuples, including defaults. The
  injected row constructor retains values and table ID. Check discarded
  type lists against independent reads, and schema types and defaults
  against `aas`. One/two byte counts were 175,726/100 for type and tuple
  smarts and 10,063/7,186 for packed IDs. Rebuild the repository from the
  independent records. Apply `read_catalog_tables(39,40,41)` and
  `load_sailing_content` to both with identical authored rules. Compare
  fields, ordered mappings, sequences, sorted sets and ShopStock attributes
  without object addresses. This tests downstream equivalence using the
  same gameplay rules. The [DB inventory](#database-world-entities-and-music)
  retains the wider schema and music work.
- Coordinate reads including stops split 4,764,078/448,479 by width.
  Independently read the 4 × 64 × 64 terrain loop (`rl4.to/os`) and compare
  flags, last overlay water and exact cursor. The tile stream stops before
  a zero byte on 2,962 maps and at 80,426 of 89,990 on 16457. Preserve the
  tails and compare the entire file separately. Lower for bridges, exclude
  71,769 below ground, apply scalar terrain masks and `toggle_loc` against
  the same definitions. Rebuild first key order, latest shapes and wall
  offsets, zone lists and water. Compare with both actual loader modes.
  Their entire coverage dictionaries matched across builds. SHA-256 for
  scenery was `6322405a9c9071c41430033dda2cfb6da185d0acae6585fbc980cf58ba753e6c`,
  water `48472478e0012fe24c736d81a1a6a9b3294626bee826b2f3cf1263879d91ed96`
  and collision `c165cb6ea62c61baa8be185859dcca5564f9f10300a9dd022b72cc9c7d17328c`.

### Matched Stage 2B costs

Linux CPython 3.12.16, GIL on, hash seed 42, same 2796 files and warm OS
cache. Recheck the pre-edit baseline from the parent in separate processes
in parent, candidate, candidate, parent order. Milliseconds below are the
median of process medians, five timeit batches per process, three for DB
and full scenery. Preload the scenery buffers for the decode-only run.

| Work per batch | Parent | Candidate |
|---|---:|---:|
| 500k unsigned 01 / 8080 | 21.58 / 45.91 | 23.55 / 42.09 |
| 500k incremental 01 / ffff01 | 41.86 / 98.99 | 36.27 / 96.64 |
| 200k new DB cursors and ffff01 packed IDs | 93.36 | 51.79 |
| 100k new DB cursors and a601 packed IDs | 33.59 | 19.95 |
| 20k hello decodes / NPC 660101b80100 | 55.98 / 42.70 | 56.03 / 41.41 |
| 100 scenery files of 4,096 placements, coordinate 01 / 8001, attribute 28 | 46.13 / 83.89 | 44.45 / 78.66 |
| All map scenery buffers | 700.35 | 684.11 |
| Full DbRepository, one store per process | 244.23 | 229.04 |
| 100k trigger reads / writes, component 939.17, arguments 150 and −1 | 116.45 / 124.53 | 114.89 / 136.18 |
| 100k script 1 writes with the same integer array | 205.27 | 211.12 |

Keep bound wide unpacking, the first result on non-escape runs and direct
DB bytes. The low-byte offset guard costs about 4 ns per isolated read.
It stays outside the inlined scenery branch. Checked shared writes cost
about 0.12 µs per trigger and 0.06 µs per script in these samples.
Separate tracemalloc runs after collection, with the result live, gave
unchanged current/peak bytes for DB (30,574,781/41,346,888), short scenery
(393,616/393,900) and hello (270/940). For a trigger header plus 2, 1,000
and 65,000 zero arguments, live bytes rose by 56 each. Peaks went from
767/11,310/692,942 to 823/10,621/628,253 after removing the suffix copy.

Run `gc_probe.world_trial` once per build and worker count in fresh
processes. Times in seconds include publication. RSS and peak coincided.

| Workers | Wall before / after | Terrain before / after | Scenery before / after | MiB before / after |
|---:|---:|---:|---:|---:|
| 0 | 15.290 / 15.589 | 9.378 / 9.668 | 5.571 / 5.613 | 271.76 / 271.78 |
| 4 | 16.753 / 15.826 | 9.943 / 9.628 | 6.505 / 5.874 | 285.73 / 285.84 |

For startup, time three fresh sequential OsrsServer constructions per
build with the same prepared key, isolated saves, dump pickle load/save
disabled and an empty process cache. Median ready time was 22.936 →
23.017 s. Median /proc RSS at ready, high water and RSS after stop and
two collections were 975.73 → 976.28, 978.41 → 978.63 and 606.45 →
607.54 MiB. Each run had 2,975 misses, nine hits and 13,621,858 group
cache bytes. All 2,964 map reads stayed unique on the coordinator. Handles
closed and cache and game weak references cleared. These samples establish
no general startup or worker speedup. Keep the existing worker policy.

### Stage 2B acceptance checks

- Repeat the [caller searches](#caller-recheck) and scan tracked Python
  imports, aliases, calls, attributes and literals for smart, varint,
  ULEB128, ZigZag, IF_SCRIPT_TRIGGER, packed IDs, Huffman, seven-bit
  shifts, masks, bias constants and scenery entry points. No remaining
  `_g_smart1or2`, `_varint`, parallel trigger loop or stale registration.
  Keep large and short sentinels distinct.
- Substitute the download stream with the authenticated ZIP. All 25
  installed files matched byte for byte. Default and explicit reuse needed
  no second download. The generated browser manifest matched. Over a
  native loopback listener with the game loop stubbed, independently
  deframe 2,973 adjacent JS5 replies including every map group, references
  2/5/10, groups 2/9, 38, 39, 72, 10/1 and 24/19. Check separators, XOR
  on and off, and container bytes excluding disk trailers.
- With the real game and four workers, NativeClientR243 reached
  (3222,3218,0) twice on one isolated account. Wait for readiness and
  send Play on return. The welcome gate ignores earlier chat. Send 80
  then 05838c70 on both sessions. Only hello reached the chat handler.
  JSON saved, no additional archive 5 reads occurred, and stop released
  both owners.
- Run `python -m tools.verify --full` with both cache variables and
  [pinned protocol comparison](../reference/revision-upgrade.md#compare-pinned-protocol-revisions)
  at `ff7f31d0ab2bb50f6d17955cbf714ef71923eafa`. Passed 2,757 Python
  and 635 Node tests including disk corruption, sparse icons, cancellation,
  startup failure, rollback, shutdown, native frames and browser ranges.
  The isolated Chromium 149.0.7827.0 first, Play, Escape and mobile sequence
  passed on one account. Zero failures, errors or skips. No manual
  RuneLite session or Windows GPU acceptance.

## Stage 2C verification

Compare with `e5e74207adb7e986866ad944eb05eca5796e4b78` using the
[authenticated inputs](#inputs-and-reproduction). Both named trees,
the D2 verifier, injected JAR, mapping digests, dump tree and packed
cache matched. Keep all diagnostic programs and raw records outside Git.

### Fixed widths and provider selection

Follow the [live owners](#client-evidence) from named sources through
original descriptors and injected instructions. On the original JAR use
`-Xverify:all`, the bundled runtime libraries and a default-package driver.
Read the end as `ze.ak * -836564043` in Java int arithmetic. For injected
event hooks supply an uninitialised headless client with a no-op Callbacks
proxy. Invert integer field write multipliers modulo 2³² before
comparing non-accessor fields. Use `wh.da=true` and
`new or(buffer,id,null,null,true)` for raw
members items before template composition. Use `new oa(buffer,id,true)`
and run both values of `oa.ci`. Pass −1 as the final DB constructor
argument. Do not substitute cleaned methods or run a UI to infer fields.

- `ze.dd(Lzi;B)I` calls `zi.ao(I)Lzg;` with −1217767782. Decode
  `zg.aq * 1536425493`. The seven cases in order are ex, cv, cg, ce,
  cx, static ln and cu. Match [primitive descriptors](#primitive-readers-and-boundaries).
  `yo.<clinit>()V` stores the only two implementations in `at:Lzi;`.
  `yo.ao` → `yw.ao` → `zg.ab` (6) selects signed i4 for models.
  `yo.al` → `yx.ao` → `zg.aj` (4) selects signed i3 for loc targets.
  Both methods have descriptor `(I)Lzg;`. The width path
  `yo.ao(I)I` reads `ag * 1767800723`. These are fixed choices on
  this build. Use call edges even when the labels are provisional.
- Item 44–54, NPC 61/62 and scenery 6/7 use the model provider.
  Scenery 97/98 uses the loc provider for targets and the explicit
  fallback in 98. Preserve short 77/92 and nullable selectors. Other
  model consumers are kit `om.<init>(Lze;)V`, spot `ol.<init>(Lze;I)V`,
  IF1/IF3 `lw.ax(Lze;I)V` and `lw.aj(Lze;B)V`, appearance
  `cz.ac(Lze;B)V` and graphics defaults 2 via `an.av` →
  `abo.pp(Labo;Lvs;I)V`. Exclude null-only `abo.ao(Lvs;I)V`.
  These client paths add no Python definition reader.
- Big-endian bytes mask to 255 unless signed. Sign extend shorts above
  32767 and mediums above 8388607 by subtracting 2¹⁶ or 2²⁴. i4 wraps
  at 32 bits and `cf` combines two masked words, high first, in a Java
  long. Key u3 is unsigned. Only −1 maps to a missing signed loc ID.
  Keep null u2 65535 distinct from an ordinary ID or nullable large smart.
  Colour arrays narrow with I2S. Server maps retain the unsigned 16 bits.
- Execute cv/ex/es/ej/eh, ce/cg/ek/eb/en, ln/fw/ei, cu/ft/fv/fb,
  cf/cx and both dd paths over each prefix through the complete width
  of 0000000000000000, 7fffffffffffffff, 8000000000000000,
  ffffffffffffffff, 80123456789abcde, 8000ff0080000001,
  7fffff7f00000000 and fffefffefffffffe. All 632 results include the
  end offset. Short input throws wrapped array errors after advancing
  the field width, or four then eight for a long. Server contextual
  readers leave an incomplete numeric field at its start. Entity
  paths raise on access, unpack, missing NUL or next opcode, including
  after a skipped payload. No partial scalar is returned.

### Constructor controls and ownership

| Input or path | Parent and verified decision |
|---|---|
| Item `0d7f0e801bff00` | Reproduced 127, −128, −1. Injected ed/el/eq give 127, 128, 255 at end 7. Absent remains −1. |
| Item `2d800000000000` | 2147483648 → −2147483648 at end 7. Keep signed cost, worn slots fl/ff/fq and fx/fy/fs, unsigned vertical byte after 45/48 and distinct server signed XYZ 125/126. Skip inventory and head models at full width. |
| Item 11, 160 and 75 | After decoding, mode 1 clears signed grams (ea) even if weight came last. Mode 2 preserves grams. Item 2 changes 3628 → 0. Keep notes, bought links and placeholder IDs separate from template resolution. |
| Loc `070180` | Reproduced −128 from a short slice. Injected array access fails at index 5 with cursor 6. Struct now rejects the incomplete model and bulk loading identifies archive, group and file. |
| Repeated loc models | Normal detail (`an.av`, `oa.ci` from `client.gk` false) skips subsequent lists by provider width plus shape where present. Low detail replaces them. Loc 2564 changes 25303/25307 → 25304/25305. Keep server compatibility with legacy short lists, giving wide lists precedence. |
| NPC 118 then 106 | Replacing the transform clears fallback 4. Injected targets [3, −1] include the final default. Keep count + 1 choices, signed lighting, model −1, sparse icon gaps and replacement colour arrays. |
| Parameter 249 | `lv.ao` uses u3 keys, kind 1 string, 2 signed long, otherwise signed int. `f90102000001000000000000000200` now yields 2 at key 1 and consumes the record. Loc skips the same layout. |
| Conditional operations | `pl.aa(Lze;IIIIIIB)Z` consumes 2, 13 or 15 fixed bytes then a NUL string. Loc 102 previously skipped 14. Use client item 200–202 over conflicting extension skips, NPC 251–253 and loc 100–102. Preserve NPC conditions and signed bounds. |
| DB and enum | `jp.ax` → `if.al(IB)Laae;` → `aaj.aj` → `aae.fc` → `zq.al`. Signed long minimum verified for 49, 56, 71, 110, 115, 116 and 213. Keep the type allowlist. Enum 7 uses i4 keys and i8 values, 8 discards an i8 default. See [Stage 5](#stage-5-verification) for both lookup policies. |
| World entity | `oc` passes width, height, x, y to `xj`. Signed 4–7, unsigned 8/9, 20, 25 and 27, byte 2/23/24, nullable sprite 26 and flag 28 with no payload. Preserve server geometry and action policy. |

[Fixed-width fixtures](../../tests/test_fixed_width.py) exercise every
prefix of representative records, including counted lists, discarded fields,
sentinels, negative offsets, replacement and an invalid record before a valid file.
Item 9/99, NPC 42/146/148–152 and loc colour, sound and fade payloads
must leave the next opcode aligned. Keep non-conflicting server extensions.
Unknown opcode prefix behaviour, bytes after a terminator, strings, enum
defaults and general parameter consumers remain separate decisions.
No 2796 record in the replay depended on an unknown opcode fallback.

[CacheStore](../../api/cache/cache_store.py) owns common unsigned and
signed structs for containers, indexes, stripes, smart bindings, capacities,
varbit bases, packed spawn words and map sizes. Keep disk headers, unsigned
CRC arrays, six-byte indexes and signed name hashes distinct. Binary NPC
spawn conversion keeps its short-file warning and partial list. Actual
startup uses JSON. [Definition reads](../../api/cache/definition_reader.py)
share the labelled DB/world cursor, entity IndexError reads, nullable IDs,
parameter handling and operation layouts. Retain direct bytes and bulk
array unpacking. Publish selectors after the record, isolate bad NPCs
and items and abort invalid map setup. DB/world errors retain file and
offset. No second runtime dispatch table or registration is required.
The packed wear slots feed the decoder summary. `EquipmentDefs.wearpos`,
`MagicSpellRegistry._wearpos1` and sailing tasks still resolve symbolic slots through
server definitions. The bot and player masks use the resulting coverage
of other slots. No animation, menu or movement rule moved here.

Run 68 additional injected skip controls with a known suffix setting
wear slot, size or width to 3, then check the end. For 200–202, 251–253
and 100–102, supply action 31 first and sub-action (1,1) before the
conditional sub-action. Without those parents the client consumes the
payload then fails attaching to a missing menu node. The server only
projects data and tolerates standalone rules, including unused metadata.
The historical loc fixture with 14 zero bytes before Option still aligns
because its first character becomes byte 15. The new control uses a zero
at byte 15 and checks the following field.

### Fixed-width population replay

Repeat the [independent sector, index and map procedures](#stage-2b-population-and-runtime-checks).
With admission disabled, all 23 references, 121,759 ordinary groups
including 24/19, 63,454 holes, 488,228 sectors and 779,097 files
matched. No missing, extra, reordered or changed entries. Check the
master, raw, split and injected index digests again. CRC-enabled and
disabled paths agreed on 1,022,633 short and five wide index reads.

Feed independent split records in order through the constructors above
and compare end offsets with file sizes. Also repeat with a ze subclass
which saves the entry position, calls the original method and independently
folds bytes from that position with the required extension. Assert the
result, width and provider identity. Counts for cv, ex, ce, cg, cx, cu
and cf were 1,987,056, 75,805, 765,913, 22,901, 93,966, 481,182
and zero. Nested dd calls account for 93,966 loc and 189,505 model
reads. Both runs gave identical projections. Test long fields synthetically.

Compare Python singular and repository results, including ordered IDs,
and trace return offsets for entities, enum and DB. Patch only the enum
index and split with the checked inputs to avoid repeating the full split.
Use ordered key/value pairs, ordered dataclass fields and sorted sets for
parent versus candidate comparisons. Recheck differences field by field.
All 160,509 files ended at the expected injected offset. No mismatch
remained in the following client comparisons. Changes are against the parent.

| Group and injected comparison | Records | Missing | Extra | Changed |
|---|---:|---:|---:|---:|
| 2/5 inventory capacity | 1,037 | 0 | 0 | 0 |
| 2/6 loc grouped models, bounds, effective blocking, transforms and selectors | 63,934 | 0 | 0 | 201 models |
| 2/8 enum ordered pairs folded to server maps | 5,993 | 0 | 0 | 0 |
| 2/9 NPC body and head models, transforms, icons and size | 17,005 | 0 | 0 | 0 |
| 2/10 item wear slots, six worn models, cost and weight | 35,077 | 0 | 0 | 1,126 weights |
| 2/14 varbit tuples | 19,926 | 0 | 0 | 0 |
| 2/38 DB table IDs, values and independent type lists | 17,249 | 0 | 0 | 0 |
| 2/39 DB schema types and defaults | 274 | 0 | 0 | 0 |
| 2/72 world geometry, plane, idle, sprite, tint and interaction | 14 | 0 | 0 | 0 |

- Compare DB via independent BytesIO reads as well. Preserve an allocated
  array containing an empty column separately from an absent array.
  All 99,425 tuples and 129,949 values, complete DB order, catalogues
  39/40/41, 15 fields of the sailing projection, 4,891 multilocs and
  selector sets of 2,333 varbits and 20 varps matched. These comparisons
  reuse the server's authored joins and gameplay rules.
- Compare both model detail settings over every loc. Parent matched low
  and candidate matched normal. Only models differed. DoorCatalog uses
  these groups and retains the [pinned catalogue](../../tests/test_doors_and_gates.py).
  Interaction dispatcher, instance, occupancy, NPC appearance, browser
  selectors and boat scenes keep their own state. For every item call
  `_grams((id,1),definitions,worn)` both ways. No carried weight changed.
  Equipment's dump-backed slot rules remain separate. At the
  [OpenRune pin](../../AGENTS.md#setup-and-reference), CodecsOsrs server
  groups 55/58/59 use separate schemas, including ObjectServerCodec
  int transforms and ItemServerCodec double weight. PlayerRunUpdateProcessor
  updates run weight before step-based energy work. Preserve Python's
  existing [run rules](../reference/run-energy.md) and tick order.
- Compare all 2,964 map groups. Preserve auxiliary 25287 and terrain
  tails separately. All 2,963 maps reached readiness, 427 with empty
  scenery. Injected reads and scalar replay matched 5,069,551 ordered
  placements and ends. After bridge filtering 4,997,782 applied, with
  4,997,024 indexed keys, 833,276 distinct wall keys, 1,662 water bitsets
  and 16,421,568 collision positions across 256,587 zones. No missing,
  extra or changed output. All [Stage 2B digests](#stage-2b-population-and-runtime-checks)
  and complete coverage dictionaries matched for zero and four workers.

### Matched fixed-width costs

Use the [same Linux setup](#matched-costs), GIL enabled. Before editing,
fresh item/NPC/loc/DB loads took 623/281/328/315 ms. Sequential and
four-worker world runs took 14.57/15.64 s and median cold startup was
22.08 s. Repeat with interleaved fresh processes to reduce host drift.
For the next table use candidate, parent, parent, candidate and report
medians. Time five repeats of 50,000 calls with timeit. For bulk rows
use a shared store per process in the listed order. Time first call
and median of five repeats, then collect, start tracemalloc and retain
one result. Memory columns give live and peak Python allocation deltas
in bytes, separate from process RSS.

| Work | Parent ms | Stage 2C ms | Live / peak delta |
|---|---:|---:|---:|
| Item `0d7f0e801bff2d80000000004b80000c8000000000` | 121.47 | 114.52 | |
| NPC `3d01ffffffff64006580660101b80100` | 160.85 | 145.45 | |
| Loc `07020000000100000002610001ffff01800000ffffff00` | 100.83 | 67.51 | |
| DB type 0 `80000000` | 17.70 | 11.81 | |
| World `04800005ffff068000077fff08ffff09800000` | 163.25 | 135.51 | |
| decode_all_objs first / repeated | 399.92 / 277.16 | 552.68 / 260.86 | +42,076 / +42,044 |
| decode_all_npcs | 306.79 / 197.01 | 291.63 / 204.70 | 0 / 0 |
| load_loc_types | 323.89 / 247.62 | 319.94 / 220.40 | +559,528 / +559,107 |
| DbRepository | 409.70 / 247.89 | 375.33 / 246.43 | +164,060 / +164,060 |

The first item sample was noisy. Repeat only decode_all_objs with
a fresh store and collection before timing. Retain all 35,077 results.
Run parent/candidate/candidate/parent, its reverse and the original
sequence, three cycles in total. Across 18 fresh processes per build,
median wall time was 366.25 → 348.94 ms, ranges 324–656 and 310–544 ms.
The original two-process cold penalty did not reproduce consistently.

Retain checked unpacking for exact widths and the loc bulk improvement.
The allocation increases include Python integer storage and the corrected
projections. Growing the short wear lists in one extension reduced the
item increase from 243,916 bytes. Keep direct entity u2 indexing with the
negative-offset guard. One million reads took 64 ms versus 68 ms with
unpack and error translation or 100 ms with a separate length check.
Repeated NPC loading was slower in this sample. The DB scalar parent
samples varied from 12 to 23 ms. Do not extrapolate these timings.

For world preparation use `gc_probe.world_trial` in fresh processes,
candidate, parent, parent, candidate, zero then four workers per pair.
High-water outstanding jobs were zero and eight. For cold startup run
parent, candidate, candidate, parent, parent, candidate with zero workers,
pickle reads and writes disabled, an existing key, isolated prices,
and no listener. Measure OsrsServer construction, stop, drop owners
and run two collections. Use /proc RSS and high water in MiB.

| Work | Parent seconds | Stage 2C seconds | Parent RSS / peak | Stage 2C RSS / peak |
|---|---:|---:|---:|---:|
| Sequential world / terrain / scenery | 15.969 / 9.769 / 5.878 | 15.762 / 9.384 / 6.093 | 271.65 / 271.65 | 271.63 / 271.63 |
| Four workers | 17.060 / 10.543 / 6.190 | 17.033 / 10.293 / 6.425 | 285.87 / 285.87 | 285.66 / 285.66 |
| Startup | 25.669 | 24.892 | 976.52 / 978.03 | 976.65 / 978.04 |

Median stopped RSS was 606.38 → 605.22 MiB. All coordinator reads were
unique, 2,964 per startup, with 2,975 total misses, nine hits and
13,621,858 bytes admitted. Both owners collected and all handles closed.
Scenery phase times rose while terrain fell in untouched loops. The first
non-interleaved candidate also took 16.09/16.50 s for world preparation.
No general startup or worker speed claim. Keep worker policy unchanged.

### Stage 2C acceptance checks

- Repeat the [caller searches](#caller-recheck) including AST imports,
  aliases, attributes, strings, calls, shifts at 8/16/24/32 bits,
  from_bytes, unpack, masks, width constants, selector writes and
  consumers. No stale scalar helper, cursor method, menu width or
  registration remained. Retain terrain's guarded u2 and signed overlay,
  one-byte scenery coordinates, little-endian collision pages, indexed
  transport ranges, key-file DER, offline pose and class-file tools.
  The [dump inventory](#dump-retirement-and-cost-controls) remains open.
- Replay JagBuf and PacketBuffer at offset one against the injected
  patterns above. 664 value, error and position checks passed.
  JagBuf g3 consumes available bytes. Other failed fixed reads retain
  their start. PacketBuffer consumes the available prefix and raises
  BufferError. Repeat [ISAAC and bit controls](#packed-fields-and-packet-ownership)
  with inbound seed 51,52,53,54. The stream 97ef1ff94b45c261 gives
  127,128,32767,0,0 at 1,3,5,6,8. Reading 3/6/5/2 bits from aabcde
  after byte one gives 5/57/23/2 and ends at 3. Keep cipher peeks,
  framing, transforms, contextual errors and bit cursors in protocol code.
  Repeat both [pinned comparisons](../reference/revision-upgrade.md#compare-pinned-protocol-revisions).
  No diagnostics. The five reviewed layouts include the minimap prefix.
  The wider protocol catalogue still carries manual review items.
- Recheck the 112 shuffled chains and 112 corruptions from
  [Stage 1](#replay-and-lifetime). All reads or rejections and admissions
  matched. Install and reuse the authenticated ZIP with only the download
  stream substituted. All 25 files and the browser manifest matched.
  With a real four-worker loopback world, native first and returning
  logins reached (3222,3218,0). Check readiness, returning Play, chat
  send, save and logout. No additional gameplay map reads. On the same
  listener independently construct and match 2,979 JS5 frames alternating
  XOR 0 and 0x51, including master, references 2/5/10, all nine config
  groups above, 10/1, 24/19 and every archive 5 group. Stop closed
  all cache handles and released both owners.
- Run `python -m tools.verify --full` with both cache variables and
  `PYTHON_RS_RSPROX_CHECKOUT` at `ff7f31d0ab2bb50f6d17955cbf714ef71923eafa`.
  All 2,774 Python and 635 Node tests passed. The separate Chromium
  149.0.7827.0 sequence passed first login, Play, Escape and mobile
  on one saved account. Zero failures, errors or skips. Coverage includes
  damaged sectors, sparse icons, checked deltas, DB IDs, script fields,
  chat, fragmented packets, browser delivery, interrupted startup, worker
  failure, cancellation, rollback, retry and shutdown. These are automated
  results on Linux. No manual RuneLite or Windows hardware sign-off.

## Stage 2D verification

The measured code baseline was `f0abbb4dbb55a1c8bae273714f6cf04798ceea9f`.
Its successor `14f8f512acb3fbc949a129e0f06b8f8cb589b7ab` changed only
AGENTS.md and was preserved. Compare both builds with the
[authenticated inputs](#inputs-and-reproduction). The complete D2 and
separate named ZIPs passed CRC, path and digest checks. All 2,499 named
files matched. D2 verified 4,611 digests, 32 JARs and 14,184 links.
The mapping counts, injected client, revision multipliers, dump tree,
packed ZIP, DAT2 and reference digests (including 3, 10 and 12) matched
the pins above. Use the [live owners](#client-evidence), named then
direct sources, mapping descriptors, candidate and null-only audits and
injected instructions. Retain the [headless setup](#fixed-widths-and-provider-selection)
with normal detail (`oa.ci=false`). The following checks used the
unmodified injected JAR. No cleaned class or provisional label served
as an oracle.

### Character and cursor controls

- Buffer.readStringCp1252NullTerminated `ze.dr(B)Ljava/lang/String;`
  with 58 advances the offset before each array access. A first zero
  yields the empty string at 1. `41004200` yields A at 2 then B at 4.
  Missing NUL, including empty input, throws through `acb` at length + 1.
  Buffer.readNullableCp1252String `ze.mp(Lze;S)Ljava/lang/String;`
  with 152 peeks first. Zero returns null at 1 and an empty input fails
  at 0. Buffer.readStringCp1252NullCircumfixed `ze.dt(B)Ljava/lang/String;`
  with 1 consumes a required zero before the scan. A bad prefix fails
  at 1. Test every prefix of the empty field and 80819f, 81, 418142,
  ff, c3a9, 5a and 9d with each framing. Exclude null-only `ze.dk` and `ze.cr`.
- Cp1252Extension.decodeStringCp1252 `go.ac([BIIB)Ljava/lang/String;`
  with −60 skips every zero in a counted span. Run each byte between
  two zeros and separately with a following terminator through dr.
  Cp1252Extension.cp1252ByteToChar `mh.at(BI)C` with 1447218829
  agrees for every nonzero byte and rejects zero. Bytes 01–7f and
  a0–ff retain their value. Use `nk.ao` for 80–9f. Its five holes
  81, 8d, 8f, 90 and 9d become U+003F. The independent
  [fixture](../../tests/test_cache_text.py) lists all 32 entries.
- Execute Cp1252Encoder.charToCp1252Byte `an.ao(CB)B` with −13,
  encodeStringCp1252 `dh.aj(Ljava/lang/CharSequence;II[BII)I`
  with −1062136262 and `ix.ax(Ljava/lang/CharSequence;S)[B` with
  −25605. For every one of 65,536 Java char values compare both encoders,
  the signed byte and the single-character hash against the explicit inverse
  table. Unsupported units, C1 controls and NUL become 63. Supplementary
  characters consume two units. A lone surrogate consumes one.
  Buffer.writeStringCp1252NullTerminated
  `ze.wl(Lze;Ljava/lang/String;I)V` with 228916162 and
  writeStringCp1252NullCircumfixed `ze.cc(Ljava/lang/String;B)V`
  with 12 reject embedded NUL before writing even the prefix.
- StringUtils.hashString `jb.ak(Ljava/lang/CharSequence;B)I` with 0
  starts at zero. For each unit subtract the running total from that
  total shifted left five, then add the **signed** converted byte.
  Wrap to Java int. IndexDataBase.takeFileByNames
  `vs.ce(Ljava/lang/String;Ljava/lang/String;B)[B` lowercases both
  inputs before hashing. Keep [name_hash](../../api/cache/cache_store.py)
  case sensitive. It has no production lookup caller. Packed indexes
  already carry hashes.

| Control | Parent | Verified result |
|---|---|---|
| NPC or item `0280819f0000`, loc name, DB or enum value | € U+FFFD Ÿ | `€?Ÿ` |
| World field `80819f00`, JagBuf, PacketBuffer, command and social name | U+0080 U+0081 U+009F | `€?Ÿ` at end 4 |
| Single € / Ÿ / é | 8364 / 376 / 233 | −128 / −97 / −23 |
| 😀 / NUL / Rune€Ÿé界😀 | 128512 / 0 / 742549495 | 2016 / 63 / −1533614001 |
| huffman / ZZZZZZZZ | 1258058669 / −1127396096 | unchanged |

[Shared text](../../api/cache/text.py) scans once in native bytes,
skips discarded spans without decoding, decodes ASCII directly and
uses a counted charmap with only byte zero ignored. The standard
encoder with explicit NUL and supplementary handling passed the entire
inverse check. [DefinitionBuffer](../../api/cache/definition_reader.py)
commits a complete field or reports the original label and offset.
Functional readers raise ValueError on an absent delimiter. Whole-file
loaders keep their own record isolation and warnings. Do not copy a
failed Java array index back into a live server cursor. Test every
proper prefix of the retained and skipped fixtures, including parameter
249, enum default, conditions, DB defaults, adjacent fields and both
packet cursor policies. No packed Python consumer needs a nullable
script-name reader yet.

### Constructor and population replay

Repeat the [sector walk](#replay-and-lifetime) with group admission
disabled, independent decompression and stripe reconstruction. Match
all 23 references, 121,759 groups, 63,454 holes including two reference
holes, 488,228 unique sectors and 779,097 files. CRCs, versions, lengths,
ordered splits and existing raw, file and master digests matched.
Run IndexDataBase.decodeIndex on each raw reference. Compare every group
and ordered file ID, CRC and both Python CRC modes including 1,022,633
short and five wide smart events. For each named index in archive order
append all group hashes and then all file hashes
in group/file order as big-endian words. Injected `vs.bk` and `vs.bi`
matched the independent columns, 20,092 words each across all archives.
Combined SHA-256
`d3d9e1b392b236878405beed2a8bd078dc17f7f1e9a458e8fbfe437a29b8d0c4`.
These checks compare stored hashes. The index does not supply original
text for every key. Archive 10 resolves huffman to 1.

For each ordered file in archive 2, subclass Buffer and log the original
dr start, returned value and end around the superclass call. Require the
constructor's final offset to equal the file length. Replay all 192,319
spans, including empty and skipped strings, against the same bytes.
Trace Python bytes.index/find and return offsets, compare single and bulk
results and retain ordered field projections before and after, including
empty and absent values. Match all 167,344 constructor IDs. The nine
existing Python projections cover 160,509. Missing and extra were zero
in **each** population. Changes below are record differences from the
parent. No remaining mismatch in the compared client fields.

| Group | Files | dr calls | Changed | Checks |
|---|---:|---:|---:|---|
| 5 | 1,037 | 0 | 0 | Inventory capacity controls |
| 6 | 63,934 | 58,433 | 0 | Names, base slots, all normal-detail model IDs, selectors and 668 hidden strings |
| 8 | 5,993 | 7,034 | 0 | Default spans and 47,682 ordered pairs, including five literal hidden strings |
| 9 | 17,005 | 30,086 | 373 | Names, five slots, sparse head icons, conditions and ordered suboperations |
| 10 | 35,077 | 57,202 | 27 | Names, examines, five ground and five inventory slots, signed weights |
| 11 | 2,784 | 310 | client only | ParamDefinition defaults, no packed server repository |
| 14 | 19,926 | 0 | 0 | Varbit tuple controls |
| 34 | 4,051 | 6,147 | client only | StructComposition and independent 249 key, type, value and cursor replay |
| 38 | 17,249 | 33,075 | 0 | 99,145 tuples, 129,641 values |
| 39 | 274 | 22 | 0 | 280 default tuples, 308 values |
| 72 | 14 | 10 | 0 | Names, actions, interactability and boat scene validation |

- EntityOps.decodeOpcode `pl.aa(Lze;IIIIIIB)Z` consumes base labels
  30–34. A case-insensitive hidden update leaves the previous value
  intact. EntityOp `pc.<init>(Ljava/lang/String;)V` maps an empty
  label to no base action.
  Execute the nine pairings of a visible, an empty and a hidden
  label across all three constructors. Compare
  EntityOps.getOpName `pl.ax(I[IB)Ljava/lang/String;` for each slot
  with no player variables. Keep item slots
  zero-based, NPC and loc slots one-based. Do not synthesise client
  Take or Drop defaults in sparse server fields. Inventory 35–39 stores
  even empty or hidden strings. WorldEntityConfig assigns the slot first,
  clears hidden and retains its interaction flag and empty strings.
  NPC 251–253 preserve the raw labels and rule order. Discarded item
  9, 43 and 200–202, loc 100–102 and ignored params still advance.
  NPC and loc opcode 3 remain legacy compatibility branches. They are
  absent as description fields in the live constructors. On `03410000`
  the NPC stopped at 3 and scenery failed. Item 3 is an actual examine.
- The only differences were removal of 504 hidden labels in NPC slots
  1–5 (17, 143, 36, 149, 159) and 27 in item slots 3 and 4 (1, 26).
  NPC 394 retains Lure and Bait, 537 retains Attack, item 1511 retains
  Light. No other field or order changed. The only extension byte among
  the traced fields was 99 (hex), already mapped correctly there.
  Synthetic controls expose the latent decoding failures.
- Replay typed columns independently from type IDs, flags and tuple
  counts. Compare all 269 populated DB indexes, catalogues 39/40/41,
  4,891 multilocs, 2,333 varbit and 20 varp selectors and all 15
  fields of the sailing projection including nested records. No missing,
  extra or changed results. Keep dump-backed EntityDefs, symbolic
  registration, authored defaults, per-player rules and template
  resolution separate. The pinned OpenRune
  [ItemServerType.hasOp](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/or-cache/src/main/kotlin/dev/openrune/types/ItemServerType.kt) also
  excludes blank and hidden operations. hasInvOp checks only for a
  nonblank label. This gameplay predicate cannot
  establish the decoding order for repeated slots.
- Execute Script.decodeScript `xg.ax([BB)Lbm;` with −67 on 10,330 scripts.
  The [independent operand walk](#interfaces-scripts-and-symbols)
  agrees on 757,499 instructions, all 28,804 string literals and their
  positions, and 10,330 null names. Archive 12 group 0 remains `000a`.
  Replay HitSplatDefinition `po.<init>(Lze;)V` on all 83 files
  in 2/32. Opcode 8 requires the zero prefix. Text and end positions
  matched an independent layout walk.
- Reproduce the WidgetDefinition load branch in `lm.gc(Llm;II)Z` for
  every archive 3 child. Widget.decodeIf3 `lw.aj(Lze;B)V` with 2 reads
  25,276 and Widget.decodeIf1 `lw.ax(Lze;I)V` with 477114260 reads
  1,932. Compare 67,012 string spans, 58,014 empty. All matched.
  An exact end check exposed four IF3 type 6 exceptions at 19/19,
  272/4, 415/70 and 428/4. Each consumes 72 of 74 bytes. Width and
  height alignments 1 and 0 enable only the first conditional short.
  Changing the last two zeros to ff ff or removing them still ends at
  72. All other offsets reach EOF. Preserve this distinction when
  validating packed widgets in Stage 8. No server IF reader added.
- Repeat the [map controls](#stage-2b-population-and-runtime-checks).
  Across 2,963 maps compare 48,545,792 terrain tiles, ground water and
  5,069,551 scenery positions, flags and cursor ends with scalar walks
  and injected scenery reads. Match 143,006 ID runs, 891 escape words,
  71,769 below ground and 4,997,782 placements. Preserve 427 empty
  scenery squares and group 25287 with 38 three-byte auxiliary files.
  No changes to terrain, direct one-byte coordinates, checked deltas,
  collision or merge order. World coverage and all three pinned digests
  matched in sequential and four-worker runs.

### Runtime and wire ownership

- [Startup](../../game_server.py) validates world hulls and builds DB
  projections, loads map definitions and selectors, installs the chat
  codec and passes packed NPC and item data into NPC world, ground items
  and sailing. Keep packed and dump paths distinguishable. Interaction
  dispatch, door and weapon scripts still use EntityDefs or actor
  definitions. Browser startup also loads loc selectors. Tournament
  supplies uses load_enum on demand. There is no new plugin, tick
  listener, queue, shared cursor or cache. Existing failure, shutdown
  and retry boundaries own all resources.
- Buffer.writeCompressedString `gg.al(Lze;Ljava/lang/String;I)I`
  with 696157729 counts encoded units before writing the short smart.
  Inject the exact 10/1 table into `sn.ao`. Use Huffman.compress
  `kw.ao([BII[BII)I` with −1192636082 to emit each raw byte and the
  ordered 256-byte block independently. Compare the live reader
  `sq.at(Lze;I)Ljava/lang/String;` with 161259692 against counted
  decoding and Python public and private payloads. All 257 matched.
  For the 1,482 proper prefixes the client display fallback was Cabbage.
  Python still signals IndexError so malformed input can be dropped
  without broadcasting invented text. Compressed zero `01000000`
  reads empty. Encoding A, NUL, B yields `0306838600` and A?B.
  Emoji U+1F600 yields `020707`. Keep the reverse and transformed
  [player mask](../../net/player_masks.py) payload, colour and effect,
  chat prefixes and smart bounds. The pinned OpenRune
  [NetworkFactory.getHuffmanCodecProvider](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/net/src/main/kotlin/org/rsmod/api/net/rsprot/NetworkFactory.kt)
  uses DefaultHuffmanCodecProvider. Python used the matching dump table
  on PlayerInfoState at Stage 2D. See [packed chat](#packed-chat-ownership).
- Trace [protocol registrations](../../net/protocol.py) through
  PlayerInputProcess, public chat masks, [private delivery](../../api/social/social.py),
  echo, friends, ignores, filters, command flags, dialog resumes,
  client scripts, interface messages, player appearance and world list.
  Remove the second private string writer, script guard, redundant
  dialog cursor and split-list allocation. Split game text after
  expanding supplementary units. Bare names remain valid for friend
  and ignore requests. Missing command delimiter returns None. A
  private recipient requires its terminator before the compressed bytes.
- JagBuf leaves the failing offset on ValueError. PacketBuffer consumes
  available bytes and raises BufferError, retaining a seek beyond EOF.
  Its circumfixed prefix assertion still consumes the first byte.
  Run 704 independent fixed-width, transform, cursor and truncation
  checks across both classes using the eight [width patterns](#fixed-widths-and-provider-selection).
  Repeat the injected [ISAAC and bit controls](#stage-2c-acceptance-checks).
  The same seeds, peeks, five values and offsets, four bit fields and
  aligned end matched. No change to fragmentation, length classes,
  cipher progression, bit order or network error context.
- Login identity uses terminated text. Native text credentials require
  strict representability and reject embedded zero before connecting.
  Forward the binary tsps preview password verbatim, including undefined
  octets. Server password hashes keep the previous reversible Latin-1
  mapping. Replacement there would merge credentials. The preview
  envelope and restricted username, HTTP, jav_config and offline JAR
  bytes retain their own contracts. Browser JSON usernames, printable
  passwords and public chat admission still have separate validation.
  Browser byte-to-character reads, TextDecoder windows-1252 and
  lowercase ordinal index hashing are separate implementations.
  No assumption of parity on undefined or non-ASCII input and no
  WebGL change.
- Repeat the [caller recheck](#caller-recheck) and inspect Python
  imports, aliases, calls, constants, inherited methods and callbacks
  for cp1252, latin1, ISO-8859, chr, ord, zero scans, index/find,
  partition, _read_string, _jstr, gjstr, pjstr, hidden, conditions,
  Huffman and name_hash. No duplicate Python game-text codec, stale
  registration or old item/NPC wrapper remained. Retain distinct HTTP,
  credential, offline and [dump dependencies](#dump-retirement-and-cost-controls).

### Matched text costs

CPython 3.12.16, Linux, GIL on, hash seed 42. Use a clean export of
the parent and candidate on the same machine and snapshot. Take a
pre-edit control, then alternate fresh processes candidate, parent,
parent, candidate. Below are the means of two process medians in ms
for five timeit repeats of 50,000 calls (20,000 for chat). Trace one
additional result in isolation with tracemalloc after GC. Deltas are
candidate minus parent in bytes, live then peak. Decode opcode 2 and
a trailing stop for entity names. Use DB type 36, the world cursor,
JagBuf and PacketBuffer on just the field. Compare ASCII Examine
and hex 80819f, both terminated. Include cursor creation.

| Work | ASCII parent → candidate | Extension parent → candidate | ASCII live / peak Δ | Extension live / peak Δ |
|---|---:|---:|---:|---:|
| Item | 83.90 → 72.66 | 99.38 → 78.18 | −56 / −272 | −136 / −706 |
| NPC | 114.09 → 106.67 | 138.39 → 111.26 | −56 / −416 | −136 / −794 |
| Loc | 40.38 → 24.14 | 63.76 → 29.35 | −56 / −184 | −136 / −602 |
| DB | 27.69 → 16.01 | 43.34 → 20.87 | −56 / −416 | −136 / −794 |
| World | 18.63 → 19.03 | 15.17 → 28.03 | 0 / 0 | +4 / +48 |
| JagBuf | 16.54 → 17.99 | 13.06 → 22.20 | 0 / 0 | +4 / +48 |
| PacketBuffer | 35.99 → 17.85 | 21.97 → 21.32 | 0 / −24 | +4 / +52 |
| Hash huffman / €éŸ | 24.49 → 22.37 | 11.09 → 38.37 | 0 / +40 | +172 / +152 |

JagBuf writing Sample name took 30.17 → 23.66 ms (0 / +22 bytes).
Huffman hello decode including hex conversion took 67.96 → 59.05
(−56 / −416), encode 55.01 → 50.69 (−112 / −112). Correct mapping
costs more than direct Latin-1 in world and JagBuf and ordinal hashing
on extensions. Retain the ASCII path and the standard-library table.
A speculative name or string cache would add lifetime and has no
demonstrated benefit.

For bulk work use one fresh CacheStore in row order. Release the first
result, take the median of three single repeats, then trace one further
load as above. First use includes shared index warmup, allocator and OS
cache variation. Units are ms and bytes.

| Work | First parent → candidate | Repeated parent → candidate | Live / peak Δ |
|---|---:|---:|---:|
| All items | 462.00 → 579.24 | 264.57 → 233.45 | −1,485 / −1,542 |
| All NPCs | 364.80 → 258.32 | 218.12 → 199.32 | −41,184 / −41,184 |
| All locs | 324.03 → 297.10 | 273.81 → 208.08 | −56 / −126 |
| DB | 425.72 → 346.70 | 261.09 → 252.52 | 0 / 0 |

The pre-edit control gave 633.41/244.09/304.72/351.77 ms first use
in this order, 17.424/18.798 s for world 0/4 and 25.724 s median
startup. Investigate the higher first item sample above with 12 further
fresh processes per build. Run parent, candidate, candidate, parent,
candidate, parent, parent, candidate three times, asserting 35,077 items.
First load median 464.56 → 369.39 ms, ranges 402–663 and 312–627.

Run gc_probe.world_trial for 0 then 4 workers per build, each a fresh
process. Reverse the initial build order for a second block. All four
trials per build and worker count included. Medians below in seconds
and absolute process MiB. Subphases are independent medians.

| Workers | Wall parent → candidate | Terrain | Scenery | RSS parent → candidate | Peak parent → candidate |
|---|---:|---:|---:|---:|---:|
| 0 | 17.055 → 17.315 | 10.169 → 10.458 | 6.232 → 6.544 | 272.93 → 272.77 | 272.93 → 272.77 |
| 4 | 18.478 → 19.269 | 11.224 → 11.942 | 6.929 → 6.901 | 286.94 → 286.89 | 286.94 → 286.89 |

Investigate the slower integrated medians against pass boundaries.
The changed definition work precedes both map passes. Per run subtract
the measured terrain and scenery intervals from wall time. Remaining
setup and overhead medians were 301 → 314 ms sequential and 325 → 303
ms parallel. Four-worker wall ranges were 16.98–23.29 and 17.33–21.29 s.
These samples include substantial variation in unchanged terrain work.

Time construction of OsrsServer after imports with a prepared key,
isolated saves and prices, dump pickle reads and writes disabled and
zero workers. Alternate parent, candidate, candidate, parent, parent,
candidate with fresh processes.
Median of three per build was **25.118 → 26.979 s**, ranges 24.76–26.43
and 23.69–27.79 s. Ready RSS 979.02 → 976.01 MiB, peak 979.02 →
978.67 MiB and RSS after stop and two collections 610.73 → 607.69 MiB.
All runs recorded 2,975 misses, nine hits and 13,621,858 cached bytes.
Every one of 2,964 map groups was read once on the coordinator.
All handles closed and weak references to game and store cleared.
These results support the repeated reader savings. They do not establish
an integrated speedup, a guaranteed startup bound or free-threaded
Windows performance. Preserve existing worker policy.

### Stage 2D acceptance checks

- Run the [text fixtures](../../tests/test_cache_text.py) and
  [login tests](../../tests/test_game_login.py). All 24 passed.
  The injected boundary replay checked 92 framed prefixes and 27
  action pairings. Check every value, exception and next cursor.
- Repeat both [pinned protocol reports](../reference/revision-upgrade.md#compare-pinned-protocol-revisions)
  and the historical tests with rsprox at
  `ff7f31d0ab2bb50f6d17955cbf714ef71923eafa`. Five tests passed.
  No diagnostics. Four layouts and the minimap movement prefix matched.
  Remaining manual catalogue reviews and minimap telemetry stay open.
- Repeat 112 shuffled valid chains and 112 corruptions across both
  header sizes. All valid payloads matched. Damaged groups returned
  missing with no admission. Install the authenticated ZIP through a
  substituted download stream, rediscover and reuse it. All 25 files
  and the regenerated web manifest matched.
- Run a four-worker loopback server with isolated saves. First and
  returning native logins with extension bytes reached (3222,3218,0),
  readiness, returning Play, save and logout. On both sessions malformed
  chat was dropped, followed by hello, A€Ÿ and ?. No additional static
  map reads. On the same listener independently frame and compare
  2,981 JS5 responses with alternating XOR 0 and 0x51. Include master,
  references 2/5/10, the eleven config groups above, 10/1, 24/19 and
  every map group. Check handler drain, closed files and owner release.
- On the final build run `python -m tools.verify --full` with both
  cache variables, the pinned PYTHON_RS_RSPROX_CHECKOUT and Chromium
  149.0.7827.0 from the local browser cache. All 2,788 Python and 635
  Node tests passed. Separate four-login run on one account passed first
  login, Play, Escape and mobile. Zero failures, errors or skips.
  Includes Stage 1 chain and lifetime checks, sparse and repeated NPC
  icons, short and packed bounds, scenery overflow, DB types, chat
  prefixes, providers, weights and normal-detail models. Also covers
  packet fragmentation, browser delivery, startup interruption, worker
  failures, cancellation, publication rollback, retry and shutdown.
  These are automated Linux checks. No manual RuneLite, GPU or Windows
  acceptance is implied.
- On the same live world send preview login frames over WebSocket
  with password bytes 80 81 8d 8f 90 9d 9f. Wait for fully_ready
  before logout, as PlayerLogoutProcess only saves ready characters.
  Verify the saved credential, reject seven question marks with status
  3 and log in again with the original bytes. All three responses and
  subsequent cleanup matched. Early disconnect did not create a save.

## Stage 2E verification

Start from `5e056ad52d1d1e481f17aa0e6f1dd5e8fe9408c2`. The five reader
commits from Stage 1 through 2D were present in order. The intervening
`14f8f512` changed AGENTS.md only. Repeat [input authentication](#inputs-and-reproduction)
and the [client lookup](#client-evidence). ZIP identities, named member
comparison, D2 verification, original declarations, mapped descriptors,
dump tree, manifest and the three extra references all matched. Follow
Client.init through GameEngine.startThread and Client.getRevision to
confirm 243. Use the injected 1.13.10 JAR with its bundled runtime JARs
and full JVM verification. No remapped implementation served as the oracle.

### Frame and cursor controls

- [JagBuf and PacketReader](../../net/packet_framing.py) share scalar
  formats with cache_store and definition_reader. Compare eight big-endian
  words at offset one after aa, namely 0000000000000000, 7fffffffffffffff,
  8000000000000000, ffffffffffffffff, 80123456789abcde, 8000ff0080000001,
  7fffff7f00000000 and fffefffefffffffe. Include every prefix through
  the field width. Instantiate a fresh injected Buffer for each call.
  Inspect `ze.ak * -836564043` as a Java int. [Frozen vectors](../../tests/test_binary_readers.py)
  give the reader order. Also call signed medium and both provider
  branches as in [2C](#fixed-widths-and-provider-selection). Java advances
  before access, including the two four-byte steps in readLong.
  All 704 Python packet value, cursor or failure cases matched their
  respective contracts. JagBuf commits complete indexed or struct reads.
  Its three-byte permutations consume one byte at a time. PacketBuffer
  consumes available prefixes through gdata, raises BufferError and
  retains permissive slice and seek. Its only production construction
  is the [world list](../../net/world_list.py) writer.
- For every 16-bit word verify Buffer.writeShort (`ze.co(II)V`),
  readShortAlias (`ze.cg(I)I`), readUnsignedShortAdd (`ze.eb(B)I`) and
  readUnsignedShortAddLE (`ze.en(I)I`). Interpret in the selected byte
  order then XOR 128. Subtraction modulo 256 flips just bit 7 of the
  **low** byte. Share these reads with both rebuild variants. The separate
  byte subtraction uses `(128 - value) & 255`. Mixed int orders,
  sign extension, counted text and bit access keep their own operations.
- PacketBufferNode.getPacketBufferNode (`br.al(Ljx;Lzx;I)Ljd;`) calls
  PacketBuffer.writeByteIsaac (`zd.br(Lzd;IS)V`). Seed 1,2,3,4 and
  emit opcodes 0–109 three times, one word per header. Feed the resulting
  330 bytes as headers with synthetic fixed, 127-byte and 300-byte bodies,
  one wire byte at a time, checking every completion and cipher count
  through refill. The fixture also cuts a mixed stream at every position.
  PacketReader resolves a new opcode once, holds it while a length or
  body is incomplete and clears unknown input after one cipher word.
  Reflect static jx and jo entries, undo the field multipliers from the
  constructors and compare opcode and size. All 110 client and 153 server
  entries matched. Python also declares PACKET_GROUP_END 254/0 and
  RECONNECT 255/−2. Keep these local entries separate from client evidence.
- In the reverse direction Client.processServerPackets (`client.jz(Ldo;B)Z`)
  peeks at offset 155 with PacketBuffer.isNextOpcodeLarge (`zd.ie(Lzd;I)Z`)
  then calls readSmartByteShortIsaac (`zd.ab(I)I`) at 229. With seeds
  51–54 and 97ef1ff94b45c261, two peeks per header left position unchanged.
  Reads gave 127,128,32767,0,0 at 1,3,5,6,8. This is the smart header
  used by [native receive](../../net/native_client_r243.py). Inspect
  importIndex, readBits and exportIndex (`zd.tx(Lzd;I)V`, `zd.ap(IB)I`,
  `zd.en(Lzd;I)V`). From byte one of aabcde, widths 3,6,5,2 give
  5,57,23,2 and byte position 3. Exclude null-only zd.aa/ac/af/aj/ak/ax
  and db.al. Retain MSB-first GPI, actor masks, rebuild and Huffman
  bit state with their respective owners.

### Reader changes and ownership

Repeat [the caller searches](#caller-recheck) across tracked Python,
including AST imports, aliases, inheritance, attribute and literal
getattr targets, shifts, masks, unpack, from_bytes, readexactly, string
delimiters, registration and direct calls. Check registry closures and
aliases again after migration.

- [Game login](../../net/game_login.py) reads revision before the bridge
  hint and block size. Skip the already checked word in the header.
  Native index, lengths, JS5 revision and u3 group, GPI position and
  diagnostic zone windows reuse the scalar formats. Keep rejection order,
  exact stream reads, display CP1252 and one-to-one credential bytes.
  No change to authentication, ISAAC implementation or JS5 body handling.
- [game_streams](../../net/protocol.py) binds one reader and writer per
  accepted session. [PlayerInputProcess](../../engine/process/player_input_process.py)
  queues complete frames, caps pending at 1,024 and processes a snapshot
  of up to 100 each tick. Trace the welcome gate, 37 interactions
  (including OPPLAYER_FIELDS and the diagnostic INTERACTION_PACKETS
  alias), two movements, eight core interface and eight other core
  bindings. Registry adapters cover pause and three dialogs, six social
  messages, two map inputs, heading and five dynamic world options.
  Keep fixed size, optional telemetry, ignored input, malformed chat
  drop and decoder exception policies distinct. Input errors stop the
  batch and queue logout. EOF, overflow, cancellation and reset use
  the existing logout phase, registry release and writer cleanup.
- Interpreter.handleClientOpcode (`cc.bv(ILbm;ZB)I`) case 3115 builds
  jx.af (10, size 2), writes one short, then queues. Direct object-dialog
  dispatch used to accept empty, short and overlong data as 0, a single
  byte or a truncated ID. It could consume the prompt. Require exactly
  two bytes before invoking [dialog registration](../../api/player_output/dialogs.py).
  [Regression](../../tests/test_protocol_input.py) preserves the same
  pending input through all failures then delivers abcd once. TCP
  fragmentation still waits for the declared size. Count stays signed.
  Both combined and script inputs reuse the existing nullable slot rule.
  At the [OpenRune pin](../../AGENTS.md#setup-and-reference),
  ResumePObjDialogHandler resolves the item before resuming
  ProtectedAccess.objDialog. PlayerInterfaceExtensions includes this
  wait in modal abort. Python retains the kind, target and cancellation
  checks on InputDialog. Grand Exchange `_search` checks the selected type,
  stock market eligibility, certificate and tradeability before updating price and varps.
- PlayerUpdateManager.initializePlayerSlots (`db.fc(Ldb;Lzd;B)V`)
  consumes the 30-bit local position and 18-bit remote slots.
  Client.readRebuildNormal (`ia.dk(Lzd;I)V`) ends with ey, eb, en.
  Client.processRebuildRegion (`dn.dc(Lzd;I)V`) has eh, eb, ce before
  template bits. The [active alias](../../net/rebuild.py) and
  [revision codec](../../net/rebuild_r243.py) retain normal tail and
  instance prefix offsets, zone-to-tile scaling and ValueError on short
  input. Browser relay uses this base for the active world.
- WorldView.updateWorldEntities (`ix.ao(Ldf;Lzd;I)V`) at client.jz
  10460 trims the tracked list, handles removal or retention, then
  reads additions. High-resolution flags follow optional coordinates.
  An ADD carries unsigned view, priority, transformed flags, **signed**
  config and transformed dimensions before coordinates. Use the raw
  `ct.ao(Lze;Lgt;S)Z` operation, excluding its speculative label.
  All 256 selectors consumed one plus four widths selected from 0,1,2,4
  at shifts 0,2,4,6 through Buffer.readTypedValueFromTag (`vd.al(Lze;BII)I`).
  In both branches bit 0 then bit 1 consume eh then eb and cv.
  Pinned rsprox WorldEntityInfoClient agrees. Previously 8000 and ffff
  yielded 32768 and 65535, high extensions failed and ADD extras became
  another view. [The observer](../../net/worldentity_codecs.py) now
  returns −32768 and −1, skips both verified blocks and validates bounds
  before publishing replacement membership. Keep unknown bits unsupported
  at the observer. The client only tests the two known bits. Relay drops
  stale deck bases and origins, retains chunk dimensions for subsequent
  deck rebuilds and forwards the original payload. All 14 packed types
  fit. Current producers send zero flags. No renderer or producer change.
- Keep [2D text boundaries](#runtime-and-wire-ownership), strict command
  and private terminators, optional social endings, public length and
  smart-prefix checks, CS2 packed fields and Huffman display fallback.
  The preview WebSocket envelope, UI prefix/suffix probes, paired deck
  coordinates and HTTP ranges have local framing and partial-read rules.
  Browser widget observations already use JagBuf for transformed fields.
  DER, block processing and ZIP/class patching have independent formats.
  The pose profiler's texture slice is offline and permissive. Snapshot,
  protocol diff and importer dump readers remain [offline](#offline-callers-and-verification).
  Preserve labelled DefinitionBuffer failures, NPC and entity short-field
  IndexError, provider selection, bulk model and colour arrays, direct
  terrain words, one-byte scenery deltas, little-endian collision merges,
  packed zone records and coordinator-owned map reads. No global cursor,
  fallback cache, extra plugin or new runtime dump requirement.

### Combined population replay

Use the [Stage 1 physical walk](#replay-and-lifetime) with admission
disabled. Independently inflate, check CRC, version and length columns,
reconstruct stripes and compare file order and bytes on parent and
candidate. Retain ordered archive, group, file, length and payload for
the control families outside Git. Require byte equality before reusing
the injected projections. Call the original constructors as in
[2C](#fixed-width-population-replay) and [2D](#constructor-and-population-replay)
and compare against independent parsing and the server. For enums,
supply the already split group to each singular lookup in the probe.
Keep typed model lists grouped by the actual type vector and distinguish
an absent examine from an explicit empty string by tracing opcode 3.

| Population | Replayed result |
|---|---|
| Disk and index | 23 references, 121,759 groups, 63,454 holes, 488,228 distinct sectors, 779,097 files. All prior stream, file, index, name and master digests matched. Both CRC modes agreed at all 1,022,633 short and five wide offsets. Injected vs.nz matched every ordered ID, CRC and 40,184 name words. |
| Config | 167,344 injected records in the eleven [2D groups](#constructor-and-population-replay), 192,319 strings. Nine Python projections covered 160,509 records. Zero missing, extra or changed IDs in each comparison. No differences in the compared client fields. Param and struct are still client controls. Separately checked 83 group 32 cursors. |
| Derived | 4,891 multilocs, 2,333 varbit and 20 varp selectors. Checked 99,425 DB tuples and 129,949 values including defaults, all 269 populated row indexes, catalogues 39/40/41, 14 hull definitions and 15 sailing projection fields. |
| Interfaces and scripts | Injected widget readers made 67,012 text reads. The same four IF3 suffixes remained at 72/74. Separate group zero, then compare 757,499 instructions and 28,804 literals against independent operand walks. |
| Maps | 2,963 static terrain and scenery pairs, 427 empty scenery streams, one non-map group. Compare flags and water bits, 143,006 object runs, 891 smart continuations, 5,069,551 decoded locations and 71,769 below ground. Retain the known terrain suffix and existing placement exclusions. |
| Prepared world | All trials agreed on coverage including 4,997,782 placements, 256,587 zones, 16,421,568 mask positions and 1,662 water bitsets. Collision c165cb6e, scenery 6322405a and water 48472478 matched the earlier SHA-256 values in full. No failed or incomplete squares. |

Repeat the [sparse mask vectors](#population-replay), [signed and unsigned
smart controls](#short-values-and-scenery-overflow), [packed overflow cases](#packed-fields-and-packet-ownership)
and [text controls](#character-and-cursor-controls). Original methods
confirmed 256 mixed masks with following size, 65,536 large encodings
in both modes, 32,896 short encodings including signed deltas, the
incremental int boundary, and Java wrap versus bounded DB reads.
Checked 92 framed text prefixes, 27 repeated action pairs, 65,536 Java
units including signed hashes, 257 compressed cases and 1,482 cuts.
The five undefined extensions still decode to question marks in game
text. Credentials preserve distinct bytes.

For direct reproduction of the two live owners, reuse the [headless
constructor setup](#constructor-controls-and-ownership). For case 3115
set one integer on the interpreter stack, initialise client.ar.ax with
1,2,3,4 and pass byte 29. Inspect the queued node before unlinking it.
For abcd, 0, 8000, ffff, 10000 (hex) and −1 the actual frames were
48abcd, 410000, 7d8000, 4effff, a50000 and b7ffff. For the view replay
bind the 104-square parent to az.dv for despawn callbacks, set fg.km
and populate oc.ah with distinct empty configs under −32768 and −1.
Set the packet length and call ix.ao with 1402620989. Inputs in order
were 008001027d80005d060102037eff7f0200010280ffff3b00,
020201ff037fff7f010100, 0201017e0102ff7f04 and 020000. The original
selected both signed entries, applied the expected masks and delays,
consumed 24, 11, 9 and 3 bytes, then retained zero views. Use ff7f for
the no-sequence case to avoid needing an animation archive. These are
synthetic IDs to exercise the actual dispatch, outside the packed ID range.

### Matched Stage 2E costs

Linux CPython 3.12.16, GIL on, hash seed 42. D denotes 5e056ad5,
E the candidate. Fresh processes, D → E medians. Freeze D before editing
and rerun it interleaved. Reader runs used D E E D then E D D E.
Collect before first call and separately before a one-call tracemalloc
sample retaining the result. Take the median of five timeit batches
per process. Use 100,000 calls on 80123456789abcde repeated twice.
Read 2, signed 2, both added shorts, 4 and LE4 for JagBuf, and
2, signed 2, 4 and 8 for PacketBuffer. Use the leading bytes for
dialogs. View is 000102028012345d00. Frames use 1,000 batches of all
110 client opcodes, zero variable lengths and a zero cipher stub for
timing only. First calls in microseconds are noisy.

| Operation | First µs | Repeated ms | Live bytes | Peak bytes |
|---|---:|---:|---:|---:|
| JagBuf | 17.4 → 16.6 | 72.22 → 70.20 | 372 → 372 | 533 → 533 |
| PacketBuffer | 15.3 → 12.5 | 47.84 → 53.68 | 296 → 296 | 448 → 489 |
| Movement | 25.1 → 24.3 | 67.54 → 64.30 | 396 → 396 | 557 → 557 |
| IF_BUTTOND | 20.4 → 17.6 | 129.29 → 136.09 | 800 → 800 | 1025 → 1025 |
| Object | 10.1 → 5.8 | 10.01 → 11.22 | 28 → 76 | 135 → 183 |
| Count | 4.2 → 4.2 | 10.89 → 11.42 | 32 → 80 | 141 → 189 |
| Rebuild base | 15.6 → 8.3 | 19.26 → 26.97 | 120 → 168 | 184 → 232 |
| View ADD | 17.2 → 38.0 | 85.16 → 82.53 | 672 → 700 | 1336 → 940 |
| Frames | 86.9 → 115.0 | 29.00 → 26.16 | 10448 → 10448 | 10454 → 10454 |

For bulk reads run E D D E, items then NPCs, locs and DB on one
fresh store per process, three timed repeats per loader. The candidate
bulk and first world block preceded the last protocol-only adjustments.
The final scalar block and additional world pair include them. All
bulk and world code and input files were unchanged.

| Bulk | First ms | Repeat ms | Same live / peak bytes |
|---|---:|---:|---:|
| decode_all_objs | 429.23 → 504.43 | 228.27 → 236.91 | 92204544 / 104307122 |
| decode_all_npcs | 241.46 → 241.71 | 196.42 → 199.38 | 56473444 / 68891754 |
| load_loc_types | 272.40 → 259.79 | 198.10 → 220.05 | 44876274 / 60659110 |
| DbRepository | 360.43 → 297.59 | 220.39 → 238.96 | 30738833 / 41510644 |

Run gc_probe world trials at zero then four workers in E D D E
order, plus one E D pair. Compare every coverage field, maximum
outstanding 0/8 and all three digests. Subtract both pass intervals
per trial before taking medians. Include every run.

| Workers | Wall ms | Terrain ms | Scenery ms | Other ms | RSS MiB | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 16069.78 → 15713.42 | 9742.14 → 9270.60 | 5868.29 → 6156.69 | 336.22 → 286.12 | 275.80 → 275.73 | 275.80 → 275.73 |
| 4 | 17054.09 → 16673.40 | 10272.83 → 10216.58 | 6505.03 → 6156.76 | 275.74 → 300.07 | 290.44 → 289.81 | 290.44 → 289.81 |

Four-worker wall ranges were 16458.413–17675.733 and 15838.849–20245.781 ms.
Repeat the [2D construction protocol](#matched-text-costs) after imports
with zero workers, isolated prices and saves, prepared key and dump
pickle disabled. Use D E E D D E plus E D. Wall 24.845 → 25.095 s,
ranges 24.341–28.696 and 24.012–28.471 s. CPU 24.241 → 24.660 s.
World preparation 16.117 → 16.405 s. Remaining time
8.943 → 8.870 s, including dump load 1.698 → 1.535 s.
Ready RSS 975.80 → 975.77 MiB, peak 978.03 → 977.85 MiB,
after stop and two collections 606.20 → 607.70 MiB.
Every start retained 13,621,858 raw bytes with 2,975 misses and nine
hits, 2,964 unique coordinator map reads and no surviving game or
store owner. Process RSS after collection includes allocator retention.

### Timing investigation

The previous 2C → 2D start medians were 25.118 → 26.979 s.
Before editing, repeat with f0abbb4d and D in C D D C C D order.
Wall 25.523 → 24.565 s, ranges 24.567–26.566 and 24.367–25.046 s.
World preparation 17.126 → 16.254 s, rest 8.397 → 8.425 s. In
C D D C standalone world runs, sequential wall 16.659 → 16.257 s
and four-worker wall 19.094 → 18.444 s. Outside terrain and scenery
304 → 340 and 336 → 317 ms respectively. Some initial controls
shared the host with independent probes. In the separate D/E comparison
the slowest starts on both builds included over 17.7 s of world work
and over 2.4 s of dump loading. Timing differences moved with unchanged
phases and the direction reversed between samples. These observations
establish neither a sustained integrated penalty nor a speedup.
Preserve worker policy. This host does not measure free-threaded Windows.

The shared strict gdata calls cost about 58 ns per four-field read on
a buffer only written by production. Rebuild bounds and shared transforms
cost about 77 ns per base, and exact object width about 12 ns per call.
Retain the checks. The drag batch was also slower while the movement
and JagBuf batches were faster. Frame throughput here excludes cipher
generation. No claim about end-to-end tick cost follows from it.

The first bulk comparison showed higher repeated medians on all four
unchanged readers. Repeat without allocation tracing, D E E D twice,
asserting each population. Repeated medians in ms were 249.47 → 236.94
items, 200.29 → 192.24 NPCs, 197.84 → 206.70 locs and 228.95 → 239.72
DB. All ranges overlapped. First item load was still higher at
379.53 → 459.62 ms with ranges 354.59–556.45 and 426.40–533.74.
Isolate decode_all_objs in 16 fresh processes (D E E D E D D E twice).
Collect before timing and count GC start/stop intervals inside the call.
Assert 35,077 results and that no changed network module was imported.
Wall 351.49 → 409.22 ms, ranges 321.85–728.17 and 313.23–542.75.
Process CPU 351.47 → 407.99 ms, GC 99.53 → 97.70 ms. The higher
median also occurs with identical loader code and no candidate reader
executed. GC alone cannot explain it. Retain this variability in future
controls. The samples do not identify a cause or justify a loader change.

### Stage 2E acceptance checks

- Reproduce direct dispatch against the unchanged parent and the candidate.
  Empty, ab and abcdef previously delivered 0, 171 and 43981. All now
  fail before the callback. Replay 0101037f121401 against a retained
  view and 008001027d80005d060102037e12140200010280ffff3b00 against
  an empty set. Formerly ValueError and IndexError, both now stay aligned.
  Verify all coordinate selectors with all four masks in both positions.
  Check every original server size with a native stream, including wide
  opcodes, and both [pinned reports](../reference/revision-upgrade.md#compare-pinned-protocol-revisions)
  at rsprox ff7f31d0ab2bb50f6d17955cbf714ef71923eafa. Five pin tests passed.
  No diagnostics. Four reviewed layouts and the minimap prefix match.
  Keep the separate catalogue, telemetry and payload review items open.
- Repeat the 112 shuffled valid and 112 corrupt chains across the header
  boundary. No corrupt admission. Install the actual ZIP in a temporary
  directory substituting only the download stream. All 25 files matched,
  default reuse and explicit selection performed no second download.
  HTTP returned 500 on a damaged indexed sector, succeeded on repair,
  then reused the warm bytes. Worker files closed and executor joined.
  Check 2/9, excluded 2/2 and 24/19 and a range clipped to the final
  280 bytes. Compare 2,981 consecutive TCP JS5 responses with the
  [same groups and alternating XOR](#stage-2d-acceptance-checks).
- Four-worker loopback, isolated saves and prices. Two native sessions
  with extension characters reached (3222,3218,0), readiness and save,
  including returning Play. Each dropped malformed chat then delivered
  hello, A€Ÿ and ?. Preview WebSocket accepted 80 81 8d 8f 90 9d 9f,
  rejected seven question marks with 3, then accepted the original.
  Verified the saved credentials. No extra map reads during gameplay.
  Stop drained handlers, closed files and released both game and store.
- Run `python -m tools.verify --full` with both cache variables,
  PYTHON_RS_RSPROX_CHECKOUT and cached Chromium 149.0.7827.0. Passed
  all 635 Node and 2,794 Python tests plus the separate four-login
  sequence on one save (first, Play, Escape and mobile). Zero failures,
  errors or skips. Includes chain and startup failures, interruption,
  worker cancellation, publication rollback and retry, shutdown, login
  races, packet state, UI callbacks, cache and definition regressions
  from Stages 1 and 2A–2D and browser integrations. Automated Linux
  coverage only. No manual RuneLite, Windows or GPU acceptance.
  No runtime dump migration or change to the tracked dump tree.

## Stage 3 verification

### JS5 reference and group delivery

Baseline `0c424dd6618c6cfb79682ad4ed5e8406247e9275` contains Stages 1
and 2A–2E in order. Use the [D2 inputs](#inputs-and-reproduction).
Rechecked ZIPs, named trees, bundle verifier, mappings, injected JAR,
revision field, DAT2, Git dump tree, manifest and additional reference
hashes. Start in the named JS5 package, check descriptors in methods.tsv
and direct-methods.tsv, then follow the non-null direct paths and
injected instructions. Exclude the [null-only copies](#client-evidence).
The earlier [Stage 0 vectors](#reference-tables-compression-and-splitting)
are pre-fix controls.

- Archive.load (`vv.rd(Lvv;Lvn;I[BZI)V`) checks the master reference
  CRC and revision before Archive.loadIndex (`vv.br([B)V`). Missing
  or mismatched data can queue another request. Archive.write
  (`vv.lc(Lvv;I[BZZI)V`) also reaches IndexDataBase.decodeIndex
  (`vs.nz(Lvs;[BB)V`). Ordinary client disk reads try a four-byte
  version then a two-byte version on mismatch. Packed 2796 uses two
  throughout. Keep Python's disk limit, raw range and JS5 framing
  contracts. No client download or write queue belongs in this reader.
- In a fresh subclass of vs with super(true,true), call nz with −91
  on raw containers. Use [table fixtures](../../tests/test_js5_files.py)
  with sparse IDs, optional name and size columns. Protocols 4 and 8
  formerly returned IDs. The JVM accepts 5–7, consumes the revision
  from 6 and uses large smarts for all four positions only at 7.
  Mask bits 1 and 4 add columns, 2 and 8 reject. High bits tested
  individually 16 through 128 add no bytes. Removed Python's spurious
  0x20 and digest skips. Signed group hashes map to the first declared
  ID on collision, confirmed via IntHashTable.get (`aac.ao(II)I`,
  −635678974) with key 7 at groups 2 and 7. Do not synthesize keys
  for sparse holes. Validate the file-hash tail without retaining it.
  Reject duplicate IDs, overflow of the client's max ID plus one and
  non-exact table consumption. These are stricter server checks.
- Reference data absent or failing inflation still yields an empty
  index. Invalid populated table layouts raise ValueError with archive
  context. The [world owner](../../game_server.py) scopes reuse to
  construction. The [eight callers](#observed-startup-reads) keep their
  read requests. Decode admitted 255/2 once, including CRCs for scenery.
  Copy lists and maps independently and expose CRCs only on request.
  The separate read in prepare_world authenticates the raw reference.
  No parsed admission on a miss, bad table or unadmitted bytes. Drop
  the temporary index on success, exception, cancellation or close.
  Use a new store for changed disk contents. Direct standalone reads,
  tournament, map and sound indexes, browser manifest and offline tools
  retain their own lifetimes. No split data survives in the store.
- MayaAnimationCurveLoadWorker.decompressBytes (`sc.br([BB)[B`)
  reads unsigned kind then signed packed size and, for compressed
  input, signed output size. Raw copies must fit. Kind 1 calls the
  bzip2 decoder at offset 9. Other nonzero kinds reach GZipDecompressor
  (`abn.ls(Lze;[B)V` → `abn.ao(Lze;[BB)V`). The JVM allocates
  the declared output and ignores the inflater return count. Python
  accepts only 0/1/2, a complete stream and exact output, with at most
  a two-byte disk version. Limit inflation to expected length plus
  one. Master extraction uses this same decoder and retains zero for
  missing or invalid versions. OS read failures still propagate.
- IndexDataBase.buildFilesInternal (`vs.pj(Lvs;I[II)Z`) sizes fixed
  arrays with signed deltas reset per stripe, then copies bytes.
  Python previously accumulated an unused length list and could
  consume table bytes, overlap files or drop a suffix. Validate each
  range and the final total in one pass. Slice one stripe directly,
  append multiple stripes in order and preserve a single empty file.
  Malformed splits return an empty mapping. Required group reads raise
  with archive and group. NPC and varbit loads now use this common
  read, retaining warning and empty results. DB, world and inventory
  require their records. Items and enum keep their missing-data
  policies. Scenery and maps keep early CRC checks, error context
  and the existing profiling hooks. Remove the now redundant map
  output and stripe total checks. No terrain, placement, collision,
  coordinator, worker or transport implementation changed.

### Independent file replay

Walk the [physical indexes](#replay-and-lifetime) on each build with
admission off. Use absolute sector slices, manual count and delta
reads, independent inflation and stripe reconstruction. Compare
every smart cursor, name, CRC and ordered file list in both modes.
Check each length pair against container size without version and
inflated length, then compare the low version word with disk.
Feed the original raw records to nz and call IndexDataBase.buildFiles
(`vs.mo(I[I)Z`, guard −1608911520 into pj) with no keys and shallow
files. Inspect bs before any overlay. Validate bp, bj, bq, bt against
the actual CRC, version, packed and unpacked sizes. Hash in the
[Stage 2A order](#population-replay) and repeat the
[name stream](#constructor-and-population-replay).

All 23 references, 63,454 holes, 488,228 unique sectors, 121,759
groups and 779,097 ordered files matched. Zero missing, extra,
reordered or changed records. Both modes matched 1,022,633 short
and five wide reads. The raw, master, index, name and file digests
matched the earlier full values. Injected files independently gave
`7b2358b40b835996ef630898756a4ccaeac3ab84c5571eae32d7314e90392ed0`.
All 4,309 single-stripe and 11,237 three-stripe groups matched.
Group 24/19 remained readable.


For malformed controls call sc.br on compressed abc, kinds 1 and 2
and gzip labelled 3. For sizes 2, 3, 4 all three returned ab, abc
and abc followed by zero. The Python decoder accepts only 1 and 2
at size 3. Pass raw abc plus two signed deltas and a stripe count
of one to mo. Deltas (1,1) returned a and bc, (1,0) lost c, (2,0)
consumed a zero from the table and (1,−2) threw. Python publishes
only the first result. A short raw body also failed in the JVM.

### Stage 3 combined controls

Use the [combined replay](#stage-2e-verification) as the comparison
set. Rebuild the raw file stream first. Run the injected constructors
and readers once per distinct input, then compare both Python exports
to that independent output and to each other. Reuse the JVM output only
after matching every file and its order.

- 167,344 config inputs including 2,784 parameters and 4,051 structs.
  Compare server projections on 160,509. Check singular versus bulk
  decodes where available. Compare inventory capacities, loc names,
  dimensions, models and targets, ordered enums, NPC names, sizes, both
  model lists, icons and transformations, item names, costs, signed
  weights and slots and worn models, varbit triples, DB types, values
  and defaults, world bounds and sprites. No new differences. See [Stage 5](#packed-structs-and-parameters)
  for parameter and struct semantics. Recheck 4,891 multilocs,
  2,333 varbit and 20 varp selectors, 99,425 DB tuples with 129,949
  values, 269 row indexes and catalogue tables 39–41. Normalise ordered
  mappings and dataclass fields recursively, sorting only sets. The
  catalogue and all 15 sailing fields matched between builds.
- Follow injected cursors through 27,208 widgets (retain the four known
  suffixes), 10,330 scripts and 757,499 instructions. Compare opcodes
  and operand bytes or decoded strings independently. Keep 12/0 separate.
  Compare all 48,545,792 terrain flag bytes and ground water bits and
  5,069,551 placements in order. Use files 0 and 1 only for terrain
  and scenery. Retain auxiliary files, empty regions and 25287 in
  the byte replay. No change to these projections or client inputs.
- Repeat 65,536 text units, 32,896 short and 65,536 ordinary nullable
  smart cases, masks, overflow, DB, ISAAC, bit and fragmented frame
  controls. Check 110 and 153 catalogue entries and 330 fragmented
  headers. Replay 112 good and 112 damaged chains. Repeat both pinned
  protocol comparisons and the five pin tests. No new issues.
- Repeat the Stage 2E temporary ZIP install and reuse, explicit path,
  HTTP damage, repair, caching, absent routes, range clipping and
  executor cleanup. Compare the generated browser manifest byte for
  byte. Verify 3,001 alternating-XOR native JS5 responses including
  master, all references, eleven config groups, maps, 10/1 and 24/19.
  Repeat four-worker native new and returning Play with malformed then
  valid chat, preview credential cases, save, no extra map reads,
  shutdown and weak release. Include rollback, cancellation, interrupt
  and retry regressions in full discovery. Linux automation only.
  No manual client, Windows timing or GPU acceptance.
- JS5 checkpoint passed 2,802 Python and 635 Node tests and the separate
  four-login sequence on one account in cached Chromium 149.0.7827.0.
  No failures, errors or skips.

### JS5 matched costs

Linux CPython 3.12.16 with GIL, GC on, hash seed 42, same cache,
price file and prepared key. Use isolated exports, disable dump pickle
load and save, time OsrsServer construction before listening, wrap
read_group and parse, time prepare_world separately. Check all 2,964
distinct coordinator reads, stop and collect twice. Compare fresh
processes with zero workers. Wall 28.270 → 26.339 s, process CPU
26.781 → 25.108, preparation 17.601 → 16.988, dump load 2.678 → 2.366,
all index calls 264 → 44 ms. Raw cache 2,975 misses, nine hits and
13,621,858 bytes on each. RSS / high water 977.62 / 978.52 →
981.93 / 981.93 MiB, after stop 619.09 → 612.98 with both owners
released. Exclude timing trials overlapping other workloads. The
pre-edit control also gave 26.523 s. As in Stage 2E, first item,
dump and map times vary independently. Do not attribute the whole
difference to parsing or infer a repeatable overall speedup.

For components collect before each series. Measure the first call,
then median of five (three for all references and bulk). Measure
tracemalloc separately with a fresh result. Use one store per series
of related operations. Only the eight-call case uses startup_config.
Request CRCs on the third call. Times in ms, bytes in the final column.

| Operation | First | Repeated | Traced peak |
|---|---|---|---|
| Eight config requests | 192.65 → 45.23 | 188.28 → 28.21 | 16,721,301 → 11,464,520 |
| All 25 slots with CRCs | 172.25 → 204.25 | 164.79 → 166.38 | 17,274,797 → 17,275,445 |
| Inflate locs | 38.31 → 37.64 | 37.76 → 45.36 | 8,827,452 → 5,820,821 |
| Split locs | 21.52 → 12.17 | 21.10 → 9.55 | 16,200,910 → 7,073,249 |
| Split NPCs | 6.16 → 3.28 | 5.60 → 2.53 | 6,450,672 → 2,943,794 |
| Split items | 12.26 → 5.58 | 11.11 → 5.21 | 11,283,150 → 5,068,401 |
| Split DB rows | 10.92 → 2.88 | 9.55 → 2.53 | 6,526,634 → 2,972,511 |

The eight-call run held 8,154,432 → 8,010,744 traced bytes.
Standalone table and stream checks cost time on some samples.
Bulk repeated items 552.73 → 450.43, NPCs 258.74 → 271.14,
locs 275.88 → 277.54 and DB 379.08 → 353.60 ms. First item
465.40 → 384.30 (earlier control 386.62). Traced live bulk bytes
unchanged for all four. Keep the common checks and direct bulk reads.

Run gc_probe world with identical coverage and outstanding bounds
0/8. Sequential wall 18.545 → 18.079 s, RSS/peak 275.75 → 275.97 MiB.
Four workers in parent, candidate, candidate, parent, parent, candidate
order gave medians 19.575 → 20.019 s (+2.3%), ranges 18.421–19.882
and 19.842–20.707, RSS/peak 289.60 → 289.87 MiB. Terrain medians
11.495 → 12.038, coordinator terrain wait 2.467 → 3.086 and scenery
7.791 → 7.598 s. Wait is included in terrain. Separately pre-read
all map containers, time inflation then checked splits in process CPU
over seven warm passes. Medians 323.75 → 305.27 and 28.26 → 23.70 ms.
The parallel sample warrants tracking. No consistent penalty isolated
to the new readers. Keep the coordinator, worker policy and hot loops.
These measurements cannot establish free-threaded performance.

### Packed chat ownership

Base `03d5149fa8fadbf15acab1d5be6ea7d67e7604c3`. Start at
[load_huffman](../../net/huffman.py) and the readable client loading
stages. Use the D2 mappings with the injected 1.13.10 build.
Client.runLoadingStages (`an.av(I)V`) assigns
BufferTransformerTask.loginAndHuffmanArchive (`lv.hp:Lvv;`).
At offsets 4574–4589 it tests IndexDataBase.tryLoadFileByNames
(`vs.cg(Ljava/lang/String;Ljava/lang/String;I)Z`) on that archive.
A miss reports loading progress and waits. At 4644–4658
IndexDataBase.takeFileByNames (`vs.ce(Ljava/lang/String;Ljava/lang/String;B)[B`)
supplies Huffman (`kw.<init>([B)V`). Both use lower-case group
and file names. Huffman.setHuffman (`bl.ao(Lkw;I)V`) sets
SharedStatics.huffman (`sn.ao:Lkw;`) before stage advance.
The client process owns one codebook. Server worlds can overlap.

- Decode 255/10 with nz. The signed hash of huffman is 1258058669,
  the empty file name hashes to zero. Both lookups select 10/1/0.
  The 256 file bytes matched the tracked binary and SHA-256
  `779460467727aac19739d70d6b21afa911f01e1a66f7d826a2f0b79836111620`.
  Keep the [codec and packet controls](#runtime-and-wire-ownership).
  The [pinned OpenRune provider](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/or-cache/src/main/kotlin/dev/openrune/net/CacheJs5GroupProvider.kt)
  reads 10/1 and NetworkFactory supplies DefaultHuffmanCodecProvider.
  Retain Python's demand-driven store and existing compression algorithm.
- On the baseline install a valid codec, create a player, then install
  the missing-table result for a second world. The first player's
  codec became None. [GameServer](../../game_server.py) now loads
  once at registry construction, after DB validation and before static
  preparation. [PlayerRegistry](../../net/player_registry.py) owns
  the codec. Login and bots supply this registry to
  [PlayerInfoState](../../net/player_info.py), including its 243 alias.
  There is no class write, process cache, retained store reference in
  the codec or lazy reload on reconnect.
- [Public input](../../engine/process/player_input_process.py) decodes
  on the session. The [server relay](../../net/browser_server.py)
  encodes validated browser text after the command branch.
  [Masks](../../net/player_masks.py) use the same player's codec before
  observer visibility and pending-state clearing.
  [Social registration](../../api/social/social.py) passes the sender's
  codec through decode, same-world recipient delivery and both echo
  paths. Ignored PMs still echo, offline and malformed messages retain
  their separate handling. Keep chat filters, persistence, packet
  widths, tick order, login and browser rendering unchanged.
- Validate the named group and sole file via ArchiveIndex and the
  shared group reader. Check decoded bytes against the revision pin
  before constructing the tree. This covers a different but valid
  256-byte table too. No added global CRC requirement. Missing or
  unreadable index or group disables chat with a warning. A malformed
  populated reference, unexpected identity or wrong decoded payload
  raises ValueError. OS errors propagate. Server construction failure
  unwinds the store before listening. Retry with a fresh store for
  repaired disk contents. A disabled world never borrows another
  world's table. Stop releases the registry with the game.
- [Packed fixtures](../../tests/test_packed_huffman.py) cover cold
  stores, missing and corrupt data, independent worlds and browser
  input. The only remaining Python reads of binary/huffman are offline
  comparisons in test_smart_chat and test_cache_text. Keep the tracked
  file. Other dump dependencies remain in the [plan](../plans/cache-readers.md).

### Packed chat replay and costs

Use the [headless setup](#fixed-widths-and-provider-selection). Keep
the original injected classes. For the miss use an empty group slot.
For named delivery initialise a concrete Archive instance with index 10,
decode its reference and put the raw group into slot 1. A bare vs
subclass cannot serve takeFileByNames because the injected overlay
check casts to vv. The supplied JARs lack the launcher resource
`/runelite/index`. Supply only its four-byte −1 terminator on the
isolated classpath to select no overlays. No launcher overlay or
network update was exercised. Call cg with 2090840888, ce with −87
and bl.ao with −1568180574. Verify the missing result, then a hit,
byte equality with the independent buildFiles replay and A€Ÿ from
030680006a23e4e0. Repeat the 257 injected cases and all 1,482 cuts
against a Python codec built from packed bytes.

Repeat the [Stage 2E live owner vectors](#combined-population-replay).
Reproduced all six object selection frames, 256 coordinate selectors,
signed config selection, both update blocks and view cursors 24,
11, 9, 3 ending empty. Cross all selectors and flags on the server
in both positions. Rechecked the 92 text prefixes and 27 repeated
action pairs using the injected readers and constructors.
Run an independent startup fault at the group read with a valid
container holding 256 zeros, OSError and CancelledError. Each failed
before serving, cleared scoped state and closed every opened file.
An existing player retained its original codebook and decoded hello.
The codec did not keep its closed store alive.

Repeat the [combined controls](#stage-3-combined-controls) on
the final export. Match the same raw, master, index, name and
ordered file digests before comparing against the injected output.
Both config and derived reports matched the Stage 2E baseline.
Repeat map, script, chain and wire checks, both pinned comparisons
and all five pin tests. No changes to the generated cache manifest.
Remove only binary/huffman in the isolated export. From before
imports, record and reject open, stat, lstat or access on that path.
Run the actual installer with the local ZIP, HTTP checks and a
four-worker server. Both native logins at (3222,3218,0) delivered
public hello, A€Ÿ and ? after a malformed prefix. Send a malformed
then valid private packet to the same account. Check private delivery
and echo payloads on both logins. Separate fixtures exercise another
recipient and ignore. Preview and all 3,001 JS5 responses passed.
No binary probe. Stop closed handles, drained handlers and released
game, store and codec. The remaining dumps were available to other
server readers. This run establishes independence from the Huffman
binary only.

With offline controls present, `python -m tools.verify --full`
passed 2,805 Python and 635 Node tests plus the separate complete
first, Play, Escape and mobile sequence on one saved account.
Zero failures, errors or skips. Same platform limits as JS5.

Use the JS5 export C and packed chat export H. In a fresh process
construct one codec and check hello against 05838c70. Repeat 101 times
on the same store, timing just construction. Trace allocation separately
after collection. In C H H C C H order the median first call was
556 → 756 µs and median warm call 450 → 469 µs. Traced live / peak
bytes 26,112 / 30,915 → 25,952 / 31,097. The added work replaces
filesystem lookup and the dump read with named index selection, shared
inflation and payload authentication. Production does it once per
world. Two new cold reads, 255/10 and 10/1, add 241 admitted bytes
(13,622,099 total, 2,977 misses and nine hits).

Repeat the JS5 world probe on H. Zero and four workers took 17.325
and 18.639 s at 275.78 and 289.97 MiB RSS/peak. Coverage matched in
full, including 4,997,782 placements, 256,587 zones and all collision,
scenery and water hashes. The eight-call median was 27.93 ms.
Warm item, NPC, loc and DB reads were 370.74, 258.21, 250.25 and
350.98 ms. Traced live bytes were unchanged. The four-worker time
fell inside the range observed on the original parent.

For integrated timing repeat the same fresh-start procedure in reverse
order as well. B is Stage 2E. Time in seconds except index calls in ms.
RSS, process peak and post-stop RSS in MiB. All releases succeeded.

| Build | Wall | CPU | Prepare | Dump load | Index ms | RSS / peak / stopped |
|---|---:|---:|---:|---:|---:|---|
| B | 28.270 | 26.781 | 17.601 | 2.678 | 263.6 | 977.62 / 978.52 / 619.09 |
| C | 26.339 | 25.108 | 16.988 | 2.366 | 43.6 | 981.93 / 981.93 / 612.98 |
| H | 27.259 | 27.129 | 18.767 | 1.098 | 57.8 | 980.08 / 980.08 / 609.12 |
| H | 24.362 | 24.230 | 16.200 | 0.967 | 53.7 | 981.39 / 981.39 / 609.43 |
| C | 27.780 | 26.175 | 17.220 | 2.661 | 45.5 | 982.14 / 982.14 / 615.29 |
| B | 29.451 | 27.876 | 17.736 | 2.850 | 266.2 | 975.71 / 978.48 / 611.91 |

The H export lacks the binary comparison fixture. C and B keep it.
All use the same remaining dump inputs and bypass pickle load and
save. The observed dump-load difference greatly exceeds codec cost.
The packed codec loads before that phase. No dump loader changes
were made. World time varied by 2.57 s on H alone. These observations
support a reduction in repeated parsing and split allocations, with
a small increase in process peak compared with B. They do not
establish an end-to-end performance guarantee.

## Stage 4 verification

### Packed variables and revision symbols

The control at `7ef6e808` differs from Stage 3 only in guidance.
Rechecked all [input pins](#inputs-and-reproduction), ZIP CRCs, unique
paths, 2,499 identical named files, the D2 verifier, manifest, additional
references and dump tree. The [symbol exception](../plans/cache-readers.md#runtime-boundary)
remains permanent. No mapping was regenerated.

Use named sources and mappings, direct methods and injected Textifier
output. In the [headless JVM](#fixed-widths-and-provider-selection) pass
each independently split record through the original constructor. Require
`ze.ak * -836564043` to equal the record length in Java int arithmetic.
The 167,344 previous config inputs plus 6,274 group 16 records consumed
exactly. Compare by ID before comparing fields.

- VarbitComposition (`pr.<init>(Lze;)V`) reads opcode 1 as unsigned
  short parent and two unsigned bytes, last assignment wins. Compare
  getIndex, getLeastSignificantBit and getMostSignificantBit against
  direct unpack, both Python builds and the [text control](#varbits-and-inventory).
  All 19,926 triples matched. For each insert the original object into
  pr.ax with je.jc. Against −1, INT_MIN, 0, 0x12345678 and 0x87654321,
  VarpStorage.getVarbitValue (`gm.al(IB)I`, −40) and
  VarbitComposition.extractValue (`pr.uk(Lpr;IB)I`) agreed with arithmetic
  right shift then the inclusive mask. Exclude null-only pr.al.
  The mask at index 31 in ln.ac is −1. [PlayerVarps](../../engine/game/varbits.py)
  now reads a full-width −1 as −1 instead of 4294967295. Only synthetic
  input reaches width 32 here.
- The interpreter calls VarpStorage.setVarbitValue (`bj.at(IIB)V`, 69).
  With 010003040600, inputs −1, 7 and 9 read back 0, 7 and 0. For
  010003001f00 even positive inputs clear the field because the signed
  limit is −1. Client.setVarbitValue (`client.setVarbitValue([III)V`)
  instead inserts the low bits. Set uu.rj to the calling thread, populate
  client.ir with parent << 16, high << 8 and low combined by OR, and
  start each parent at 0x87654321. All 99,630 writes agreed with
  PlayerVarps for −1, 0, 9, INT_MAX and INT_MIN. Preserve this behaviour for
  server edits, including signed writes. The server sends whole parents.
  At the [OpenRune pin](../../AGENTS.md#setup-and-reference),
  VarPlayerIntMapSetter.set checks bounds before withBits, records
  pre-tick changes and applies transmit policy. Python retains coalescing
  in first-write order, explicit resync and separate login flushes.
- VarpDefinition.getVarpDefinition (`hk.al(II)Lop;`) selects 16/id.
  Decode `op.aj` by inverting 1713788819 modulo 2³². Only 17 records
  carry opcode 5. All 118 long markers select terminator-only files.
  Client.processServerPackets (`client.jz(Ldo;B)Z`) reads the long via
  Buffer.readLongME (`ze.fd(B)J`) then the little-endian ID before
  setting aao.aj and updating the server and local values. The packet
  supplies the width. Preserve the source annotations in `varp.sym`.

The old reader accepted 7f00 as parent zero, inverted ranges, high bit
32 and trailing bytes. A short second record could leave the first
published. The JVM skips unknown tags, returns zeros on 00 and ignores
suffixes. The server requires a complete known tuple, exact stop and
valid parent before replacing the table. A missing group now aborts
startup. Unknown gameplay IDs still read zero and ignore writes.

[GameServer](../../game_server.py) passes the packed store to
[DumpsLoader](../../api/parsers/dumps_loader.py). Read both files once
per world through [shared resolution](../../api/parsers/sym_resolve.py).
The loader shares tuples and reverse maps with the store. Hunter and
sailing schematics use its forward map. Standalone schematic tools
can still load the matching symbol file. Preserve numeric commands,
varp before varbit before varc, exact aliases, last reverse label and
unused symbols. Ambiguous names across IDs within a required file,
incompatible widths, missing sources and mismatched IDs fail startup.
Both directions of all 19,926 and 6,274 mappings and all long IDs
matched. Zero missing, extra or changed entries.

Only [offline comparison](../../tools/cache_diff.py) and test fixtures
need the text tuples. A standalone DumpsLoader without a store exposes
variable names only. Version the remaining pickle and read variables
outside it on every boot. Ignore obsolete variable keys and gather all
required cached fields before updating. This does not repair the
newest-mtime limitation for unrelated cached content.

[Regression fixtures](../../tests/test_packed_varbits.py) cover
truncation, unknown opcodes, repeated tuples, failed publication and retry,
alias conflicts, warm and stale pickle fields, signed parent boundaries,
failed flush and JSON restoration. Login resets defaults before applying
saved differences. Bots use the same store. Commands, prayers and sailing
retain their flush and resync points. Price 5753 is transient. The
negative long in tax slot 5754 survives reload.

### Packed inventory capacities

[InvDefinition](../../api/cache/inv_type.py) starts at zero.
The named and direct sources and injected `jb.al(II)Lok;` select
config 2/5 by ID. In `ok.<init>(Lze;)V` read opcode 2 as unsigned
short. Recover ok.aj by inverting −679776921 modulo 2³². Later
assignments replace earlier sizes. Opcode 249 consumes a parameter
block through lv.ao. Preserve the four-byte fast path for all 1,037
real files. The injected result, direct unpack, both Python readers
and the independent dump comparison agreed by ID and value. Zero
missing, extra or changed entries. All sizes were positive.

- In the original JVM, 00 yields zero, 02000502000700 yields seven,
  and 02001cf901000000010000000700 yields 28 with integer parameter
  1 equal to seven. The former Python reader rejected both longer
  records. Use DefinitionBuffer and read_params to consume verified
  widths for the capacity projection. See [Stage 5](#packed-structs-and-parameters) for values.
  A short field failed in the JVM. Unknown 0300 yielded zero there.
  The server rejects unknown tags, truncation and suffixes. Keep zero
  as the decoder default and reject it when loading usable capacities.
- [GameServer](../../game_server.py) validates the entire group, then
  checks every supported player container before publishing the resolver
  or loading characters. An absent or different size now aborts startup.
  [INV_SIZES](../../engine/game/inv.py) is the save layout contract for
  21 player containers, including five 240-slot cargo holds. Allocation
  and offline character loading can run without a world. Never register
  an arbitrary client inventory as player storage merely because 2/5
  has an entry. Unregistered IDs retain 28 slots. The static declaration
  scan checks the selected Git source independently.
- Read inv.sym once per world outside the pickle. Keep both directions,
  aliases, unused names, ID zero and numeric inputs. All 1,037 IDs and
  names agree with the text headers and packed ID set. No missing,
  extra, conflicting or changed mappings. Preserve the dump as a separate
  [offline comparison](../../tools/cache_diff.py). Remove the EntityDefs
  text parse and the warning-only check. The [shipyard](../../api/sailing/boat_shop.py)
  takes 969 → 5 from the same startup projection. Release the temporary
  map after construction. Standalone callers may still request one ID.
- Tournament preview 207 already has 42 slots (14 worn and 28 backpack).
  Remove the import-time setdefault. Keep the current scope for
  INV_PLAYER_TEMP and group storage, bank stacking and backpack/worn aliases.
  The item picker owns a temporary display and the shipyard owns shared
  stock. Neither belongs in character data. The eight exchange
  collections retain three temporary slots each. Settlement pays to
  slots zero and one. The exchange repository saves all three separately,
  including offline payments. The third slot remains collectable.
- At the pinned OpenRune revision, InventoryMap.getOrPut and InvMapInit
  manage owned inventories and common aliases. CharacterInventoryApplier
  restores individual slots, CharacterInventoryPipeline filters Perm
  and PlayerInvUpdateProcessor handles full and partial sends. Python
  retains numeric keys, explicit inv_send and JSON ownership. No change
  to transaction copies, modified slots, tick order or transmission.

The previous [save parser](../../api/account/character/character_data.py)
skipped bounds for unregistered IDs. ID 99999 with slot −1 wrote to
the last slot. Slot 28 or a fractional index failed after clearing live
state. Validate integer slots against the allocation rule during parsing,
before the applier mutates any segment. Reject booleans as well.
[Tests](../../tests/test_packed_inventories.py) cover all boundaries,
legacy rows, failed multi-container loads, retry, warm names and aliases.
For an independent save replay fill every slot with item 995, count
slot + 1. Restore 3,094 declared slots plus 28 fallback slots. Save and
reload the 3,098 permanent slots. All contents matched. No temporary
collection slots entered the character save.

The static [declaration scan](../../tools/cache_diff.py) previously
passed a null AST key for the unpacked cargo entry to literal_eval.
Read the exact dict.fromkeys expansion and the selected tree's
MappingProxyType slot range without importing that tree. Reject
unrecognised forms. At `ee22ec39` all 21 declarations agree with the
runtime map. Compare the `f6e9696b` dump with revision 243 using
these declarations. Of 1,375 references, 1,050 matched without review
and 325 reflected definition changes. The eight exchange capacities
grew from two to three, verified independently. Leave the other
315 components and two script signatures for Stage 8. These historical
differences do not indicate missing revision 243 symbols.

Repeat with the staged inventory sources and the same dump paths.
The standalone and protocol-integrated reports agreed on all 1,375
entries with no protocol issues. The size caller index now follows
aliased inventory_size and verify_inv_sizes imports to the character
parser and startup check. Against the historical `dd508020` Python
declarations, compare old and new tools. All 1,245 rows agreed on
identities, values and actions. Only the startup caller was added to
16 inventory rows. Use the 239 tree for the old dump. Its own Python
source predates the required interface alias table.

### Combined regression checks

Repeat the [disk walk](#stage-1-verification) and [file checks](#independent-file-replay).
All 488,228 sectors, 63,454 holes, 23 references, 121,759 groups and
779,097 files matched including 24/19. Compare independent CRCs and
all five pinned digests. Rebuild ordered projections before and after
the change. Normalise dataclass fields, mappings in iteration order,
sequences and sorted sets before hashing ID and value pairs. All
160,509 records in the nine projections matched. So did 269 populated
row indexes, catalogues 39–41, 4,891 multilocs, selector sets of
2,333 varbits and 20 varps and all 15 sailing fields. This checks
stability of the existing projections. It leaves later semantic work
open.

Use the local authenticated archive as the installer response in
a temporary directory, verify all 25 files, reuse and explicit selection.
Exercise HTTP damage, repair and retry on 2/14, repeat 2/5, test
404s and an EOF range. Run a four-worker TCP server against a fresh
dump root with dump.varbit, binary/huffman and pickle absent. On the
inventory build also remove dump.inv. Reject opens of migrated data.
Check one startup read each of 2/5 and 2/14 and ID zero by name. Log in twice via NativeClientR243 on
one save, press Play on return, send chat, check bank slot 1409 and
negative long 5754 after logout and reload. No further map reads
before JS5 requests. Check all 3,002 TCP replies bytewise with
alternating XOR keys, including master, references, maps, selected
configs, 10/1 and 24/19. Check handler removal, file closure and
weak owner release. The pinned 239 and 243 protocol reports had no
issues. The dump snapshot and WebGL sources remain intact.

Replay 27,208 widget records with the original decoders. Only
19/19, 272/4, 415/70 and 428/4 still stop at 72 of 74 bytes.
Leave these for Stage 8. Check 10,330 scripts with the injected
parser against a separate operand walk (757,499 instructions,
28,804 string operands). Verify group zero separately. Repeat the
independent Java walk using original buffer methods for 48,545,792
terrain tiles, water masks and 5,069,551 raw placements. Keep filtered
world counts separate. The maps use the previously verified extraction
rules, without running the graphical client.

The inventory build produced byte-identical widget, script and map
replay input including decoded placement and tile controls. The disk
walk, combined projections, native and installer checks passed again.

With map preparation stubbed, inject a missing group (2/14 and then
2/5 on the inventory build), OSError,
CancelledError and KeyboardInterrupt at read_group. All abort before
resolver publication, discard startup state and close the store.
A repository text and AST recheck found no runtime dump.varbit or
dump.inv reader on the combined build.

Full variable verification passed 2,809 Python and 641 Node tests
plus the separate four-login sequence with no skips. The first run
exposed a Hunter fixture lacking the shared server loader (41 errors).
Supply it in common setup. All 31 StepAway tests passed unchanged
in scope, followed by full discovery and the updated browser sequence.

The inventory build passed 2,816 Python and 641 Node tests plus the
separate four-login sequence with zero skips. After the offline
caller-index adjustment, rerun the 19 affected audit, protocol,
inventory and variable tests and both report commands. All passed.

### Stage 4 cost controls

Use the [Stage 3 procedure](#js5-matched-costs) on Linux CPython
3.12.16 with GIL, GC enabled and hash seed 42. Compare fresh processes,
same key and prices, no pickle, coordinator map reads only. Check GC
and file handles after stop. For components, parse index 2 first in
each startup scope. Time the first result and the median of the next
seven. Report the median of three processes, including a separate
tracemalloc pass per process. Times in ms, memory in bytes.

| Component | First | Repeated | Live | Peak |
|---|---:|---:|---:|---:|
| Original variable work | 82.509 | 60.688 | 15,512,526 | 15,526,831 |
| Shared variables | 54.167 | 43.702 | 6,328,902 | 6,988,998 |
| Text inventory and packed shop | 2.392 | 2.265 | 556,479 | 2,297,752 |
| Packed inventory and symbols | 1.206 | 1.049 | 188,103 | 1,741,441 |

Include VarbitStore, names, the loader's variable loops and text
tuples, and the schematic symbol pass. Clear the standalone symbol
cache each time. Compare with constructing both owners and calling
`_load_variables` with the packed store. Exclude unrelated loader work.
At startup varbit.sym opens fell from three to one, varp.sym from
two to one and dump.varbit from one to zero. Inventory migration
replaces one dump.inv read with one inv.sym read.

For inventory compare the variable build V with the combined build I
in V I I V V I order. Pre-import both owners in both cases. The initial
7.900 ms first result on I included the inv module import and was
excluded from the matched rows above. Time the text parse plus single
packed shop read on V against all packed sizes, verification, fresh
name maps and the shared shop lookup on I. Traced live bytes include
the temporary size map. Repeat integrated starts in reverse order.

| Build | Wall s | CPU s | World s | Loader s | RSS / peak / stopped MiB |
|---|---:|---:|---:|---:|---|
| Control | 27.561 | 27.179 | 18.173 | 1.368 | 984.88 / 984.88 / 615.05 |
| Variables | 29.650 | 28.197 | 21.048 | 1.871 | 974.66 / 974.66 / 637.79 |
| Combined | 27.751 | 26.913 | 17.937 | 2.658 | 974.92 / 974.92 / 640.35 |
| Combined repeat | 25.570 | 25.141 | 17.076 | 1.191 | 975.59 / 975.59 / 640.00 |
| Variables repeat | 25.536 | 25.263 | 16.987 | 0.900 | 974.43 / 974.43 / 634.55 |

All 2,964 map groups remained unique. Raw misses, hits and bytes
were 2,977, 9 and 13,622,099. Both owners released after stop.
The first variable start took 2.088 s longer including 2.875 s more in unchanged
map preparation. Stopped process RSS includes retained allocator
pages and global application state. Treat these as observations.

Run the same gc_probe world trials with zero workers and twice with
four. Compare every coverage field and trial_errors against the first
control. All matched, including collision, water, scenery, zones and
placements. Outstanding work reached zero and eight respectively.

| Build | Sequential s | Four workers s | Sequential / parallel peak MiB |
|---|---:|---|---|
| Control | 16.416 | 17.331, 17.007 | 275.73 / 289.82, 289.78 |
| Variables | 18.059 | 16.278, 17.213 | 275.72 / 289.68, 290.49 |
| Combined | 18.314 | 18.172, 16.348 | 275.61 / 289.84, 289.97 |

The reverse-order starts differed by 34 ms. Loader time includes
unrelated interfaces and script parsing. The parallel intervals overlap. As in the [Stage 2E investigation](#timing-investigation)
and [Stage 3 starts](#packed-chat-replay-and-costs), unrelated phases
move independently. Retain the worker policy and scoped index. The
component allocation reduction is measurable. Overall speed and
free-threaded Windows behaviour remain unproven.

## Stage 5 verification

### Ordered enums and symbolic views

The [inputs](#inputs-and-reproduction) and bundle verification matched,
including 2,499 identical standalone named entries. The Stage 4 base
and subsequent overhead chat work share the same tracked dump tree.
Use the [headless JVM](#fixed-widths-and-provider-selection) on the D2
injected JAR. Start in named sources and check raw descriptors, direct
calls, null-only exclusions and Textifier instructions.

EnumComposition.getEnumComposition (`dg.al(II)Los;`) reads 2/8.
In `os.<init>(Lze;)V` use the [wire layout](#enums-structs-and-parameters).
Check key and output chars au/af, ak, signed defaults with getIntValue
and getLongValue on an absent key, and the ordered parallel arrays.
Interpreter.handleEnum (`ch.bk(ILbm;ZI)I`) checks both tags for 3408.
String 115 selects `os.jr(Los;IS)Ljava/lang/String;`, long 207 selects
`os.zt(Los;II)J`, otherwise use `os.aq(II)I`. Mismatched types take
the generic null or zero path. Do not use null-receiver decoys.
[EnumType](../../api/cache/enum_type.py) retains all three defaults
and scans from zero for a lookup of the declared type. No interpreter
change. An unknown opcode used to return a prefix. Reject it, truncation,
absent stop and suffixes before publishing a world. A standalone missing
ID or unreadable group retains its empty result.

- Match all 5,993 IDs, 47,682 ordered pairs, declared defaults and first
  hits using the original constructor and lookups. Compare explicit
  server maps separately. All 47,666 keys agree with the old packed reader.
  The 14 repeated-key enums and three differing first hits are those
  [listed above](#enums-structs-and-parameters). There are no shipped long
  lists. Test signed extremes, repeated keys and long defaults with
  [independent fixtures](../../tests/test_packed_enums.py).
- [EnumViews](../../api/parsers/enum_views.py) builds values and str_values
  only on demand. Resolve both sides by tag. Compare all explicit entries
  with dump.enum after removing syntactic quotes around symbols. Zero
  missing, extra, reordered or changed entries. Preserve literal string
  data. Check coord plane, region and local fields, constant/int.sym,
  null references, component 65535 under interface 600, spot headers
  and numeric area, colour and texture labels separately. Keep all
  enum.sym names, aliases, ID zero and reverse labels outside pickle.
  Refresh interface and component names even on a cache hit. The
  [offline snapshot](../../tools/cache_diff.py) reads those same names.
- [Tournament supplies](../../content/interfaces/tournament_supplies/tournament_supplies.py)
  reuses the world split. Keep the first gap or negative stop, the
  per-server list and beta disabled. All 648 and 86 objects match,
  including the eight quoted main-list entries. Standalone callers can
  still use load_enum. Combat slots retain their fallback tables, spell
  sublists enumerate only explicit values, staff affinities filter true,
  smithing validates before registration and emotes keep missing labels.
  At the [OpenRune pin](../../AGENTS.md#setup-and-reference), EnumTypeMap
  separates converted entries and defaults. MagicSpellRegistry,
  CompactRuneRepository and UnlimitedRuneRepository filter nulls.
  SmithingData joins requirement, bars and yield by product. Preserve the
  Python recipe checks and sublists. No equivalent tournament script
  was found at that pin.

### Packed structs and parameters

Use [the group and constructor map](#inputs-and-reproduction) and
[the independent headless replay](#fixed-widths-and-provider-selection).
Compare the two populations separately before joining by numeric key.
The [packed reader](../../api/cache/struct_type.py) reads 2/11 first.
The only live struct projection is the settings catalogue. Publish both
groups together after validating symbols and the stored kinds.

- ParamDefinition (mq.ao → `ps.<init>(Lze;I)V`) starts with type and both
  numbers zero, null string and isMembersOnly true. Apply 1 and 8 in
  stream order. The former rejects zero and selects type 36 for 's',
  otherwise 0. The latter uses the unsigned byte. Read signed defaults
  2 and 7 independently, 5 as a terminated string, 4 clears membership.
  Compare ps.ag × −1904100337 modulo 2³², rd(), ma(), au, ak and
  getDefaultValue (`ps.ax(B)Ljava/lang/Object;`). For each of 256 final
  bytes, test string and long selection through `if.al(IB)Laae;` and
  aaj.aj. The array has 220 entries. Only 36 selects a string. Share
  49, 56, 71, 110, 115, 116 and 213 with the DB reader. See the
  [DB type replay](#db-rows-and-schemas) for the type 42 correction. Out-of-range final types
  fail at client lookup and are rejected during server load.
- All 2,784 definitions matched the JVM including 1,612 empty records,
  862 integer and 310 string defaults and 64 cleared flags. Check all
  param.sym annotations against the types in dump.param. The names and
  IDs come from symbols, the defaults and types from 2/11. Retain the
  distinction between a missing string and an empty string. No live
  parameter text reader was needed. No change to membership policy.
- StructComposition (dj.al → `pd.<init>(Lze;I)V`) and InvDefinition
  (jb.al → `ok.<init>(Lze;)V`) share `lv.ao(Lze;Lzc;B)Lzc;`. Retain
  [249 widths](#enums-structs-and-parameters). IterableHashTable
  appends (`zc.al(Lwa;J)V`) and getByHash (`zc.lq(Lzc;J)Lwa;`) walks
  oldest first. The old Python reader overwrote an existing key.
  The JVM returns 7 for key 1 in
  `f9020000000100000007000000010000000800`. Consume later duplicates
  fully while keeping the first, including across separate 249 blocks.
  Check getIntParam (`pd.ax(IIB)I`), getStringParam
  (`pd.ac(ILjava/lang/String;I)Ljava/lang/String;`) and getLongParam
  (`pd.aj(IJ)J`). Absent keys use the supplied fallback. The long
  getter also accepts an int. Other mismatches throw. Reject a missing
  definition or incompatible first value in a struct at load time.
- Compare the iterator keys and typed getters for all 4,051 structs
  including 752 empty records. The 14,774 integers and 6,147 strings
  matched by key and value. No missing, extra or changed IDs for either
  group. Across enums, structs and parameters, compare the headers
  with the three symbol files in both directions. Group each dump
  token by the declared type, substitute the independent symbol or
  constant and compare each occurrence including keys and defaults.
  All 120,081 comparisons across 27 types passed, including 2,928
  tokens starting with a quote. Literal string content stays intact.
- Replay the three [ordered enum fixtures](../../tests/test_packed_enums.py)
  and [struct fixtures](../../tests/test_packed_structs.py) on the JVM.
  The signed long minimum and fallback −1, empty string and CP1252
  fallback, and signed integer fallback matched. Interleave size 2,
  both test blocks and size 4 in an inventory. The JVM returns size
  4 and string €? for key 2. Use the same blocks for items and NPCs
  and check the subsequent scenery width with values skipped.
  Keep the four-byte inventory path for every real capacity.
  Reject truncated or unknown records and bytes past the terminator.

### Settings catalogue ownership

[SettingsPlugin](../../content/interfaces/settings_plugin.py) resolves
category 422 in key order, follows struct.sym and the enum ID at
param_745, then resolves param_1077, param_1078 and param_1086 by
param.sym. Retain absent setting −1, widget 0 and label empty for
dispatch even though the definition defaults include 0 and “Missing
name”. Keep slots stable. The OpenRune Settings.getCategories TreeMap,
SettingCategory.populateSettings and Setting getters use ordered
categories and explicit fallbacks. AllSettingsScript dispatches by
setting type. Python retains its own event grants, search order,
dropdown transforms and browser-only dialogue override.

Compare every row and sub-index. Native has 541, browser 542.
The extra chat row is (62, 4452) in enum 1561, setting 303. Both
[bridge](../../net/browser_server.py) sends use the existing world
scope on the initial tick and before opening interface 134. Build the
two lists and payload before replacing the world's catalogue. Bind
script-derived toggle and dropdown maps to each registration. Test
nested worlds, invalid rebuild, category selection, search, controls
and close. No change to click timing, login rules or the client payload.

The [loader](../../api/parsers/dumps_loader.py) reads fresh enum,
parameter and struct symbols before pickle admission. An alias retains
its forward entry and the last reverse label. Reject conflicting names
and mismatched ID sets. Keep struct and spot reverse labels local to
the world views. Cache-free comparisons use [offline fixtures](../../tests/fixtures.py).
Repeat the source and AST search for paths, attributes, imports and
aliases. Remaining enum text references in content and magic are
provenance comments. Entity text and settings script reads belong to
Stages 6 and 8. The unrelated pickle remains for later migration.

### Stage 5 combined checks

Repeat the [Stage 4 controls](#combined-regression-checks). Run the
physical disk walk, independent inflation, CRC, version, length and split
checks. The raw, master and ordered file digests matched. With identical
inputs, the original constructors consumed 173,701 records across the
twelve config groups plus group 32. The four known widget suffixes
remained. The separate script operand walk agreed on 757,499 instructions
and 28,804 strings. Original buffer methods walked 48,545,792 tiles
and 5,069,551 raw placements. Compare all nine earlier server projections
by ordered field digest, all DB row indexes, multilocs and selectors,
catalogues, sailing fields and the settings index with Stage 4.
No missing, extra or changed records in these controls.

Substitute the local ZIP for the installer response. All 25 files,
default reuse, explicit selection and browser manifest matched. At the
HTTP handler, damage a sector header in a disposable copy for each
of 2/5, 8, 11, 14 and 34. Check 500, repair, retry, warm hit, excluded
routes, EOF clipping and executor shutdown. Run both pinned protocol
reports. Retain the existing manual codec and telemetry reviews.

For live checks remove migrated files in an isolated dump root, reject
opens before import and start four workers. Use NativeClientR243 twice
on one temporary save. Check (3222,3218,0), returning Play, bank slot
1409, negative long 5754 and malformed then valid public chat. Compare
3,003 alternating XOR responses including all maps and references, the
thirteen config groups, master, 10/1 and 24/19. Check handler drain,
closed files and weak release of game and store. Use the full suite
with the pinned rsprox checkout and a separate four-login sequence.
Automated Linux checks only. No Windows, GPU or manual acceptance.

The enum change passed full verification with 2,821 Python and 648
Node tests, no skips and all four browser scenarios. Five cache-free
checks also passed. Inject a missing group, OSError, CancelledError
and KeyboardInterrupt at 2/8 during construction. In every case the
startup index was discarded, data and index files closed and the prior
symbol resolver remained installed.

The combined change passed 27 focused tests and six offline checks.
Repeat the four fault injections at 2/8, 2/11 and 2/34. All twelve
cleaned up. Start two loaders from a warm pickle with stale packed
fields and poison enum, struct and parameter dumps. Reject opens of
those dumps, add aliases to all three symbol files between loads and
verify both catalogue lists and the exact browser payload stay equal.
Check the original loader still has its own names.

On the final build full discovery passed 2,826 Python tests and 648 Node
tests. The separate four-login sequence passed with no skips. Two benchmark preflight
checks required more free space on the repository volume. Use the same
staged sources on a volume with at least 512 MiB free. One run there
logged two rendering errors, stopped during browser discovery and
recorded a first-login renderer crash after login_ok. No confirmed
cause. Release temporary analysis files before browser checks. The
isolated first login, pyramid doors, scene depth and world menu tests
passed before the full rerun. On that rerun discovery passed and
Chromium crashed on returning Play at the summary panel. Run
`python -m tools.verify tests.test_web_welcome_login.WelcomeLoginTests.run_play`,
then `python -m tools.verify tests.test_web_welcome_login`. Both passed
with the same application and no changes to checks or timeouts. The
earlier four-login sequence on this build also passed.

### Stage 5 matched costs

Use the [Stage 4 process controls](#stage-4-cost-controls) with seed 42.
For enum construction compare text parsing with packed load plus enum.sym,
before requesting symbolic views. For the tournament compare standalone
1124 in a warm index scope with dict construction from the world entries.
Time the first and median of seven subsequent calls in three processes.
Trace one additional retained result after collection. Values in ms and bytes.

| Component | First | Repeated | Live | Peak |
|---|---:|---:|---:|---:|
| Text enums | 28.551 | 25.675 | 7,736,046 | 7,750,239 |
| Ordered packed enums | 37.954 | 37.729 | 6,722,490 | 8,357,567 |
| Tournament single split | 13.906 | 12.999 | 56,248 | 3,252,149 |
| Tournament reused group | 0.038 | 0.008 | 20,376 | 30,048 |
| Text structs alone | 9.554 | 8.170 | 3,428,924 | 3,442,784 |
| Packed structs, parameters and both symbol maps | 26.207 | 24.333 | 4,092,425 | 5,525,352 |

The packed reader checks every record even on warm pickle loads.
Startup admits 215,891 additional raw bytes for 2/8 and another
141,984 for 2/11 and 2/34. Include validation and symbol costs.
The previous struct projection had no parameter definition coverage. Lazy symbol maps have
additional cost when used. Keep the ordered representation to preserve
repeats. Avoid repeated full group work on a live interaction.

Run fresh gc_probe processes with zero then four workers twice. Check
every coverage field and trial_errors against the initial control.
Coverage matched, with 0 and 8 outstanding jobs at peak. Use a cold
pickle, identical local key and prices, and time through listener
startup. Times in seconds, process RSS in MiB. Each start uses all
2,964 map groups. The first control preceded a concurrent browser change.

| Build | Sequential | Four workers | Boot / CPU | Prepare / loader | Ready / stopped RSS |
|---|---:|---|---|---|---|
| Stage 4 | 18.746 | 17.024, 18.590 | 30.197 / 28.618 | 17.341 / 3.304 | 977.01 / 570.16 |
| Enums | 16.372 | 17.107, 17.236 | 24.132 / 23.747 | 16.406 / 1.424 | 978.52 / 645.86 |
| All Stage 5 | 18.854 | 21.935, 18.566 | 25.511 / 25.283 | 17.177 / 1.526 | 977.78 / 641.78 |

For the two final four-worker trials compare terrain wait 2.745 / 0.293 s,
aggregate terrain thread CPU 21.515 / 22.275 s, scenery CPU 22.779 /
23.096 s and GC pauses 1.068 / 1.145 s. Wall variation includes waiting.
The three new group reads occur after preparation. All three starts
released the world and store. Post-stop RSS includes allocator retention.

As in [Stage 2E](#timing-investigation), [Stage 3](#js5-matched-costs)
and Stage 4, map, loader, GC and allocator effects vary independently.
Do not infer a startup gain, a four-worker regression or Windows timing.

## Stage 5A verification

### DB rows and schemas

Repeat the [input checks](#inputs-and-reproduction) against Stage 5
at 3a2de552. D2 verification, all 2,499 named files, injected JAR,
mapping pins, cache and the full 11,434-file Git dump tree matched.
Keep all of [the revision symbols](../reference/revision-upgrade.md#revision-symbols).
No mapping was generated or retired.

Trace the high-confidence named constructors to the original
[DB loaders](#client-evidence). Check Interpreter.handleDbOpcode
(`px.cr(ILbm;ZI)I`, 7502 and 7503) and DBRowConfig.getColumnValues
(`aaf.iq(Laaf;II)[Ljava/lang/Object;`). Exclude the null-only aaf.ax.
An explicit empty row column suppresses schema fallback. Preserve the
server distinction between unavailable fields and caller-selected
fallbacks. Do not synthesise CS2 stack values in the repository.

Use a default-package JVM probe on the [independent split](#independent-file-replay).
Pass each original Buffer, file ID and −1 to aaf and aas. Check end
offsets, getTableID(), aaf.ac, aas.aj and aas.ac. For row type vectors
pass a second buffer through hs.aj with two arrays of the declared
size and compare the entire flattened value array to the first read.
Regroup in tuple-major order. Check each view field against the row
first, then its schema. Compare file order independently of column
slot order.

- Invoke jp.ax on count 1 and each type 0–220 with eight ff bytes and
  zero. Follow if.al → aaj.aj → aae.fc. Only 36 reads text. The seven
  [long types](#packed-structs-and-parameters) read signed i8. Other
  non-null slots read signed i4, including 42. The previous text
  fixture used 42 for the empty string. Keep that check using 36
  alongside signed 42. No real DB field used 42. Reject null slots
  (50, 123–208, 210–211, 215–216 and 218–219) and out-of-range types
  at the type smart, even without values. The independent
  [browser dispatch](../../web/rs/config/db/ScriptVarType.js) also
  treats 42 as text. Recheck its typed-value reader with the signed
  fixture before using such a field in the browser.
- Row opcode 3 and schema opcode 1 each allocate fresh column slots.
  Check the declared count after masking the schema default bit only.
  Duplicate row values replace earlier values. A new schema type block
  retains the independently allocated default array. Repeating a type
  without a new default keeps the old value. Check the
  [synthetic vectors](../../tests/test_packed_db.py) with both constructors.
  The old server merged blocks, lost repeated defaults and admitted
  out-of-bounds slots and suffixes. Reject incompatible retained types
  and bytes beyond the stop as server validation. Preserve the signed
  [bounded table ID](#packed-fields-and-packet-ownership) and missing −1.
- All 17,249 rows, 274 schemas, 99,425 tuples and 129,949 values
  matched. All 269 populated indexes agreed. Tables 17, 169, 183,
  240 and 268 are schema-only. Checked 79,675 row fields, 37,946
  inherited defaults and 98,619 absent fields. Zero missing, extra
  or changed. Compare dbrow.sym and dbtable.sym both ways with headers.
  Split dbcolumn.sym on tabs, then numeric paths on colons. Verify
  each column and tuple position, symbolic path, reverse mapping and
  type annotation. All 2,380 paths matched across 25 packed types.
  Keep the composite namespace separate from simple integer IDs.

[DbRepository](../../api/cache/db_repository.py) supplies ordered immutable
row indexes to table views, part, facility and dock joins. Reuse an index
only for the same source tuple in one repository. Duplicate or misplaced
identities fail before publication. The 164 stats and 166 boat lookups
are shared, as is 176 for facilities and appearance. Keep semantic ID,
geometry, quest, widget, port, sea, chart, NPC, loc, crew, reward and
shop indexes separate from row IDs. Preserve the three catalogue views
(32 shops, 337 stock rows, 48 currencies), ordered multi-currency costs
and [all sailing projections](../reference/sailing.md#catalog-and-saved-state).
The server releases the temporary DB after building its consumers.
The views hold selected rows without retaining that owner.

At the [OpenRune pin](../../AGENTS.md#setup-and-reference),
Omnishop.RawDbRow uses the row then the table default. OmnishopScript
checks the active shop, selected stock and funds before applying
payments. Python retains the existing fixed-price and sailing checks.
The general shop script supplies no authority for authored ship layouts,
quest gates, XP or timing. Keep the server supplements and the separate
script migration. The weapon attack importer remains an offline DB text
consumer. The Slayer reference is provenance only.

### World entity records

Trace [WorldEntityConfig](#client-evidence) from jk.al through the
injected constructor and ix.ao(Ldf;Lzd;I)V. Exclude null-only oc.ax,
ab and af. Pass each 2/72 file and ID to oc. Check the Buffer offset,
oc.ph, aj, ac, four bounds getters, name, interaction, all five
actions, oc.qh, sprite and tint. Compare getCategory, ak and the two
selectors through ao. All 14 records matched the server projection,
IDs and names in both directions. Zero missing, extra or changed.

- Categories were 2395 for 1–3, 2439 for 13–14, otherwise −1.
  Only 4 selected type 1. The others used 2. Policy 1 applied to
  1–3 and 9, otherwise 2. Invalid selector bytes ab and cd selected
  null. The server consumes these fields without assigning movement
  rules. Entry 9 has Board in slot zero and zero bounds. Entries 13
  and 14 have Attack in slot one. Seven entities allow interaction.
- Run the [synthetic vectors](../../tests/test_world_entity_repository.py)
  through oc as well. Replacing Use with mixed-case Hidden cleared
  the action but kept interaction. An empty label stayed empty.
  Idle ffff produced 65535 and sprite 7fff produced −1. Opcode 28
  set ak with no payload. No shipped entity sets it. The flag affects
  client scene handling. The [browser decoder](../../web/rs/config/worldentitytype/WorldEntityType.js)
  would reject it. Replay 1c 00 there before adopting data using 28.
- With 00 01 the client returned at offset one. The old server
  accepted the suffix. Enforce exact file boundaries in the shared
  [DefinitionBuffer](../../api/cache/definition_reader.py) for world
  entities, inventories, DB rows and schemas, structs and parameters.
  Keep the inventory fast path and the separate enum cursor. JS5
  already checks exact stripe ranges, duplicate IDs and completeness.
  Retire the redundant world key set comparison. Exercise an invalid
  second file with sparse IDs in a correctly sized stripe.

[WorldEntityScene](../../api/instances/world_entity_scene.py) validates
identity and zone dimensions 1–15 for ADD and rebuild. BoatHull uses
fine bounds for collision. Preserve both, including validation before
deck publication, missing definitions, gangplank entry, shipyard
preview, static ships and [restore](../reference/sailing.md#catalog-and-saved-state).
At the OpenRune pin RegionRegistry manages slot and UID lifetime and
WorldEntityProvider supplies RSProt. Neither establishes Python hull
or boarding rules. No change to movement, replacement, cancellation,
view removal or packet timing.

### Packed music

[MusicDefs.load](../../api/music/music_defs.py) projects the temporary
DB before publishing the symbol resolver. The [server](../../game_server.py)
still constructs MusicSystem before plugin registration and retains
only the jukebox and region tuples there. Weak-reference the DB, release
it and collect before comparing the projections. The row cache expires
with its repository. The [standalone inspection](../../api/music/music_defs.py)
uses the selected cache with a closing store.

Compare all 893 ordered table 44 rows from aaf, aas defaults and the
[offline dump fixture](../../tests/fixtures.py). Require every field of
MusicTrack, the order of the row and MIDI dictionaries, all grouped
lists and defaults, symbolic names and both slot sequences. Zero
missing, extra or changed. All 893 distinct MIDI IDs exist in archive 6.

| Field | Observation and decision |
|---|---|
| Display | Use column 1. Sort key 0 differed on 129 rows, first 2512. Duration 3 and MIDI 4 also present throughout. Preserve missing display, duration and MIDI as empty text, 0 and −1. |
| Unlock | Column 5 supplied 869 pairs. The other 24 use the schema pair (−1,−1). Check indices 1–28 and bit positions 0–31 against all musicmulti symbols. |
| Area | 686 rows omitted 7, 203 supplied one entry. Keep the last on 2788 and 2823 (17,38), 3027 (11,38) and 3172 (10,60). Preserve all packed tuples for other consumers. |
| Defaults | Presence of 8 selects a default, including explicit zero. Keep source order for 62 markers and the last selection per final area. There are 63 area lists and 60 defaults. |
| Visibility | Column 9 defaults to false. All 893 sorted row IDs address regions. The jukebox exposes 868 after removing 25 hidden entries. |

Confirm the selection against the actual script and DB indexes.

1. In the injected script replay select 12/9290. Constants 180368
   (44,9), 0 and 0 precede opcode 7500. Two 7506 operations select
   result rows. Match [music_list_setup](../../data/osrs-dumps/script/[proc,music_list_setup].cs2)
   and px.cr. The script sorts display positions but keeps the filtered
   result index for each child. Verify packet slots and live grants.
2. Read 21/44 files 0, 6, 8, 9, 10, 11 and 14 independently.
   Both DbTableIndex constructors select aaa.ar(Laaa;Lze;B)V.
   Exclude null-only aaa.al. Invoke ar on an empty instance and each
   original buffer. Check end offsets and aaa.at(Object,int,int) for
   every key. Independently read unsigned LEB128 map counts, type
   0, key counts, signed i4 keys and counted LEB128 row IDs.
   Compare to the all-row list and each indexed tuple position from
   columns 5, 7, 8, 9, 10 and 13, including defaults. Eight maps,
   196 keys and 5,631 ordered references matched. File 10 key 0
   exactly matched the jukebox. No extra server index is needed.

[World-local names](../../api/parsers/dumps_loader.py) load independently
of the script pickle. Read dbrow.sym and midi.sym once per server,
both directions, with all 17,249 and 899 names, including six unused
MIDI names. Reuse the maps in enum views, sailing schematic gates,
music and command resolution. Numeric command input remains valid.
Standalone loads read fresh symbols. Remove the music text parser and
the second MIDI symbol parser. Recheck production, test and offline
callers. Only the offline weapon importer and test fixture still read
dump.dbrow. The Slayer comment describes provenance. Keep the full
dump tree, all aliases and long markers.

[MusicSystem](../../api/music/music_system.py) respects mute, mode,
region changes, same-track suppression and replacement fades.
PlayerMainProcess advances ticks. Stop after the duration is exceeded.
Retain playlist preferences, existing login grants and saved mode
without a stale current track. Compare the pinned MusicRepository,
MusicTabScript, MusicTimerScript, MusicAreaScript and MusicPlayer.
OpenRune handles unlocks, area events and a soft sync timer separately.
The Python login grants all 28 varps before saved state and uses a
server region file. Preserve that policy and its filtering.

The first region fixture assumed every slot was valid and raised
IndexError. Compare the preceding and current region maps. Both
preserve 602 regions and select 618 of 633 slots. The [exact 15
out-of-range entries](../../tests/test_packed_music.py) leave 14
regions empty. Their indices range from 929 to 969. Resolve the
original region source against revision-matched track identities
before changing any. No substitutions or region edits.

### Stage 5A combined checks

Repeat the [Stage 5 controls](#stage-5-combined-checks). Compare the
physical walk with the three pinned digests and the server projections
with Stage 5. The 488,228 sectors, 23 references, 121,759 groups and
779,097 ordered files matched. No differences in the nine config
projections, table order, catalogues, 4,891 multilocs, both selector
sets, all 15 sailing fields or either settings list. Compare all ordered
enums, structs and parameters with the JVM independently.

Start the Java replay only after closing the split input. An early
attempt at the script tail ended at 10,303 scripts. Replaying the
completed file with explicit process exit produced the Stage 5 oracle
byte for byte. The constructors consumed 173,701 config records.
The same four [widget suffixes](#combined-regression-checks) remained
among 27,208 records. The independent walk agreed on 10,330 scripts,
757,499 instructions and 28,804 strings. Original buffer methods
consumed 48,545,792 tiles and 5,069,551 raw placements.

Check default installation from the verified ZIP, all 25 files,
reuse, explicit selection and the browser manifest. Damage and repair
2/5, 8, 11, 14, 34, 38, 39 and 72 in a disposable installation.
HTTP failure, retry, warm reuse, exclusions, clipped range and executor
cleanup passed. Inject a missing group, OSError, CancelledError and
KeyboardInterrupt on each of 2/8, 11, 34, 38, 39 and 72 during startup.
All 24 failures discarded the scoped index, closed the handles and
preserved the previous symbol resolver. Both [pinned protocol reports](../reference/revision-upgrade.md#compare-pinned-protocol-revisions)
retain the existing manual codec and minimap review items.

On a fresh dump root without migrated data, reject opens before
imports. Use a local key, temporary saves and four workers. Require
one startup read per migrated config group and all 2,964 maps.
NativeClientR243 reached (3222,3218,0) twice, including returning
Play, restored bank slot 1409 and negative long 5754, and handled
malformed then valid public chat. Check 3,003 alternating XOR
responses, handler drain, file closure and weak release of game and
store. Use the full suite with the pinned rsprox checkout and the
separate four-login journey. Linux automation only.

The first DB run ended during discovery after a skill callback error.
The focused callback passed. First login also lost the Chromium renderer
twice under memory pressure. The host OOM counter advanced during one
crash. After releasing the Java replay and staging on disk, focused
first login passed. On the final DB build, all 2,830 Python and 648
Node checks passed with zero skips. The separate first, Play, Escape
and mobile sequence passed in 144.1 s. No timeout or assertion changed.

After the world boundary change, 107 focused checks passed. Repeat
the combined disk, field, symbol, installer, startup, fault, native,
protocol and world checks above. The same populations and reports
matched. All 2,831 Python and 648 Node checks passed without skips.
The complete separate four-login test passed in 143.1 s.

For table 44, 64 focused checks and five cache-free packet tests
passed. Reuse the script pickle in an isolated directory, append aliases
for row 2 and MIDI 777 and load again with script parsing forbidden.
The original names still resolved. Only the new loader selected the
new reverse labels. Missing, conflicting and incomplete dbrow.sym or
midi.sym each closed the store, cleared the scoped config and left
the prior resolver intact. The standalone reader resolved 893 tracks.
Block dump.dbrow alongside the previous exclusions on native startup.
Verify one open per row and MIDI symbol file, symbol sharing, both
logins, saved state and release. All combined controls above matched.

The music build passed all 2,836 Python and 648 Node checks and the
separate four-login journey in 142.8 s. With concurrent social changes
included, all 2,840 Python and 649 Node checks passed, again without
skips. The four-login sequence passed in 140.2 s. Repeating the native
exercise with these changes again passed both logins and 3,003 responses.

### Stage 5A matched costs

Use [the Stage 5 process controls](#stage-5-matched-costs) with CPython
3.12.16 and hash seed 42. In a scoped config index time one construction
and the median of seven more, then retain a new result under tracemalloc.
Take medians across three processes per build. Times in ms, traced bytes.

| Component | First | Repeated | Live | Peak |
|---|---:|---:|---:|---:|
| Stage 5 DB | 295.37 | 296.14 | 30,194,497 | 35,009,392 |
| Checked DB before scalar path | 333.49 | 327.71 | 27,058,145 | 31,873,040 |
| Final DB | 277.61 | 360.85 | 27,058,145 | 31,873,040 |
| World entities before | 0.658 | 0.304 | 11,251 | 1,665,498 |
| World entities after | 1.248 | 0.404 | 11,251 | 1,665,498 |
| Music text | 50.38 | 56.10 | 531,641 | 537,858 |
| Music packed with fresh symbols | 12.86 | 13.73 | 355,499 | 3,056,714 |

The DB construction samples include the new checks. Slotted records
save 3,136,352 traced bytes. Measure join indexes separately from the
initial repository. They are created only on demand and expire with
their last consumer. No retained global cache. Replaying 17 index
requests retained 870 entries across the views. Unique indexes fell
from 17 to 13 and live bytes from 36,732 to 28,788.

The 69,413 single-value columns can avoid two generators without
changing the tuple shape. Check the spread separately since the final
first-load samples ranged from 231 to 649 ms and the repeated median
rose. Alternate Stage 5 and final in ABBA BAAB order in one process
with the same scoped index. Collect before each construction and drop
the first of four per block. The remaining twelve per build measured
286–583 ms (median 338) and 231–584 ms (median 283) respectively.
No consistent end-to-end speedup established.

For 2/72 repeat ABBA BAAB with 100 reads per block under timeit.
The median full read moved from 0.516 to 0.520 ms with overlapping
ranges. Decoding the same 14 pre-split files took 0.0511 and 0.0515 ms.
Keep the boundary check for correctness. Avoid a second metadata cache.

Standalone music construction avoids scanning 4,753,056 text bytes.
Its peak grows because it now reads the full row symbols. Measure
the combined cost separately. Keep a decoded DB, clear its lazy
indexes and alternate ABBA BAAB with collection before each trial.
A includes the previous sailing dbrow symbol pair, text reader and
MusicSystem. B retains the loader with both fresh symbol pairs,
packed projection and MusicSystem. Use the same region mapping.
Median time was 68.28 versus 13.81 ms. Holding the symbol owner
and playback system after collection traced 3,119,366 versus
3,043,274 live bytes and 3,292,891 versus 3,139,318 peak bytes.
Do not add standalone symbol costs again to the shared case.

Check every gc_probe coverage field and trial_errors in fresh processes.
Use zero workers and then four twice. For boot use the same key, prices,
cold pickle and four-worker listener. Seconds and MiB below.

| Build | Sequential | Four workers | Boot / CPU | Prepare / loader | Ready / stopped RSS |
|---|---:|---|---|---|---|
| Stage 5 | 16.651 | 19.735, 18.445 | 25.422 / 25.431 | 18.051 / 1.551 | 983.37 / 644.74 |
| Before scalar path | 17.319 | 20.577, 24.795 | 29.489 / 29.207 | 20.632 / 2.427 | 982.40 / 644.42 |
| Final DB | 16.761 | 25.818, 23.447 | 35.933 / 33.388 | 21.672 / 3.799 | 982.45 / 643.52 |
| World entities | 18.233 | 18.972, 22.042 | 27.544 / 26.075 | 18.231 / 2.930 | 981.10 / 639.50 |
| Packed music | 17.486 | 19.308, 20.255 | 27.812 / 26.447 | 18.476 / 3.576 | 980.30 / 636.99 |

Before the scalar path both four-worker trials had eight jobs at peak. Terrain waits rose
from 0.431 to 1.398 s and GC pauses from 1.172 to 1.418 s. The slower
trial used 19.202 terrain and 21.725 scenery thread CPU seconds.
The probe does not instantiate the DB. Preparation and loader changes
accounted for 3.46 s of the 4.07 s difference between the single boots.
Final four-worker trials again peaked at eight jobs, with 2.431
and 1.602 s terrain waits and 1.605 and 1.292 s GC pauses. The
single final DB boot spent 25.471 s in preparation and loader alone.
After 2/72 the same phases took 21.161 s. Four-worker terrain waits
were 0.446 and 1.869 s with 0.948 and 1.200 s in GC. The sub-ms
decoder trials cannot explain the boot swings. Music trials had
0.172 and 2.744 s terrain waits, 1.178 and 1.023 s GC pauses and
eight outstanding jobs at peak. The extra 0.268 s on the single
listener trial is within the observed preparation and loader variation.
Raw admission stayed at 13,979,974 bytes. As in [Stage 2E](#timing-investigation),
[Stage 3](#js5-matched-costs), [Stage 4](#stage-4-cost-controls) and
Stage 5, separate variability in untouched work from reader costs.
No worker policy change or Windows performance claim.

## Binary and JS5 comparisons

These are Stage 0 observations. See [the large smart replay](#stage-2a-verification),
[short and packed replay](#stage-2b-verification),
[fixed widths](#stage-2c-verification), [text](#stage-2d-verification) and [JS5](#stage-3-verification) for current behaviour.

### Reference tables, compression and splitting

For an independent replay, consume the full reference payload with an
iterator, requiring exhaustion. Read protocol u1, revision i4 from protocol
6, flags u1 and group count. Read delta-coded group IDs, optional signed
name hashes, unsigned CRCs, optional compressed and uncompressed length
pairs, versions, all file counts, then delta IDs reset per group and
optional file hashes. Use u2 for counts and deltas before 7. At 7, read
u2 and, if its high bit is set, combine its low 15 bits with the next u2.
Compare IDs, group names and CRCs to `ArchiveIndex.parse(include_crcs=True)`.
Independently check the omitted columns against actual bytes.

- **Retain** sparse IDs, optional CRC retention and length skipping. All 23
  tables are protocol 7. Flags are 5 on 6, 8, 10, 12 and 13, and 4 elsewhere.
  Group and file IDs, group name maps and CRCs agreed. File name lookup,
  versions and sizes are absent from the Python result. Avoid retaining
  columns without a consumer.
- **Repair** unsupported input handling. `vs.nz` accepts 5–7, uses bits
  1 and 4 and rejects 2 and 8. Python skips 64 bytes per group for 2,
  ignores 8 and skips four for 0x20. Missing references or failed inflate
  yield empty indexes. Truncation can raise or pass unnoticed after the
  last ID. For a one-group fixture wrap `protocol`, four zero bytes if
  protocol ≥6, `flags` and hex `000100020000000100000002000200020005`
  in an uncompressed container. Flags 0 produced `{2: [2, 7]}` for protocols
  4 through 8 including both invalid ends. At 7, flag 8 also passed, 2 and
  0x20 raised `IndexError` on that layout. Test optional columns with their
  real widths and malformed deltas before any consolidation.
- **Consolidate** `_extract_index_version` and `decompress` only behind
  their existing zero/None failure contracts. Independently slice at
  offset 5 for raw or 9 for compressed, using signed, nonnegative sizes.
  Compare `bz2.decompress(b'BZh1' + payload)` or `zlib.decompress(payload, 31)`
  and actual output length. These use the same underlying standard codecs.
  The framing and length checks are independent. `sc.br` uses bzip2 for 1
  and the gzip path for other nonzero kinds. Keep unsupported kinds explicit.
  Python returns `ab` for raw declaring six bytes with only two present,
  and for gzip of `ab` declaring three output bytes. `container_size` computes
  an end, without validating availability. Preserve callers' trailer rules.
- **Repair** `split_group_files` validation. For multiple files take final u1
  stripe count, subtract `4 * stripes * file_count + 1`, iterate signed i4
  rows once, restart the running length at zero per stripe and append to each
  file in ID order. Reject negative running lengths and consumption past or
  short of the table start. Check exact bytes against Python. For a single
  file compare the whole payload, separately testing empty files. The current
  first pass computes unused lengths. Either validate with it or remove it
  once the one-pass checks have equivalent coverage. `read_group_files`
  raises for absent IDs or unreadable groups but passes an empty split through.

For IDs 2 and 7 use payload `abCdefGH`, deltas `(2,-1),(3,-1)` and final
count 2. Both give `abdef` and `CGH`. Short `7801` and zero `00` return
empty maps. With one stripe, `xy` and `(1,-2)` produces `x` and empty,
`xy` and `(1,1)` consumes a zero from the trailer, and `xyz` with `(1,0)`
silently leaves `z`. These are malformed controls. Rejecting them cleanly
is a proposed server contract, separate from exact JVM exception behaviour.

### Primitive readers and boundaries

| Reader or equivalent | Evidence and disposition |
|---|---|
| Buffer numeric operations | `ze.cv(I)I` u1, `ze.ex(I)B` signed byte, `ze.ce(B)I` u2, `ze.cg(I)I` signed short, `ze.ln(Lze;I)I` u3, `ze.cx(B)I` signed medium, `ze.cu(I)I` i4 and `ze.cf(B)J` i8. Cache fields use big-endian. Preserve distinct null conventions. Stage 2C shares numeric reads. Stage 2D shares NUL scans. Test value **and next offset** at both sign boundaries and each truncated prefix. A Python slice can silently shorten where `struct` raises. |
| Unsigned and incremental smarts | `read_short_smart` matches `ze.jb()I` → `ze.dy(I)I`. `read_incr_short_smart` follows `ze.sq()I` → `ze.dq(B)I`. `7f` → 127/1, `8000` → 0/2, `ffff` → 32767/2, `ffff00` incremental → 32767/3. Bare `ffff` is incomplete for the latter. Keep the hot one-byte scenery branch. DB wraps errors with context. Huffman now shares the unsigned read and preserves its truncation errors. |
| Large and nullable smarts | `read_smart2or4` follows `ze.dp(I)I`. `7fff` means 32767 here and −1 in `ze.df(B)I` and world `_Buffer.big_smart`. `80008000` and `ffffffff` give 32768 and 2147483647 in both. `80` raises `struct.error` in the cache helper, `ValueError` in the world buffer and `IndexError` in Huffman. NPC 102 also uses `ze.dl(I)I`, subtracting one from the small smart. See the sparse-slot failure below. |
| Encoded IDs | `ze.dd(Lzi;B)I` dispatches by provider. From `yo.<clinit>()V` follow `yx.ao(I)Lzg;` to `zg.aj` (4, signed three bytes) and `yw.ao(I)Lzg;` to `zg.ab` (6, four bytes). These provider labels are provisional. Use the actual choices for loc and model references. Stage 2C verifies signed model boundaries. |
| Text and group names | `ze.dr(B)Ljava/lang/String;` → `go.ac([BIIB)Ljava/lang/String;` maps undefined CP1252 extension bytes to `?`. Stage 2D replaces codec replacement and Latin-1 game text with the verified table. `name_hash` adds signed bytes and wraps as a Java int. No production hash caller. |
| Protocol boundary | [JagBuf and PacketReader](../../net/packet_framing.py) use cursor reads, signed integers, shared game text, alt byte orders and stream state. Consumers include input, interface, interaction, browser widget and protocol codecs and the player input loop. [PacketBuffer](../../net/packet_buffer.py) uses BytesIO, explicit underflow, signed/unsigned variants, prefix assertions and permissive slices. World list constructs it for writing. No cache consumer. Retain separate from packed readers. |
| Other formats | Login and native/browser bridge frames, social/chat bits, rebuild, zone, actor and world-entity codecs, HTTP file serving, key-file DER (`net/rsa.py`), offline JAR ZIP/class handling (`tools/runelite_jar_patcher.py`) and little-endian collision page merges have separate owners and failure contracts. See [Stage 2E](#reader-changes-and-ownership) for the shared fields and retained exceptions. |

## Definition inventory

[GameServer._initialize](../../game_server.py) creates the world-entity
repository, checks boat scenes, decodes the DB and builds catalogues. It
prepares the world before publishing the map loader. It then creates
varbits, loads dump products, chat and entities, checks capacities, builds
NPC and item types, spawns actors, binds combat and loc services, builds
the multiloc and sailing products and releases its local DB reference.
Spell and rune repositories use the resolved tables before script startup.
The plugin scan, music system and `refs.verify` are also boot consumers.
A failed constructor must leave no listening world. Distinguish per-world
tables, process globals and per-player mutable state during every migration.

### Observed startup reads

In a separate Git export set `PYTHON_RS_WORLD_WORKERS=0` and construct
`GameServer(store)` inside `closing(CacheStore(path))`, without listeners
or ticks. Force a cold parse by stubbing only `DumpsLoader._try_load_cache`
to false and `_save_cache` to a no-op. Wrap `CacheStore.read_group`,
`ArchiveIndex.parse` and `DbRepository.get_rows` with forwarding counters.
Count `open` audit events under `osrs-dumps/` from before importing the
server. This exercises plugin binding and startup as well as direct calls.

- World ready, 35,077 items, 17,005 NPCs and no `refs.verify` errors.
  The store recorded 2,975 misses, nine hits and 13,621,858 admitted payload
  bytes. All opened index and DAT2 handles were closed on exit.
- Exactly 2,964 archive 5 reads. Config groups 72, 39, 38, 6, 14, 9, 10
  and 5 each read once. Reference 255/2 read nine times, including seven
  parses without CRCs and one with them. 255/5 read twice, 255/4 once.
  No packed enum group was needed at this point.
- 58 DB row-set requests covering 42 distinct tables. Catalogue 39–41,
  docks/quests 194 and 0, charting 154–161, 194 and 200–201, boat and
  facility data 164, 166, 175–179, 181, 184–186 and 230, appearance
  167–172, 176, 183, 187–189 and 229, crew 173, cargo 196 and port tasks
  194, 197–198. Shared IDs are intentional. Music table 44 was decoded
  but the boot path still read its dump.
- The cold process opened 10,331 CS2 files counting the second schematic
  read, 933 IF3 files, varbit.sym three times and varp.sym twice.
  Other symbol files opened once each were varc, clientscript, interface,
  toplevelinterface, overlayinterface, component, seq, obj, npc, stat,
  dbrow, loc and midi. Config reads were varbit, struct, enum, npc, obj,
  loc, inv, seq, spot and dbrow plus the binary Huffman table. Later
  commands, offline tools and optional content can require other names.
- For a separate warm check, copy the dump tree to a temporary directory
  excluding pickle files. Run `DumpsLoader(root).load()` twice, with
  `_load_symbols` set to raise on the second run to detect a rebuild.
  All `_CACHE_FIELDS` compared equal and both reference checks returned
  no errors. The generated pickle was 27,559,895 bytes in that run.
  Measure retained memory separately from serialized size.

### Varbits and inventory

**Revision 243 symbol baseline.** In the [pinned dump tree](#inputs-and-reproduction),
split the UTF-8 files below on tabs. Count rows, distinct integer IDs in
column one and distinct nonempty names in column two separately. All three
counts agree within each file. Compare each original row as well as both
lookup directions when consolidating readers.

| Symbol source | Rows | Extra check |
|---|---:|---|
| [varbit.sym](../../data/osrs-dumps/symbols/varbit.sym) | 19,926 | `side_transparency` resolves to 4609. |
| [varp.sym](../../data/osrs-dumps/symbols/varp.sym) | 6,274 | Column three marks 118 IDs as `long`, including `ge_newoffer_price` at 5753. |
| [inv.sym](../../data/osrs-dumps/symbols/inv.sym) | 1,037 | `trawler_rewardinv` resolves to 0. Check capacities separately against 2/5. |

These Stage 0 counts are controls for the [Stage 4 comparison](#stage-4-verification).

For record comparisons below use the independent split from the complete
snapshot. Compare key differences in each direction before comparing common
keys. To replay the Stage 0 production side without reading or writing the pickle,
create `DumpsLoader(Path("data/osrs-dumps"))` and call `_load_symbols`,
`_load_varbit_defs`, `_load_enums`, `_load_structs`, `_load_interfaces` and
`_load_scripts` directly. For the packed side use a closing store with
`ArchiveIndex.parse` and `read_group_files`. The latter alone cannot prove
the disk reader or splitter.

- **Retain [VarbitStore](../../engine/game/varbits.py), consolidate runtime
  tuples.** All 19,926 records in 2/14 are exactly `01 u2 u1 u1 00`.
  Compare `struct.unpack(">HBB", data[1:-1])` with `VarbitStore(cache).defs`
  and `DumpsLoader.varbit_defs`. Zero missing, extra or changed IDs on either
  comparison. SHA-256 of concatenated `struct.pack(">IHBB", id,parent,low,high)`
  in ascending ID order is `e535d72fc55ef4c15b9774d818a1b3e412d0f53d5488390c860f26b4a7ce02fc`.
  Maximum high bit and maximum inclusive width are both 31. Use
  `((1 << (high-low+1))-1) << low`. Test the unobserved 32-bit case.
- `load_names` matched all 19,926 varbit and 6,274 varp reverse names.
  All 118 long varps from column three of `varp.sym` have only `00` in
  2/16. No varbit parent is long. Only 17 varp records carry opcode 5.
  **Keep the long markers.** Login creates `PlayerVarps` from the store.
  Ordinary writes wrap to i32, long writes do not. Preserve unknown read
  zero/write no-op, dirty order, resync, reset, persistence and `encode_varp`.
  At Stage 0 missing groups warned and left an empty store. Unknown
  opcodes could publish a partial/default tuple. Enforce format and bit bounds before
  making this the sole source. Dump parsing resolves named or numeric parents,
  drops unresolved names and defaults omitted bits to zero. Keep this for
  [Snapshot](../../tools/cache_diff.py) and dump-only fixtures. No gameplay
  read of the duplicate `varbit_defs` dictionary was found.
- **Retain [capacity reader](../../api/cache/inv_type.py) for the Stage 0
  projection.** All 1,037 records in 2/5 are `02 u2 00` with positive size.
  Direct u2, `decode_inv_capacity` and `_parse_config_dump(dump.inv)`
  matched all IDs and sizes. All 21 declared `INV_SIZES` entries matched.
  `load_shipyard_shop` uses 969 → 5. The Stage 0 reader accepts a lone 00 as zero
  but the loader rejects absent and nonpositive capacity. The client starts
  at zero, loops and accepts 249 parameters. Synthetic
  `02001cf901000000010000000700` means size 28 and integer parameter 1 = 7.
  Stage 0 Python raises `ValueError`. No such record occurred here.
- [Inventory](../../engine/game/inv.py) originally verified dump sizes at boot
  with warnings. It defaults unknown capacities to 28 in the common path
  and shares the table with [character validation](../../api/account/character/character_data.py).
  Tournament preview previously registered via `setdefault`. Keep stack, temporary/shared
  scope, exchange settlement and save bounds as server policy. Compare every
  saved slot and offline declaration before replacing the dump check.

### Enums, structs and parameters

**Stage 0 baseline.** See [Stage 5](#stage-5-verification) for the migrated readers.
 For every 2/8 record start
with type codes 0, default string `"null"` and numeric defaults 0. Read
1/2 as u1 tags, 3 as NUL string, 4 as i4, 8 as i8. For 5/6/7 read u2 count
and ordered pairs of i4 key and string/i4/i8. Require terminator and EOF.
Compare the ordered pairs, first-match lookup, last-write map and defaults
as distinct products.

| Observation | Result |
|---|---|
| 5,993 IDs | 3,369 terminator-only, 2,624 with both type tags, 79 tag pairs including absent tags. 364 string lists and defaults, 2,260 integer lists and defaults. Zero opcodes 7 or 8. |
| 47,682 ordered entries | 47,666 unique per-enum keys. Repeated keys in 1745, 2674, 3302, 3782, 3790, 4045, 4047, 4128, 4152, 4187, 4391, 4976, 5571 and 5943. ID 4976 loses three entries, the rest one each. |
| First versus last | 2674 key 1 gives 2316 versus 2317. 3782 key 37 gives 6 versus 8. 5943 key 1 gives 8320 versus 8321. All other repeats agree in value. |
| [Packed reader](../../api/cache/enum_type.py) | Zero differences versus last-write maps across all IDs when supplying the already compared index and split through `unittest.mock.patch` on `enum_type.ArchiveIndex.parse` and `enum_type.read_group_files`. Unpatched checks also passed for 55, 1124 and 1906. Defaults and types are discarded. Absent ID or group ValueError yields an empty map, unknown opcode returns a prefix and short fields can raise. |
| [Dump reader](../../api/parsers/dumps_loader.py) | Same ID set. 39,190 numeric and 8,476 symbolic keys, 315 enums containing symbolic keys. Values remain text. Missing defaults, types and duplicate positions cannot be inferred from these maps. |

The client scans from index zero. Preserve order and explicit defaults for
client-style lookups. Retain intentional server missing-value rules. The
only production `load_enum` call is tournament supplies `_walk`. It caches
the contiguous result on the server, ending at a missing or negative value.
1124 has 648 keys from zero, optional 1906 has 86 and is disabled by default.
No conflicting repeat affects these. Using `obj.sym`, enum 55 maps
`airrune` → `"1"` to 556 → 1, and all 23 entries agree. Resolve object
**values** for 1124 and 1906 instead. Eight keys in 1124 (67, 127, 156, 161,
184, 306, 552, 553) require removal of surrounding quotes, e.g. key 67
`"antivenom+4"` → 12913. After that all 734 values agree. Other symbolic
joins remain open. Preserve `values`, `str_values`, `enum_N` and object
symbols used by combat, combat tab, magic spells, rune repositories,
settings, smithing and emotes. Exercise long defaults and values synthetically.

- **[Parameter widths shared in Stage 2C](#constructor-controls-and-ownership).**
  Opcode 249 has u1 count, then u1 kind and u3 key per entry. Kind 1 is a
  string, 2 a signed long, otherwise i4 in `lv.ao`. Item, NPC and loc code
  previously treated any nonzero kind as string. Loc discards the values.
  `f90102000001000000000000000200` now returns long 2 at item key 1
  and reaches the terminator.
- **Replace only after symbolic conversion.** All 4,051 structs in 2/34
  match dump IDs and per-record `param_N` key sets. There were 14,774
  integer and 6,147 string entries. No complete value equivalence claimed.
  Settings uses string references and string comparisons. All 2,784
  parameter definition IDs match 2/11. Observed 1,172 each of opcodes 1
  and 8, 862 integer defaults (2), 310 strings (5), 64 flag clears (4)
  and no long defaults (7). Preserve type resolution order, initial zero
  numeric defaults, null string and member flag. There is no general Python
  packed struct or parameter-definition reader to retire.

### Database, world entities and music

[DB rows and schemas](#db-rows-and-schemas), [world entity records](#world-entity-records)
and [packed music](#packed-music) supersede these Stage 0 observations.
Retain the [symbol exception](../plans/cache-readers.md#runtime-boundary).

### Items, NPCs, scenery and maps

**Retain the three packed projections.** For each independent file run the
singular decoder. Inspect the return frame with `sys.setprofile` for
`pos == len(data)` and `op == 0` (loc uses `code == 0`). Compare ID sets
against `// <id>` headers, then compare `str(decoded[field])` with the
explicit raw dump values only. All three had zero ID differences, exceptions,
incomplete cursor exits or differences in the following samples. Omitted
fields, aliases and postprocessing need their own controls.

| Owner | Compared values | Limits and consumers |
|---|---|---|
| [Items](../../engine/game/obj_type_decoder.py) 2/10, 35,077 | 17,925 names, 18,014 descriptions, 13,077 costs | Defaults include `null`, cost 1 and slots −1. Keep worn models, resize, offsets, recolours, actions, links, whitelists and params. GE, ground items, shops, picker, energy, construction, farming, sailing and instance checks use packed data. Inventory model and heads are skipped. Stage 2C verifies unsigned wear slots, signed models and stack weight. Check notes, bought/placeholder links and members-world changes before equating raw and resolved items. |
| [NPCs](../../engine/game/npc_type_decoder.py) 2/9, 17,005 | 14,101 names, 9,384 sizes, 17,005 visible levels | Defaults include size 1, level −1 and animation −1. Preserve models, directional sequences, transforms 106/118, operation conditions, stats and movement defaults for NpcWorld, occupancy, bosses, fishing, sailing, commands and browser snapshots. Server movement/combat overrides are separate. |
| [Scenery](../../engine/map/map_loader.py) 2/6, 63,934 | 30,783 names, 15,061 widths, 14,358 lengths | Default 1×1, walk mode 2, projectile blocking true. Keep grouped models, operations, selectors, 77/92 short and 97/98 wide transforms, null and explicit fallback. Conditional operations and params can be skipped without being represented. LocWorld, interaction dispatcher, climb links, doors, ladders, sailing and browser selectors share the result. |

- **[Repaired in Stage 2A](#population-replay).** Opcode 102 uses the
  bit length for array size and writes −1 in holes. Python previously appended only
  present pairs and missed the short 32767 sprite sentinel. For
  `66027fff0100` Python returned `[(32767, 0)]`. The client fields give
  `[(-1,-1),(-1,0)]`. Actual decoded graphic IDs were 440 (47) and
  5529 (30). The fixture establishes a format gap, without evidence of an
  affected live icon.
- Bulk item and NPC paths log missing data or return empty tables, skip
  exceptions per record and can retain prefixes on unknown opcodes.
  `load_loc_types` checks CRC and file count but its inner decoder can
  also return partial data. Test unknown opcodes, truncation, terminators
  and rollback before sharing a failure policy. `build_multiloc_table`
  selects varbit before varp, omits null children and rejects missing
  selectors. Preserve dispatcher fallback and per-player choice. Repeat
  tests on dynamic changes and copied instance zones.
- **Retain [terrain](../../engine/map/terrain.py), scenery cursor and
  [preparation](server-startup.md).** Iterate sorted archive
  5 groups through `GameMapLoader.read_map_buffer(*divmod(group,256))`
  and `decode_map`. Of 2,964 groups, 2,963 yielded buffers and 5,069,551
  placements before collision filtering. Preserve static bounds, hole and
  placeholder checks, files 0/1, SHA pins, CRC, exact output and split
  length checks. Terrain reads plane/x/z, u2 codes, one-byte explicit
  height, signed overlay, rule bits and last ground overlay for water.
  Scenery starts ID at −1, adds incremental deltas, accumulates coordinate
  delta minus one and unpacks plane/x/z and shape/rotation. Check
  `rl4.os` and `rl4.ru`, including `ze.ws()I`, `ze.ra()I` and `ze.pv()I`.
  The server intentionally projects collision and water, with an authored
  water list in `terrain_water.py`.
- Preserve coordinator-only reads, bounded work, terrain before scenery,
  archive-order publication, bridge lowering, zone reuse, packed collision
  merging, water bitsets and automatic four-worker cap. Keep readiness gated
  on success, scoped error context, rollback and executor join/cancellation.
  Test corrupted squares, fresh-loader retry, sequential/worker equality,
  no static reads during play and instance teardown. A successful decode
  scan alone cannot validate placement or collision semantics.

### Sequence, model and chat data

- **Replace the delay source only.** [SeqDurations](../../api/npc/combat_npc_defs.py)
  scans `dump.seq` for combat death delays. All 15,312 IDs match 2/12.
  Read opcode 1 as u2 n, n u2 delays then two n-u2 frame ID halves.
  For this snapshot skip 2/6/7 by two bytes, 3/17 by u1 count plus that
  many bytes, 4/19 by zero, 5/8–11/16 by one, 12 by u1 count and four
  bytes each, 13/15 by four, 14 by u2 count and eight bytes each.
  Require exact termination. All had opcode 1 and 1,095 had 13 and 15.
  Passing the delays through the existing `_tick_duration` matched every
  dump result. This shares the server formula. It trims trailing delays
  above 30, adds five units if trimmed, rounds up at 30 units/tick and
  floors at one. Preserve fallback for missing sequences, sequence symbols
  and separate attack timing. Verify frame references and skeletal cases.
- **Retain ID-only consumers.** All 4,478 spot IDs in 2/13 match the dump.
  [`_sym` and `_spot_names`](../../api/parsers/sym_resolve.py) scan
  [dump.spot](../../data/osrs-dumps/config/dump.spot) and extract the ID
  and bracketed name from each header for spot labels. This snapshot has
  no `symbols/spotanim.sym`. Models in 7, animation assets, spot visuals and interface rendering have no general Python
  geometry or animation decoder to replace. `tools/profile_npc_poses.py`
  reads 9/0 for texture dependencies. All 216 records are seven bytes and
  `fo` reads sprite u2 first. Check sprite references in 8, including
  missing IDs, independently of rendering. Keep client model dispatch
  and server animation choices with their owners.
- **Historical [Huffman source](../../net/huffman.py) control.**
  See [packed chat](#packed-chat-ownership) for the replacement.
  Archive 10 hash 1258058669 for `huffman` selects group 1.
  Its 256 bytes match `binary/huffman` exactly, SHA-256
  `779460467727aac19739d70d6b21afa911f01e1a66f7d826a2f0b79836111620`.
  The existing smart-prefixed bit codec round-tripped repeated ASCII A
  at lengths 0, 1, 127, 128 and 255. The class setting once served
  player input, extended masks, private messaging and the browser
  bridge. A missing binary disabled chat across worlds.

### Interfaces, scripts and symbols

- **Keep the text consumers until semantic parity.** In archive 3 classify
  each file by first byte ff for IF3. Compare pairs to `// interface:child`
  headers in each dump extension. All 25,276 IF3 children across 933
  groups and 1,932 legacy children across 61 groups match separately.
  `component.sym` covers 27,208 keys. `_load_interfaces` only parses
  `*.if3`. It keeps raw fields, type, events, operation list, load/op
  handlers, hidden and layer. Invalid event text is ignored. Check gaps in
  operation slots, listener arguments, triggers, metadata, combined IDs and
  overlays before using packed fields. Do not automatically activate IF1.
- Archive 12 has 10,331 groups. Group 0 is just hex `000a`. The other
  10,330 IDs match `script_by_id`. Read final u2 trailer length L, set code
  end to `len(data)-18-L`, read i4 instruction count, six u2 local/argument
  counts (int, string, long), u1 switch count and u2 case counts with i4
  key/offset pairs. Require trailer end at the last two bytes. Start code
  after a nullable NUL name. Opcodes are u2, 3 takes a string, 61 an i8,
  21/38/39/62/63 and values above 99 a u1, the rest i4. All code ends
  and counts agreed. 757,499 instructions, 207 long literals, 1,373
  switches, 15,271 cases and **zero nonempty script names**. Verify jump
  targets, switch behaviour, signatures and execution separately. The
  group-zero exception requires an explicit decision.
- `_parse_cs2` accepts a dump header, name/kind and parameters, then
  extracts handlers, calls, variable reads and writes by regex. It
  retains full text and indexes by kind/name and ID. Bad headers can be
  skipped. Preserve proc versus clientscript collisions. Settings reads
  `settings_clicked_toggle` and `settings_set_dropdown` source cases,
  follows procs and uses `var_writes`. `api/sailing/facility_definitions.py`
  separately parses `[proc,sailing_customisation_return_unlocked].cs2`
  with dbrow/varbit/obj symbols and rejects conflicting schematic gates.
  A list of bytecode IDs cannot replace either path. Verify whether unused
  analysis fields can be omitted from runtime without breaking offline tools.
- **Keep symbolic maps.** `resolve_dumps_path` tries OSRS_DUMPS_PATH,
  DATA_DIR/osrs-dumps then the project fallback. `DumpsLoader` loads
  varp, varbit, varc, clientscript, interface, toplevelinterface,
  overlayinterface and component symbols. `refs.verify` checks declarations
  and aliases after plugin startup. `resolve_var` checks varp, varbit, varc
  in order. Keep registration names, clientscript-only lookup and numeric
  pass-through. [sym_resolve](../../api/parsers/sym_resolve.py) has a process
  loader plus path-keyed cached maps and display scans. Missing files can
  yield empty maps, unresolved registrations raise and ambiguous command
  text requires disambiguation. Boss helpers use seq, spotanim, synth,
  npc, obj and stat. Commands also use graphic and MIDI. Doors, drops,
  emotes, campfire, bots, combat, workbench, port rewards and schematic
  definitions depend on these translations. The facility wind-mote lookup
  also uses the module's default dump path. Test override isolation.
- `init_resolver` → script DSL, dialogs, skill plugins, gathering tools
  and direct content registrations include containers, agility, cooking
  and combinations, crafting, farming, firemaking, fishing, hunter, mining,
  runecrafting, smithing, thieving and woodcutting. Check lazy imports and
  names passed through callbacks. [ComponentNames](../../api/parsers/component_names.py)
  is a separate optional project-root `component.sym` for input logging.
  Absent here, it falls back to numeric text. Consolidate only if overrides,
  log formatting and dynamic `COMPONENT_EVENTS` survive.

## Dump retirement and cost controls

[EntityDefs](../../api/parsers/entity_defs.py) eagerly reparses `dump.obj`,
`dump.npc` and `dump.loc`. [Stage 4](#packed-inventory-capacities) retired
the runtime `dump.inv` read. Its UTF-8 reader warns and returns
empty for absent files. It keeps header symbols, string fields, parameters,
repeated models and multilocs, otherwise last value, plus `objs_by_sym` and
lazy loc pairing. Preserve fallback examines, name `null`, absent operations,
level −1, size 1 and caller-specific numeric defaults. Match these consumers
before removing each projection.

| Consumer family | Dependencies that survive numeric decoding |
|---|---|
| Equipment, bank, GE, inventory, combat and items | Keep symbol links, template relationships, held and ground options, categories, params, descriptions, price policy and charge state. `inv._stackable_ids` uses packed stackable or positive certificate template, otherwise rescans `dump.obj`. In fresh states both sets contained the same 7,130 IDs. Test the module-level memo across worlds and fallback-first boot. |
| NPCs, bosses and spawns | Keep `npc_world` movement and combat defaults, plugin stats, drop tables, attack/defence profiles and `rsmod_toml._parse_rsmod_toml` for NPC overrides. `load_npc_spawns` uses NPC_SPAWNS_PATH then data/project JSON and skips missing files. `decode_npc_spawn_file` reads u2 count plus packed i4 records, returns a prefix on truncation and has only a test caller. No basis for switching live spawns to map files. |
| Interactions, plugins and skills | Keep door/gate pairing and authored catalogue, ladder and climb links, transport connections, multiway polygons, scripts, item picker, consumables, recipe and spell symbols. Entity reads also feed alchemy, prayer, fishing, thieving, crafting, cooking, herblore, farming, runecrafting, sailing and encounter instances. Browser snapshots and diagnostic names use the same world state. |
| Server definitions | Keep [gameplay data](../../data/definitions/README.md), TSPS stances/attacks, weapon profiles, equipment groups, special attacks, ammunition, enchanted bolts, NPC defences and immunities. Keep sailing boat part supplements, XP, dock data, spyglass views and port rewards. Preserve snapshot validation, cached immutable lookups, registration order, JSON saves and authored overrides. |

### Cost opportunities in order of confidence

1. The raw cache avoids disk I/O but not repeated 255/2 inflation and parsing.
   World entities, DB, scenery, varbits, NPCs, items, shipyard, workbench and
   tournament all parse the config index. Reuse an existing, scoped result
   if measured beneficial. Keep opt-in CRCs, release temporary splits and
   avoid retaining every decoded group. Tournament currently splits 5,993
   records for one lookup, then caches the resulting list.
2. Retire duplicate tuples and full definition scans after migrating callers.
   Share repeated symbol reads while preserving every lookup. Music can
   use the existing DB before release. Avoid a permanent second set of entity objects. Measure
   retained and peak memory separately. Keep offline dump-only paths.
3. `DumpsLoader.load` reads or saves `.dumps_cache.pkl`. Its fingerprint
   is only the newest immediate child mtime across four directories.
   Older edits, deletion and schema changes can be missed. A failed field
   restore may have already assigned earlier dictionaries. Read/write errors
   log and rebuild or continue. Check fresh, warm, stale, incomplete and
   failed writes, removal of sources and a second world. Restrict pickle to
   trusted local generated data. Invalidate or retire it when fields change.
   Measure avoided parsing against retained script text before adding caches.

These are Stage 0 cost hypotheses. See the disk, smart and fixed-width
measurements above. No hardware acceptance is implied.

### Caller recheck

Repeat the initial repository searches after each change. Also search
attributes and literal strings supplied to `getattr`, aliases in imports
and paths built from symbol kinds. The audit used Python AST calls,
attributes and string constants on matching tracked modules alongside
text searches. Search terms for the downstream checks are

```sh
git grep -nE 'entity_defs|objs_by_sym|npc_types|obj_types|loc_types|_loc_types_ref|world_entity_types|loc_pairs|_multiloc_table' -- '*.py'
git grep -nE 'varbit_defs|varbit_store|long_varps|INV_SIZES|_stackable_ids|inv_capacity|load_enum|[.]enums|[.]structs|str_values' -- '*.py'
git grep -nE 'load_sym_names|symbol_rows|resolve_sym|resolve_var|component_ids|client_script_names|script_by_id|get_proc|var_writes|raw_text' -- '*.py'
git grep -nE 'get_rows|read_db_table|require_column|require_scalar|read_catalog_tables|load_sailing_content|huffman|SeqDurations' -- '*.py'
```

The explicit store/index test callers include fixtures, cache installer,
cache 2796 maps, static and parallel world, startup definitions, food, game
login, protocol interfaces and rebuild, recipe definitions, run energy,
sailing appearance, boat health, build lifecycle, cache definitions,
catalogues, charting, multiloc, progress, task lifecycle, rewards and
workbench, shipyard services and supply shop, web chat CS2 and world entity
repository. A constructor count misses fixture consumers, patched imports
and plugin callbacks. Static reachability and the single boot trace do not
establish that every gameplay branch ran.

## Offline callers and verification

These checks describe Stage 0. Implementation results are recorded under
[Stage 1](#stage-1-verification), [Stage 2A](#stage-2a-verification) through
[Stage 2E](#stage-2e-verification).

- `tools.cache_diff.Snapshot` independently requires dump files, uses
  symbol/varbit/interface loaders, parses inventory and selected scripts
  and compares references in Git. `tools.protocol_diff` can include it.
  Keep historical snapshots usable without a packed cache. The static
  declaration scan now covers the [cargo expansion](#packed-inventory-capacities)
  for the revision 243 layout.
  Weapon stance and attack importers read item text and seq symbols.
  Attacks also use synth and DB rows. The bolt defence, ranged defence and
  status immunity importers read NPC text. Preserve source pins and checks.
- `tools.verify.prepare_cache` validates its selected store under `closing`.
  `gc_probe.WorldProbe` registers close on its cleanup stack and observes
  raw cache internals. Terrain profiling loads NPC 2790 and closes the
  store before serving. Pose profiling closes the texture store in finally.
  Existing preflight also calls directory validation. No changes to those
  tools are part of the migration audit.
- `tests/fixtures.py` memoizes dump, item, entity, DB, object and scenery
  products. Packed helper stores close after construction. MapTestCase owns
  a class store with cleanup and makes per-test mutable state. Preserve
  isolation. `test_cache_2796_maps` also reads raw groups and checks sizes,
  `test_world_entity_repository` builds synthetic sectors, `test_web_cache_startup`
  reconstructs a range chain, and `test_web_chat_cs2` supplies packed scripts
  to browser tests. These are different levels of evidence.

The following command passed **81 tests** in an isolated export with the
cache environment above. The missing raft definition message belongs to
the negative case. No tests were added or edited in Stage 0.

```sh
python3 -B -m unittest tests.test_cache_installer tests.test_rev243_startup_definitions \
  tests.test_world_entity_repository tests.test_scenery_decoding tests.test_terrain \
  tests.test_cache_2796_maps tests.test_sailing_cache_definitions tests.test_cache_diff
```

Review-only checks also cover document paths, headings, index links and
the complete diff. For implementation, add explicit failure fixtures,
replay the affected populations and exercise the direct and indirect
callers above. Include static/parallel world, protocol, symbol resolution,
recipes, combat, sailing, world isolation, saves, chat and browser startup
controls as affected. Full Python, Node, both live clients and the separate
four-login sequence remain implementation gates under the [project
rules](../../AGENTS.md#verification-and-delivery). Neither end-to-end live
sessions nor complete JVM field parity were run for this audit.
