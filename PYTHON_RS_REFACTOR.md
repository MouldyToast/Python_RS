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

Reusable prompt, active only when sent by the user. Replace `<target area>`
and choose the mode on first use.

> Continue MouldyToast/Python_RS on `rev243_refactor`. Read AGENTS.md and
> PYTHON_RS_REFACTOR.md in full. Resume the checkpoint. Only if idle,
> start a review only of `<target area>`. Push verified work to this branch.

**Review only** is the default. Map the entire area, compare it with
OpenRune and plan the work. Stop before implementation. **Full refactor**
adds implementation and verification, one responsibility at a time.
**Continue** preserves the saved mode and scope. When idle, wait for a new
target before starting work.
Repeating the prompt cannot restart it or expand a review into implementation.

Update the checkpoint in place. Track modules reviewed and outstanding.
For each responsibility note the current owner, caller, reference, overlap
or gap and decision. For changes name the intended owner, migrations,
retired path and acceptance checks. Recheck affected evidence against
HEAD, local edits and new callers on resume. Rebuild inventories from
source. Keep history in Git and unrelated discoveries out of the queue.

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
