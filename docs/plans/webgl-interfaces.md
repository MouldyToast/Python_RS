# WebGL interface work

**Next transaction — deposit box 192.** Start with the [storage matrix](#storage-and-commerce).
It decodes and has native handlers. Trace one authorised click through
[dispatch](../reference/webgl-interfaces.md#action-dispatch) before changing a gate.
Keep the other cases independent unless the same owner or decoder is involved.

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

- **IF1 missing.** Reproduce all [61 groups](../reference/webgl-interfaces.md#complete-group-scan)
  through `WidgetLoader.decodeWidget`. Compare `lm.gc` → `lw.ax` and TSPS
  `WidgetLoader.decodeIf1`. Keep 324 and 326 blocked until real groups,
  layout and interactions work. Preserve every currently decoded IF3 group.
- **IF3 length mismatch.** Compare raw offsets through `lw.aj` in all four
  failing models. Keep the byte-count guard. Group 17 is a passing control
  for 19. Validate dynamic and static children independently.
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
| Tanning 324 | `_on_tanner_npc` emits item, name and price at 100/108/116 + index and binds 124/132/140/148 + index. Static input is eligible. Resolve the [decode failure](#widget-decoding) before testing cost, quantity and inventory in the browser. |
| [Tools](../../content/skills/farming/leprechaun.py) 125:4–21, 126:1–12 | Native paired routes exist, but no matching WebGL action gate. Test quantities, noted variants, store, retrieve and Deposit-all. |
| [Construction](../../content/skills/construction/construction.py) 212:4 and 458:2 | Both register modal selection with pause grants. A granted room test covers duplicate and protected replies. Verify keyboard and mouse selection, materials, leaving, preview cancellation and stale rows in the [house checks](../evidence/houses-and-instances.md#windows-and-in-game-checks-still-open). |
| [Portal nexus](../../content/skills/construction/rooms/portal_nexus.py) | Picker 17:7/8/13/17 uses granted main-modal pauses. Compare key and mouse against the same filtered destinations, including alternate requirements. Configuration 19:14/15/17/27/35/36/44 has a decode failure and separate unsupported button and drag paths. Test confirm, cancel and stale destinations. |
| [Tele Other](../../content/skills/magic/magic.py) 326:89/91/97/99 | Text updates and static button or pause validation are distinct from drawing. A synthetic confirmation tests protection and duplicate delivery. IF1 blocks live display. Verify acceptance, refusal, replacement and disappearing caster with two accounts. |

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
| Account, Friends and Channel | Establish 109 data/actions, 429 snapshots, friend/ignore mutations, status and channel 7 membership and switching. Verify autochat, overhead, private, friends and clan messaging with two accounts, including minimap colours. Public type 0 is the existing control. |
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
