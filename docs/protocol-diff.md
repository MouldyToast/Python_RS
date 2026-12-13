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

The pinned 239 audit identifies the old layout for all five probes, while the pinned 243 audit identifies the target layout. In the offline regression a seven-byte IF_OPENSUB with opcode 1 and the old transform order is still flagged for a codec port.
