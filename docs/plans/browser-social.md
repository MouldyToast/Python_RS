# Revision 243 browser social and private messaging

This plan owns contacts, presence, private messages and their integration
with chat, settings and the minimap on `rev243_pure_python`. The
[interface plan](webgl-interfaces.md) retains general input, Account,
channels and unrelated tabs. Its checkpoint and the cache migration are
independent. **No implementation has started.**

- [x] **Stage 0 · Investigation · High.** Traced `SocialPlugin.startup`
  through both clients. The [native replay](../evidence/browser-social.md#injected-controls)
  and [server controls](../evidence/browser-social.md#live-observations) distinguish
  lost packets from policy failures. Documentation only. All live paths retained.

## Current checkpoint

**Next when authorized — Stage 1A.** Read [api/social/social.py](../../api/social/social.py)
in full starting at `SocialPlugin.startup`. Map `get_social`, load, lookup,
both lists, watcher comparisons, PM lookup, boarding and save back to
account identity. Compare `Username.cleanName` (`aar.at`), `NameableContainer`
(`sb`), TSPS `typedAccount` and `PlayerRelations` and OpenRune
`CentralSocialService`. Start with conflicting login keys and the injected
name vectors. Before edits, record the working map, policy evidence and
ordered changes here. No automatic save merges.

The [reference](../reference/browser-social.md) supplies raw owners, descriptors,
packet fields, existing callers and comparator rules for every item below.
Use the [comparison revisions](../evidence/browser-social.md#inputs) and
[packed callers](../evidence/browser-social.md#packed-call-sites) alongside it.
The order below moves enforcement into Stage 1. Private Off already leaks
through native traffic and packed setup can undo the setting. Waiting for a
working browser sender would expose both failures to another client.

## Baseline and decisions

| Responsibility | Status and first dependency |
|---|---|
| Ordinary public type 0 | Verified within overhead A–C scope. Keep observer selection, allocation, history, timing, projection, effects, filters, clipping and reuse |
| Native lists, PM and persistence | Working basic framing, delivery, echo, offline response, list save and restore. Partial validation, single-world presence, no previous names produced |
| Server authority | Incorrect. Off and nonfriend delivery, hidden presence, unsaved modes, inconsistent identities, unvalidated mutations, incomplete ignore refresh. Both clients affected |
| Browser contacts | Partial change-only `chatContacts` for public/history. Duplicated access via disconnected VM fields. 3600 is a zero fallback. Native 74/29/121 discarded |
| Friends and ignores | 429 mounts and prompts open. Valid rows, readiness, notifications, sort, friend transmit, switch receiver and mutations unavailable. 432 and row scripts exist behind missing dependencies |
| Private history | Generic storage, script layout, colours, split and feedback exist. 69/6 dropped. No private decoder, duplicate ring, arrival or authoritative echo integration |
| Composition | Packed prompt and keyboard partially usable. No 3609, 5009, browser private send or native bridge writer. No evidence for separate arbitrary recipient UI |
| Preferences | 49/21/66 working transport. Private varbit inconsistent. Client display and server enforcement separate |
| Shared consumers | Friend dot priority implemented but data inaccessible and predicate incomplete. Menu scripts present, broken at relation tests. Preserve team/channel/clan fallbacks |

Keep one authoritative server relation and preference state per account and
one ordered **client view per login**. Extend the existing client contact
owner into that view. Replace its data source with native deltas. CS2,
actor predicates, history and minimap must share it. Do not keep JSON
snapshots alongside native state, or poll either list per tick. Respect
the [public dispatch ordering](../reference/browser-social.md#current-ownership).

## Gates for every item

Each letter below is a separately verified responsibility. Inherit these
gates, the named stage's probes and the preceding item's acceptance before
starting the next letter. At each stop update the single checkpoint and
publish only that responsibility. Continue only within the authorized stage.

1. Follow [AGENTS.md](../../AGENTS.md) independently. Fetch, preserve concurrent
   work, read the index, relevant documents, component READMEs and starting
   file in full. Recheck the current archive and packed data, refresh TSPS
   main and record its SHA, verify pinned OpenRune and rsprox. Search the
   entire repo for direct state, aliases, parallel gameplay, registrations,
   events, scripts, tests and teardown. Record the map before changing code.
2. Revisit the responsible server operation every time. Fix a demonstrated
   server defect there with both clients covered. Preserve distinct policies
   and timings. Keep gameplay in content, operations in API, shared execution
   in engine. Move all equivalent callers and remove replaced paths and stale
   fixtures in the same verified change. Search again. Add no second service,
   hardcoded panel, HTML prompt, private timer loop or channel implementation.
3. Preserve revision 243, packed 2796 readers, automatic world preparation,
   JSON saves, login and tick order, native gameplay, renderer optimizations,
   attribution and overhead A–C. Preserve `7ef6e808ef87b9325f3108102916427704009fe8`
   and the **complete revision-matched `data/osrs-dumps` tree** including all
   names, aliases, ID mappings and metadata such as `varp.sym` long markers.
   Use those symbols at runtime and packed content for shipped properties.
   No cache migration, benchmark project, combat, sailing, clan or friends
   chat channel work here.
4. Add failing fixtures first. Exercise the real registration and lifecycle,
   including malformed and interrupted paths. Run [focused controls](../evidence/browser-social.md#automated-regression-baseline)
   and `python -m tools.verify --full` with both cache variables, working
   Chromium, the full Python and Node suites and uninterrupted saved-account
   four-login sequence (first, Play, Escape, mobile). Confirm discovery,
   native and browser execution. Investigate skips, empty selections and
   failures. Never weaken timeouts, assertions or coverage.
5. Run the [live matrix](#live-matrix) for each affected responsibility.
   Compare the native client and actual WebGL behaviour, including visible
   results in game where applicable. Protocol probes can isolate an upstream
   item while a later UI is absent. Mark only the verified boundary complete.
   Keep parity open if either client cannot be verified at that boundary.
   Never treat a synthetic widget, missing sender or invisible line as success.
6. Compare bytes per change, idle tick allocations, JS redraws, queue depth,
   retained references after repeated logins and relevant server work on
   matched inputs. No list cloning per tick, full scene redraw for a badge,
   duplicated history or unbounded session retention. Use existing profiling
   controls. Preserve all earlier gains.
7. If evidence, policy, recovery or regression checks fail, leave the item
   open. Keep the last verified behaviour, discard partial updates and
   invalidate stale callbacks. Never roll back into a privacy leak or rewrite
   saves to conceal mismatches. Isolate changes so a forward fix or ordinary
   revert can restore the last safe boundary. Document the precise next check.
   Update the plan in place, reference, evidence and links. Verify diff and
   publish separately, fetch again, compare parent, tree and every file.

### Live matrix

Use isolated accounts A, B, C. A and C list B. B lists only C, later
ignores A. Rotate the roles across native and rendered browser clients.
Cover native → native, native → browser, browser → native and two rendered
browsers. Compare actual wire receipt, client state, script redraw and
feedback separately. Keep unrelated clients unchanged. Include cold and
returning login, death of a socket mid-action, same and different account
reconnect, stale slot reuse, concurrent sends, rapid edits and opposite
changes within a tick. Compare fixed, resizable and mobile transfers.
Replay world 0, local, other, positive-to-positive and Classic with controlled
native rows, record a real world transition separately if available. A
single-world test cannot close a multiworld claim.

## Stage 1 — Shared identity, authority and ordered state

**Very high · after Stage 0.** Native owners `Username` (`abj` and `aar.at`),
`FriendSystem` (`bp`), lists `rq/rb`, `TransmitTracker` (`pi`) and
`Client.processServerPackets` (`client.jz`). Compare TSPS `PlayerRelations`,
`FriendsChatManager`, `OsrsClient` subscriptions and OpenRune social handlers
and `CentralSocialClientPackets`. Use 162/429/432 and 925/123/127 as readers.

- [ ] **1A · Identity and account lifetime.** Start at `api/social/social.py`
  `SocialPlugin.startup` as above. Resolve current and previous names,
  own name, valid display and canonical keys consistently in add/delete,
  ignore, PM, presence and `is_visible_to`. Preserve save keys and displayed
  spelling. Replace ad hoc lower/casefold scans, migrate JS
  `web/rs/cs2/SocialSort.js` `cleanPlayerName` and equivalent consumers.
  Test identical and conflicting aliases, accents, #[], NBSP, icon prefixes,
  12/13 characters, 20-character logins, corrupt legacy entries and reconnect.
  Reject ambiguous delivery, retain unresolved save data and document any
  required owner decision. Stop when both clients agree on keys and no
  lookup can route to the wrong account.
- [ ] **1B · Server authorization and preference round trip.** Start at
  `api/social/social.py` `handle_message_private`. Trace `is_visible_to`,
  `handle_set_chatfiltersettings`, `SocialPersistence`, login varps, 113,
  184 and 924. Apply target mode and ignore before 69. Validate native 49
  alongside browser validation. Keep 21/66, 13674 and restored preference
  consistent before UI setup with one durable source. Remove unchecked
  sends, contradictory defaults and routine cleartext PM logging. Compare
  27/69/6/119 for On, Friends both directions, Off, ignored, self, offline,
  unknown, malformed and blank. Verify no prohibited bytes reach the
  recipient and 924/relogin never relaxes Off. Resolve sender-list and
  ignored-echo policy explicitly before changing either. Failed writes must
  not leave a permissive fallback. Stop before presence publication.
- [ ] **1C · Presence and list protocol.** Start at `api/social/social.py`
  `send_social_login`. Migrate add, delete, mode, ignore, both login
  directions and logout to consistent per-viewer visibility. Preserve
  boarding semantics and decide ignored presence with evidence. Replace
  unconditional world broadcasts, fabricated initial offline changes and
  `_send_full_ignore_snapshot`. Use `net/social_codecs.py` `friends` and
  `ignores`, authoritative 74/66/29/121 login, delta 29 and incremental
  121 including kind 4 as appropriate. Preserve ready ordering and failed
  observer cleanup. Verify offline/reveal/retract, rapid changes, empty
  refresh, simultaneous logins and disconnect without revealing a hidden
  transition. Bound work to affected watchers on changes. Stop at matching
  native and gateway input with no false startup notices.
- [ ] **1D · Browser view and transmit.** Start at `net/browser_server.py`
  `relay_ticks` through `NativeClientR243.receive`, `decodeServerPacket`,
  `handleGameMessage`, `OsrsClient.applyServerPacket` and `handleInboundUi`.
  Parse 74/29/121 completely, including optional bytes, previous alias
  collisions, world changes, rank, flags and removals. Reject truncation
  atomically. Replace `chatContacts` projection, tuple construction,
  `setChatContacts` copies and disconnected arrays together. Expose one
  indexed view to `SocialOps` 3609/3623, `ChatOps`, public receipt,
  `PlayerEcs` and minimap. Maintain wire order before dependent speech
  without delaying pre-copy attachment. Add 1420/2420 delivery through
  `web/game/TransmitCycles.js` `createTransmitCycles` and
  `WidgetTransmitProcessor.processWidgetTransmits`. Coalesce by cycle and
  guard remount and work queued during dispatch. Keep transferred roots,
  reset on new login and abort late work. Test injected readiness vectors,
  alternating list/speech in one tick, no-op ticks, hidden tab, malformed
  rows and account switch. Stop after trace-equivalent state, invalidation
  and overhead regression checks. Exercise 3600/3621 against the new
  owner in fixtures. Publish nonempty counts to live scripts together
  with the corresponding row and sort operations in 2A and 4A. Exposing
  3600 alone breaks 125 at 3628 on every populated redraw. **No Stage 2 UI work.**


## Stage 2 — Friends panel, worlds, sorting and notices

**High · after 1D.** Compare `Friend.compareToFriend` (`rv.ao`),
`FriendContainer.decode` (`rq.ap`), `FriendSystem` (`bp.ay`), `rf.bq`,
TSPS `SocialSort`, `ClientOps` and `FriendLoginUpdates` and OpenRune
`writeCentralFriendPresence`. Retain 29 order and 429 mount.

- [ ] **2A · Read and sort.** Start `web/rs/cs2/handlers/SocialOps.js`
  `registerSocialOps`. Complete 3600–03, 3628–39 and 3656 as required by
  123/125/631, 1669/1670 and shared 1664. Replace the zero fallback,
  bind current/previous, world, rank, order, flags and stable ties. Keep
  user order in the session and widget scroll in the appropriate varcs.
  Correct `registerClientOps` 3318 against actual session world. Check
  every MAP_WORLD consumer before removing 301. Compare empty, loading,
  full, renamed and mixed-world lists on both clients including every
  header direction, previous-name hover and hidden changes. Sort on change,
  skip stale rows after transfer. Stop at identical rows and selection.
- [ ] **2B · Notices.** Start `web/game/OsrsClient.js` `applyServerPacket`.
  Feed committed 29 changes into one per-session pending deque. Drain
  through existing client cycles → type 5 → 663/84/89, 90/91 and 4487.
  Keep wall-clock seconds separate from display cycles. Test first online,
  opposite changes, repeated hops, rename, removal, strict 5/6-second
  boundary and 499/500 cycles. No pending work after logout, busy polling
  or second server-generated notice. Stop before edits.

## Stage 3 — Friend mutations

**High · after 2B.** Compare `FriendSystem.addFriend/removeFriend`
(`bp.fy/ai`), `rf.bq`, TSPS `SocialOps`, `sendFriendsChatAction`,
`handleRelationAction` and OpenRune friend handlers.

- [ ] **3A · Server edits.** Start `api/social/social.py` `handle_friendlist_add`
  and pair deletion. Validate 88/70 and account existence after canonical
  lookup, enforce self, duplicate, conflict and real membership limits.
  Preserve JSON order, 29, 119 and authorized presence changes. Replace
  permissive insert and ambiguous delete. Test direct invalid requests,
  aliases, missing offline account vs known offline, capacity edges, rapid
  add/delete and save failure. Avoid scanning save files every tick. Stop
  when invalid requests cannot mutate either account.
- [ ] **3B · Browser edits.** Start `web/rs/cs2/handlers/SocialOps.js`
  `registerSocialOps` 3605/06 → outgoing `inventoryChat.js` →
  `net/browser_server.py` `relay_input` → `net/native_client_r243.py`
  beside `set_chat_filter_settings`. Bind all prompt and row callers
  (429, 162, 103/104, 112, 681, 126) through one validated action each.
  Never use a generic raw-packet bridge. Add waits for 29, remove locally
  first with authoritative recovery on rejection or lost connection. Exercise
  row and typed names, failed submit, double Enter and remount. No retained
  pending operation or silent divergent delete. Stop before ignore UI.

## Stage 4 — Ignore panel and suppression

**High · after 3B.** Compare `IgnoreList.decode` (`rb.at`), `FriendSystem`
(`bp.ad/aa`), `Client.invalidateIgnoreds` (`hz.gc`), public `cf.ay`,
TSPS `FriendsList.plugin.js`, `showPanel` and `restorePanel` and OpenRune
ignore handlers. Retain the established native delta path.

- [ ] **4A · Switch and rows.** Start `net/browser_widget_actions.py`
  `BrowserWidgetActions.allows_action`. Follow `GameframeLoader.__init__`,
  server button registration and mounted flags through 36, 1/77/79, 46
  and 83/90. Implement only granted 429:1 ↔ 432:1 and evidenced stone
  actions, 6516 restoration, 127/129/630, 1653/1654 and 3621–23/3640–43.
  Reuse one pane and sort view. Exercise hidden tabs, forged slot and op,
  transfer, logout and stale close. Reject stale actions without replacing
  the valid pane. Stop at one correct mount with ordered alias rows.
- [ ] **4B · Mutations.** Start `api/social/social.py` `handle_ignorelist_add`,
  pair delete with browser 3607/08, 48/89, 121 and 119. Migrate 105/106,
  112/681 and 130 to the Stage 3 validated path. Repeat the 3A/3B boundary
  cases with ignore limits. Check both lists remain ready, local delete
  plus server kind 4 sends no second request and stale omissions cannot
  resurrect entries. Restore from authority on failure. No invented TTL.
- [ ] **4C · Filtering.** Start `web/game/OsrsClient.js` `applyServerPacket`.
  Distinguish 32 public, 119 named feedback, 69 private eligibility and
  surviving history. Replace unconditional and stale name checks with
  packet-specific tests. Use 925/663 and 84/89 to redraw only affected
  consumers. Compare ordinary, staff, ignored, hidden, local, filtered,
  unignored and same-tick reorder cases, including 150-cycle overhead.
  Verify the server refuses forbidden 69 separately. Stop at public and
  history parity, reserving actual browser 69 receipt for Stage 5.

## Stage 5 — Private receipt, echoes and history

**High · after 4C.** Compare `Client.processServerPackets` (`client.jz`),
`Messages.addChatMessage` (`bq.ao`), `Interpreter.handleChatOpcode`
(`kb.bi`), TSPS chat subscription and OpenRune `writeCentralPrivateMessage`
and `MessagePrivateHandler`.

- [ ] **5A · Delivery.** Start `net/browser_server.py` `relay_ticks` at
  `_UI_PACKET_TYPES`. Route 69/6 once in order through
  `web/network/packet/ServerBinaryDecoder.js` `decodeServerPacket` and
  `handleInboundUi`. Keep one authoritative H decode, verify table 10/1
  and reuse proven CP1252 handling. If decoding natively in the browser,
  verify lazy table readiness, bounded buffering and unload. Do not reuse
  the audio codebook. Resolve crown provenance and counter lifetime on
  the server. Implement accepted-only 100-slot ring, area and ignore gates,
  separate echo and single normalization. Compare exact injected vectors,
  zero key, equal counters on two worlds, wrap, 101 messages, malformed
  smart, truncated text, icons and reconnect. Preserve order through pending
  loads, never leak rejected text, clear IDs on session change. Stop at
  verified events including controlled 6 before browser sending exists.
- [ ] **5B · History and display.** Start `web/rs/cs2/ChatHistory.js`
  `ChatHistoryStore.addMessage` and `handlers/ChatOps.js` `pushHistory`.
  Correct UID start, neighbour order, stack shapes, reserved values and
  relationship invalidation. Preserve bounded storage and existing public
  commands. Resolve timestamp compatibility consumers 876/4649/4742
  before removing any extensions. Exercise 162/163, 925/926, 663/553,
  84/89/90/91, 192/180 and 5030/31. Compare 3/5/6/7, mixed same-cycle
  lines, clearing, expiry, resize, split, opaque, transparent, notifications
  and scrolling. Stop at matching history, reply target, alerts and visible
  text without synthetic insertion for incoming PMs.

## Stage 6 — Composition, sending and replies

**High · after 5B.** Compare `Interpreter.handleChatOpcode` (`kb.bi`),
`jx.bf`, TSPS `sendPrivateMessage`, `WidgetInputController` and OpenRune
`MessagePrivateHandler`. Preserve draft ownership in packed scripts.

- [ ] **6A · Send.** Start `web/rs/cs2/handlers/ChatOps.js` `registerChatOps`.
  Wire 5009 via the existing socket and native writer, 49 before 27 when
  required, 69/6 only from server, 119 on supported failures. Reuse one
  game Huffman codec and the Stage 1 policy. Exercise 429 → 126 → 107,
  162:44 → 112/74 → 681, offline, restricted, private Off and rapid sends.
  Verify exact bytes for CP1252 extensions, punctuation, angle brackets,
  literal command/colour prefixes, blank, unsupported characters, NUL,
  79/80/81 and codec smart boundaries independently. No public fallback,
  optimistic echo, replay after reconnect or stale recipient. Stop at all
  four live directions with each permitted line appearing once.
- [ ] **6B · Input and reply.** Start `web/game/widgets/input/widgetKeyboardInput.js`
  `processWidgetKeyboardInput` and `ChatKeyboard.restore`. Cover 73/80,
  621:76, 356, 3609, 107/677/927, 299, 2157/2158, 86/7822 and 88.
  Use the verified Escape route, offline feedback and 50-cycle throttle.
  Test tied PM and echo, name change, reply after deletion, Escape before
  Enter, backspace, paste, modal interruption, settings search, mobile
  keyboard, layout transfer, delayed script and logout. Preserve public
  draft, remove conflicting key capture, release every listener exactly
  once. Stop with no stale send or double ownership.

## Stage 7 — Settings and privacy integration

**Medium to high · after 6B.** Start `content/interfaces/settings_plugin.py`
`SettingsPlugin.startup`. Compare native `kb.bi`, TSPS `setChatFilters`,
`restoreChatFilters` and OpenRune `SetChatFilterSettingsHandler`.

- [ ] **7A · Preferences.** Trace 116/134, 162/163, 175/184/185/552,
  3984/3985, 4487, varps, 5000/01/05/5016, 49/21/66 and 924. Complete
  verified public, trade, split, hide, notices and colour controls. Reuse
  Stage 1 restoration and world-local settings. Retire shadow defaults.
  Compare restart, prior saves, invalid mode, failed save, mobile and desktop
  settings. No repeated write or setup feedback loop. Stop at identical
  saved and displayed state for supported controls.
- [ ] **7B · Policy regression.** Start `api/social/social.py`
  `handle_set_chatfiltersettings`. Reconcile every live settings caller
  against 1B/1C, including eligibility after 681, edits, rapid toggles,
  initial login and logout. Compare per-viewer 29, 69, 6 and 119 and
  absence of hidden traffic. Check public and trade display independently.
  Stop when no stale viewer cache, duplicate broadcast or privacy downgrade
  survives the live matrix.

## Stage 8 — Menus, minimap and other consumers

**Medium to high · after 7B.** Compare `Player.checkIsFriend` (`cz.ag`),
`Client.drawPlayerDots` (`client.zx`), `rf.bq`, TSPS `minimapMarkers.ts`
and relation actions with the Stage 1 server visibility and OpenRune presence.

- [ ] **8A · Operations.** Start `net/browser_widget_actions.py`
  `BrowserWidgetActions.allows_action` and track local operations before
  server admission. Verify all packed callers of 3605–09/3623, row reveal,
  Message, add, delete, ignore, report boundaries, selection and long press
  across 429/432, 162/163, 86/7822/88 and 109. Migrate remaining direct
  readers to the shared predicates. Confirm one intended packet or local
  effect, none for stale/forged operations. Keep channel and hop handoffs
  separate. Preserve the explicitly open instance Friends option and
  unavailable house visits as [separate policies](../reference/browser-social.md#server-policy-and-failures).
  Stop at matching labels, targets, permissions and effects.
- [ ] **8B · Identification.** Start `web/widgets/gl/widgetsGl/renderWidgetTree.js`
  `drawMinimapDots`. Consume the online predicate from 29 in actors and
  minimap. Remove redundant per-draw name sets. Compare frame 3 against
  4/5/6/2, ignored, offline, hidden, floor, equipment, deck, alias, slot
  reuse and remount. Keep GPU projection and caches. Check existing 7/94,
  1664 and other mounted consumers for invalidation only. Stop after matched
  visual controls and unchanged unrelated gameplay.

## Stage 9 — Consolidation and parity

**High · after 8B.** Start `web/game/OsrsClientApp.js` `handleGameMessage`
and `closeSession`. Follow `resetSession`, `resetWidgetSession`, native
`FriendSystem.clear` (`bp.as`), TSPS teardown and OpenRune session checks.

- [ ] **9A · Lifetime and removal.** Search every caller and test against the
  [wire and stack tables](../reference/browser-social.md#wire-contract).
  Remove any remaining obsolete projection, stub, alias scan, duplicate
  registration or test-only fallback with its replacements verified.
  Alternate accounts and roots with delayed work. Assert bounded history,
  ring, pending notices and listener counts, zero retained private text,
  old IDs or old views after logout and no idle social snapshots.
- [ ] **9B · Final comparison.** Start `api/social/social.py`
  `SocialPlugin.startup`. Replay every stage's fixtures and full live matrix
  against the verified client and cache, including UI transfers, saved state,
  privacy failures and overhead controls. Record deliberate server choices,
  unsupported external dependencies and manual evidence separately. Leave
  unverified claims open. Retire this plan and update the index only after
  complete acceptance. Stop without beginning adjacent features.

## Stage 1 continuation prompt

```text
Implement Stage 1 only of docs/plans/browser-social.md on rev243_pure_python.
Follow AGENTS.md independently for 1A–1D. Start with api/social/social.py
SocialPlugin.startup and the linked evidence. Preserve concurrent changes,
overhead A–C and the complete revision-matched osrs-dumps symbolic tree
including aliases, ID mappings and metadata under 7ef6e808. Verify both
clients, full suites, four logins and live multi-account controls. Update
the checkpoint, push and verify each responsibility separately. Keep
unresolved policy or parity gates open. Stop before Stage 2.
```
