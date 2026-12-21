# Python_RS agent instructions

Read this guide and [the live plan](PYTHON_RS_REFACTOR.md) in full before work.
The plan is the only checkpoint. Editing these guides or quoting a prompt
does not start a review.

## Eight objectives

1. **Map the target before editing.** For a targeted refactor, read the
   named file in full. Account for every function, class and module-level
   responsibility. For a wider target, do this for every module in scope.
   Trace callers, dependencies, state changes, failure, interruption,
   cleanup and tests. Finish the map, comparison and ordered plan before
   changing production code or tests.
2. **Search the whole repository.** Find existing capabilities, duplicate
   handling and misplaced responsibilities by behaviour, state access and
   name. Check indirect callers, discovery, registrations, callbacks,
   inheritance and partial implementations before declaring code unused.
3. **Compare with the pinned OpenRune revision.** Follow real scripts through
   API and engine in both directions. Adopt useful ownership and lifecycle
   ideas selectively in idiomatic Python. Skip unrelated features and layouts.
4. **Give each responsibility one owner.** Reuse existing operations.
   Content defines gameplay, the API exposes reusable operations and the
   engine owns shared execution and lifecycle. Move misplaced logic and
   consolidate duplicates while preserving distinct failure guarantees.
   Require a live caller and a demonstrated gap before adding an API.
5. **Simplify the code.** Improve names, control flow and function boundaries.
   Remove proven dead code, redundant abstractions, pass-through wrappers,
   historical notes and comments that restate the code. Keep explanations
   of intent, constraints and non-obvious behaviour.
6. **Keep Python_RS lightweight and standalone.** Prefer existing Python
   facilities and focused modules. Exclude OpenRune's dependency injection,
   Kotlin module hierarchy, Gradle, code generation, database services,
   `or-cache` and YAML. Avoid new frameworks, parallel queues and synthetic
   production actors. Obtain approval for a new subsystem or top-level package.
7. **Follow the responsibility across files.** A single file is the starting
   point. Include other files as needed to consolidate the same operation,
   correct ownership, migrate all callers and verify behaviour. Remove
   superseded paths in the same batch. Preserve gameplay and limit incidental
   content edits to migration. Record unrelated findings briefly and stop
   tracing them. Stay within scope without routine approval stops.
8. **Verify and publish.** Choose checks by actual impact, regardless of
   file count. Preserve other work, keep the checkpoint current and verify
   the published files. Follow the completion and reset rules below.

## Project constraints

- Keep revision 243, cache 2796, automatic discovery, JSON saves, both
  clients, tick order, existing readers, configuration and launch commands.
  Preserve licences, attribution, directives and runtime documentation.
- Keep renderer and data work separate. For cache-backed changes trace
  definitions from `data/osrs-dumps` to runtime consumers. Verify missing or
  ambiguous data and decoder changes against the packed cache.
- For browser work refresh [TSPS](https://github.com/RSPSApp/tsps) main
  before each relevant change and record its full SHA. Follow the actual
  `client/` paths, symbols, ownership and execution order in `web/`. Verify
  packet producers, masks, byte order and decoders where relevant.

## Verification and delivery

| Impact | Required checks |
| --- | --- |
| Guides or review only | Check evidence, links, consistency and diff. Edit documentation only. |
| Bounded change | Exercise the owner, all affected callers, registration, lifecycle and adjacent integrations. |
| Broad or uncertain impact, shared execution, queues, movement, persistence or verification tools | Full Python and Node suites. |
| Login, protocol, tick order or client compatibility | Full suites plus relevant native and browser integration. Confirm both ran. |

Characterise behaviour before editing. Add regression tests for confirmed
bugs. Check normal and interrupted paths, stale state, rollback and cleanup
as applicable. Isolate mutable fixtures. Verify visual changes in game or
with the relevant profiler. Run the WebGL visible draw workflow on request
or when local checks cannot provide the required capture.

Use [the verification commands](PYTHON_RS_REFACTOR.md#verification-commands).
Avoid redundant runs. Rerun invalidated checks and investigate failures,
empty selections and skips. Preserve assertions, scenarios and timeouts.

Fetch before publishing. Commit verified work with its checkpoint only to
`rev243_refactor`. Never force-push or overwrite concurrent changes. Fetch
again and compare the remote commit and files. Report decisions, checks,
failures, skips and remaining gaps. For implementation include caller
migrations, automated versus manual coverage and per-file changes from
`git diff --name-status -M` and `git diff --numstat -M`. Separate production
totals (+/−/net) from tests, documentation and data.

After every completed refactor, publish and verify the completed checkpoint
with the final changes so Git preserves the map, decisions and test results.
Then reset only [Current checkpoint](PYTHON_RS_REFACTOR.md#current-checkpoint)
to idle in a separate documentation commit. Preserve standing pauses and
deferred work. Push and verify the reset. Keep unfinished work active.
