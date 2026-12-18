# Python_RS agent instructions

## Working on rev243_refactor

Read this file and [PYTHON_RS_REFACTOR.md](PYTHON_RS_REFACTOR.md) in full
before starting or resuming work. That plan is the sole refactor handover.
Check the branch, working tree, remote head and changes since the plan was
last updated. Verify the next task against the live code. Preserve other work.

Work and publish only on `rev243_refactor`. Keep `main` and `rev243_testing`
unchanged. The latter is a source of individual ideas and regression tests.
Its restoration plan and full parity requirements do not apply here.

## Python-first API and engine work

Follow OpenRune’s approach to shared gameplay APIs. Start with what a
content author needs to express. Compare how scripts use the pinned API
and how the engine implements it. Adapt that division of work in place
using ordinary Python functions, classes and data structures.

- Content chooses the gameplay rules, rewards and feedback. Authors should
  be able to write a script without knowing engine phases, internal state
  layouts, packet encoding or how shared resources are cleaned up.
- The API exposes operations that scripts can reuse. When scripts repeat
  mechanics or reach into engine internals, improve the existing operation
  and migrate its callers. Avoid a separate helper for each activity.
- The engine enforces shared invariants and owns execution order,
  cancellation and cleanup. Verify those guarantees through real callers.
- Prioritise shared API and engine work. Fix confirmed bugs within that
  work and record unrelated gameplay gaps in the handover for later.
- Keep Python_RS standalone. Retain its readers and data formats. Do not
  introduce `or-cache`, YAML, Kotlin module layouts or build frameworks.
- Trace an existing content action from discovery through real input, the
  tick, output and cleanup. Identify the pain for its author and the old
  code that the change will remove. Check indirect callers and tests.
- Prefer an existing module when it owns the responsibility. Avoid file
  count targets. When a distinct responsibility has live callers and no
  suitable owner, create a clearly named module in the existing package
  and explain its purpose. Keep gameplay and API implementations out of
  `__init__.py`. Leave package initialisers empty unless package setup
  is required. Obtain explicit user approval before introducing a new
  top-level package or subsystem.
- Keep automatic discovery and narrow dependencies. Avoid speculative
  infrastructure, pass-through wrappers, new global state, manual registration
  and broad server access. Give each responsibility one production owner.
- By default, batch related changes in the active area that share callers,
  lifecycle or regression coverage. Start with the handover's first task.
  Keep unrelated responsibilities and architectural changes separate.
- Complete each behaviour before starting the next. Migrate all callers,
  remove superseded code and compatibility paths, and verify the live path.
  Resolve only prerequisites needed for that behaviour. After a small fix,
  continue with the other callers of the same shared responsibility.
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

Run focused behavioural tests immediately after each change. Cover the
normal path and relevant failure or interruption cases. Check packet
decoding, movement and actor state where affected. Fix failures before
moving on. For visual changes, verify the affected scene in game or with
the relevant local profiler when available. Record the reproduction and
what was observed.

Review the combined diff and run final regressions once per batch. Choose
coverage from the combined impact on production paths. For a scoped batch,
group all affected modules and shared-path regressions in one
`python -m unittest` invocation. For broad changes, run
`python -m unittest discover -s tests -t .` and `node --test tests/*.mjs`.
Full discovery covers the Python subsets. Avoid duplicate runs on unchanged
code. After fixes, rerun the checks affected by the edits. Report failures,
skips and unavailable checks.

Reuse parsed definitions from `tests.fixtures` and banking setup from
`tests.bank_fixture`. Treat shared data as read-only. Copy any definition
you need to change and give each case fresh player, inventory and world
state. Use named subtests for the same behaviour with different inputs.

Use the manual `WebGL visible draw` GitHub Actions workflow when the user asks
for it or when the change needs a repeatable CI capture or benchmark that local
verification cannot provide. Select the scenario for the changed path and link
the run when used. Routine fixes can ship after the relevant local verification.

Update the handover once per batch with the next concrete starting point
and any unfinished work. Fetch before publishing. Commit and push the
verified batch together to `rev243_refactor` only. Never force-push,
overwrite concurrent changes or merge into another branch. Fetch again and
verify the remote commit and files. Use the plan's reporting checklist for
implementation changes. Include the commit, checks, skips and remaining work.
