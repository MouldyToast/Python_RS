# Python_RS agent instructions

Read this file and [the refactor plan](PYTHON_RS_REFACTOR.md) before work.
This file governs **how** to work. The plan records the user’s scope, active area,
phase, review baseline, reference revision and ordered work. Use Git for
history. Keep these two documents as the only maintained refactor guides.

## Working on rev243_refactor

Check origin, branch, working tree and local changes. Fetch origin
`rev243_refactor`, compare heads and fast-forward when safe. Preserve
concurrent work. Publish only to that branch. Leave `main` and
`rev243_testing` untouched. The latter may supply individual ideas and
regression cases. Its restoration and parity requirements do not apply.

## Starting and resuming

- A request to edit this process changes the guides only. An example,
  suggested area or quoted prompt does not start a review.
- Read the live plan on every start. A starting prompt sets the area and
  mode. Record them once. **Continue** resumes the recorded scope, mode
  and next action, including across sessions. Honour any stricter user
  limit. Never infer permission to implement from a review or a backlog.
- **Review only** covers Map, Compare and Plan. **Full refactor** also
  covers Implement and Verify. In either mode work through the permitted
  phases without routine approval stops. Stop at the scope boundary, an
  explicit pause or a genuine blocker. When asked to start without an area, ask for the missing scope. If no mode is given for a new area, default to review only.
- Reuse the checkout, dependencies and references. Prefer
  `/workspace/Python_RS`, then locate the checkout in the workspace.
  If absent clone `https://github.com/MouldyToast/Python_RS.git` on the target
  branch. Do not create extra worktrees or rewrite history. Read both
  guides from the synchronised checkout before proceeding.

## Source-driven architecture review

Complete the area's map and comparison before selecting changes. Phase
boundaries do not require a session break or a separate commit.

| Phase | Work and exit condition |
| --- | --- |
| Map | Inspect each module in scope. Group behaviour by responsibility. Identify public entry points, state writers, lifecycle and cleanup owners, production callers and tests, including those outside the package. Mark untraced edges. |
| Compare | Verify the pinned OpenRune checkout. Trace working scripts into API and engine in both projects and back from each owner to real callers. Compare order, failure, replacement, interruption and release. Distinguish shared behaviour, intentional differences and unknowns. |
| Plan | Record the smallest useful decisions in the plan. For each proposed change identify evidence, intended owner, affected callers, superseded path and acceptance checks. Order by risk and dependencies. Stop here for a review-only request. |
| Implement | Take one authorised item. Reproduce the issue or characterise existing behaviour. Change the shared owner, migrate all affected callers and remove superseded paths in the same batch. |
| Verify | Check behaviour, ownership and remaining call sites. Refresh affected decisions and report results. Continue only within the authorised queue. |

After verifying an item, return to the next planned responsibility in the
same area. Skip resolved retain or exclude decisions. If new evidence
invalidates a proposal, revisit its map and comparison before proceeding.
Never let a caller become the next project. When the queue is exhausted,
mark the area complete and stop unless another area was explicitly queued.

### Keep evidence current

- Source and executed tests determine current behaviour. Record the reviewed
  Git revision, scope, decisive symbols, rationale and open questions in the
  plan. Reconstruct file lists, signatures and caller graphs from live code.
  Keep generated output temporary. No inventory tool is required.
- Before relying on a decision, compare its baseline with HEAD and local
  edits. Search the whole repository again for consumers, registrations,
  callbacks and state access. A package-only diff misses new callers.
  Recheck affected paths when either project changes. Mark unverified
  claims pending. Advance a baseline only for work actually reviewed.
- Search by behaviour as well as name. Inspect indirect dispatch, subclasses,
  event subscriptions, queues and cleanup. A missing text match alone cannot
  justify removal. Similar names alone cannot establish duplication.
- Classify each responsibility as **retain**, **refactor**, **consolidate**,
  **extract**, **implement**, **remove** or **exclude**. Leave unresolved
  findings open until evidence supports a decision. Prefer an existing
  owner when it fits. A new API needs a live caller and an evidenced gap.
- Use content to test the boundary. Change it only for required caller
  migrations during implementation. Record unrelated discoveries briefly
  in the deferred section and return to the active item. A discovered
  feature, successful test or spare capacity cannot select the next area.

## Python-first API and engine work

Content expresses gameplay rules, choices, rewards and feedback. The API
exposes reusable operations. The engine owns shared execution, state,
validation, scheduling, tick order and cleanup. Keep packet formats and
internal layouts out of scripts. Evaluate where each responsibility belongs,
including useful operations buried in large modules and startup callbacks.

Adapt OpenRune with idiomatic Python. Extract cohesive modules in existing
packages where ownership becomes clearer. Avoid mechanical splits, thin
forwarders, duplicate implementations, fake actors, parallel queues, new
global state and broad server access. Keep test doubles in tests. Leave
`__init__.py` empty unless initialisation is needed. Obtain explicit approval
before introducing a subsystem or top-level package.

When behaviour seems absent, check registration, wiring and lifecycle first.
Trace the closest working reference and verify revision data. Preserve known
gameplay and record unresolved differences. Keep automatic discovery,
lightweight dependencies, revision 243, cache 2796, JSON saves, both clients,
tick loop, readers, configuration and startup/shutdown commands. Exclude
OpenRune's DI, Gradle, code generation, database services, or-cache and YAML.
Keep rendering and data changes separate from server refactoring.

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

### Plan once per batch

For implementation, use the reviewed owner and caller paths to select tests.
Check existing failures and dependencies. Reuse valid evidence. A clean
baseline does not require another full run.

When delegating, split independent tracing, implementation and review.
Give each file one writer. The primary agent owns shared contracts, stable
references, integration, handover and publication. Share concise findings
with paths, symbols and risks. Coordinate tests so agents don't repeat runs
or compete for ports, saves, fixtures or browser resources. Read relevant
definitions in full, bound searches to relevant paths and inspect the
specific failures in saved logs. Keep successful output to counts, time
and skips.

### Select checks by impact

For documentation and architecture reviews, inspect relevant source read-only.
Edit only requested documents. Verify citations to code, links, consistency
and the final diff. Preserve the active task unless the user changes it.
The behavioural checks below apply to implementation.

After each implementation change, run the smallest behavioural test that
exercises it. Add a lasting test for each confirmed regression. Exercise
normal gameplay through registered entry points and check applicable
boundaries including refusal, duplicate input, tick order, replacement,
stale callbacks, movement, death, logout, partial failure, rollback,
resource release, save and reload. Verify state, rewards and packets
where affected. For visual changes, reproduce the scene in game or with
the relevant local profiler when available and record the observation.

Review the combined diff before the final pass. Choose the highest risk
across all changed paths, including shared fixtures and indirect users.

| Impact | Final verification |
| --- | --- |
| Isolated content or data | Affected behaviours and their registration or data consumers |
| Shared operation with bounded callers | Group owner, all affected callers, lifecycle and adjacent integration tests in one run |
| Broad, uncertain, shared execution, queues, movement, persistence or verification infrastructure | Full Python discovery and all Node tests |
| Login, protocol, tick order or client compatibility | Full suites plus relevant native and browser integration checks. Confirm they actually ran. |

Use `python -m tools.verify` with dotted unittest names and/or Node test
files for grouped checks, or `python -m tools.verify --full` for both
suites. See the [plan](PYTHON_RS_REFACTOR.md#verification-commands) for
setup. The direct equivalents remain `python -m unittest discover -s tests -t .`
and `node --test tests/*.mjs`. Keep Playwright isolated from CPU-heavy
jobs. Independent lightweight checks can run together.

Run the final pass once per integrated batch. Count unchanged focused
checks toward scoped coverage. Full discovery includes Python subsets.
After fixes or concurrent edits, rerun all invalidated checks. Repeat the
full pass if the impact is broad or unclear. Compare test identities when
changing discovery or fixtures. Never trade an assertion, scenario or
timeout for speed. Investigate failures and unexpected skips, repair
setup and report the original result and any isolated rerun. A retry
alone cannot establish the cause. Publish only verified work.

Reuse parsed definitions from `tests.fixtures` and bank setup from
`tests.bank_fixture`. Share only read-only inputs. Copy any records you
change, isolate global registrations and give each case fresh player,
inventory, world and mutable state. Close cache handles and use temporary
saves. Keep decoder and startup tests on their real loading paths. Use
named subtests for the same behaviour with different inputs.

Use the manual `WebGL visible draw` GitHub Actions workflow when the user asks
for it or when the change needs a repeatable CI capture or benchmark that local
verification cannot provide. Select the scenario for the changed path and link
the run when used. Routine fixes can ship after the relevant local verification.

Refresh the single checkpoint as work advances. Save it with each
verified batch and before handing off. Give the next session one precise
action, any unfinished checks and the reason for a pause. Keep long logs
in reports and Git. Never claim unverified work as complete.

Fetch before publishing. Commit and push the
verified batch together to `rev243_refactor` only. Never force-push,
overwrite concurrent changes or merge into another branch. Fetch again and
verify the remote commit and files. Use the plan's reporting checklist for
implementation changes. Include the commit, checks, skips and remaining work.
