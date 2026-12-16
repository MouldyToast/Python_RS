# Python_RS agent instructions

## Port traceability

Match the upstream module structure and filenames, using snake_case for
Python files. At the top of each ported file, add a short comment naming
the upstream repository and the original file path relative to its root.
Do not add an automated traceability checker, manifest or other tracking tools.

<!-- BEGIN TEMPORARY OPENRUNE RESTORATION -->
## Temporary instructions for API and engine restoration on `rev243_testing`

These instructions override conflicting defaults below, including the instruction
to push to `main`. Verify the branch before editing. Publish restoration work
only to `rev243_testing`. Check remote changes first, push verified work and
verify the remote commit and files. Never force-push over concurrent work.

Read [the restoration plan](docs/OPENRUNE_ARCHITECTURE.md) in full at session
start and before resuming, including “continue” in the same session. It is the
sole plan and handover. Trace both implementations before editing, resolve
in-scope prerequisites first and compare again after testing. Keep incomplete
stages open even after publishing.

Use the pinned OpenRune-Server source for API and engine structure, names,
ownership, injection, automatic plugins, scripts, events, entity state,
interactions, queues, timing, cancellation and network responsibilities.
Match gameplay execution order in idiomatic Python. TSPS remains the reference
for client rendering and gameplay data.

Keep Python_RS standalone. Preserve `config.py`, `web/game-cache.json`, the
existing launch and shutdown paths, JSON saves, cache handling and lightweight
dependencies. Preserve existing data readers, including TOML content. Do not
port YAML settings, new parser frameworks, PostgreSQL, Central, JVM bridges
or deployment services. Keep those systems outside the restoration scope.
Trace a dependency to the gameplay behaviour it serves and use the existing
Python owner for any configuration, storage or runtime needs.

After verified API and engine parity, follow the plan's final cleanup step
on `rev243_testing`.
Remove this entire marked block, including both markers, before integration
into `main`. Integration requires separate authorization.
<!-- END TEMPORARY OPENRUNE RESTORATION -->

## Browser renderer implementation

Use revision 243 and OpenRS2 cache 2796 as configured in `web/game-cache.json`.
Use the latest `main` from https://github.com/RSPSApp/tsps as the code and logic
reference. Record the TSPS commit used for each change. TSPS `client/`
corresponds to Python_RS `web/`.

Trace the actual TSPS caller and callee before changing behavior. Follow its
module paths, filenames, symbols, ownership and execution order. Where Python_RS
owns the logic in the wrong file, move it into the module corresponding to TSPS
and update its callers. For packet changes, also verify the revision-243 producer,
mask, byte order and browser decoder.

## Revision 243 cache references

Use `data/osrs-dumps` as the first lookup for revision-243 cache-backed
work. Start from the available ID, symbol, interface component, script,
packet, or reproduction. Read the complete relevant definition and follow
its references. The dump includes decoded definitions, interfaces, CS2
scripts, and symbols. When a record or asset is missing from the dump,
look it up directly in the active cache.

- **Interfaces and client scripts:** Trace the interface and component
  through its layout, listeners, CS2 scripts, variables, and assets.
  Identify what opens or updates it, what runs on input, and which
  state changes reach the screen.
- **Sound and music:** Resolve the sound, ambient sound, jingle, or
  MIDI ID. Trace the trigger through loading, scheduling, playback,
  and any relevant volume, range, or loop settings.
- **Projectiles and spot animations:** Follow the graphic definition
  to its model and sequence. Trace the producer or packet through
  spawn timing, source and target coordinates, height offsets,
  movement, rendering, and expiry.
- **Actors, items, scenery, and maps:** Follow relevant definitions
  through variants, equipment slots, models, animations, materials,
  and region placements.

Use the active cache for the packed records and assets consumed at runtime.
Verify raw bytes, opcodes, or asset data when changing a decoder or
when the decoded dump leaves the behavior unclear.

Trace the corresponding path in TSPS, from the caller that
triggers the feature through the module that owns it to the consumer
that renders it, plays it, or updates state. Follow TSPS module paths,
filenames, symbols, ownership, and execution order. Use the
revision-243 cache to verify the data that flows through that path.

Record the IDs or symbols, the relevant caller and consumer, and the
expected result in the test or change notes. Verify the feature
through its normal entry point when the change crosses modules.

## Verification and delivery

Run the smallest test that proves the change. Use focused tests for packet
decoding, movement and actor state. For visual changes, verify the affected
scene in game or with the relevant local profiler when available. Record the
reproduction and what was observed.

Use the manual `WebGL visible draw` GitHub Actions workflow when the user asks
for it or when the change needs a repeatable CI capture or benchmark that local
verification cannot provide. Select the scenario for the changed path and link
the run when used. Routine fixes can ship after the relevant local verification.

Update the affected plan item and remove completed tasks from the active list.
Push verified changes to `main`. Report the pushed commit, what was
verified and what remains open.
