# Python_RS documentation

Start with [project instructions](../AGENTS.md) and the row for your task.
Read the linked plan, relevant reference and controls in full. Plans own open
work and decisions. References explain the current code. Evidence records
reproducible observations and the limits of each comparison.

| Requested work | Start here | Implementation and controls |
|---|---|---|
| Run energy | [Movement and recovery](reference/run-energy.md) | [Regression tests](../tests/test_run_energy.py) |
| Follow another player | [Player Follow](reference/player-follow.md) | [Lifecycle and controls](reference/player-follow.md#interaction-lifecycle), [regression tests](../tests/test_player_follow.py) |
| Continue skills or shared execution | [Skills roadmap](plans/Python_RS-Skills-Refactor.md) | [Gameplay comparison rules](../AGENTS.md#gameplay-review-for-every-item-affecting-gameplay) |
| Review combat, NPCs or equipment | [Combat migration](plans/combat.md) | [Definitions](../data/definitions/README.md), [migration controls](evidence/combat-definitions.md), [boss content](../content/bosses/README.md) |
| Investigate player or NPC rendering | [Actors](reference/webgl-actors.md) | [Raft helm](evidence/raft-helm.md), [crowds](evidence/webgl-measurements.md#crowded-player-controls), [historical replay](evidence/webgl-crowd-replay.md), [scene plan](plans/webgl-scene.md#stage-1) |
| Audit or migrate revision 243 cache and definition readers | [Cache reader migration](plans/cache-readers.md) | [Current checkpoint](plans/cache-readers.md#current-checkpoint), [Stage 6 prompt](plans/cache-readers.md#stage-6-continuation-prompt), [Audit and disk replay](evidence/cache-readers.md#stage-1-verification), [large smart replay](evidence/cache-readers.md#stage-2a-verification), [short and packed replay](evidence/cache-readers.md#stage-2b-verification), [fixed-width replay](evidence/cache-readers.md#stage-2c-verification), [text and hashing](evidence/cache-readers.md#stage-2d-verification), [binary inventory](evidence/cache-readers.md#stage-2e-verification), [JS5 delivery](evidence/cache-readers.md#stage-3-verification), [Stage 4 variables and inventories](evidence/cache-readers.md#stage-4-verification), [Stage 5 enums, structs and parameters](evidence/cache-readers.md#stage-5-verification), [Stage 5A DB, world entities and music](evidence/cache-readers.md#stage-5a-verification), [client archive](reference/revision-upgrade.md#client-archive), [cache setup](../README.md#game-cache) |
| Benchmark working files or compare saved runs | [Benchmarking roadmap](plans/benchmarks.md) | [Measurement contract](reference/benchmarks.md), [historical controls](evidence/benchmarks.md), [scene measurements](plans/webgl-scene.md#matched-windows-measurements) |
| Improve rendering or browser performance | [Scene plan](plans/webgl-scene.md) | [Reference controls](evidence/webgl-controls.md), [source traces](reference/webgl-scene.md), [measurements](evidence/webgl-measurements.md), [browser](../web/README.md) |
| Investigate minimap, camera or steering | [Minimap and camera](reference/minimap-camera.md) | [Raster experiments](evidence/minimap-raster.md), [scene checks](plans/webgl-scene.md#required-comparisons-by-checkpoint) |
| Implement sailing gameplay | [Sailing plan](plans/sailing.md) | [Catalogues and gameplay](reference/sailing.md), [browser actions](plans/webgl-interfaces.md#sailing-interfaces) |
| Audit browser startup, login, world preparation and Welcome | [Browser entry roadmap](plans/browser-entry.md#current-checkpoint) | [Chronology and discrepancies](reference/browser-entry.md), [injected and browser controls](evidence/browser-entry.md), [first implementation prompt](plans/browser-entry.md#first-implementation-prompt) |
| Implement browser friends, ignores, presence or private messages | [Social plan](plans/browser-social.md#current-checkpoint) | [Wire and CS2 reference](reference/browser-social.md), [injected and live controls](evidence/browser-social.md), [Stage 1 prompt](plans/browser-social.md#stage-1-continuation-prompt) |
| Fix widgets, chat, keyboard or banking | [Interface plan](plans/webgl-interfaces.md) | [Interfaces and input](reference/webgl-interfaces.md) |
| Investigate houses or private encounters | [House and instance evidence](evidence/houses-and-instances.md) | [Transitions](reference/webgl-scene.md), [scene checks](plans/webgl-scene.md#stage-4) |
| Upgrade revisions | [Revision upgrade](reference/revision-upgrade.md) | [Source hierarchy](../AGENTS.md#client-and-rendering-references), [cache manifest](../web/game-cache.json) |
| Run or diagnose the server | [Setup and launch](../README.md) | [Startup, measurements and open checks](evidence/server-startup.md) |

Use the verified RuneLite client for behaviour, the enabled GPU plugin for
rendering and packed cache 2796 for shipped data. Use the matching
[`osrs-dumps` symbols](../AGENTS.md#revision-symbols) for names and IDs.
Compare TSPS browser callers and
retain task-specific gameplay pins. Use [pinned OpenRune](../AGENTS.md#setup-and-reference)
for server comparisons. Only the running Python_RS paths establish current
support. See [credits and licences](../README.md#third-party-credits-and-licences).
