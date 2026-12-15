# Sailing cache-reader handover progress

Cache: configured revision 243 / OpenRS2 2796. This notes the reader work
against the handover dated 14 December 2026 (base branch commit 3844ffdc).
The existing packed DB opcode decoder documents TSPS reference 62775a1694d0;
these changes use the installed packed groups 38/39 and the local
`dump.dbtable` schemas, not a new TSPS gameplay or rendering port.

## Deck and appearance

- World-entity group 72 reader was added in e49deeb0; descriptor lifecycle
  wiring followed in 94e6c03b and c490fdbf.
- `api/cache/db_repository.py`: selected-table views validate schema and row
  types and distinguish explicit empty values, defaults, missing fields and
  schema-only tables.
- `api/sailing/appearance_tables.py`: startup reader for tables 187 (3 rows),
  188 (23), 189 (16), 183 (0), plus sidepanel 167 and widget tables
  168–172 and 229. Validates 99 facility-to-angle references, 62
  facility-to-sidepanel references and 28 ordered widget references.
- Table 183 is schema-only. No ornament records or behavior inferred.
- These are read-only descriptors, not a replacement for authored deck
  geometry, player naming, animation logic or the sidepanel renderer.
  Those runtime acceptance checks remain open.

## Purchases and supplies

- `api/cache/catalog_tables.py`: startup reader for tables 39–41, retaining
  ordered stock and currency references, explicit raw costs and defaults.
  Verified 32 shop rows, 337 stock rows and 48 currency rows.
- Existing boat shop row 8548: all three inline stock rows match packed order,
  deed identity, linked boat type/level and raw coin-cost fields.
  The packed display-object references are present; the old inline tuple
  does not distinguish a display object from a deed.
- No new stock data, prices or purchase behavior were added. Manager supply
  inventory, transaction modifiers, repair and paid retrieval rules and
  runtime catalog consumption remain open.

## Crew and port tasks

- `api/sailing/crew_tables.py`: startup reader for table 173, all 10
  unique IDs and DB rows, boat/cargo NPC references, sprite IDs, and three
  packed stat fields. All 40 NPC references exist in the cache config
  index. World NPCs, recruitment requirements and order strings are not
  in the packed schema; no recruitment or assignment rules inferred.
- `api/sailing/port_task_tables.py`: startup reader for tables 197–198,
  606 tasks (443 courier, 163 bounty) and two board layouts. Separates
  unique IDs and row IDs, resolves referenced ports through table 194,
  indexes 602 starting-port links into 23 groups, preserves ordered cargo
  and board-style tuples and exposes separate packed bounty fields.
- Existing registry audit: all 606 saved IDs and DB-row mappings match.
  All 602 existing board-pool entries match packed starting-port groups.
  Existing task type, level, destination and present courier cargo fields
  match. Four tasks have no packed starting port; two have no cargo port
  or packed cargo tuple. Do not synthesize those omissions.
- All 326 bounty NPC refs, 441 cargo item refs and 163 bounty item refs
  exist in packed config indexes. The existing courier-oriented tuple
  does not represent the bounty object's ID/quantity for any of the 163
  bounty rows. The separate descriptor preserves these fields without
  adding bounty gameplay. XP/coin reward fields are not packed.
- The new descriptors are available at startup, not new runtime crew,
  bounty, or task-board implementations. Existing gameplay and reward
  logic remains unchanged.

## Next unfinished reader items

Dock geometry and access checks still require verified supplemental
information; the existing packed dock reader alone does not establish
shore positions or authored access behavior. Charting and seas/hazards readers are now covered below. Runtime
consumption and the remaining content reader families are still pending. Do not treat prior gameplay guard
commits as completing these reader items.

Verification: `test_sailing_appearance_tables.py` and
`test_sailing_catalog_tables.py` and `test_sailing_progress_tables.py` use synthetic fixtures for malformed/missing
data and the installed cache for schema/count/reference audits. The live
client and authored gameplay acceptance checks remain unverified.

## Charting, seas and hazards — reference-driven reader audit

Reference commit: TSPS `62775a1694d0c48baf44417f17206b018c784553`.
Inspected its browser `client/rs/config/db/{DbRepository,DbRowLoader,DbTableLoader}.ts`
and its server `CacheDefinitions.ts` DB accessors. The latter use named
columns and lazy row decoding; Python_RS uses eager loading with schema
validation. The two approaches are not identical. For the charting ownership
boundary, traced `charting/Common.Charting.js` (`allSeas`, `allSpots`,
`spotsOfType`, `sendProgress`) and `Progress.Charting.js` login hook;
the type handlers use the shared catalog for selection and keep their
interaction logic and supplemental data separate.

- `api/sailing/charting_tables.py` loads 358 core rows (154), exactly one
  linked typed row in 155–160 for each core row (94/57/54/65/31/57),
  five tool-recovery rows (161), 81 sea/group/ocean rows (201), and 11
  hazard rows (200). Cross-checks all references, including optional
  secondary sea, hazard and required dock. Preserves raw schema/defaults.
- Typed tables only ship their core-row link; table 200 only ships ID/name.
  Sea table 201 does not ship the rapid-presence field. Camera, area,
  timing, damage and reward data are not inferred.
- Existing chart task IDs, types, primary sea keys and all 358 completion
  varp/bit positions match the revision-243 symbols and varbit definitions.
  One old hint differs; 21 sea display values differ or are missing
  (including the seven ocean/Miscellaneous parents absent from the legacy
  map). These differences are recorded, not silently reconciled.
- Reader is wired at cache startup; existing charting completion and
  hazard behavior are not switched to it. Live UI/interaction acceptance,
  supplemental source verification and consumer migration remain open.

### Initial retrospective audit against TSPS

- Group 72: compared `WorldEntityType.ts` and `WorldEntityTypeLoader.ts`
  to `api/cache/world_entity_repository.py`: defaults, recognized opcode
  widths, signed offsets, actions and big-smart sprite field agree at
  source level. TSPS `WorldEntityAnimator.ts` and
  `render/render/worldEntity.ts` are downstream consumers; scene/render
  behavior and packet ordering have not been audited end to end.
- Crew: `crew/Common.Crew.js::all` maps the named packed columns for ship
  NPC, cargo NPC and stats to the supplemental crew identity. Python_RS
  reader agrees on those columns but has not joined them with the authored
  recruitment/assignment definitions or replaced the live consumers.
- Port tasks: `porttasks/Common.PortTasks.js::taskById/taskByRow` consumes
  a generated supplemental catalog (cache plus externally sourced XP),
  not direct table reads. Python_RS retains both indices but has not
  switched the runtime registry or reconciled reward sources. Reader
  coverage is not gameplay parity.

Full retrospective audit still needed for scene/shipyard/appearance,
catalog and runtime consumer acceptance; this initial audit only covers
the paths listed above.

## Boat shop catalog consumer and further appearance audit

Reference: TSPS `62775a1694d0c48baf44417f17206b018c784553`.
Traced `BoatShop.Sailing.js::boatOf/describe/canBuy` through
`interface/Omnishop.plugin.js::shopOf/costRate/buyOne/clickList/clickBuy`.
The reference resolves ordered stock and the dynamic description's boat row;
the shared shop owns price/currency/quantity handling. Verified the
corresponding rev-243 columns and `omnishop_cost`, `omnishop_buyprice_calc`
and `omnishop_custom_cost` scripts.

- `api/sailing/boat_shop.py` joins the shared catalog to the loaded boat
  definitions at startup. The existing Python_RS coin-only transaction
  supports the configured single-unit, unrestricted, flat positive price
  rows; unsupported currency, purchase-policy or price fields fail closed
  rather than being treated as supported general Omnishop behavior.
- The existing shipwright open handler holds the loaded ordered catalog
  for its modal lifetime. Select, examine and both purchase paths use
  that same list; closing clears it. Removed the inline numeric stock
  tuple and moved display size/capacity/facility-count values to the
  packed reader. Existing authored description notes remain separate.
- All three prices and saved type IDs agree with the former values.
  The legacy raft description disagreed with packed size, player capacity
  and facility count; the panel now takes these values from table 166.
  Added tests for reordered synthetic stock, exact debit, and rejection
  of invalid packed purchase policy/reference/price.
- This is a source migration of the existing transaction, not a full
  shared-shop port. Manager supply inventory, repair/retrieval, dock
  delivery, ownership rules and UI packet parity remain separate.
- Appearance/deck audit: TSPS `BoatFacilities.Sailing.js::hotspotsOf`
  reads the table 166 hotspot tuples and projects template coordinates;
  `Sidepanel.Sailing.js` consumes facility state and part stat values
  rather than authoring the packed widget layouts. All 21 current
  Python_RS hotspot positions, plane, facing, indices and option order
  match the active packed table; regression test added. Placeholder loc
  models, the second side field and placement rotations still require
  their own source/consumer verification.
- Name options: traced TSPS `SailingContent.Sailing.js::boatName` and
  the cache's `sailing_boat_name_core` script. They use saved word indices,
  but have distinct handling of empty/default words. Do not assume the
  TSPS supplemental names file and the packed row defaults are identical.
  Naming/persistence and customisation/sidepanel widget rendering remain
  unverified. Table 183 remains schema-only.

## Consumer migration and duplicate deletion

Reference: TSPS `62775a1694d0c48baf44417f17206b018c784553`,
`charting/Common.Charting.js::allSpots/allSeas/setSeaBit` and the
`Progress.Charting.js` shared progression path. This is a narrow migration
of the existing Python_RS completion handler, not a port of TSPS rewards or
interaction content.

- Shared charting registration binds the already loaded cache reader;
  normal loc/NPC completion and deferred spyglass completion now consume
  the same packed hint, primary membership, sea title and member count.
  Supplemental coordinates, object/NPC matching, level gates and reward
  policy remain in their existing owners, because they are not packed.
- Replaced the hand-maintained sea completion/ever-complete varbit list
  with the interleaved varp word/bit projection verified for all 81
  sea IDs against revision-243 symbols and definitions. All 70 old normal
  sea completion and ever-complete mappings agreed; four bonus-group
  mappings had missing complete bits, one also had a missing ever bit.
  New completions set the actual bits without overwriting neighboring
  bits. No historical-save backfill or ocean aggregation added in this
  change. Existing task completion varbits are unchanged.
- Preserved the existing size-based bonus formula and its old eligibility
  (normal seas and three previously eligible groups); the newly tracked
  fourth group does not gain an invented reward. Removed the unconditional
  rapid-unlock statement because that flag is not in packed table 201.
  The old missing jingle sender was replaced with the existing effect
  codec/output path after the completion-path test exposed its import error.
- Deleted `sailing_charting_sea_defs.py` (920 lines) after migrating its
  only runtime consumer and replacing its audit test. The jingle constant
  remains next to its only use.
- Deleted `sailing_upgrade_defs.py` (201 lines). Repository-wide search
  found no live imports, symbol users, or indirect module-name consumers;
  the module contained only dataclasses/data/functions, no plugin
  registration or import side effects. TSPS `BoatParts.Sailing.js` and
  `BoatFacilities.Sailing.js` establish the packed part/facility ownership;
  Python_RS already has mast, hull/keel, boat-part and facility readers
  with existing callers. No legacy values promoted without a live caller.
- Runtime tests exercise first completion, existing neighboring save bits,
  packed hint/title/count and repeat-click refusal. Actual client,
  supplemental sea reward data, historical group completion reconciliation,
  ocean aggregates, hazard rules and live charting lifecycle acceptance
  remain open.

## Port-task runtime catalog and legacy registry removal

Reference: TSPS `62775a1694d0c48baf44417f17206b018c784553`,
`porttasks/Common.PortTasks.js::taskById/taskByRow`,
`Board.PortTasks.js::boardTasks/clickBoard/answerTask`,
`Ledger.PortTasks.js::collectable/takeCargo/take` and
`Cargo.PortTasks.js`. TSPS consumes a supplemental task catalog with
separate saved-ID and row-ID indices. The Python_RS reader now supplies
those packed fields directly; no supplemental catalog copied.

- Added the packed task name and derived courier-item set to the existing
  `PortTaskTables`/descriptor, not another data module. The registered
  noticeboard, popup acceptance/cancellation, pickup/delivery and cargo
  deposit/withdraw paths now use those descriptors or the shared set.
- All 606 names, identities, types, requirements, destinations and present
  courier cargo fields match the old registry. All 23 board lists match
  in order (602 rows). Replaced tests importing the legacy file with
  stable pre-removal fingerprints of verified fields/board order and
  live handler tests. The two missing-cargo placeholders remain absent;
  bounty objects cannot be interpreted as courier crates.
- Deleted `sailing_task_registry.py` (1,252 lines), including its duplicate
  ID/row and dock-pool maps. Removed unused stale DB-column declarations
  in `sailing_task_defs.py` and `sailing_crew_defs.py` (old crew NPC
  column incorrectly denoted cargo variants). Crew slot/assignment
  protocol references remain separate; no live recruitment consumer
  currently imports this module, so no recruitment behavior inferred.
- All 271 existing supplemental XP reward rows still resolve to packed
  tasks; retained the reward table and existing coin placeholder.
  Existing quantity/slot rules are unchanged: the Python_RS courier
  handler still handles one crate per task, not TSPS's multiple-crate/
  crew-assisted flow. Bounty execution, reward source verification,
  task prerequisites and persisted board lifecycle remain open.
- Table 198 layouts remain client-owned: revision-243 script
  `port_task_board_init` (8912) chooses a layout and calls the draw
  proc with eight DB rows. No duplicate server layout renderer needed.
- Synthetic event registration and board acceptance, absent/bounty
  cargo refusal, clicked-slot inventory movement and deferred delivery
  tests verify the replaced consumer path. No in-game acceptance run.

## Packed boat identity in presentation consumers

Reference: TSPS `62775a1694d0c48baf44417f17206b018c784553`,
`Sidepanel.Sailing.js::boatVarps`, `Shipyard.Sailing.js` customisation
config, and `BoatParts.Sailing.js::typeRow`. The presentation varp
requires the DB row identity, distinct from the persisted boat type ID.

- The existing table 166 reader now supplies the identity to the
  owner/guest embark and login restore varbit writer, shipyard preview,
  and all three customisation open paths. Removed the three hardcoded
  row IDs in the per-hull stats dictionaries and the unused optional
  type-ID override/fallback in the embark writer. No new reader.
- Packed tests already verify the three row/type pairs; synthetic
  presentation tests deliberately supply substituted row IDs to verify
  that the live paths consume the loaded definitions without changing
  the saved type/slot or fitted facility.
- TSPS's `statsOf` explicitly describes per-style defences as captured
  supplemental data rather than packed part stats. Retain those
  fields rather than treating them as obsolete. The sloop sidepanel
  event-end value differs between Python_RS (52) and TSPS (64);
  retained 52 pending client-script/event-range verification, not
  assumed to be a packed hotspot count. Remaining inline placement
  data is not replaced by this change.
- No changes to the packet order, cache asset data, or saved schema.
  In-game verification remains open.

## Hotspot placement and option ownership

Reference: TSPS `62775a1694d0c48baf44417f17206b018c784553`,
`BoatFacilities.Sailing.js::hotspotsOf/hotspotLocs`,
`Panel.Sailing.js` deck projection, `Shipyard.Sailing.js` preview,
and `ShipyardFacilities.Sailing.js` live placement updates.

- Existing facility reader now retains the complete table 166 column 32
  tuple: template coordinate, facing, second side field, and table 175
  row reference. The same descriptor owns the ordered option list;
  removed the separate option-only dictionary and accessor.
- Table 175 has only column 2 in the packed schema. Placeholder IDs
  and the existing rotation convention remain supplemental, in one
  small per-type mapping in the facility reader; no coordinates or
  facings retained as fallback. A count mismatch fails at startup.
- Deleted `HotspotDef`, all three inline hotspot tuples, the
  `BoatTypeDef.hotspots` field and the import-time placeholder index.
  Boarding, reconnect, deck building, shipyard preview, placeholder
  registration/clicks, customisation, deferred build/remove and cargo
  capacity all consume the same loaded descriptors.
- The 21 entries exactly match a pre-removal fingerprint of the seven
  existing placement fields; option ordering and facility rows are
  unchanged. The second side code is preserved, not interpreted as a
  rendering rotation. The current per-facility rotation formula and
  packet order remain unchanged. Placeholder clicks from another hull
  no longer match just because the numeric hotspot index is shared.
- Synthetic live/preview placement and collision tests exercise dynamic
  descriptors, alongside packed-cache build/remove and delayed edit
  tests. No in-game acceptance run. Deck/helm/sail supplemental inputs
  and the sidepanel event range are separate remaining items.

## Sidepanel action range ownership

Reference: TSPS `62775a1694d0c48baf44417f17206b018c784553`,
`Sidepanel.Sailing.js::openSidepanel` and supplemental
`data/boats.json`. Revision-243 client scripts 8727/8729/8730/9025
trace the facility content, redraw, per-row action children and
part/facility sidepanel-layout selection.

- Action children are dynamically created from fitted parts, widget
  lists, linked rows, assignment controls and preview state. Table 166's
  facility count is not an action-child upper bound. No new packed
  reader or assumed count formula added.
- Centralized the six duplicated shipyard range-send blocks with the
  boarding/guest sidepanel sender. Removed the three UI range keys
  from the boat stats dictionaries. The common sender uses the same
  encoder and immediate output path; preserves mask and packet order,
  wide and narrow modes, omitted NPC-target resend on disembark,
  and the existing explicit exit-capture range of 40.
- Initial shipyard preview previously used the raft range for every
  hull; it now uses the selected hull's existing range, as do later
  refreshes. Retained 16/40/52 rather than replacing 52 with the TSPS
  supplemental sloop value of 64 without a matching capture or proven
  maximum. The required maximum under different fitted configurations
  remains an in-game verification item.
- Entry-point tests compare ordered event ranges for guest/owner,
  all three initial preview hulls, narrowing and the exit capture.
  240 focused tests passed against cache 2796; in-game verification
  remains open. Next reader audit: remaining inline deck and helm/sail
  definitions (distinguish packed fields from captured inputs).

## Core deck placement: keel and trim

Reference: TSPS `62775a1694d0c48baf44417f17206b018c784553`,
`BoatParts.Sailing.js::specFor` and `cosmeticLoc`. The existing
fitted-part reader already resolves option IDs from table 166; the
revision-243 packed option rows also contain complete placement tuples.

- Extended the existing keel reader (table 177 column 3) to retain
  placement using precisely the trim/flag/brazier tuple decoder.
  Table 186 column 2 already supplied trim placement. Both now feed
  `fit_boat_part_models` for initial boarding, reconnect, shipyard
  preview and subsequent upgrades. Removed the four captured keel/trim
  deck entries, not retained as fallback. Base descriptors now hold
  only their remaining unfitted deck locs; the runtime fitter prepends
  the two underside parts in their original order and removes old
  fitted variants before replacement.
- All 14 keel and 36 trim option rows were checked against the
  packed coordinate/shape/rotation. The complete default deck
  placement/order/op-flag fingerprint for all three hulls matches
  before removal. Re-fitting remains idempotent; raft has no keel
  or trim. The existing operation mask is supplemental, unchanged.
- Removed the unused stored `unpainted_trim_locs` ID tuple. Its
  consumers only needed the count of hull-matched finish options,
  now derived from loaded options with no duplicate data.
- Also audited stable placement fields in table 179 column 12,
  table 181 column 6 and table 230 column 12: all three base
  placements match the existing mast, helm and cloth records and
  remain stable across the ordered tiers. Table 181 animation
  column 8 is absent in the packed schema; do not infer the sequence
  sets from a model ID. Those placements/animation anchors remain
  separate follow-up work.
- The captured base cargo locs are also duplicated by the fitted
  hotspot reader. Audit empty-slot/persisted default handling before
  removing them, since the current live deck builder skips an empty
  slot but the base list retains a cargo loc. No change to ownership,
  default facilities or cargo in this patch.
- 246 focused tests passed against cache 2796 (including part
  construction, restoration and protocol snapshots). No in-game
  acceptance run.

## Facility placement: starter cargo hold and saved slots

Reference: TSPS `62775a1694d0c48baf44417f17206b018c784553`,
`BoatFacilities.Sailing.js::facilitiesOf/facilitiesUnaltered` and
`Sidepanel.Sailing.js::describeBoat`, with supplemental boat defaults.

- Cache 2796 confirms the three existing starter option selections
  resolve to the same cargo hold locations as the captured base deck
  entries. Removed those three base entries and nine duplicate stats
  keys. Both deck builders now use the loaded hotspot/option placement.
- Centralized the existing supplemental starter choices in the facility
  definitions module and validate them against the packed cargo rows.
  Initialize all facility slots only on acquisition, including purchase.
  An already-owned boat with a zero facility value stays empty; no
  retroactive default or old hardcoded loc fallback. Removal clears the
  unaltered flag, as construction already does.
- Boarding, guest view and initial shipyard preview project the active
  saved slot through the same helper. Guest projection uses owner state
  without changing either player's saved facilities. Invalid option
  indices are cleared for display only; saved state is not rewritten.
- Tests exercise all three hulls, new-slot state, empty saved slots on
  reboard, preview placeholder, no phantom cargo collision, guest state,
  and slot isolation using the real cache. The non-facility deck
  fingerprint remains unchanged. In-game verification still outstanding.
- Next placement audit: mast, helm and cloth; retain supplemental
  sequence/anchor data where packed columns do not supply it.

## Core deck placement: mast, steering and cloth

Reference: TSPS `62775a1694d0c48baf44417f17206b018c784553`,
`BoatParts.Sailing.js::specFor/sailClothFor/cosmeticLoc`.

- Mast (179 column 12), steering (181 column 6), and cloth pattern
  (230 column 12) already supplied fitted loc IDs. Their existing
  readers now also retain the packed coordinate, shape and rotation
  using the same tuple placement decoder as keel and trim.
- Removed the nine captured mast/helm/cloth locs and all static
  duplicate helm and sail animation anchors from the three base
  descriptors. Both boarding and shipyard fit the rig before placing
  the deck. Steering and sails establish their animation anchors from
  the fitted definitions. Shipyard sail refresh sends the fitted
  placements rather than constructing a second placement.
- Retained the supplemental unpatterned cloth material ID mapping used
  by TSPS, and existing animation sequences, op masks, and board
  destinations. Packed pattern tier zero supplies the plain cloth
  placement; painted options use their own tuple.
- Tests cover all 21 masts, 21 steering options and 30 cloth options,
  including refit without duplicate locs, fitted anchors, option
  ordering, and unchanged default non-facility deck fingerprint.
  Existing animation packets still assume level 1, shape 10, rotation
  0, verified for every supported packed rig row. No new sequence data
  inferred from loc models. In-game verification remains open.
- Next: compare the remaining supplemental invisible/sound deck
  locations and template/boarding metadata against TSPS and packed
  rows; keep capture-backed data if no equivalent packed field exists.

## Boat template grid and world-entity hull bounds

Reference: TSPS `62775a1694d0c48baf44417f17206b018c784553`,
`data/boats.json`, `BoatParts.Sailing.js::specFor`, and existing
cache world-entity repository (archive 2 group 72).

- Entity definitions 1, 2 and 3 contain the exact existing collision
  bounds for the raft, skiff and sloop, including the sloop's negative
  longitudinal offset. Live embark and login restore now construct
  BoatHull from these packed bounds, not from BoatTypeDef or the
  presentation base offsets. Removed the three hardcoded hulls.
  Server startup rejects missing/non-positive sailing bounds. Static
  entity scenes and preview dimensions retain their existing separate
  contracts.
- The boat-size value (166 column 6) is not a world-entity reference.
  Keep the TSPS supplemental config IDs instead of guessing an ID
  mapping from the size. Scene zone counts remain supplemental.
- Checked the 21 hull model IDs (178 column 3) against map group
  (60,100) and their actual placement in the selected template zone.
  All match the TSPS tier-column formula. Consolidated template origin,
  subscene tile origin and boarding destination into one base zone
  plus a local boarding tile; hull tier selects the copied template
  without shifting deck coordinates. Removed redundant raft origin
  constants. No separate map reader or second source of hull placement.
- Table 166 column 33 (static facility) has no values for these three
  boats, and none of the 27 remaining captured invisible/sound locs
  are baked into their tier-zero template zones. TSPS supplemental
  ambient placements agree for raft/skiff but differ for sloop
  (8 versus 11 placements). TSPS also boards sloop at local (3,8)
  versus the captured Python_RS (4,10). Retained current captured
  values and separate sound/preview op masks pending in-game evidence.
- 250 focused tests passed. Actual revision-243 GameServer construction
  succeeded against cache 2796. Packed checks cover every hull tier, absolute
  boarding destinations, local instance conversion, both sloop
  zones, and signed collision offsets. In-game acceptance still open.
- Next: review remaining supplemental defence values, shipyard/dock
  pose offsets, and trim VFX against packed stat rows and TSPS before
  changing protocol-visible behavior.
