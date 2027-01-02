# WebGL interface work

## Shared Welcome checkpoint

- [x] **[Shared Welcome](../reference/webgl-interfaces.md#login-and-restoration) verified.**
  The owner confirmed Welcome works in RuneLite. Automated native packet
  and live browser checks passed. [PlayerLoginProcess._prepare](../../engine/process/player_login_process.py)
  now decides once for both clients after the first tick, replacing the separate
  browser trigger. RuneLite hosts interface 378 at 165:40 and the browser uses it as the root.

**Next — public overhead chat C, style and visibility.** The browser projects
local and remote speech with NPCs. Start with OverheadTextOverlay and compare
ActorFacing and FontTypeFace against TSPS. Check colour tables and motion,
clip scroll and slide, then verify chat effects and viewer filters without
changing chatbox delivery or NPC lifetime.

**Next widget backlog item — [W1, shared IF1 decoding](#w1-shared-if1-decoding).**
Work in order, [one responsibility at a time](../../AGENTS.md#one-responsibility-at-a-time).
Apply the [verification requirements](#verification-for-every-checkpoint)
separately before advancing from each checkpoint. W1–W6 cover widget
compatibility. W7 resumes the transaction backlog with deposit box 192.

## Completion criteria

For each action prove definition load, actual layout and paint, hit testing,
CS2 and any outgoing packet, native validation and the intended state change.
For a local action establish why no packet is expected. Check refusal, duplicate
delivery and cleanup, including stale callbacks after replacement. Use the
[focused tests](../reference/webgl-interfaces.md#verification) and compare
against the active revision 243 client. Extend the existing owner and remove
superseded routes only with equivalent caller coverage.

For a missing interaction record the native opcode, payload, target, current parent and grants,
first failing script and instruction, listener, effective visibility, painted and clickable bounds,
outgoing message and resulting state. Exercise cold and cached opens, hidden updates, replacement,
resize, interruption, stale input, logout and reconnect. Compare 161 desktop layers with 164,
fixed and mobile. A retained bank alone cannot establish chat, held input, Escape, minimap or world
map behaviour after every transfer. Check desktop assumptions such as 161:16, 74 and 18.

## Widget decoding

Use the [complete group scan](../reference/webgl-interfaces.md#complete-group-scan)
on revision 243, cache 2796. Compare individual files **and** complete groups
by ID. One failed child prevents the whole group from loading.

| Decode milestone | Nonempty groups loaded | Files decoded independently | Remaining failures |
|---|---:|---:|---|
| Baseline | 929 / 994 | 25,272 / 27,208 | 61 IF1 groups and four IF3 model records |
| W1 target | 990 / 994 | 27,204 / 27,208 | Only 19:19, 272:4, 415:70 and 428:4 |
| W5 target | 994 / 994 | 27,208 / 27,208 | None |

These targets measure decoding only. Include all 65 failing groups in the scan.
Groups 324, 326 and 19 have confirmed gameplay callers. The other 62 need
no new quest or minigame content here.

### Verification for every checkpoint

Follow [project verification](../../AGENTS.md#verification-and-delivery).
Record the Python_RS SHA, cache, browser and refreshed TSPS main SHA.
Compare the [revision 243 callers](../reference/webgl-interfaces.md#reference-and-evidence)
and check relevant server behaviour against pinned OpenRune. The browser
comparison starts with [TSPS WidgetLoader](https://github.com/RSPSApp/tsps/blob/a56b40d7e6a78795e2f49ee804486cd3a86911db/client/widgets/WidgetLoader.ts).

- Reproduce the failure first. Add regressions through the shared owners.
  Repeat the full scan after decoder changes, including a fresh load and
  cached reopen. Reject skipped files, fabricated widgets, partial groups
  and unexplained differences in previously passing definitions.
- Run the [focused checks](../reference/webgl-interfaces.md#verification)
  for affected paths. For shared execution or client compatibility run
  `python -m tools.verify --full` and relevant native and browser integrations.
  Protect Welcome and gameframe transfer, bank, chat, production and sailing.
- Apply the [completion criteria](#completion-criteria) to each interactive
  case. Capture the rendered control, input, dispatch and before/after state.
  Record automated results, live checks and owner acceptance separately.
  Keep a checkpoint unchecked if evidence is missing. Record the exact gap,
  update the next action and stop. Close only after verifying equivalent
  callers and retiring any superseded routes in the same change.

### W1 Shared IF1 decoding

- [ ] **Implement the legacy format in [WidgetLoader.decodeWidget](../../web/widgets/WidgetLoader.js).**
  Follow `WidgetDefinition.loadInterfaceInternal` (`lm.gc(Llm;II)Z`) into
  `Widget.decodeIf1` (`lw.ax(Lze;I)V`) and compare with TSPS `decodeIf1`.
  Keep `Widget.decodeIf3` (`lw.aj(Lze;B)V`) for a leading 0xff.
  Trace index 3 through `loadWidgetGroup` to
  [WidgetManager.loadGroupInstance](../../web/widgets/WidgetManager.js).

**Verify** all 61 IF1 groups and 1,932 files, including every type present
(0, 3, 4, 5, 6 and 8). Compare decoded fields with independent client
fixtures for parent IDs, sentinels, bounds, CS1 conditions and instructions,
assets, text, button types and flags. Check exact byte consumption, truncated
input and invalid lengths. A malformed child must never publish a partial group.

**Accept** at the W1 target with all 156 tanning and 115 Tele Other widgets
intact, unchanged IF3 controls and only the four identified IF3 failures.
Leave layout, clicks and gameplay open.

### W2 Shared IF1 rendering and interaction

- [ ] **Follow the decoded groups through [layout](../../web/widgets/layout/WidgetLayout.js),
  [painting](../../web/widgets/gl/widgetsOverlayFactory.js) and
  [action dispatch](../reference/webgl-interfaces.md#action-dispatch).**
  Reuse the existing widget lifecycle and permission checks.

**Verify** real 324 and 326 mounts plus representative controls for each
remaining IF1 type. Compare the same native and WebGL views for parent
clipping, conditional visibility, hover text, sprites, models and text updates.
Test primary action, overlapping menu choices, close, pause, resize, scale,
hidden updates, replacement during load and reopen. Trace static and dynamic
children separately. Check [keyboard release](../reference/webgl-interfaces.md#keyboard-ownership).

**Accept** when painted and clickable bounds agree, each intended operation
reaches the correct listener or packet once, and hidden, clipped, stale or
unauthorised controls cannot act. Preserve IF3 behaviour. W3 and W4 own the
live transaction decisions.

### W3 Tanning

- [ ] **Complete group 324 through a real tanner.** Trace
  [`_on_tanner_npc` → `_prompt_tanning` / `_tan_leather`](../../content/skills/crafting/crafting.py),
  [recipe prices](../../content/skills/crafting/crafting_defs.py) and
  [`allows_action`](../../net/browser_widget_actions.py). Compare OpenRune
  `LeatherTannerScript` and TSPS `Tanning.plugin.js`.

**Verify** Trade at Ellis (3231). Check all eight rows at 100/108/116 + index
for item, name and price. Exercise All/X/5/1 at 124/132/140/148 + index,
including the owned modal, static slot −1 and op 1. Test absent hides,
insufficient coins, partial quantities, cancelled X, replacement, stale replies
and repeated opens.

**Accept** when a WebGL Tan 5 with sufficient supplies consumes five cowhides
(1739) and five coins for five soft leathers (1741), matching native inventory.
Verify the other quantities and hard leather pricing independently. Only
successful exchanges consume materials, exactly once. Check closure and chat
restoration after the prompt.

### W4 Tele Other

- [ ] **Complete group 326 with two accounts.** Trace
  [`_offer_teleother` → `_accept_teleother`](../../content/skills/magic/magic.py)
  and [rune payment](../../api/combat/combat_manager/magic_rune_manager.py).
  Compare TSPS `Teleother.plugin.js`, [native cases](../../tests/test_magic_content_discovery.py)
  and [button and pause validation](../../tests/test_browser_modal_replies.py).

**Verify** Lumbridge, Falador and Camelot with a WebGL recipient and a native
control. Check caster and destination at 326:89/91 and Accept/Decline at 326:97/99.
Record runes and XP before the offer, at display and after reply. The server
currently consumes requirements and awards XP before opening the recipient's
modal. Synthetic replies exercise protection and duplicate delivery. Exercise
aid off, busy recipient, interrupted approach, missing runes, disappearing
caster, close, walk, replacement, duplicate reply, logout and reconnect.

**Accept** when a valid paid offer is visible and actionable, one accepted
reply teleports the recipient once and decline or stale input cannot teleport.
Verify protected replies, cleanup and recasting. Require no payment for
failed preconditions and no second charge or XP award on reply. Compare
post-offer cancellation with native behaviour separately.

### W5 IF3 model records

- [ ] **Resolve the shared length failure in `WidgetLoader.decodeIf3`.**
  Trace `Widget.decodeIf3` (`lw.aj(Lze;B)V`) and
  `Buffer.readEncodedInt` (`ze.dd(Lzi;B)I`) against the injected client,
  the revision-specific TSPS profile and the actual packed bytes.

**Verify** 19:19, 272:4, 415:70 and 428:4. All four type 6 records have
width/height modes 1/0. The browser consumes 72 of 74 bytes, leaving two
zeros. Passing control 17:3 uses 2/1 and consumes 74 of 74. Compare offsets
through the model ID, optional dimensions, flags, actions, listeners and
triggers. Identify the first divergence. The common modes alone do not
establish the cause. Compare all 4,861 IF3 model records and both static
and dynamic child handling.

**Accept** at the W5 target with independently verified field values and
malformed-input rejection. Keep the final byte-count guard. Do not skip
trailing bytes, special-case group IDs or change model ID width by guesswork.
If the encoding remains unexplained, keep W5 open.

### W6 Portal Nexus

- [ ] **Complete configuration 19 and protect picker 17.** Start at
  [`_op3_configuration` → `_save_config`](../../content/skills/construction/rooms/portal_nexus.py).
  Compare TSPS `Nexus.Construction.js` and the
  [native edit and teleport tests](../../tests/test_teleport.py).

**Verify** button and drag support at 19:14/15/17/27/35/36/44. Both browser
routes have gaps independent of the decode failure.
Trace both drag endpoints, slot grants, temporary selections and the current
house. Add, reorder, remove and set a left-click destination. Try duplicates,
invalid slots, cancellation, stale destinations, replacement and teardown.
Compare keyboard and mouse on 17:7/8/13/17 against the same filtered choices,
including alternate requirements and granted main-modal pauses.

**Accept** when confirmation commits once, cancellation of confirmation
preserves only the pending edit, and abandoned edits cannot overwrite saved
state. Verify the displayed loc, saved order, default destination and actual
teleport after house re-entry and relog. Recheck chat ownership on both UIs.

### W7 Deposit box and return to the backlog

- [ ] **Resume with 192** using the [storage matrix](#storage-and-commerce).
  The group already decodes. Trace one authorised click through dispatch
  before changing a gate. Keep other cases independent unless they share
  the same owner or decoder.

**Verify** the backpack, worn and quantity cases below with a real browser
and native control. Compare slots, metadata, bank totals and refusal paths.
Replay the Varrock bank controls after any shared change.

**Accept** the deposit transaction when each authorised transfer reconciles
once and cancelled, stale and disallowed requests cannot move items. Keep
unverified controls, including 192:32 and the lock panel, explicitly open.
Record one remaining responsibility below as the next action. Continue
only if the request covers it and the project continuation rules are met.

## Other CS2 and relay work

- **Partial CS2 and relay.** Check 3189 sequence prefetch and visible 7040
  group highlighting in 6687 separately. Compare model V2, active NPC head,
  angle, position, colour, rotation speed and scroll packets with actual
  producers before adding forwarding. Keep [listener lifetime](../reference/webgl-interfaces.md#widget-lifetime),
  computed operands, eviction, transfer and stale-load regression cases.

## Storage and commerce

Start at [`open_deposit_box`](../../content/interfaces/bank/deposit_box.py).
Compare TSPS `BankDepositBooth.plugin.js`. Trace one backpack deposit, one worn deposit,
quantity X, cancel and a stale reply after close through both the relay and native handler.
Use the following distinctions when testing related controls.

| Interface | Evidence and remaining checks |
|---|---|
| Deposit box 192 | The group decodes. Native controls include grid 24, worn 30, carried 31, lock 34 and quantities 35–39. `allows_action` has no corresponding general route. [Native tests](../../tests/test_deposit_box_interface.py) cannot establish browser dispatch. Check resync on changed slots. The native Empty containers handler at 192:32 only logs the request. |
| [Shared storage](../../content/interfaces/bank/group_storage.py) 724:10/18 and 725:0 | Bank entry 12:125 is explicitly excluded. The separate pair lacks a browser action route. Verify eligibility, staged inventory, two accounts, save, back, rollback and release on close/disconnect against [transaction tests](../../tests/test_group_storage_transactions.py). |
| [Slot locks](../../content/interfaces/bank/slot_locks.py) 906:8/10/11 | Bank entry 12:141 is excluded. Check deposit entry 192:34, host popup, 7784, locked slots, ignore and extra options. Native grants alone cannot open the panel from WebGL. |
| [Tutorial](../../content/interfaces/bank/bank_tutorial.py) 664:9/31/32 | `tutorial_open` requires a live read-only pair and matching highlight at 12:108. Page, pause, close and refusal to withdraw have relay tests. Still compare visual highlight placement and replacement. |
| [Exchange](../../content/grand_exchange/grand_exchange.py) 465:6/7–14/23/24/26/30, 467:0, 383:2/3, 402:3/4 and 5+slot | Native offer, history and collection handlers exist. No matching general browser button route or offer status in the UI relay. Check search, price, amount, back, cancel and single collection independently from inventory updates. |
| [Item sets](../../content/grand_exchange/item_sets.py) 451:2 and 430:0 | Native pack/unpack registered. Neither group has a dedicated browser dispatch path. Check both directions and original slots. |
| Guide prices 464:2/10/12 and 238:0, death 4:5–10/14–18 | Equipment launch buttons are routed. `open_prices` mounts a pair and `open_deathkeep` checks combat and opens a modal. Verify valuation, risk, actual containers and actions. |

Still unverified across all variants are looting bags, tab-heading drops, per-tab placeholder release,
metadata differences with the same item ID, potion transactions, individual side operations, toggles,
screen sizes and live close-during-load races. Slot and ID checks alone do not compare item metadata.

Replay the [Varrock controls](../reference/webgl-interfaces.md#bank-regression-fixtures)
before accepting any bank change. Verify metadata as well as slot and ID.

## Production and spells

| Surface | Where the current path reaches and what remains |
|---|---|
| [Smithing](../../content/skills/smithing/smithing.py) 312:3–38 | Static op 1 with slot −1 is admitted on the owned main modal. Make 5 updates `makexcrafting`. Verify bar selection, highlight, product, quantity, interrupted production and exactly one consumption. |
| [Gold and silver](../../content/skills/crafting/crafting.py) 446:60–64 and 6:32–36 | Both are production groups. Gold Make X tests clamp 40 to 28 and reject stale prompts. Exercise both rendered mould and material paths through the final recipe. |
| Tanning 324 | [W3](#w3-tanning) owns the tanner, quantity, cost and inventory checks. |
| [Tools](../../content/skills/farming/leprechaun.py) 125:4–21, 126:1–12 | Native paired routes exist, but no matching WebGL action gate. Test quantities, noted variants, store, retrieve and Deposit-all. |
| [Construction](../../content/skills/construction/construction.py) 212:4 and 458:2 | Both register modal selection with pause grants. A granted room test covers duplicate and protected replies. Verify keyboard and mouse selection, materials, leaving, preview cancellation and stale rows using the [house fixtures](../evidence/houses-and-instances.md#regression-fixtures). |
| Portal Nexus 19 and 17 | [W6](#w6-portal-nexus) owns configuration, selection and travel. |
| Tele Other 326 | [W4](#w4-tele-other) owns the two-account offer and reply checks. |

- Verify quantity extremes, prompt replacement and portrait animation on
  Windows using [dialogue controls](../reference/webgl-interfaces.md#dialogues-and-production).
  Include other animated models, repeated opening and performance.
- Spellbook 218 accepts static self-casts and selected destinations.
  Check dynamic filters against the slot −1 guard, book changes and availability.
  Follow selected spells through widget, NPC, player, object and ground
  actions, distinguishing menu suppression from actual cast and payment.

## Tabs, chat and settings

Use the [fourteen-tab matrix](../reference/webgl-interfaces.md#resizable-tabs)
for IDs, owners and supported controls. Test hidden changes on reopen, selection,
event ranges and one effective action per click.

| Area | Remaining evidence or work |
|---|---|
| Skills and Journal | Prove tooltip after 1154 XP and boost to 15, 320 op 2 → guide init, navigation and 860:4 close. Check Journal saved page and 399 quest details beyond list grants. |
| Combat, inventory, equipment and Prayer | Check special and autocast restoration, quick prayer and level displays across layouts. Reproduce rapid Shift release on shark 385, sparse submenus, drag reconciliation and item-specific effects. See storage for the price and death panels. |
| Public overhead chat | A verified through [player updates](../reference/webgl-interfaces.md#chat-and-keyboard-input). B [shared actor drawing](../reference/webgl-actors.md#overhead-speech) verified. C formatting and visibility remains open. |
| Account, Friends and Channel | Establish 109 data/actions, 429 snapshots, friend/ignore mutations, status and channel 7 membership and switching. Verify autochat, private, friends and clan messaging with two accounts, including minimap colours. Public type 0 is the existing control. |
| Logout, Emotes and Music | Separate world selection and hopping from logout. Trace 216 grid ops 1–3 through missing sequences and dispatch. Verify 239 unlock progression, other operations and audible output independently of selection. |
| Settings | Check saved values, custom colours, key remapping, device limits, actual fullscreen, gamma invalidation and hardware hit alignment using the [scale fixtures](../reference/webgl-interfaces.md#settings-and-scaling). |
| Chat | Keep draft and prompt ownership across modal closure and gameframe transfer. Check stale script continuations, scrolling and click-through with [keyboard ownership](../reference/webgl-interfaces.md#keyboard-ownership). |

For a quick manual check, type part of a message, open Build Big Tree Space,
then close it and type another letter. Repeat with Escape enabled, a valid
numbered choice, walking away and another window replacing the menu.
The draft should survive, the number should select only the menu option,
and the next letter should appear exactly once.

## Sailing interfaces

The [sailing plan](sailing.md#5-client-acceptance) owns the server lifecycle.
Use [paired controls](../reference/webgl-interfaces.md#sailing-interfaces)
for UI regression. The general trigger gate admits Settings only.

- Follow 939:17 through 8809, row and action, trigger 3442404753 and
  the owned modal. Check preview, locked rows, cancellation, confirmation,
  one payment and reopening after deck changes. Do not widen the general grant.
- Check 300/301 stock revisions, prices, coin deltas, selling, restock,
  stale clicks and two shoppers. Verify 943/944 Withdraw-5 (17 → 12 in
  inventory 963), deposit, capacity, stack toggle, tools, warnings, Examine
  without mutation, permissions, redraw and closed or replaced holds.
- Check [log](../../content/skills/sailing/sailing_charting.py) 935, [spyglass](../../content/skills/sailing/sailing_spyglass.py)
  936:4, [board and details](../../content/skills/sailing/sailing_tasks.py) 941:3/5 and 942
  through actual selection and close. Crew and Barracuda Trials still need gameplay consumers.
  When available, compare `Crew.Sailing.js` and `BarracudaTrials.Sailing.js` including delegated
  handlers, assignments, removal, trial start, cancel, flags, guest access and cleanup.

## World and map actions

Compare moving skeletal picking with the actual rendered frame. Keep the
[world input controls](../reference/webgl-interfaces.md#world-input).

- Verify Walk, five loc operations, Examine and selected-item `OPLOCT_V3` 108 through native
  walk-to revalidation. Keep option five below Walk and use the captured menu coordinates.
  Compare item targets for [actors and ground items](../reference/webgl-actors.md#npcs-interaction-and-combat).
  Selected spells suppress ordinary entries in these branches. Check actual spell dispatch,
  specialized submenus, warp actions and fog/distance limits separately.
- [Scenery regression controls](webgl-scene.md#graphics-and-gameplay)
  cover build, update, picking and resource lifetime. [Ground markers](../reference/minimap-camera.md#ground-markers)
  own template conversion and deck overlap. On return from Welcome verify root 161:95,
  frame 1177, masks 1178/1179, varp 1021, varbit 6719, state 1 refusal, compass 1050,
  map-flag reset and hint 92. Check run, XP, prayer and special orbs in both map modes.

- Verify 595 controls, search, legend, filters, drag, zoom and overview.
  Trace orb op 3 to root 165 and op 4 map toggle separately from op 2,
  browser fullscreen, plugin icons, clue and gravestone updates. Repeat the
  [historical tile checks](../reference/webgl-interfaces.md#floating-world-map)
  on 2796 before inferring tile formats.
- [Minimap input](../reference/minimap-camera.md#input-differences-in-rev243) lacks the
  button-4 path when mouse camera is off. Test both settings on land and
  at the helm, in and out of mask, menu open and control disabled. Require
  one permitted press without orbit, drag-only orbit with camera enabled
  and right-click reset. Compare fixed versus dynamic zoom 4 edges, linked
  scenery, markers, rotation and clicks. Port a fixed path only for a proven
  difference. Check marker colour, label, sharing and confirmation separately.
