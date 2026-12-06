# Python_RS agent instructions

## WebGL implementation

Use revision 243 and cache 2777. For WebGL client work, use
https://github.com/RSPSApp/tsps at commit
50f1ef12fb128611b8d75fec26337095021cef22 as the code and logic reference.
TSPS `client/` corresponds to Python_RS `web/`.

Trace the actual TSPS caller and callee before changing behavior. Follow its
module paths, filenames, symbols, ownership and execution order. Where Python_RS
owns the logic in the wrong file, move it into the module corresponding to TSPS
and update its callers. For packet changes, also verify the revision-243 producer,
mask, byte order and browser decoder.

## Continuing planned work

Fetch the latest `rev243_WebGL` and preserve newer work. Read the plan named in
the request. For the WebGL actor upgrade, use `docs/TSPS-NPC-upgrade-plan.md`.
When asked to continue, take the next open item from the current branch.
If the implementation already matches TSPS, record the evidence, close that
item and proceed to the next verified difference.

## Verification and delivery

Run the smallest test that proves the change. Use focused tests for packet
decoding, movement and actor state. When a claim depends on a rendered frame,
visibility or timing, run the `WebGL visible draw` GitHub Actions workflow on
the commit being verified. Choose a scenario that exercises the changed path,
wait for completion and include the run link.

Update the affected plan item and remove completed tasks from the active list.
Push verified changes to `rev243_WebGL`. Report the pushed commit, what was
verified and what remains open.
