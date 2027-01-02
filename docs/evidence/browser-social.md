# Browser social investigation controls

[Plan and gates](../plans/browser-social.md) · [Wire, owner and stack tables](../reference/browser-social.md)

## Inputs

Baseline Python_RS `b992e3eccd8e7b4b55f5515620710cb0d90e4760` on
`rev243_pure_python` includes overhead `bb96e1f1feeda6a75c4c4e8f381d5b189c258cbe`.
The subsequent packed struct and settings change
`3a2de5523392fea235a8cd743715537ca1a3753c` keeps the browser, social plugin,
wire and overhead paths intact. It moves settings lookups into world-local
catalogues and startup closures. No application changes in this review.

Recalculated the [input hashes](cache-readers.md#inputs-and-reproduction).
D2 `b32fee18…4135` passed `sha256sum -c SHA256SUMS` at archive root.
The separate Library `named.zip` (`d9a12288…4082`) matches all 2,499
uncompressed named files. The mapping, candidate and named JAR digests match.
Original injected 1.13.10 `61a4e006…2a94` and cache ZIP `3d8b8dac…7680`,
DAT2 `0518d2aa…8582` match the full values in that table. Follow D2
`tools/d2/README.md`. Search `named/src`, recover the raw r243 member from
the mapping, check direct calls and null-only exclusions, then disassemble
the original with `javap -p -s -c`. The two named copies are one witness.
The dump tree remains `00342ee959371f6bf50897652a868586bca5d446`.

Verified comparison heads, with paths relative to each commit.

- [TSPS main](https://github.com/RSPSApp/tsps/tree/528655da45a502726b9e041953d5a5cf957fc6e7)
  `528655da45a502726b9e041953d5a5cf957fc6e7`, refreshed for this comparison.
- [OpenRune](https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338)
  `8151c2e9709c64511d3fbdf4f476b2b48786c338`. Use this pin over old plugin comments.
- [rsprox](https://github.com/blurite/rsprox/tree/ff7f31d0ab2bb50f6d17955cbf714ef71923eafa)
  `ff7f31d0ab2bb50f6d17955cbf714ef71923eafa`. Check `protocol/osrs-243` IDs,
  sizes, version registrations and overrides against common
  `protocol/src/main/kotlin/net/rsprox/protocol/game` incoming and outgoing
  codecs. In particular use the revision's negated public byte in 21.
  Packet declarations alone cannot establish the effects of 74 or 121.

## Injected controls

Temporary default-package JVM 21 harnesses used the original JAR and
supplied runtime dependencies outside Git. Allocate a constructor-free client
shell for `cf.cs`, install a no-op RuneLite callbacks proxy in `uf`, initialize
`ej.fe = new bp(abr.ao)`. No desktop rendering or external service was involved.
The shell bypasses application startup. These results are independent of the
Python codec and JS VM.

1. Construct `abj` and read `al((byte)1)`. ` À-B_ß ` → `a_b_b`, `A#[]` →
   `a#[]`, Bob NBSP Jones → `bob_jones`, `îìíï` → `iii`, `!` and 13 a's → null.
   Crossing out a disallowed character after the length test matters.
2. Dispatch 3600 and 3621 with `rf.bq(op,null,false,-2037569146)`. Read the
   top of `bj.ak` using `rw.as * 1924796247`. Fresh (−2,−1), after
   `bp.af(993764049)` (−1,−1), after empty `bp.au(new ze(bytes),length,(byte)-50)`
   (0,0). Feed these 29 rows in order through that last call.

   | Hex | Count | Pending queue nonempty |
   |---|---|---|
   | `00426f6200000000000000` | 1 | no |
   | `00426f62000000010000727370726f782d7079203100080000000000` | 1 | yes |
   | `00426f6200000000000000` | 1 | no |
   | `014361726100426f62000000000000` | 1 | no |

3. `rb.at(new ze(bytes),length,1310600415)` with `00416c696365000000`
   inserts Alice. Apply 74 then empty 121. Alice remains, ready is false.
   `04416c69636500` removes Alice, still unready. Thus Python's refresh
   both strands the native list until another 29 and fails to retract a row by
   omission. Local native deletion can mask the latter.
4. Populate both real containers using `sb.wd`. Test both values of the
   encoded membership field at sizes 99, 100, 199, 200, 399, 400. The full
   predicates switch at 200 friends and 100 ignores for 0, both 400 for 1.
5. Install `kw` from unpacked 10/1 in `sn.ao`. With the normal writer and a
   test ISAAC seed, put Bob then `hELLo € <ok>` in `bj.ae`, set string depth
   to two and invoke `kb.bi(5009,null,false,1410058873)`. Queued `jx.bf`,
   bytes **after opcode** `0014426f62000c8066200818400035200017170001c0`.
   Use `0c8066200818400035200017170001c0` as H below.
6. Supply a loopback socket via `vo.az` to writer `do.av`. Set its decoded
   packet field `an` and encoded length `ab = body.length * 981113117`.
   Invoke `client.jz(writer,(byte)1)` per body. This bypasses frame selection,
   retaining the actual reader, ring, ignore check, text and history.

   | Body, in order | Observed newest change | Ring index |
   |---|---|---|
   | 69 `416c69636500000100000200` + H | 3 UID 0 Alice, `Hello € <lt>ok<gt>` | 1 |
   | same | none | 1 |
   | 69 `416c69636500000200000202` + H | 7 UID 1 `<img=1>Alice`, same text | 2 |
   | 6 `426f6200` + H | 6 UID 2 Bob, same text | 2 |
   | 121 add Alice, then 69 world 1 counter 3 types 2 then 0 | neither accepted | 2 |
   | 121 remove as above, repeat counter 3 type 0 | 3 UID 3 Alice | 3 |

7. From UID 1, newer returned 2 and older 0. 5003/5004 consumed the
   lookup inputs and left three integers and three strings, 5030/5031 four
   each, reserved tail empty and zero. 5024/5025 returned status 2 here.
   Bytecode cross-checks in `client.jz` include offsets 5447/5459 (74),
   11194 (121), 12480 (69), 12565/12630 (ID checks) and 16019 (29).
   `kb.bi` selects `jx.bf` at 1625 and `jx.bd` at 3294.

## Packed call sites

Unpack archive 3 files with `api.cache.cache_store.read_group_files` and the web widget
decoder. Scan archive 12 with `CacheStore.read_group`, `decompress` and
[parseScriptFromBytes](../../web/rs/cs2/Script.js). Of 10,331 nonempty groups
through 10339, 10,330 parsed. Group 0 was `000a`. Record each instruction
index before resolving symbolic names. In the following table `script.pc` is
zero-based. Sites include conditional, mobile, spectator and channel consumers.
A site alone does not establish that its interface is reachable here.

| Opcode | Packed callers |
|---|---|
| 1420 | 4376.81 |
| 2420 | 123.47 127.43 432.21 925.60 1656.68 1662.31 4395.64 5255.164 6266.69 |
| 3600 | 125.82 681.47 1664.67 5257.643 |
| 3601 | 125.226 1664.188 |
| 3602 | 125.266 |
| 3603 | 1664.354 |
| 3604 | 1667.9 |
| 3605 | 88.47 681.59 2202.26 3763.19 4401.84 4451.16 5259.70 7822.95 |
| 3606 | 126.13 681.66 681.103 2202.12 3763.33 4401.81 4451.13 5259.67 |
| 3607 | 88.61 681.38 3763.26 4401.94 4451.19 5105.55 5259.92 7822.109 |
| 3608 | 130.10 681.45 3763.40 4401.91 5259.89 |
| 3609 | 73.845 88.17 2202.20 4381.1 4399.335 4399.433 4450.72 5217.9 5257.652 5259.40 5259.62 7822.65 |
| 3621 | 129.40 681.26 5257.647 |
| 3622 | 129.111 |
| 3623 | 4381.9 4399.346 4399.447 5217.23 5257.664 5259.84 |
| 3626 | 435.584 1658.492 |
| 3627 | 435.595 1658.504 |
| 3628 | 125.154 1664.148 |
| 3629 | 125.159 1664.153 |
| 3630 | 125.164 125.169 125.190 125.193 125.210 125.213 1664.156 1664.159 1664.164 1664.169 |
| 3631 | 125.186 125.206 |
| 3632 | 125.174 125.179 125.196 125.199 125.216 125.219 |
| 3633 | 125.162 125.167 125.172 125.177 125.182 125.202 |
| 3636 | 125.184 125.204 |
| 3639 | 125.220 1664.170 |
| 3640 | 129.93 |
| 3641 | 129.98 |
| 3642 | 129.101 129.104 |
| 3643 | 129.105 |
| 3656 | 1664.162 1664.167 |
| 5000 | 90.88 90.150 184.8 184.19 185.3 552.28 681.87 5161.24 |
| 5001 | 184.6 184.11 184.22 552.35 681.90 |
| 5002 | 4179.3 5105.48 |
| 5005 | 90.203 90.209 90.293 91.32 91.38 91.80 113.374 184.4 184.20 185.6 552.33 681.83 |
| 5008 | 5517.180 |
| 5009 | 681.107 |
| 5016 | 90.228 90.234 90.376 90.408 90.414 90.466 184.5 184.10 185.15 210.62 210.68 552.34 681.89 |
| 5017 | 89.217 553.29 |
| 5019 | 84.2356 89.586 192.151 5161.131 |
| 5021 | 548.13 681.240 925.288 |
| 5022 | 84.290 84.297 90.99 90.106 90.156 90.163 548.7 |
| 5024 | 876.37 |
| 5025 | 4649.0 4742.3 |
| 5030 | 89.223 553.35 |
| 5031 | 84.417 89.375 192.47 663.28 5161.41 |

### Mounts, listeners and rows

- Follow Welcome 165/378 through the [gameframe transfer](../reference/webgl-interfaces.md#login-and-restoration).
  In 161 (99 files, root 901), stone 45/52 targets side 85. Compare fixed
  548, alternate 164 and mobile 601. Script 914 selects the tab. Inspect
  907 and `friends_panel` 6516 for the alternate panel and stone op 2.
  Do not infer an op 2 grant from cache flags 2 (op 1). Account 109
  (95 files, root 2497) has inbox 44 and name change 51. Neither is a PM prompt.
- 429 (19 files) root 123 → 125 then registers 631. At PC 82, 3600
  controls loading, unset name (8119), empty hints or rows. Nonempty
  reaches PC 154 reset, then sort, names and world. 1669/1670 set order
  183 and secondary 205 via enum 1912. Exercise legacy, name, recent world
  change and world, both directions and saved scroll 9. Rows show red
  Offline, local World in colour 901389 and remote yellow World, or Classic
  above 5000 with 5000 subtracted. The wire world label does not drive the text.
  126 strips tags. Op 1 opens 107 online, 2 gives offline feedback, 3 deletes,
  4 hands off to 7573 when supported on a different world, 10 reveals the
  previous name. Inspect 1926/2467/2468 for hover and alias display.
- 432 (17 files) root 127 → 129 then registers 630. Count at 40,
  reset 93, sort 105, names 111. 1653/1654 use 184 for legacy/name.
  130 op 1 deletes, 10 reveals. Both panels' child 1 has flags 2 and
  no local onOp. An authoritative switch needs a mounted action, server
  receiver, variable update and replacement subinterface.
- 429:14/16 invoke 103/104 (modes 2/3). 432:12/14 invoke 105/106 (4/5).
  These enter the shared message layer. 681 checks 3621 before ignore
  mutations, 3600 before friend mutations. Row actions call directly.
  Script 432 itself is grouping initialization, distinct from group 432.
  Other consumers include 7 (1656), 94 (1662 → 1664), spectator 2202,
  applicant 4376, clan 4395, GIM 5255 and PvP arena 6266. Retain the
  shared predicates and invalidations without opening channel work.

### Chat and input

- 162 (569 files) root 925 binds 663 to chat and friend transmit at 56
  and 60. 663 → 553 scans types 0–119, checking newest line of each nonempty
  type. The overall cursor updates on greater cycle **or** UID. For 3, 6 and
  7 a strictly newer cycle writes stripped sender to varc 356. **An echo can
  change the Tab target.** A three-way cycle tie favours 3. 663 then calls
  84 (chat), 89 (split), 192 (alerts via 180, including private tab state).
  Do not invent a separate last-sender variable, desktop notification or sound.
- 84 walks 5031/5019 through 90. Respect clear cutoffs 383 and 175, ignored
  status even on 7, split routing with the 210 exception, and On or Friends
  for 3/7. 5/6 use the non-Off branch. For 163 (six files, 926, enum 580,
  five-line layout), 89 uses 91. Here 7 bypasses ordinary mode checks
  after the cutoff and ignore tests. 3 needs On or Friends with relationship 1.
  5/6 require non-Off. For 5 check 4487 (1627 overrides 12274 when nonzero),
  2 hides and 0 times out at age **≥500 client cycles**, distinct from the
  pre-insertion seconds delay. Compare 3984 (split varp 287), 3985 (hide
  4089, resizable split only), 4608 and colour overrides 2993/3001/3008
  through settings 116/134. Account notification controls in 89 are separate.
- Regular menu 84 → 86 → 7822:65 and split menu 89 → 88:17 retest 3609
  on a stripped name. Friend messaging and nonfriend add/ignore choices use
  different op positions (6/7 vs 7/8). Preserve report and crown actions.
  73 key 80 first checks 621:76 dynamic slot 1, then varc 356 and 3609,
  with separate empty and nonfriend feedback throttled by varc 60 for 50 cycles.
  A friend enters 107. No independent free-form recipient prompt was found
  on these paths. The manual name forms edit lists. A raw 27 can address a
  string without going through that UI.
- 107 checks 8119 and varc 11, sets recipient 360 and enters mode 6 via
  677. This replaces previous input, disables 73 via 927 and attaches 112
  to 162:44 below label 43. 112 → 74 edits draft 359 separately from public
  335. Name mode permits alphanumerics, space, underscore and hyphen up to
  12. Text uses printable characters, backspace 85 and ordinary limit 80
  (79 on the 1353 GIM condition). Enter 84 runs 681. Private Off changes
  to Friends through 5001 **before** 5009. Check the 4394 `chat_stfu`
  diversion at 103 to 3606. Do not turn that branch into a PM. 299 handles
  close and restores the appropriate listener. 112 has mode-specific Escape
  branches. Modes 2 and 6 do not directly reach those 299 calls on key 13.
  Trace the outer cancellation route before defining Escape behaviour.
- [Keyboard dispatch](../../web/game/widgets/input/widgetKeyboardInput.js)
  enumerates mounted visible listeners, handles modal Escape with 4681,
  prepares groups, and revalidates mounts after waits.
  [ChatKeyboard](../../web/game/widgets/input/ChatKeyboard.js) guards
  2157/2158, 4079 and restoration after 299/925. Preserve bank, settings,
  dialogue, search and numbered menu ownership, including late close after transfer.

## Live observations

Temporary harnesses outside the checkout used the [welcome test](../../tests/test_web_welcome_login.py)
setup, loopback `OsrsServer` on port 0, isolated saves, key and GE state,
real cache and framed `NativeClientR243` connections. Drain each reader,
tap `receive` before gateway selection, send native payloads via the framed
writer and wait through input and output ticks. Use `serve_browser`, matching
WebSocket Origin, `instrument_http` and Playwright with Chromium 149 and
SwiftShader. Record tick payloads, console, mounted listeners, VM and history.
Native below means real TCP protocol clients. Desktop game windows were not used.

### Native control

1. Cold Alice, Bob and Cara each got 21 `0000`, 74 empty, 66 `00`, 29
   empty, 121 empty. Bob sent 49 `020201` and received 21 `fe01`, 66 `02`.
   Alice added Bob while he was Off. Her 29 disclosed world 1. Her PM with
   the JVM vector produced **both** the exact 69 body above for Bob and 6
   for Alice. Display suppression cannot fix this disclosure.
2. Bob set Friends and added only Cara. Send from both Alice and Cara
   together. Bob received **both** 69s, counters 3 and 4, each sender got 6.
   Sender order varied across runs. Preserve committed order within a connection.
3. Bob ignored Alice. He got 74,121. Her next PM produced only a sender
   echo. Missing recipient produced 119 type 0, no name, “That player is
   not online.” Rapid deletion and re-add sent 74, empty 121, 74, populated
   121. Cara could add herself, add Nonexistent offline and ignore herself
   while still listed as a friend. These raw requests bypass client checks.
4. Bob disconnected. Alice got an offline 29. On returning at a new slot
   (2 → 4), Bob retained Cara and ignored Alice but private mode returned
   to 0. Cara appeared offline then online. Alice was told Bob was online
   despite the ignore. No real two-world service was available. The injected
   world and counter change tests wire semantics only.

### Browser boundary

| Direction or operation | Observed result and first break |
|---|---|
| Native → WebSocket Dora and desktop browser | 69 reached each gateway reader, sender received 6. No PM in tick or desktop history. 74/29/121 also absent downstream. 21/66 crossed. First loss in `relay_ticks` |
| Browser → native and browser → browser | Negative probes only. A socket tried `private_message` and private `chat` payloads. The page called `sendChat` with private type. No PM/echo. There is no supported writer and 5009 fails earlier on the real prompt. One rendered page plus a second browser-protocol connection, no claim of two rendered PM sessions |
| Positive control | Five ready accounts. Socket and page sent public type 0. Desktop history had type 2 Dora “Fromsocket” and self “Frompage”. This establishes the page receive path only |
| Physical click 161:45 | Mounted 429 at 161:85, header World 301 vs server 1, 631 installed, no rows. 3318 is fixed and 3600 returns zero for undefined data |
| Click 429:1 | `widget_action` UID 28114945 op 1 slot −1 emitted, group stayed 429. [Admission](../../net/browser_widget_actions.py) and server registration missing |
| Click 429:14, type Alice, Enter | Mode 2 and 359 correct, 162:44 listener 112 → 681:59 unsupported 3605. Draft and mode remained after Escape |
| Tab without history | Existing packed “You haven't received any messages to which you can reply.” branch runs |
| Preference round trip | Call `sendChatFilter(1,2,1)`. 21 `ff01`, 66 `02`, session and VM mode 2 but both 13674 values still 0. Explicitly run packed 924 → 113:374–380 → 184 → 5001. **66 returned 00**, VM returned to On. This demonstrates a reset on setup, without measuring spontaneous invocation frequency |

The privacy round trip, gateway, public control and unsupported sends reproduced
after the world-local settings update. Earlier startup lookups mapped settings
keys 35/36 to 287/4089 and had no dropdown 44 mapping. Recheck closure values
when changing settings. A page trace included a failed DAT2 request before
subsequent working tick, click and prompt observations. These runs do not
certify rendering completeness or cold-cache reliability.

### Isolated browser controls

These supplied the missing upstream input deliberately. They establish how
far the real packed scripts and JS handlers run, without establishing delivery.

| Input | Observed result |
|---|---|
| Supply a row to VM context and run 631 | 125:154 unsupported 3628. Empty state masks this |
| Mount real 432 through the widget payload path | 129:40 unsupported 3621 before 127 can install 630 |
| 104 after 299, type A and Enter | 681:66 unsupported 3606 |
| 105, type B and Enter | 681:26 unsupported 3621. Same count gate precedes delete prompt. Direct row 130:10 requires 3608 |
| Insert type 3 Alice “Probe”, run transmit | 356 Alice. Regular From label and text colour bf2020 at 4608=1, 7f0000 at 0. With 287=1, cyan 00ffff in 163 instead. Widget contents, not pixel acceptance |
| Tab with this line | 73:845 unsupported 3609, also needed by both menu paths |
| Invoke 107 for Alice, type 82 a's, Enter | Mode 6, 80 retained, 681:107 unsupported 5009. Escape after failure left mode 6. No proof of successful cancellation or send |

### Automated regression baseline

Run with both cache environment variables and a working Chromium as described
in [verification](../../AGENTS.md#verification-and-delivery).

```sh
python -m tools.verify tests.test_protocol_social tests.test_web_chat_cs2 \
  tests.test_web_browser_ticks tests.test_smart_chat \
  tests/test_web_game_message.mjs tests/test_web_overhead_chat.mjs
```

At both baseline and `3a2de552`, 36 Python and 18 Node passed, zero skipped.
The social fixture uses a deterministic test codec.
It explicitly checks 74 plus 121 after adding an ignore and a zero-world
login row. Preserve its coverage and replace those expectations only with
verified native recovery and per-viewer login assertions. The overhead
fixture calls `setChatContacts` directly. The packed chat test checks
listener installation, which does not establish friend event dispatch. The JVM and live probes
above add actual Huffman and routing evidence. Full suites, uninterrupted
four-login discovery, native GUI, real world hopping, hardware, successful
browser PM delivery and long-duration stale-account tests remain unverified.

## Implementation controls

Use the inputs above, both cache variables and Chromium 149. Repeat the
focused baseline with the identity and social fixtures, then run
`python -m tools.verify --full` per responsibility. Use disposable save
directories, a loopback server, real packed Huffman and separate native
connections. Tap NativeClientR243.receive before browser filtering. Browser
results here use Playwright and WebGL. Native evidence combines original
JVM calls and real protocol sessions, without manual desktop GUI sign-off.

### Identity

Replay the injected name vectors in [Python](../../tests/test_social_identity.py)
and [JS](../../tests/test_web_social.mjs). Alice and Cara list Bob-J, Bob-J
lists Cara. Adding Bób J then Bob_J gave Alice one row. A PM to bob_j
produced one 69 and one 6. Admit Bob_J as a distinct account. Repeating
the send while both were connected and after the second left gave 119
without either 69. Alice's next login restored Bob-J. Also replay a cold
repository scan with both owners. In two rendered pages with prefetch disabled and two reported cores, compare accents,
NBSP, #[], icon and length vectors. Send to Dora_M and Evan and check
69 at each native gateway. This does not test browser PM display.

Unchanged ASCII Bob-J online add and offline login payloads are 30 and
13 bytes respectively. CPython 3.12, best of three 5,000-lookup batches
on the last row including key conversion, old scan versus index in µs,
one name 0.412 → 0.823, 400 names 12.967 → 0.963. At 400 rows the index
and saved references cost about 35.6 KB excluding source strings. The
startup index retains keys, never sessions. No new tick callback, queue
or redraw. The existing gateway pair of tuples and minimap set remain
until native list consumption.

### Authorization and preferences

TSPS main refreshed to `14c8bca5204c77b5f3aa7a9905c281724dd77367`.
Only quest changes since the earlier comparison. Same original client,
OpenRune, rsprox and DAT2. Feed 21 ff01 and 66 00, 01, 02 into the
injected packet loop. 5000/5016 read 1 and 5005 moved from −1 to 0, 1,
2. Pushing 1, 2, 1 into 5001 produced 49 010201. Packed 924 calls
113:374–380, which invokes 184 on disagreement with 13674.

Replay the [registered packet cases](../../tests/test_protocol_social.py).
With Alice and Cara listing Bob-J and only Cara listed back, Friends
delivered to Bob-J from Cara alone. Off rejected Cara before and after
native reconnect. On with Alice ignored still accepted Cara and denied
Alice. Check 119 on denial and absence of 69 and 6. A missing delimiter disconnected the bad client without delivery.
Truncated text and whitespace did not deliver. On the rendered account
set 1/2/1, replay 924 and repeat after two mobile reconnects without a
contact segment. The first 66 carried 02 both times. Alice still received a
positive world 29 when Dora M logged in while Off. This is a separate
presence leak tracked in 1C. Compare VM, packed field, server mode and
failed native send each time. Stage 1 does not include a browser writer.

For Alice → Bob-J with the injected Huffman sample, count payload bytes,
excluding framing. Before and after, allowed 69/6 used 28/22 bytes.
Off went from the same disclosure to only 119 (29 bytes). CPython 3.12,
best of three batches of 500 handler calls with packet capture in place
of sockets, allowed 57.6 → 58.7 µs, Off 57.3 → 28.1 µs. A changed nonzero
mode adds the ordinary six-byte parent payload when dirty. No new idle
scan, redraw loop, queued callback or retained account object.
