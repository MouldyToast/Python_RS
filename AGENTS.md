# Python_RS agent instructions

Read this guide and the [documentation index](docs/README.md) first. Identify the plan,
references, evidence and component READMEs for the requested responsibility.
Read those documents in full before editing. Unrelated plans can stay closed.
Respect the requested scope. Review and documentation work never start a
checkpoint, change application files or imply implementation acceptance.

## Improve the server within each existing task

When changing a server responsibility, revisit the assumptions behind it.
For client-visible behaviour, trace which values the revision 243 client
reads and the order in which it applies them. Check game data against
packed cache 2796. Distinguish these requirements from server gameplay
decisions. The client alone cannot establish drop rates or combat formulas.

When a workaround hides a verified defect, fix the cause where the server
owns that behaviour. Verify affected callers and both clients where
relevant. Preserve proven behaviour and optimisations. For issues outside
the task, note the evidence and next check in the existing handover.
Keep the current roadmap order and scope. No separate audit or plan is
required.

## One responsibility at a time

Keep one checkpoint active. A session can complete several related
responsibilities in sequence. Repeat the full process for each one.
An explicit scope, review-only request or stopping point always takes
precedence.

1. **Resume.** Check the branch and recent changes. Continue the active
   responsibility or take the first unchecked item in roadmap order.
   If all are complete, stop. Honour explicit review-only requests without
   changing code or marking implementation complete.
2. **Trace and compare.** Read the starting file in full. Map each
   responsibility from callers through API and engine to state changes,
   interruption, failure and cleanup. Search the whole repository for
   equivalent handling, including registrations, callbacks, inheritance,
   aliases, direct state access and tests. For gameplay, compare real scripts and
   processors at the pinned OpenRune revision and identify simplifications.
   Put a brief working map, decisions and ordered plan in the current
   checkpoint before editing code or tests.
3. **Consolidate.** Follow the selected responsibility across files. Reuse
   existing operations. Keep gameplay in content, reusable operations in the
   API and shared execution in the engine. Migrate every affected caller and
   remove superseded paths in the same verified batch. Search again for old
   uses. Preserve differences in timing, cancellation and failure guarantees.
4. **Simplify.** Improve names and control flow. Remove proven dead code,
   redundant wrappers and stale comments. Keep explanations of intent and
   constraints. Limit content changes to caller migration. Leave unrelated
   features for later. Raid features remain paused.
5. **Verify and hand over.** Apply the project and roadmap checks to this
   responsibility. Record its evidence, decision and one next action.
   Commit and push its verified changes separately and verify the remote
   commit and files before moving on.

Continue automatically to the next related item in roadmap order when
the request covers it, its dependencies are satisfied and there is enough
time to investigate, implement, verify and hand it over in full. For an
open-ended roadmap request, stay within the active stage unless the user
authorises a wider scope.

Stop when the requested work is complete or a condition above fails.
If required evidence, manual acceptance or an owner decision is missing,
or a regression remains unresolved, keep the affected work open and
record the exact next check. Stop there unless the roadmap explicitly
allows independent work while that check is pending. Never skip checks
or combine acceptance decisions to fit more work into a session.

Use OpenRune selectively. Prefer lightweight Python and require a live caller
and a demonstrated gap for new APIs. Avoid parallel queues, synthetic actors,
dependency injection frameworks, Kotlin module layouts, Gradle, code generation,
database services, `or-cache` and YAML. Obtain approval for a new subsystem
or top-level package.

## Multi-agent investigation and verification

You are explicitly authorised and encouraged to spawn multiple independent
sub-agents whenever delegation improves depth, accuracy, coverage, reliability
or speed. No repeat request is needed. Consider parallel work at the start of
each substantial task and as dependencies emerge. Use fresh agents in
successive waves where useful. Keep trivial work local. When prior conclusions
could bias a review, start with a fresh context and supply only the task,
applicable rules and authorised evidence. Withhold prior hypotheses and
other reviewers' findings until independent conclusions are recorded.

Delegate parts of the current responsibility only. All agents follow this
guide, the selected plan, reference pins, approval boundaries and stopping
points. The coordinator owns scope, architecture, integration, verification
and delivery. Only the coordinator may commit or push unless the user
explicitly authorises otherwise.

### Trace references and establish parity

- For substantial comparisons, assign independent traces of Python_RS and
  each relevant reference (e.g. TSPS and the revision 243 client). Give
  investigators the exact revision, commit or archive digest and the question
  each source can answer. Apply the source priorities below. Separate
  original client behaviour from RuneLite injections, plugins and extensions.
- Follow the trace in step 2 through every relevant dependency. Account for
  initialisation, dispatch, event and tick order, replacement, validation,
  exceptions, persistence and cleanup. For client-visible paths connect
  packet producers to decoders, scripts, state and presentation. Trace
  equivalent callers even when they bypass the expected API.
- Require reproducible evidence for material claims. Identify the build,
  files, symbols, signatures and relevant lines or instruction offsets.
  Record the call chain, conditions, state changes, controls, observed
  results and limits. Distinguish runtime observations, possible paths in
  code, inference and unknowns. Keep relevant failures and counterexamples.
- The coordinator checks decisive evidence directly and resolves conflicting
  accounts against the authoritative source or a distinguishing test. Agent
  agreement, names and comments cannot establish behaviour. Identify exact
  matches, gaps, partial or incorrect behaviour, timing differences,
  duplication and unverified assumptions. Preserve required behaviour in
  Python_RS architecture. Justify and disclose any deviation.

### Plan, implement and challenge

- For substantial plans, investigate reusable infrastructure, missing
  dependencies, migration order, legacy removal, compatibility and risks
  before settling the design. Define independently verifiable stages with
  scope, references, prerequisites, affected callers, expected behaviour,
  checks, completion criteria, open questions and continuation instructions.
  Have an independent reviewer challenge omissions and assumptions. Resolve
  material objections before finalising the plan. Planning grants no
  implementation authority.
- For difficult or recurring bugs, give fresh investigators the original
  symptoms and reproduction conditions. Require expected and actual
  behaviour, the failing path, competing causes, a distinguishing test,
  the proposed correction and regression risks. Reproduce the failure where
  practical and establish the cause before editing. Repeat the failing
  scenario after the fix.
- Before parallel edits, agree on behaviour, interfaces and ownership.
  Assign disjoint files where practical and sequence shared edits. Each
  implementer checks their changes and reports limitations. The coordinator
  reviews the combined diff, reconciles interfaces and verifies the
  integrated result against the checks below.
- For substantial or high-risk changes, use a fresh reviewer outside the
  implementation team where practical. Have them derive expectations
  independently before inspecting the solution. Challenge missed callers,
  boundary cases, state corruption, resource leaks, timing, leftover paths,
  performance and tests that could pass despite a defect. Require evidence,
  correct confirmed defects in scope and repeat affected checks.

Coordinate memory, ports, processes and mutable fixtures. Schedule heavy
suites and benchmarks separately when contention could distort results or
exhaust resources. Keep temporary investigation tools outside production
code. Reconcile all findings before delivery. Report material investigations,
reference differences, review findings, corrections and remaining uncertainty
with the verification results. Passing tests alone cannot establish parity.

## Gameplay review for every item affecting gameplay

Before editing, trace both callers of the shared operation and gameplay that
implements the same behaviour independently. Search by behaviour across
`content/`, `api/` and `engine/`. Include tick listeners, local queues,
pending state, callbacks and direct mutations even when they never import
the shared helper. Record each mechanism, its owner and callers, and the
corresponding pinned OpenRune script and processor where available.

Compare timing, replacement, protection, cancellation, failure and cleanup.
Where the same execution rules apply, migrate the callers and retire the
duplicate code and registrations in this item. Keep gameplay choices in
content. Retain distinct mechanisms when concrete behaviour requires them.
Verify the affected gameplay paths and search again for bypasses.

## Documentation maintenance

- Keep project rules here and launch instructions in the root README.
  Keep the index current whenever a document moves, appears or retires.
- Give each implementation responsibility one status owner under `docs/plans/`.
  Standalone manual checks can stay with their evidence when no plan owns them.
  Link related plans to that owner. Reassess prose as well as checkboxes
  when work changes, completes, is discovered or is superseded.
- Update `docs/reference/` and component READMEs with the live callers,
  state lifetime, protocol and reference differences when behaviour changes.
  Link limitations to the plan. Keep continuation instructions out of references.
- Preserve reproducible controls in `docs/evidence/` or small fixtures in the
  relevant reference. Separate observed results, automated coverage, manual
  checks and explicit owner decisions. Never infer hardware sign-off.
- Retire finished plans after transferring durable knowledge and evidence.
  Replace handovers in place. Verify affected paths, symbols, links, heading
  anchors, the index and the complete diff before publication.

### Checkpoint upkeep

Keep one current checkpoint in the selected roadmap.
Before every push that updates the roadmap, review the whole handover.

- Replace the working map and plan with the next open responsibility,
  starting file and symbol, comparison target and outstanding checks.
  Keep only decisions, risks and blockers that affect remaining work.
- Update each affected checkbox in place. For partial work, keep it open
  and state what remains. Close it only after all relevant paths have been
  reviewed and required migrations verified. Keep one short result beside
  it naming the owner, retired duplication, necessary exceptions and
  decisive check. If nothing moved, state which behaviour justified that.
- Remove superseded instructions, completed investigation notes, old
  checkpoints and stale references. Preserve unrelated open work, current
  reference pins and constraints. Remove the next action when all work is done.
- Put session details in the delivery report. Use Git for history. Do not
  append session reports, commit lists, resolved debugging narratives,
  test totals or per-file change logs to the roadmap.
- Check the diff for lost tasks, accidental status changes, duplicate
  guidance and broken links. A new session should be able to start from
  the checkpoint without reconstructing previous sessions.

## Setup and reference

Reuse the checkout, dependencies and references. Prefer `/workspace/Python_RS`,
then search the workspace. Clone the target branch from
[Python_RS](https://github.com/MouldyToast/Python_RS) only if missing.
Check origin, branch and working tree. Fetch `origin rev243_pure_python`,
compare heads and fast-forward when safe. Follow an explicitly requested
branch throughout. Preserve concurrent work.
Do not add worktrees or rewrite history.

Verify [OpenRune](https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338)
at `8151c2e9709c64511d3fbdf4f476b2b48786c338` before comparison.
Use `sh /workspace/references/sync-reference.sh openrune` when available
or verify directly upstream. Check the full HEAD and keep references
read-only during comparison. Use the same helper with `tsps` when available.

## Client and rendering references

Use the latest complete RuneLite revision 243 archive supplied by the owner.
It may replace `r243.zip` or have a versioned filename. Check its handoff
and compare the injected JAR digest with the [upgrade notes](docs/reference/revision-upgrade.md#client-archive).
Check project files and the Python Rs folder in Library. Read or extract
only the entries needed for the task, outside Git. Paths start at the ZIP root. The archive
already includes the original bundle and readable sources. Follow this
lookup order even where the original notes start with `direct/`.

In plans and references, put the verified readable name first and keep
the original owner and member beside it, e.g. `Widget.decodeIf1` (`lw.ax(Lze;I)V`).
Include the original descriptor for ambiguous overloads. When the archive
changes, recheck the mapping against that build. For provisional entries in
`named/mapping/candidates.tsv`, describe the operation and keep its raw
identifier until verified. Keep historical traces tied to their own revision.

1. Search `named/src/` first for readable classes and methods. See
   `READABLE-NAMES.md` for examples. Names inferred from revision 241 can
   be wrong. Check confidence, evidence and the original owner, member
   and JVM descriptor in `named/mapping/`. Static methods can move.
2. Confirm the live callers and callbacks in `direct/`. Where supplied,
   use `audit/null-only.tsv` to exclude calls made only on null receivers
   from evidence of live behaviour. For missing or ambiguous matches
   use `classes.tsv` and `direct-methods.tsv`. The
   cleaned `deob/` tree can omit hooks. Resolve discrepancies against
   `input/injected-client-1.13.10.jar`.
3. For revision comparisons use `named/changes.tsv` as leads and check
   both builds. Reserve matcher inputs, work files and rebuild tools for
   regeneration or upgrade work. See the [upgrade notes](docs/reference/revision-upgrade.md).
   Use the archive handoff when present. In the full package the original
   descriptor is inside `raw r243`. The separate descriptor is cleaned.
   Check arithmetic and units against injected bytecode even for high-confidence
   names. A successful rename check only compares with the cleaned snapshot.

- The verified client governs scene state, models, animation, camera,
  visibility, world views, interaction and execution order. Use packed
  OpenRS2 cache 2796 for actual game data.
- Follow RuneLite GPU 1.13.10 for the enabled rendering path, including
  ownership, reuse, invalidation, projection, culling, sorting, depth, passes
  and resource lifetime. Its active path takes precedence over software drawing.
- Investigate both implementations' existing optimisations first. Preserve
  their behaviour, order and reuse when adapting to WebGL. Refresh
  [TSPS](https://github.com/RSPSApp/tsps) main before relevant browser changes,
  record its full SHA and compare actual `client/` callers with `web/`.
  Use TSPS for browser techniques (WebGL, workers, typed arrays, storage and
  fallbacks). Verified client and GPU behaviour takes precedence.
- Document browser constraints and deliberate differences. Preserve proven
  equivalent optimisations. Use matched Python_RS correctness checks and
  measurements to justify changes. Verify packet producers, masks, byte order
  and decoders where relevant.

## Project constraints

- Keep revision 243, cache 2796, automatic discovery, JSON saves, both
  clients, tick order, existing readers, configuration and launch commands.
  Preserve licences, attribution, directives and runtime documentation.
- When upgrading the revision in `web/game-cache.json`, compare RuneLite's
  latest [regions.txt](https://github.com/runelite/runelite/blob/master/runelite-client/src/main/resources/net/runelite/client/plugins/gpu/regions/regions.txt)
  with the pin in `web/scripts/runelite/import-map-areas.mjs`. Review changes,
  update the pin and BSD notice together, regenerate and run the importer
  with `--check`. The check compares against the pin only. Keep it manual.
- Keep renderer and data work separate. For cache-backed changes trace
  definitions from `data/osrs-dumps` to runtime consumers. Verify missing or
  ambiguous data and decoder changes against the packed cache.

### Revision symbols

Keep the full revision-matched `data/osrs-dumps` in Git on every upgrade
for AI research, manual checks and tools. Use its exact symbolic names
and ID mappings in code and at runtime, including aliases and required
symbol metadata such as `varp.sym` long markers. Preserve unused names for
future work. Never replace them with hardcoded IDs or a copied registry.

This is the sole permanent server exception in the [cache migration](docs/plans/cache-readers.md#runtime-boundary).
Use packed data for shipped properties, display text and script behaviour.
Check the [upgrade procedure](docs/reference/revision-upgrade.md#revision-symbols)
for changed mappings. Carry this distinction into plans and continuation prompts.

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

Reuse Python 3.12+, Node and cache 2796. Check project files and attachments before
requesting or downloading a missing cache. Set `OSRS_CACHE_2796` and
`PYTHON_RS_TEST_CACHE` to its extracted directory. For a known working
Chromium binary set `PYTHON_RS_CHROMIUM` to its path. Otherwise leave it unset.
Full verification checks browser launch before running the suites. It tries
Playwright, the local Python_RS browser cache and system Chromium in order.
An explicit override takes precedence and must launch successfully.

If Chromium is unavailable, use `python -m playwright install chromium`.
On Linux x86-64 runners where that download is unavailable, the optional
`python -m tools.browser_test_config` command installs and caches Chromium
149.0.0 from the @sparticuz/chromium npm package. It needs Node and npm.
Use `python -m tools.verify` to discover this cache. No custom launcher or
CPU assignment is required.

- Focused checks use `python -m unittest` with a dotted test name.
- Grouped checks use `python -m tools.verify` with test names or Node files.
- Full coverage uses `python -m tools.verify --full`. Keep Playwright
  isolated from CPU-heavy work.

Full and targeted browser runs through tools.verify share a per-user lock on
the same machine. Let waiting runs finish. Direct unittest runs bypass it.
Full runs write separate node.log, python.log and welcome.log files.

For a live login failure, inspect the verification log and the reported
`welcome-*/state.json` and screenshot when available. Reproduce the failing
scenario with `python -m tools.verify tests.test_web_welcome_login.WelcomeLoginTests.run_play`.
Choose `run_first` for first login, equipment, fairy rings and logout,
`run_play` for Play, inventory, scenery and cape menus, `run_escape` for Escape,
or `run_mobile` for mobile bypass. Focused returning scenarios create an
isolated account through the native server. Full discovery keeps the original
four-login sequence and its saved account. A focused pass alone cannot
establish that an end-to-end failure is resolved.

Avoid redundant runs. Rerun invalidated checks and investigate failures,
empty selections and skips. Preserve assertions, scenarios and timeouts.

Fetch before publishing. Commit verified work with its checkpoint only to
`rev243_pure_python` unless another branch was requested. Never force-push or
overwrite concurrent changes. Fetch again and compare the remote commit
and files. Report decisions, checks,
failures, skips and remaining gaps. For implementation include caller
migrations, automated versus manual coverage and per-file changes from
`git diff --name-status -M` and `git diff --numstat -M`. Separate production
totals (+/−/net) from tests, documentation and data.
