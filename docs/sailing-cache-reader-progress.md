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
shore positions or authored access behavior. Other outstanding reader
families in the handover are charting 154 and typed tables, and seas/hazards
200–201. Runtime consumption of the existing readers is still pending. Do not treat prior gameplay guard
commits as completing these reader items.

Verification: `test_sailing_appearance_tables.py` and
`test_sailing_catalog_tables.py` and `test_sailing_progress_tables.py` use synthetic fixtures for malformed/missing
data and the installed cache for schema/count/reference audits. The live
client and authored gameplay acceptance checks remain unverified.
