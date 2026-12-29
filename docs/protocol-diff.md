# Compare pinned protocol revisions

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

For manual revision 243 client checks, search `named/src/` in `r243.zip`
first. Follow the [client reference guide](../AGENTS.md#client-and-rendering-references)
to verify field order, widths, byte order, transforms and masks in the live
encoder or decoder. The archive's `named/changes.tsv` compares 241 with 243.
Even a `same` row can hide a layout change. Use the pinned probes for 239 → 243.

The pinned 239 audit identifies the old layout for all five probes, while the pinned 243 audit identifies the target layout. In the offline regression a seven-byte IF_OPENSUB with opcode 1 and the old transform order is still flagged for a codec port.

## Include cache references in the same report

Supply two decoded `osrs-dumps` directories to include the cache audit. Keep the selected dump snapshots with the upstream pins for the upgrade. For the historical 239 → 243 rehearsal, export `data/osrs-dumps` from the pinned `rev239` tree into a separate directory and use the current revision-243 dump as the target.

```powershell
python -m tools.protocol_diff @comparison --python-ref HEAD --python-catalogue net/protocol_defs_r243.py --old-dumps ../rev239-dump/data/osrs-dumps --target-dumps data/osrs-dumps > upgrade-audit.md
python -m tools.cache_diff --python-ref HEAD --old-dumps ../rev239-dump/data/osrs-dumps --target-dumps data/osrs-dumps --format json
```

The audit follows OpenRune's approach of checking project references against a target snapshot and reporting the files that use them. Python_RS reads declarations, aliases and common import-based usages from the pinned Git tree without executing that tree's Python. It reuses the dump readers for interfaces, varbits, client scripts and inventories. It reports missing and unassigned symbols, mismatched declarations, and changes such as an unchanged varbit ID with a different parent or range. JSON includes every audited declaration. Markdown lists differences and items needing review. [OpenRune GamevalChecker](https://github.com/OpenRune/OpenRune-Server/blob/599c8b77b8c9ad8965535d91b90a00c35521a8e5/or-cache/src/main/kotlin/dev/openrune/tools/GamevalChecker.kt)

This audit covers the shared declarations in `api/config/refs.py` and inventory capacities in `engine/game/inv.py`. Caller locations are a static index of common imports and attribute references. Hardcoded IDs, runtime lookups, definition formats, and packed cache verification need separate evidence. Verify the revision and provenance of both decoded dumps when supplying them. For a future revision upgrade, keep changed definitions in the review even when Python already declares the target ID.
