# Python_RS refactor

[AGENTS.md](AGENTS.md#eight-objectives) defines the eight objectives.
This file holds the scope, reference pin and next action.

## Current checkpoint

| Field | Saved state |
| --- | --- |
| Area and mode | Idle. Raid features paused. |
| Phase and reviewed revision | None |
| Map coverage, decisions and ordered work | None |
| Open checks or blockers | None |
| Next action | Wait for a starting prompt. |

## Start or continue

### Targeted refactor

> Perform a targeted refactor of `<file_path>` in MouldyToast/Python_RS
> on `rev243_refactor`. Follow AGENTS.md and PYTHON_RS_REFACTOR.md.
> Verify, push, reset the checkpoint and stop.

Replace `<file_path>` with one repository path. This authorises implementation
across the files needed for that file's responsibilities. Keep the checkpoint
brief and update it in place.

1. **Map.** Record the starting file, mode and reviewed commit. Map the
   entire file and search the repository for equivalent handling. Identify
   callers, owners, lifecycle and relevant tests. Note any unresolved paths.
2. **Compare and plan.** Compare each responsibility with pinned OpenRune.
   Record what to keep, simplify, consolidate, move or remove and why.
   List the related files needed, caller migrations and acceptance checks.
   Complete this before editing code or tests.
3. **Implement and verify.** Work through the plan one responsibility at a
   time. If another file proves necessary, map its relevant paths and update
   the comparison and plan before editing it. Leave unrelated work alone.
   Record results, open checks and one next action. Publish verified batches.
4. **Finish.** Verify the published work, then follow the
   [checkpoint reset rule](AGENTS.md#verification-and-delivery) and stop.

### Other modes and continuation

- **Review only** is the default when no mode is specified. Complete steps
  1 and 2, publish the review and stop before implementation.
- **Full refactor** applies the same process to an explicitly named wider
  area. Map that entire area before implementation.
- **Continue** resumes the saved target and mode. Recheck HEAD, local edits
  and affected callers before resuming. Keep unfinished work active. When
  idle, wait for a new target. Continuing cannot authorise implementation
  of a review or restart completed work.

## Setup and reference

Reuse the checkout, dependencies and references. Prefer `/workspace/Python_RS`,
then search the workspace. Clone the target branch from
[Python_RS](https://github.com/MouldyToast/Python_RS) only if missing.
Check origin, branch and working tree. Fetch `origin rev243_refactor`,
compare heads and fast-forward when safe. Preserve concurrent work.
Do not add worktrees or rewrite history.

Verify [OpenRune](https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338)
at `8151c2e9709c64511d3fbdf4f476b2b48786c338` before comparison.
Use `sh /workspace/references/sync-reference.sh openrune` when available
or verify directly upstream. Check the full HEAD and keep references
read-only during comparison. Use the same helper with `tsps` for browser work.

## Verification commands

Follow [the impact rules](AGENTS.md#verification-and-delivery). Reuse Python
3.12+, Node and cache 2796. Check project files and attachments before
requesting or downloading a missing cache. Set `OSRS_CACHE_2796` and
`PYTHON_RS_TEST_CACHE` to its extracted directory. Set `PYTHON_RS_CHROMIUM`
for system Chromium.

- Focused checks use `python -m unittest` with a dotted test name.
- Grouped checks use `python -m tools.verify` with test names or Node files.
- Full coverage uses `python -m tools.verify --full`. Keep Playwright
  isolated from CPU-heavy work.

## Deferred work

[Client checks](https://github.com/MouldyToast/Python_RS/blob/a40a1ddc3ec9d9e3dfe29c1628e702fc5cd7eda6/PYTHON_RS_REFACTOR.md#outstanding-client-and-interface-checks)
and [gameplay notes](https://github.com/MouldyToast/Python_RS/blob/a40a1ddc3ec9d9e3dfe29c1628e702fc5cd7eda6/PYTHON_RS_REFACTOR.md#deferred-gameplay)
are preserved in Git. Revalidate only when explicitly in scope.
