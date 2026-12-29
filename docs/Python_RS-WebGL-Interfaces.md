# WebGL interfaces and input

Revision 243 · OpenRS2 cache 2796. Numbers such as `378:72` identify a group and a child.
A dynamic row has a separate slot. See [component names](../api/config/refs.py)
and [cache symbols](../data/osrs-dumps/symbols/component.sym).

Start with [login and restoration](#login-and-restoration) for a missing frame,
[widget lifetime](#widget-lifetime) for a stale draw and
[action dispatch](#action-dispatch) for a click with no effect.
[Tabs](#resizable-tabs), [transactions](#bank-and-other-transactions),
[production](#dialogues-and-production) and [sailing](#sailing-interfaces)
distinguish verified operations from gaps. The [scene plan](Python_RS-WebGL-Scene-Performance-Plan.md)
owns future rendering work.

## Reference and evidence

Follow the [reference order](../AGENTS.md#client-and-rendering-references).
In `r243.zip` start with `named/src/`, check `named/mapping/methods.tsv` and confirm in `direct/`.
Use the original injected JAR for ambiguities. Useful verified entry points are

| Readable method | Original path and behaviour |
|---|---|
| `WidgetDefinition.loadInterfaceInternal` | `lm.gc(Llm;II)Z` selects `Widget.decodeIf3` (`lw.aj`) for a leading 0xff, otherwise `Widget.decodeIf1` (`lw.ax`). |
| `WidgetInteractionHandler.openSubInterface` | `pb.at(IIILwx;Lqe;I)Lpg;` inserts the node, resets animations, clears continuation, sizes children, calls `pb.au` for load listeners and signals root subchange. |
| `WidgetEventHandler.widgetDefaultMenuAction` → `Client.widgetDefaultMenuAction` | `dp.ax` → `lt.fh(IIIILjava/lang/String;I)V` splits sub-operation and operation, runs onOp, then checks content and operation permission before sending. |

For the browser comparison use [TSPS 5e4483b8609057858bface0d4009ccfe9373c7be](https://github.com/RSPSApp/tsps/tree/5e4483b8609057858bface0d4009ccfe9373c7be/client).
Compare `game/OsrsClient.ts`, `widgets/WidgetManager.ts`, `game/widgets/WidgetActionRouter.ts`
and `WidgetTransmitProcessor.ts`. The [plugins](https://github.com/RSPSApp/tsps/tree/5e4483b8609057858bface0d4009ccfe9373c7be/server/plugins)
provide comparison cases for Welcome, shop, bank and sailing. For server-side button and pause dispatch see
[OpenRune](https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338)
`If3ButtonHandler`, `ResumePauseButtonHandler` and `SkillingMenu`. Python_RS owns the live routes below.

### Cache decode boundaries

The [browser loader](../web/widgets/WidgetLoader.js) reads index 3 and decodes every file before
returning a group. Reproduce with `OsrsClient.initCache` as in the
[Welcome test](../tests/test_web_cs2_welcome.py), then call
`await client.widgetManager.loader.loadWidgetGroup(groupId)` separately for each group.
Inspect the raw files via `await factory.createIndex(3).getArchive(groupId)` using the
same `Dat2CacheLoaderFactory` as the client. A successful decode
only establishes that the definition can load. The following failures precede layout or clicks.

| Group | Cache 2796 result | Consequence |
|---|---|---|
| Tanning 324 | All 156 files use IF1. The first rejection is 324:0 (21233664). | The browser requires 0xff. Both the verified client and TSPS `widgets/WidgetLoader.ts` also have an IF1 path. |
| Tele Other 326 | All 115 files use IF1. The first rejection is 326:0 (21364736). | The server accepts validated replies, but a normal browser offer cannot load. |
| Portal nexus configuration 19 | Of 47 IF3 files, type 6 at 19:19 (1245203) fails the final byte-count check. | Compare the raw field boundaries with `lw.aj` before attributing the mismatch. Teleport picker 17 decodes independently. |

## Login and restoration

1. [Native login](../engine/process/player_login_process.py) supplies gameframe mounts, permissions,
   stats, inventory, energy, varps and scripts. [Browser login](../net/browser_server.py) checks
   [`should_show`](../content/interfaces/welcome_screen.py). New accounts, mobile, listed Wilderness
   coordinates on the matching plane and a resumed Fight Cave bypass Welcome. Native logins keep their own bootstrap.
2. On the first native tick `show_welcome_screen` saves the previous root, opens 378, grants Play
   and banner op 1, sets text at 378:6 and sends `1207(781, 1104, "Play", 0, 0)`.
   The [app](../web/game/OsrsClientApp.js) waits for the world to be ready, masks its image and
   presents the widget overlay. Preparing maps continues. No minimap click target should leak through.
3. Cache 2796 has 85 IF3 files in 378. Root 0 runs 312, including 4729, 1188 and key setup 2350.
   Play 72 uses hover 2810 and op 489, label 77. Check last-login and inbox varps 261/1781,
   timer 4220, sound 2266 and banner 76 replacing the spinner. Script 1207 takes four integer
   arguments and one object. Check an intentionally delayed root followed by text, masks and scripts.
4. While pending, `relay_input` only accepts op 1 on Play 72, Escape 3 or banner 76.
   [Player input](../engine/process/player_input_process.py) calls `play`, which requires
   root 378 and slot −1, consumes the saved root once and restores overlays, modals, gameframe
   flags and recorded event ranges. All three paths publish Play. Duplicate clicks cannot replay it.
5. `updateWidgetsOverlay` waits for root 161 and both chat mounts (162 at 161:96 and 163 at 161:93)
   before revealing the same scene. Retain prepared groups, rerun open listeners and initial transmits,
   and publish the completed frame without flashing Welcome or the title. On logout discard pending work.

## Widget lifetime

- [`relay_ticks`](../net/browser_server.py) groups contiguous moves with a top-level change.
  Only a fade overlay 174 immediately followed by script 948 becomes a scoped post-script.
  [Sailing fades](../api/sailing/sailing_ui_helpers.py) use this path. Script 917 and unrelated
  `run_script` commands stay independent. Do not infer general script lists from native packet adjacency.
- [Decoder](../web/network/packet/ServerBinaryDecoder.js) → [inbound UI](../web/network/serverConnection/handlers/inboundUi.js)
  → [`OsrsClient.handleWidgetPayload`](../web/game/OsrsClient.js) serializes widget work during
  JS5 reads. `mountSubInterface` checks the current root, target, group and mount after awaits.
  Apply supplied varps and varbits, parent-scoped pre-scripts, the mount, post-scripts,
  initial var transmit, hidden components and key preparation in order.
- [`WidgetManager`](../web/widgets/WidgetManager.js) lays out before onLoad, again before resize
  and before subchange. Dynamic children precede static siblings in listener traversal.
  A transferred subtree retains nested mounts, flags and state. Resize changed dimensions without
  replaying onLoad. Same-group replacement can reuse an instance. Close removes descendants and
  flags, releases continuations and invalidates suspended loads. Session reset also invalidates queued scripts.
- The [script loader](../web/game/cs2/ClientScriptLoader.js) holds 1,024 scripts. The widget loader
  caches 128 decoded groups. Prepared scripts can outlive eviction with their group. Resolve INVOKEs
  and identifiable constant or local widget operands including CC_DELETEALL before synchronous execution.
  Lookup-only groups such as 896 for script 7572 have no active timers. Computed IDs may escape this scan.
- [Transmits](../web/game/widgets/WidgetTransmitProcessor.js) use individual cursors over 32 changes.
  Hidden widgets catch up on reveal. After more than 32 changes the full interval is unknown.
  Initial var listeners consume the current count. Deduplicate inventory refreshes across var handlers.
  `flushWidgetEvents` processes transmits, timers and queued events on the client loop. Check identity
  and visibility after suspension. A held scene delays fade timing and closure.
- Welcome can tick independently. A fresh gameframe waits for a child, while a transferred frame can
  tick immediately. The [overlay](../web/ui/devoverlay/WidgetsOverlay.js) holds paint and hit regions
  together while mounts and initial modal layout settle. Keep clipped hits, menus, drag rendering,
  logical UI scale and pointer capture consistent across partial redraw, resize and replacement.

## Action dispatch

Follow [primary action](../web/game/widgets/input/widgetPrimaryAction.js) →
[router](../web/game/widgets/WidgetActionRouter.js) → [widget messages](../web/network/serverConnection/outgoing/widgets.js)
→ `relay_input` → [`BrowserWidgetActions`](../net/browser_widget_actions.py)
→ [native client](../net/native_client_r243.py) → `PlayerInputProcess` → [registered handlers](../api/script/script_dsl.py).
A local listener may finish with no packet. Compare the active parent, granted operation, dynamic slot,
item, listener arguments and current server registration. Configured handlers precede item handlers and plain buttons.
After an asynchronous redraw a matching replacement child can continue under the same parent.
A changed menu, listener, item, quantity or reopened parent must cancel a stale action.

| Revision 243 boundary | Required distinction |
|---|---|
| `IF_OPENTOP` 114, `IF_OPENSUB` 1, `IF_MOVESUB` 77, `IF_CLOSESUB` 79 | Top uses `p2_alt3`. Sub carries group, packed destination and transformed mount type. Move sends destination before source. |
| `IF_SETTEXT` 100, `RUNCLIENTSCRIPT` 86, varps 83/90/111/73 | Packed big-endian UID and terminated text. Preserve script descriptor and argument order. Keep small, large, long and reset distinct. |
| `IF_SETEVENTS_V2` 46 | Low word `p4_alt2`, start `p2_alt2`, little-endian UID, end `p2_alt1`, little-endian high word. [Widget flags](../web/widgets/WidgetFlags.js) combine ten legacy bits with up to 32 operation bits. Target bits cannot grant Examine 11. |
| `IF_BUTTONX` 36, `IF_SUBOP` 82 | UID, slot, object, op. Both shorts use 65535 for absent. Sub-op appends the zero-based row, while CS2 sees one-based rows. Keep sparse indices. |
| `IF_BUTTOND` 14, `IF_BUTTONT` 95 | Drag and item targeting have distinct 16-byte layouts. Snapshot both endpoints before release scripts. Revalidate at native dispatch. |
| `RESUME_PAUSEBUTTON` 12, `RESUME_P_COUNTDIALOG` 58, `CLOSE_MODAL` 7 | Validate the mounted continuation or original count prompt. Closing a modal differs from the Welcome shortcut. |

Check [wire IDs](../net/protocol_defs_r243.py), [payloads](../net/interface_output.py),
[codecs](../net/interface_codecs.py) and [script encoding](../net/script_codecs.py).
`_UI_PACKET_TYPES` forwards objects, animation, normal NPC and player heads, text, visibility
and event ranges. There is no generic forwarding there for model V2, active NPC head, angle,
position, colour, rotate speed or scroll position. Establish an actual producer and failing consumer
before proposing a change. Script setters and native packets have different paths.

## Resizable tabs

Root 161 uses script 901, display enum 1130 and pane, stone, icon and label enums
1137/1138/1139/1141. Check 161:34 → 97, backing 38–41 and 57, rows 42/58 and container 73.
The 903 subchange path updates available tabs. Selection through 914, 71 and 916 changes varc 171.
Script 1213 handles side modals. For each row, change state while hidden, reopen and check
the displayed value, selection, operation mask and actual effect. One pane and one stone should be active.

| Tab | Stone / icon / pane | Group | Current support and boundary |
|---|---|---|---|
| Combat | 59 / 66 / 76 | 593, 201 | Stance, retaliation, special bars and autocast have routes. See [combat controls](#combat-and-inventory). |
| Skills | 60 / 67 / 77 | 320 | Reopen after Attack XP 1154 and current level 15. Expect base 10 and current 15. Recheck tooltip text. [Guide](../content/interfaces/skill_guides.py) op 2 and close 860:4 have native handlers but no matching browser route. Check `skill_guide_v2_init` and navigation after entry. |
| Journal | 61 / 68 / 78 | 629 | [Current page](../content/interfaces/journal_tab.py) at 629:43 follows the saved varbit. Summary 712:3 rows 3/4 open Quests 399 and Tasks 259. The quest list has grants but quest detail actions still need a receiver and browser validation. |
| Inventory | 62 / 69 / 79 | 149 | Reorder, use, submenus, Shift and destroy prompts have coverage. Check each item-specific operation separately. |
| Equipment | 63 / 70 / 80 | 387 | [Equipment](../content/interfaces/equipment_tab.py) handles worn slots, stats 84:10–20 and side 85:0 with a live pair. Price and death panels have narrower support below. |
| Prayer | 64 / 71 / 81 | 541 | [Prayers](../content/interfaces/prayer_plugin.py), filtering, quick selection, point drain and depletion have tests. Check visual level and point changes across layouts. |
| Magic | 65 / 72 / 82 | 218 | Registered self-casts and validated destination ops are supported. [Filters](../content/interfaces/spellbook_filter.py) use dynamic slots while the spellbook branch requires slot −1. Recheck filter clicks, book changes, availability and targeting separately. |
| Chat Channel | 43 / 50 / 83 | 7 | Direct mount. TSPS's 707:7 shell is a comparison only. Live channel switching, members and transport remain open. |
| Account | 44 / 51 / 84 | 109 | Mount and selection tested. Verify account-specific data and actions separately from Journal Summary. |
| Friends | 45 / 52 / 85 | 429 | Friend and ignore snapshots, online status and mutations lack a demonstrated live path. |
| Logout | 46 / 53 / 86 | 182 | [Logout](../content/interfaces/logout_tab.py) and switcher open, close and logout are exercised. Actual world selection and hopping remain separate. |
| Settings | 47 / 54 / 87 | 116 | Side buttons, volume, settings catalog and modal controls have coverage. Check persistence per option. |
| Emotes | 48 / 55 / 88 | 216 | [Native emotes](../content/interfaces/emotes.py) set unlock variables and grant ops 1–3 for slots 0–55. Missing sequences and browser grid dispatch remain open. |
| Music | 49 / 56 / 89 | 239 | [Jukebox](../content/interfaces/music_plugin.py) routes selection and mode changes. The login test exercises shuffle, skip, single and 239:11 slots 810/3 → rows 7073/2513. Check unlock progression, remaining menu operations and audible output separately. |

The [four-login fixture](../tests/test_web_welcome_login.py) clicks all fourteen stones.
Check repeated Music selection, Escape to Inventory, closing the side modal and Skills remount.
Journal row replacement must preserve script 1601 only for the same operation and parent.
For logout, 182:8 during combat produces a refusal. Use 182:3 → 69:5, reopen,
then 69:25 after the 16-tick window. Verify the actual widget IDs, one logout, cleared
root and return to title. The fixture rejects a generic logout request for these controls.

### Combat and inventory

- [Combat tab](../content/interfaces/combat_tab.py) and [cache checks](../tests/test_web_combat_options.py)
  cover 7592/7593/7603, worn inventory 94 and weapon table 78. Base levels derive from XP.
  Check combat level at 593:4 against varc 52 and varbit 13027. For specials compare
  scripts 327/187/189, enum 906, slots 3/5, varps 300/301 and 593:41/57/67.
  The [Rondache](../content/combat/specials/rondache.py) uses the single or offhand bar.
  Check prevented damage after protection and before the HP cap, varbit 16438 capped at 20,
  melee reach and a live target, consumption from 10 charges, sequence 15108, effect 4422
  and next-tick damage without changing the main-hand arm state, energy or normal delay.
- Autocast 593:23/28 replaces 593 with 201. Script 235 invokes 2098. Check selector 664,
  enum 1986 and 201:1 slots 0–58. Cancel preserves the prior spell. Verify acceptance,
  restoration of 593, mode 4 when active (varp 108) and clearing on melee selection.
- Backpack 93 feeds 149:0. Scripts 6007/6010/6011 create and refresh 28 slots.
  Check count variants, notes and selected outline 2. Drag 6063/6013 should show empty slots
  and one half-opacity item, preserve a short click, cancel outside and reconcile predictions
  with authoritative snapshots. Keep source and destination item IDs through release.
- Check Use on the source to cancel, Knife on Logs for one production prompt and item use on
  [world targets](#world-input). Script 7431 reads 11556 from 1055 for Shift (3117).
  Keep original ops for Drop 7 and Druid pouch Fill 6. Recheck rapid Shift release on shark 385,
  where a previous isolated click sent no packet. Script 7779 submenus must keep sparse rows,
  flip away from the right edge and reject replaced inventory. See [inventory tests](../tests/test_web_inventory.py).

### Settings and scaling

[Settings](../content/interfaces/settings_plugin.py) opens 134 from 116:32. Resizable hosts
161:18 and 164:18 let timer 3831 → 3832 measure the viewport, unlike the 512 × 334 main modal.
Fixed mode uses 548:41. Check 134:1 → 3826 → 3827 → 3840, categories 24, search 11,
rows 20 and dropdown 29. The browser sends the catalog before opening, including struct 4452
in Chat enum 1561 at slot 62. Release search on category change or close.

- Slider releases are wired. CS2 2929 → `sendIfTriggerOpLocal` → `allows_trigger` requires
  the mounted side panel or modal and trigger grant. Native handlers check the script identifier,
  argument count and control. Test side volume, mute/restore, wrong-row rejection and saved values.
  Custom colour selection and full key remapping still need end-to-end evidence.
- [Device settings](../web/game/settings/allSettingsClient.js) include FPS, view distance,
  fullscreen and AFK timeout. Check 626 and 3217 for ranges, scripts 2791, 3861 → 3966 → 5193,
  6073 and 7881. Verify only the distance slider persists that choice. Option 27 changes
  logical scale. Map pointer, clipping, hit regions and menus through the same scale, preserving 765 × 503.
- Earlier cache-2796 controls measured 512 × 632 at 1280 × 800 and 512 × 452 at 1280 × 620,
  capped at height 800. Check 208 modal hits under the original setup, 3054 at 150% and 3334 back
  to 100%. Compare gamma 0.8 → 0.5 on a bronze scimitar, minimap floor and world map square (50,50).
  Invalidate icon and model rasters, update worker palettes and reject stale tiles including instances.
  These observations leave hardware presentation and actual fullscreen permissions open.

## Chat and keyboard input

[Keyboard ownership](Interface-keyboard-input.md) covers draft preservation, scripts 2157/2158,
prompts and release by the last owner. Welcome replay must initialize both chat groups even
without new varps. Chatbox 162:0 runs 925, including 2418. Initial transmit 924 → 113
restores tab bindings (175). Group 163 can be needed for lookup before its mount.
Prepared key listeners should survive parsed-script eviction. Check ordinary typing and Backspace
without rebuilding the script graph for every key.

- Native `MESSAGE_GAME` 119, public observer updates at the corresponding player-info tick
  and CS2 MES feed [chat history](../web/rs/cs2/ChatHistory.js). Decode smart type, optional
  sender and CP1252 text. Transmit 663 queries 5031, uses 553/5030 and refreshes 84/89.
  Test Examine on tree 1278, a painted row after deferred refresh, filter state and logout clearing.
- With varbit 8119, script 73 → 5517 → 5008 sends formatted public text. Check
  `pattern1z:wave:Cache chat testX`, Backspace and Enter for type 0, colour 14 and effect 1.
  Commands use 5020, restore `::` and send `CLIENT_CHEAT` 91 before public Huffman encoding.
  Check quotes, `::pos` feedback and the guarded `::bank` branch.
- Capture input 162:58 separately from transparent, click-through history. Check signed wheel notches
  on 162:59 and scrollbar 162:560 (31 → 32–37), repeated arrows, track click 3109, thumb drag,
  first and last visible glyphs and world wheel outside. Suppress the browser context menu across
  title, world and widget surfaces. [Chromium tests](../tests/test_web_chat_cs2.py) cover input and repaint.
- The relay accepts public type 0. NPC overhead text and social CS2 queries do not establish
  player overhead chat, autochat, private, friends or clan messaging. Verify real snapshots, sender
  status and minimap colours with two accounts. These remain open.

## Bank and other transactions

[`open_bank`](../content/interfaces/bank/bank.py) resets note mode on a fresh writable open,
flushes state, mounts 12/15 and supplies capacity, grants and inventories 95/93/94. The tutorial
uses a read-only pair. Python_RS immediately trims a freed tab slot and sends one packed bank.
TSPS `Bank.layout` and `resolveDisplaySlot` translate a different representation. Preserve the
native slot through filtering, including 12:10 tabs, 12:12 items, 12:47/49 bulk deposits and 15:3 inventory.

- `accept_request` checks the current pair, inventory identity, mount and increasing request ID.
  Dynamic bank actions require both copies of the permission. Validate the current item, operation
  and registered pair again at dispatch. Bank drag uses [both endpoints](../web/network/serverConnection/outgoing/bank.js).
  Only supported inventory moves predict a swap. Use clicks for cross-pane transfers without a native drag handler.
- Scripts 108 and 4212 bind to the pending prompt. Opcode 3104 sends signed counts. Reject an old prompt
  after another action, replacement, logout or close. Verify dialog abort, Escape with varbit 4681,
  clipped blank content and closing during a suspended load. Request replay differs from two deliberate clicks.
- [Relay tests](../tests/test_web_bank.py) and [widget tests](../tests/test_web_bank.mjs)
  check replays, permissions, wrong sessions, read-only mode, stale items, drag snapshots and
  replacement. Preserve a tab rebuilt by its own listener (504) and confirmation after 1317.
  Setters 1110/2110 reset frames when the sequence changes.

### Bank regression fixtures

Earlier cache-2796 Chromium 149 software-rendered runs used isolated saves at Varrock west
booth 10583 (3186,3438). These observations provide reproducible controls beyond unit assertions.

| Case | Expected result under the recorded setup |
|---|---|
| Cold and repeated opens | First 995 slot at (175,79)–(211,111), Withdraw-1. No intermediate empty hit at y=220. Bank 100000 → 99999 → 100000 and backpack 50 → 51 → 50. Repeat after shop replacement and same-page relog. |
| Quantities | 1/5/10, X, remembered 123, All, All-but-1 and bulk deposit. Fresh X=23 run ended at 100049 banked and one carried. Nature rune Examine uses op 11. |
| Forms and capacity | Ten 1511 withdraw as 1512, deposit as logs. From 101 unnoted logs an empty backpack takes 28, leaving 73. Fill 792 to 800/800, refuse a new stack, clear to 8/800 and add one stack. Fresh open resets note mode. |
| Tabs and search | Swap, insert, new tab, reorder icons, collapse and withdraw 1513. Search `fire` on tab 0. The first matching item 554 still targets slot 7 and changes 200 → 199. |
| Confirmation | Toggle deposit controls. Placeholder 2347 → 13884 × 0, individual release and bulk 289:8. Incinerator leaves 561 until 12:55 child 9 confirms removal from bank slot 8 only. |
| Equipment and lifetime | Wield 4151, deposit worn and individually via 12:71. Compare all saved slots after logout, login and Play. Retain the pair through 161 → 164 → 161. |

Still unverified across all variants are looting bags, tab-heading drops, per-tab placeholder release,
metadata differences with the same item ID, potion transactions, individual side operations, toggles,
screen sizes and live close-during-load races. Slot and ID checks alone do not compare item metadata.

### Other storage and commerce

**Next transaction to check** — start at [`open_deposit_box`](../content/interfaces/bank/deposit_box.py).
Compare TSPS `BankDepositBooth.plugin.js`. Trace one backpack deposit, one worn deposit,
quantity X, cancel and a stale reply after close through both the relay and native handler.
Use the following distinctions when testing related controls.

| Interface | Evidence and remaining checks |
|---|---|
| Deposit box 192 | The group decodes. Native controls include grid 24, worn 30, carried 31, lock 34 and quantities 35–39. `allows_action` has no corresponding general route. [Native tests](../tests/test_deposit_box_interface.py) cannot establish browser dispatch. Check resync on changed slots. The native Empty containers handler at 192:32 only logs the request. |
| [Shared storage](../content/interfaces/bank/group_storage.py) 724:10/18 and 725:0 | Bank entry 12:125 is explicitly excluded. The separate pair lacks a browser action route. Verify eligibility, staged inventory, two accounts, save, back, rollback and release on close/disconnect against [transaction tests](../tests/test_group_storage_transactions.py). |
| [Slot locks](../content/interfaces/bank/slot_locks.py) 906:8/10/11 | Bank entry 12:141 is excluded. Check deposit entry 192:34, host popup, 7784, locked slots, ignore and extra options. Native grants alone cannot open the panel from WebGL. |
| [Tutorial](../content/interfaces/bank/bank_tutorial.py) 664:9/31/32 | `tutorial_open` requires a live read-only pair and matching highlight at 12:108. Page, pause, close and refusal to withdraw have relay tests. Still compare visual highlight placement and replacement. |
| [Exchange](../content/grand_exchange/grand_exchange.py) 465:6/7–14/23/24/26/30, 467:0, 383:2/3, 402:3/4 and 5+slot | Native offer, history and collection handlers exist. No matching general browser button route or offer status in the UI relay. Check search, price, amount, back, cancel and single collection independently from inventory updates. |
| [Item sets](../content/grand_exchange/item_sets.py) 451:2 and 430:0 | Native pack/unpack registered. Neither group has a dedicated browser dispatch path. Check both directions and original slots. |
| Guide prices 464:2/10/12 and 238:0, death 4:5–10/14–18 | Equipment launch buttons are routed. `open_prices` mounts a pair and `open_deathkeep` checks combat and opens a modal. Verify valuation, risk, actual containers and actions. |

## Dialogues and production

[Dialogue helpers](../api/player_output/dialogs.py) own chat 162:568, message 229:4,
NPC 231:2/5, player 217:2/5, choices 219:1 (58), destroy 584:1/3 (814) and skill selection
270:15. Consume one enabled reply per page. Close and release pending state before the callback.
The slot carries the skill quantity. Test 0, 1, 28, refusal of 29, recipe limits, protection,
replacement, walking and logout. [Modal reply tests](../tests/test_browser_modal_replies.py)
exercise actual cache output for 270:15 slot 1, and separate injected relay cases.
Configured picker input requires current modal data and takes priority over ordinary item handlers.

Portraits go from `_head_dialogue` through packet or CS2 setters to `WidgetManager.tickModelAnimations`,
[widget drawing](../web/widgets/gl/widgetsOverlayFactory.js), [NPC](../web/render/ChatheadFactory.js)
or [player](../web/render/PlayerChatheadFactory.js) head assembly and
[model rasterization](../web/ui/model/Model2DRenderer.js). Animate a copy using sequence
and chat frames. Redraw the current speaker after asynchronous loads. Preserve full helm,
colour changes, NPC transformations and a second design. Earlier Chromium checks used
the Zulrah priestess, Al Kharid toll guard, expressions 567/568, plain text and boxes 193/11
with no lingering portrait. [Head tests](../tests/chathead.test.mjs) cover replacement, timing,
skeletal animation, cleanup and reuse. Windows visual/performance checks and other animated models
remain separate.

| Surface | Where the current path reaches and what remains |
|---|---|
| [Smithing](../content/skills/smithing/smithing.py) 312:3–38 | Static op 1 with slot −1 is admitted on the owned main modal. Make 5 updates `makexcrafting`. Verify bar selection, highlight, product, quantity, interrupted production and exactly one consumption. |
| [Gold and silver](../content/skills/crafting/crafting.py) 446:60–64 and 6:32–36 | Both are production groups. Gold Make X tests clamp 40 to 28 and reject stale prompts. Exercise both rendered mould and material paths through the final recipe. |
| Tanning 324 | `_on_tanner_npc` emits item, name and price at 100/108/116 + index and binds 124/132/140/148 + index. Static input is eligible. Resolve the [decode failure](#cache-decode-boundaries) before testing cost, quantity and inventory in the browser. |
| [Tools](../content/skills/farming/leprechaun.py) 125:4–21, 126:1–12 | Native paired routes exist, but no matching WebGL action gate. Test quantities, noted variants, store, retrieve and Deposit-all. |
| [Construction](../content/skills/construction/construction.py) 212:4 and 458:2 | Both register modal selection with pause grants. A granted room test covers duplicate and protected replies. Verify keyboard and mouse selection, materials, leaving, preview cancellation and stale rows in the [house checks](Python_RS-Stage-3-Evidence.md#windows-and-in-game-checks-still-open). |
| [Portal nexus](../content/skills/construction/rooms/portal_nexus.py) | Picker 17:7/8/13/17 uses granted main-modal pauses. Compare key and mouse against the same filtered destinations, including alternate requirements. Configuration 19:14/15/17/27/35/36/44 has a decode failure and separate unsupported button and drag paths. Test confirm, cancel and stale destinations. |
| [Tele Other](../content/skills/magic/magic.py) 326:89/91/97/99 | Text updates and static button or pause validation are distinct from drawing. A synthetic confirmation tests protection and duplicate delivery. IF1 blocks live display. Verify acceptance, refusal, replacement and disappearing caster with two accounts. |

## Sailing interfaces

Compare `BoatShop.Sailing.js`, `Shipyard.Sailing.js` and `CargoHold.Sailing.js` with the
following owners. Keep the [gameplay acceptance cases](sailing-cache-reader-progress.md#5-client-acceptance-queue--pending-actual-revision-243-verification)
separate from UI evidence.

- [Shipyard](../content/skills/sailing/sailing_shipyard.py) supply shop 300:16, quantities
  8/10/12/14 and sell 301:0 use `SHOP_PAIR`. The relay test buys 4819 in stock slot 1,
  reducing 1000 to 999, rejects slot 0 and stops after side close. Check rendered stock revisions,
  prices, coin deltas, selling, restock, stale clicks and two shoppers.
- [Cargo](../content/skills/sailing/sailing_cargo_hold.py) 943:10/13–15/18 and 944:1/8
  use live inventory handlers. [Protocol tests](../tests/test_protocol_interfaces.py) cover
  clicked slots and other-inventory updates. Repeat Withdraw-5 (17 → 12 in inventory 963),
  deposit, capacity, stack toggle, tools, warning and Examine without mutation. Recheck vessel,
  guest permissions, redraw, cancellation and closed-hold denial.
- Earlier browser controls include 934:5 slot 1 via pause, 937:33–35, 593:48 ↔ 937:1
  and Captain’s Log redraw 8676. At 59835 near (3051,3193), Board and Disembark each
  had two scoped 948 calls, one opacity peak, no premature overlay, minimap 2 → 0 and
  tabs 593 → 937 → 593. Software rendering did not establish frame latency.
- **Customisation has a specific routing gap.** [Native build tests](../tests/test_sailing_build_lifecycle.py)
  send the 939:17 trigger 3442404753 with row and action. Only action 0 reaches the build handler. `allows_trigger` admits only
  Settings groups 116 and 134. A generic sailing button grant cannot substitute for that trigger.
  Follow script 8809 and verify the rendered slot, locked rows, preview, cancel, payment,
  confirmation and reopening after deck changes.
- Check [log](../content/skills/sailing/sailing_charting.py) 935, [spyglass](../content/skills/sailing/sailing_spyglass.py)
  936:4, [board and details](../content/skills/sailing/sailing_tasks.py) 941:3/5 and 942
  through actual selection and close. Crew and Barracuda Trials still need gameplay consumers.
  When available, compare `Crew.Sailing.js` and `BarracudaTrials.Sailing.js` including delegated
  handlers, assignments, removal, trial start, cancel, flags, guest access and cleanup.

## World input

While the [widget overlay](../web/ui/devoverlay/WidgetsOverlay.js) captures its own regions,
the scene uses [interaction checks](../web/render/render/interact/check.js),
[raycasting](../web/game/scene/SceneRaycaster.js) and [menu dispatch](../web/ui/menu/MenuAction.js).
Keep the captured ray, active form, frame and destination stable while loading a mesh.
Discard superseded clicks. The visible name and operations follow the resolved form.
Send the original placement ID and anchor, including rotated destination coordinates.
Check linked planes, the footprint centre, both decoration faces and hidden-face bounds.
`getLocModelMesh` samples the current legacy frame, skeletal frame zero and rest after completion.
A moving skeletal pose still needs an independent hit comparison.

- Verify Walk, five loc operations, Examine and selected-item `OPLOCT_V3` 108 through native
  walk-to revalidation. Keep option five below Walk and use the captured menu coordinates.
  Compare item targets for [actors and ground items](Python_RS-WebGL-Actor-Rendering.md#npcs-interaction-and-combat).
  Selected spells suppress ordinary entries in these branches. Check actual spell dispatch,
  specialized submenus, warp actions and fog/distance limits separately.
- [Scenery regression controls](Python_RS-WebGL-Scene-Performance-Plan.md#graphics-and-gameplay)
  cover build, update, picking and resource lifetime. [Ground markers](Python_RS-Minimap.md#ground-markers)
  own template conversion and deck overlap. On return from Welcome verify root 161:95,
  frame 1177, masks 1178/1179, varp 1021, varbit 6719, state 1 refusal, compass 1050,
  map-flag reset and hint 92. Check run, XP, prayer and special orbs in both map modes.

### Floating world map

[World map controls](../content/interfaces/worldmap.py) register orb ops 1–4.
The browser explicitly forwards op 2 from 160:55 or 895:53 to open or close 595.
Check script 1707, 595:4, 38 and 24, Escape, Ctrl+M, close and reopen.
The native op 3 transition to root 165 and op 4 map toggle are outside that browser route.
Keep browser fullscreen permission separate. Plugin icon interaction and live clue/gravestone
markers still need evidence.

[`WorldMapController`](../web/game/worldMap/WorldMapController.js) and
[CS2](../web/rs/cs2/handlers/WorldMapOps.js) drive the main surface 595:8 (1400)
and overview (1401). [Tile jobs](../web/game/worker/WorldMapTileJob.js) use index 19 for areas,
18 for geography and 20 for ground. The overview uses the composite. The main surface can
scale cached coverage during raster replacement. [Archive icons](../web/rs/map/WorldMapArchiveRenderer.js)
prefer the active loc transform before an icon-bearing fallback. Preserve source and display coordinates,
deduplicate dynamic and static entries and keep icons until the [last raster](../web/game/worldMap/WorldMapImageCache.js)
for that area and square is evicted. Check zoom-dependent labels, filters, search, legend flashing,
wheel and button zoom, drag and overview recentering.

[Map input](../web/game/worldMap/WorldMapInput.js) requires two short clicks on the same
widget within 500 ms and five pixels per axis. The relay checks staff level 2 and an open map
before `CLICKWORLDMAP`. Reject single clicks, slow pairs, drags and clicks on controls.
Earlier cache-2777 comparisons covered surface (50,50)/(51,50), underground files 32/33
sharing (20,154), 192 and 256 pixel tiles and Lumbridge element 41, sprite 1487 at (3205,3215).
Repeat when changing the [icon path](../tests/test_web_world_map_icons.mjs). The historical
RGB PNG census of 2,163 images does not establish the format of every 2796 tile.

## Verification

Use the [project checks](../AGENTS.md#verification-and-delivery). These focused examples
exercise different layers. The final command runs first login, returning Play, Escape and mobile
on one isolated account. Use full verification for implementation changes as required there.

```sh
python -m tools.verify tests.test_web_cs2_welcome tests.test_web_combat_options tests.test_web_chat_cs2 tests.test_protocol_interfaces tests.test_prayer
python -m tools.verify tests.test_web_bank tests.test_browser_modal_replies tests.test_web_inventory tests.test_protocol_interface_output tests.test_sailing_build_lifecycle
node --test tests/widget-lifecycle.test.mjs tests/cs2-vm.test.mjs tests/chathead.test.mjs tests/test_web_widget_*.mjs tests/test_web_bank.mjs tests/test_web_world_map_icons.mjs
python -m tools.verify tests.test_web_welcome_login.WelcomeLoginTests.test_live_login_play_escape_and_bypasses
```

For a missing interaction record the native opcode, payload, target, current parent and grants,
first failing script and instruction, listener, effective visibility, painted and clickable bounds,
outgoing message and resulting state. Exercise cold and cached opens, hidden updates, replacement,
resize, interruption, stale input, logout and reconnect. Compare 161 desktop layers with 164,
fixed and mobile. A retained bank alone cannot establish chat, held input, Escape, minimap or world
map behaviour after every transfer. Check desktop assumptions such as 161:16, 74 and 18.

Retain VM controls for script 999 (8022/8024/8019), signed long operations, bit ranges,
inverse powers, placeholders and widget fill, alpha and arc state. Opcode 3189 consumes the
sequence without prefetch. Script 6687 includes 7040. [ClientOps](../web/rs/cs2/handlers/ClientOps.js)
pops five arguments for that operation without drawing a group highlight. Verify the visible
effect independently of a successful script return.
