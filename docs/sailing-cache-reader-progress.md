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

## Next unfinished reader items

Dock geometry and access checks still require verified supplemental
information; the existing packed dock reader alone does not establish
shore positions or authored access behavior. Other outstanding reader
families in the handover are crew 173, port tasks 197–198, charting 154 and
typed tables, and seas/hazards 200–201. Do not treat prior gameplay guard
commits as completing these reader items.

Verification: `test_sailing_appearance_tables.py` and
`test_sailing_catalog_tables.py` use synthetic fixtures for malformed/missing
data and the installed cache for schema/count/reference audits. The live
client and authored gameplay acceptance checks remain unverified.
