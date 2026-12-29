# Python_RS agent instructions

Follow the user's task and target branch. Check the remote, branch, recent
changes and working tree before editing. Use `main` by default. Preserve
concurrent work. Consult a roadmap only when the task concerns that plan.
Keep branch-specific checkpoints and sequencing in the relevant plan.
For a review or investigation, report findings and leave files unchanged
unless the user requests edits. Keep documentation-only work scoped to the
requested guides.

## Reference hierarchy

Use revision 243 and OpenRS2 cache 2796 as configured in
[web/game-cache.json](web/game-cache.json).

1. **RuneLite rev243 establishes client behaviour.** Follow the supplied
   revision 243 injected client from the real caller through state changes,
   rendering and interaction. Use `direct/` in `rev243-deob-bundle.zip` for
   callbacks and hooks, `classes.tsv` for names and `deob/` to clarify control
   flow. Check disputed branches and missing methods against the original
   class bytecode. Distinguish injected RuneLite features from game logic.
2. **The packed cache establishes the data.** Resolve the exact definitions,
   assets, placements and selector values used in the reproduction. Use the
   decoded dumps for lookup and the packed records to settle discrepancies.
3. **[TSPS](https://github.com/RSPSApp/tsps) guides browser implementation.**
   Compare its WebGL, worker, streaming and storage paths with Python_RS.
   Preserve the result established by the client and cache when adapting
   those paths to the browser.
4. **Python_RS measurements establish performance.** Compare the same
   inputs, settings, cache state and hardware before and after a change.
   For visible changes, measure through the first correct interactive frame.

When references disagree, reproduce the smallest affected case. Record the
client method, cache IDs, relevant state and evidence for the chosen result.
If a reference is unavailable, identify what remains unverified. Keep client
archives, decompiled sources and packed cache files outside version control.

For server gameplay, follow the Python_RS producer and its callers. Use
[OpenRune](https://github.com/OpenRune/OpenRune-Server) for gameplay comparisons
where relevant and honour any revision pinned by the applicable plan.
Keep gameplay in `content/`, reusable operations in `api/` and shared execution
in `engine/`.

## Browser renderer implementation

For browser implementation work, refresh TSPS `main` and record the full
commit used for comparison. TSPS `client/` corresponds to Python_RS `web/`.
Trace the actual caller and callee, including module paths, ownership,
execution order, early returns, fallback and cleanup. Follow the corresponding
module structure when moving logic and update all affected callers together.
Remove superseded workarounds once the replacement is verified.

For packet changes, trace the revision 243 producer, mask, byte order,
decoder and final consumer. Check both clients when they share the path.
Preserve existing launch commands, cache discovery, JSON saves, tick order,
licences, attribution and source notices.

## Revision 243 cache references

Use `data/osrs-dumps` as the first lookup for revision-243 cache-backed
work. Start from the available ID, symbol, interface component, script,
packet, or reproduction. Read the complete relevant definition and follow
its references. The dump includes decoded definitions, interfaces, CS2
scripts, and symbols. When a record or asset is missing from the dump,
look it up directly in the active cache.

- **Interfaces and client scripts** — Trace the interface and component
  through its layout, listeners, CS2 scripts, variables, and assets.
  Identify what opens or updates it, what runs on input, and which
  state changes reach the screen.
- **Sound and music** — Resolve the sound, ambient sound, jingle, or
  MIDI ID. Trace the trigger through loading, scheduling, playback,
  and any relevant volume, range, or loop settings.
- **Projectiles and spot animations** — Follow the graphic definition
  to its model and sequence. Trace the producer or packet through
  spawn timing, source and target coordinates, height offsets,
  movement, rendering, and expiry.
- **Actors, items, scenery, and maps** — Follow relevant definitions
  through variants, equipment slots, models, animations, materials,
  and region placements.

Verify raw bytes, opcodes or asset data in the active cache when changing
a decoder or when the decoded dump leaves the behaviour unclear.

Record the IDs or symbols, the relevant caller and consumer, and the
expected result in the test or change notes. Verify the feature
through its normal entry point when the change crosses modules.

When upgrading the revision, follow the [cache snapshot instructions](web/README.md#updating-the-cache-snapshot).
Compare RuneLite's latest GPU regions with the pin in the
[map area importer](web/scripts/runelite/import-map-areas.mjs). Review the
changes, update the pin and BSD notice together, regenerate and run the
importer with `--check`. That check compares against the pin only.

## Verification and delivery

Start with the smallest check that proves the change. Add a regression test
for a confirmed defect. Cover interrupted operations, stale state, rollback
and cleanup where relevant. Keep mutable fixtures isolated.

| Scope | Checks |
|---|---|
| Documentation | Verify claims, links, incoming anchors and the final diff. |
| Bounded change | Exercise the affected callers, normal entry point and adjacent integrations. |
| Broad or uncertain impact, shared execution, queues, movement, persistence or test tooling | Run the full Python and Node suites. |
| Login, protocol, tick order or client compatibility | Run the full suites and verify the affected native and browser integrations. |

Use Python 3.12+, Node.js and an extracted cache for integration tests.
Check existing project files before downloading another copy. For a custom
test cache, point `OSRS_CACHE_2796` and `PYTHON_RS_TEST_CACHE` at the same
directory. See [browser test setup](web/README.md#updating-the-cache-snapshot)
for Playwright, Pillow and Chromium. Set `PYTHON_RS_CHROMIUM` only for a
known working executable. The [verification runner](tools/verify.py) checks
browser launch and serialises browser suites.

- Run a focused Python check with `python -m unittest` and a dotted test name.
- Pass dotted test names or `tests/*.mjs` paths to `python -m tools.verify`
  for grouped checks. Run `python -m tools.verify --full` for full coverage.
- Inspect the reported logs, state and screenshots for live login failures.
  Reproduce the failed scenario and repeat the affected end-to-end sequence.
  Investigate skips, empty selections and failures.

Verify visual changes in game or with the relevant profiler. Record the
reproduction and what you observed. Use the manual
[WebGL visible draw workflow](.github/workflows/webgl-visible-draw.yml)
when requested or when local checks cannot provide the required capture.
Select the affected scenario and link the run when used.

Update only the relevant plan item when the task includes plan maintenance.
Review the diff and fetch the target branch again before publishing. Push
verified changes to `main` unless the user specifies another branch or
requests local work only. Never force-push or overwrite concurrent changes.
Verify the remote commit and files. Report what changed, what was checked
and any remaining gaps.
