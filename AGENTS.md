# Python_RS agent instructions

## Working on rev243_refactor

Read this file and [PYTHON_RS_REFACTOR.md](PYTHON_RS_REFACTOR.md) in full
before starting or resuming work. That plan is the sole refactor handover.
Check the branch, working tree, remote head and changes since the plan was
last updated. Verify the next task against the live code. Preserve other work.

Work and publish only on `rev243_refactor`. Keep `main` and `rev243_testing`
unchanged. The latter is a source of individual ideas and regression tests.
Its restoration plan and full parity requirements do not apply here.

## Server and content development

Make ordinary gameplay content easy to write inside its own module. Follow
OpenRune for the selected behaviour, ownership and execution order. Use
idiomatic Python and existing Python_RS facilities. Kotlin file layout, class
counts, bindings and deployment infrastructure are outside the goal.

- Trace an existing content action from discovery through real input, the
  tick, output and cleanup. Identify the pain for its author and the old
  code that the change will remove. Check indirect callers and tests.
- Refactor the current owner first. Add a file or abstraction only for a
  distinct responsibility with a production caller. Prefer explicit, narrow
  dependencies. Keep automatic discovery. Avoid new global state, manual
  registrations, broad server access and duplicate execution paths.
- Complete one behaviour at a time. Switch its callers, remove the obsolete
  implementation and verify the live path before starting unrelated work.
  If blocked, resolve the smallest prerequisite for that same behaviour.
- Preserve gameplay, data, revision 243, cache 2796, existing readers, JSON
  saves, configuration, launch and shutdown commands, both transports and
  lightweight dependencies. Keep client rendering and gameplay data changes
  separate from server refactoring.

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

Update the refactor plan with the current owner, migrated callers, removed
paths, verification, gaps and next concrete task. Fetch before publishing.
Commit and push verified work to `rev243_refactor` only. Never force-push,
overwrite concurrent changes or merge into another branch. Fetch again and
verify the remote commit and files. Report what became easier for content
authors, what was removed, the commit, checks, skips and remaining work.
