# Python_RS agent instructions

## Sailing continuation (rev243_testing)

For sailing cache-reader migration, architecture cleanup and sailing gameplay
continuation, **read `docs/sailing-cache-reader-progress.md` first** and execute
its first unfinished item. That file is the authoritative execution plan,
including the consolidation gate, reference pin, cache, test and push rules.
For this work fetch and push `rev243_testing`, use revision 243/cache 2796
and pin TSPS to `62775a1694d0c48baf44417f17206b018c784553`. These sailing-specific
branch/reference instructions take precedence over the browser-renderer
defaults below. Do not add readers or modules for already-owned responsibilities,
skip unresolved implementation work, or treat a loaded reader as a finished
gameplay feature. Remove completed items from the handover in each verified
commit. Explicit user instructions take precedence.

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

## Continuing planned work

Fetch the latest `rev243_WebGL` and preserve newer work. Read the plan named in
the request. For the WebGL actor upgrade, use `docs/TSPS-NPC-upgrade-plan.md`.
When asked to continue, take the next open item from the current branch.
If the implementation already matches TSPS, record the evidence, close that
item and proceed to the next verified difference.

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
Push verified changes to `rev243_WebGL`. Report the pushed commit, what was
verified and what remains open.
