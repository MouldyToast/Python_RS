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

Improve the existing server in place so authors can write ordinary gameplay
content inside its own module. Use OpenRune for scripting patterns, behaviour,
ownership and execution order. Keep the design idiomatic to Python_RS.

- Trace an existing content action from discovery through real input, the
  tick, output and cleanup. Identify the pain for its author and the old
  code that the change will remove. Check indirect callers and tests.
- Default to zero new production files. Consolidate existing code first.
  Justify each new file with a distinct responsibility, a live caller and
  the reason the existing owner cannot serve it cleanly. Obtain explicit
  user approval before introducing a new top-level package or subsystem.
- Keep automatic discovery and narrow dependencies. Avoid speculative
  infrastructure, pass-through wrappers, new global state, manual registration
  and broad server access. Give each responsibility one production owner.
- Complete one behaviour at a time. Switch its callers, remove the obsolete
  implementation and verify the live path before starting unrelated work.
  Remove compatibility paths with their last callers. If blocked, resolve
  the smallest prerequisite for that same behaviour.
- Preserve gameplay, data, revision 243, cache 2796, existing readers, JSON
  saves, configuration, launch and shutdown commands, both transports and
  lightweight dependencies. Keep client rendering and gameplay data changes
  separate from server refactoring.

## When behaviour is missing

1. Reproduce the gap through the real caller. Check whether Python_RS
   already implements the behaviour elsewhere or only lacks registration,
   wiring or a lifecycle step.
2. Before writing production code, trace the pinned OpenRune caller
   through validation, state changes, scheduling and cleanup. Identify
   which actor or system owns the work and what must finish or stop if
   the initiating player disconnects. Search by behaviour and related
   actions when names differ.
3. Adapt that ownership and execution order in the simplest existing
   Python_RS path. Fix misplaced ownership at its source. Never introduce
   fake actors, stand-in combat state, dummy services or parallel queues
   in production to keep a caller working. Keep test doubles in tests.
4. If the pin lacks the exact feature, use its closest working example,
   verified Python_RS behaviour and revision data. Preserve known gameplay.
   Record any unresolved rule instead of guessing.
5. Test the normal path and the relevant interruption or cleanup boundary.
   Name the OpenRune caller and owner, the Python_RS equivalent and any
   intentional differences in the commit or change report.

## Readable code and comment removal

Write code that reads clearly without explanatory comments. Use descriptive
names, named constants, direct control flow and focused functions. If a block
needs narration, simplify it first. Express edge cases in named tests.

As you refactor, remove redundant comments and docstrings, commented-out code,
section banners, stale notes and migration history from the affected code.
Keep source comparisons in the plan or commit. Preserve required attribution,
licences, tool directives and documentation consumed at runtime. Keep a brief
reason only when an external constraint cannot be expressed clearly in code
or tests. Avoid unrelated comment-only sweeps.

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

During iteration, run the affected cases. For final verification, group the
affected modules and shared-path regressions in one `python -m unittest`
invocation. A passing broader run on the same code already covers its
subsets. For broad changes, use `python -m unittest discover -s tests -t .`
and `node --test tests/*.mjs`. Report skipped and unavailable checks.

Reuse parsed definitions from `tests.fixtures` and banking setup from
`tests.bank_fixture`. Treat shared data as read-only. Copy any definition
you need to change and give each case fresh player, inventory and world
state. Use named subtests for the same behaviour with different inputs.

Use the manual `WebGL visible draw` GitHub Actions workflow when the user asks
for it or when the change needs a repeatable CI capture or benchmark that local
verification cannot provide. Select the scenario for the changed path and link
the run when used. Routine fixes can ship after the relevant local verification.

Update the refactor plan with the current owner, migrated callers, removed
paths, verification, gaps and next concrete task. Fetch before publishing.
Commit and push verified work to `rev243_refactor` only. Never force-push,
overwrite concurrent changes or merge into another branch. Fetch again and
verify the remote commit and files. Use the plan's reporting checklist for
implementation changes. Include the commit, checks, skips and remaining work.
