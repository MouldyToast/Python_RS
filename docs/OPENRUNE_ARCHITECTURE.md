# Python_RS API and engine restoration

**Goal.** Match OpenRune's API and engine design and execution in a lightweight, standalone Python server. Keep existing gameplay, data and launch commands working throughout.

## Scope and authority

| Area | Authority | What to preserve |
|---|---|---|
| Gameplay API and engine | Pinned OpenRune-Server | Module hierarchy, filenames, symbols, contracts, ownership, dependency direction, injection, extension points and behaviour |
| Game execution | Pinned OpenRune-Server | Plugin discovery and registration, scripts, events, repositories, registries, entity state, interactions, queues, timers, cancellation, tick order and cleanup |
| Network and session boundaries | OpenRune for responsibilities, Python_RS for transports | Decode and enqueue before gameplay. Keep revision-243 native packets, browser transport, login, logout and saves working |
| Configuration and runtime | Python_RS | `config.py`, `main.py`, `main_without_rsprox.py`, `game_server.py`, `start.py`, `python -m web`, existing options, defaults and shutdown paths |
| Storage, cache and installation | Python_RS | JSON character files and readers, existing data parsers, `web/game-cache.json`, cache tooling and lightweight dependencies |
| Rendering and gameplay data | TSPS | Follow the renderer and data instructions in `AGENTS.md`. Preserve revision 243 and OpenRS2 cache 2796 exclusively |

**Scope boundary.** Keep the native server runnable with Python and cryptography. Browser mode also uses websockets. Preserve existing TOML content and readers. Exclude YAML configuration, new TOML or Jackson-style parser infrastructure, PostgreSQL, database migrations, Central accounts, cross-world services, JVM dependencies, JPype and deployment frameworks. Do not add optional or bundled versions to satisfy upstream wiring. These are deliberate Python_RS choices and never count as open parity gaps.

For each dependency, identify the observable API or gameplay contract. Reproduce the contract and ordering in Python. When the upstream implementation crosses into deployment, use the existing Python owner at that boundary. For example, verify when a character is loaded, applied and saved using the JSON repository. Preserve the existing file format. Two-world tests verify isolated in-process state. They require no shared account service. Any expansion into deployment needs a separate explicit request.

## Standing Instructions

This is the sole plan and session handover. Work only on `rev243_testing`. Never push this migration to main, including where repository defaults say otherwise. Preserve working gameplay, current data and readers. Defer gameplay data migration, individual weapons, new features, balance, assets, rendering and unrelated development until architecture sign-off.

**Continuation does not imply permission to advance.** At every “continue”, including within a session, recheck the active task and its prerequisites against both repositories. Prior conversations, commits, pushes and passing tests cannot establish parity. Correct drift before migrating more consumers. Keep the server runnable between changes.

### Session startup and resumption

- [ ] Read this entire plan and applicable `AGENTS.md` files. Repeat after a context reset. Use repository evidence to recover the work.
- [ ] Confirm `rev243_testing`, inspect the working tree, recent commits and remote head, and verify the pinned OpenRune checkout. Review changes since the commit carrying this plan. Preserve concurrent work.
- [ ] Verify Current State, Next Immediate Task, open differences, temporary mechanisms and outstanding tests against the code. Correct stale guidance. Select the earliest unresolved dependency.

### Before each implementation

- [ ] Trace the OpenRune entry point through discovery, registration, construction, injection, lifetime, callers, state changes, processing phases, cancellation and cleanup. Trace the same path in Python_RS, including indirect consumers. Identify the files, symbols, owners and observable order that must match.
- [ ] Classify each dependency using the scope table. Check every required in-scope contract and service. If one is missing or temporary, put the prerequisite ahead of its dependants in this plan and implement it first. Preserve the displaced task and its acceptance checks. Update callers needed to exercise the restored contract.
- [ ] Choose a focused regression and a normal entry point that can expose the difference. Use the stage completion checklist below before advancing.

## Mandatory API and engine parity

Trace the pinned source, tests, modules, constructors, bindings, callers and consumers. Match structure, names, lifetimes and execution at each in-scope boundary. Move misplaced logic to its corresponding module, separate combined responsibilities, switch all affected callers and remove replaced paths. Passing tests alone cannot establish parity. Keep every unresolved in-scope difference open.

Use idiomatic Python for interfaces, annotations, generics, coroutines, reflection and DI. Preserve specialised extension points and API, engine, networking and content boundaries. Avoid global mutable state, duplicate implementations, permanent compatibility layers and manual registration. New content should be discoverable through its own implementation and required definitions. Require explicit upstream evidence for exceptions. Preserve the existing launchers while correcting game initialization, tick ownership and cleanup inside them.

## Reference Repositories and Revisions

- [Python_RS](https://github.com/MouldyToast/Python_RS/tree/rev243_testing) standalone baseline [`bffa1ea`](https://github.com/MouldyToast/Python_RS/commit/bffa1ea49f47908e44482def664d585a77b73d35). Use `git log -1 --format=%H -- docs/OPENRUNE_ARCHITECTURE.md` for the implementation commit carrying this plan. Check subsequent changes.
- [OpenRune-Server](https://github.com/OpenRune/OpenRune-Server/tree/bdf9e5514d7e318223038d85ce466e652d4e9ac5) pinned to `bdf9e5514d7e318223038d85ce466e652d4e9ac5`. Record any reference change before comparison. Follow bound libraries such as RSProt to their integration boundary.
- Revision **243**, OpenRS2 **2796** exclusively. [TSPS](https://github.com/RSPSApp/tsps) remains authoritative for client rendering and gameplay data only.

## Current State

Scope inventory from tracked Python sources. Review each row within the scope above. For retained Python systems check their API boundaries and regressions. Names under API correspond to hyphenated upstream modules unless the listed owner redirects them. Include package initializers. Use `git ls-files '*.py'` to expand the groups and record any new responsibility here.

| Python scope and caller | Target owner and lifetime | Verification and stage |
|---|---|---|
| Six root files including main, start, config and GameServer, plus server/app and server/shared (5) | Python launchers and config, GameServerModule and shared plugin loaders per boot | A1 startup, C2 session, D5 shutdown |
| engine/module, plugin, events (10), called from composition and script startup | engine/module, plugin, events and server/shared per injector | A1 discovery and conflict tests |
| api (269) including script, player, npc, inv_plugin, obj_plugin, player_output, cheat and skills called from scripts and input | api/script, registry, repo, player, npc, invtx and player-output per world or player | A1–A3 discovery, fishing, packet fixtures |
| engine/game, coroutine, map, routefinder, interact, objtx, utils_bits, process and packet_handler_registry (69) | engine/game, coroutine, map, routefinder, interact, utils-bits, api/game-process and api/net per world, tick or connection | B1–C1 cycle and protocol tests |
| net (38) called by native and browser connections | api/net/rsprot, engine/game and api/player-output per connection and observer | C1–C4 protocol and browser suites |
| Remaining api families called by game processes, actions and scripts | D1–D5 below, server services per world, transient state per entity, action or instance | Verify every family with its normal callers |
| content (2,467) discovered by scan, data package initializers and auxiliary tools | corresponding content plugins and definitions, existing Python data readers | D6 discovery and E lifecycle |

GameServerModule validates declared bindings after discovery, before GameServer prepares the world. Injector checks direct paths separately from deferred Provider targets, including qualified requests. Set[T] uses an ordered read-only dictionary keys view. Each contribution has its own scope. Explicit singletons such as NpcDropTableKillHook share direct and set requests in one world. PluginScriptLoader resolves scripts through injector.get before startup. See tests/test_injector.py. Remaining manual providers, base-only singleton links and full ExtendedModule parity stay open.

GameServer creates an injector from the shared PluginClasspathScan and five discovered modules. GameModule binds three world-local maps for the shared EventModule provider. Each injected ScriptContext shares that world’s EventBus, CheatCommandMap and EngineQueueCache. Constructor resolution precedes startup. Revision 243 / cache 2796 reference per world is 133 scripts, 70 command names including aliases, 97 unbound, zero suspend and 9,764 keyed handlers including five generated settings handlers and 74 route goals. Expect 3,959 NPC spec IDs and 2,896 drop IDs. NPC loot runs before despawn. Zulrah relocates drops separately.

DeathDropHooksModule declares the NPC kill, consume and receive sets in api/death. DropsModule declares api/drop_table_plugin/NpcKillExtraDrops. LootDelivery resolves each world's receive and consume sets lazily. Positive NPC drops go to PetRewards.give, then the first accepting receiver. Only single items with a decoded ObjTypeData reach consume hooks. Unclaimed drops keep the CoordGrid level. Tests cover these paths, suppression, world isolation and Zulrah relocation.

HeldOpScript and WornOpScript receive world-local interaction services and register from ScriptContext. Enum 2775 resolves 11 equipment components. Worn submenu dispatch uses the item ID, raw operation and zero-based submenu index. Legacy held submenu consumers expect a shifted operation and one-based submenu index. Inventory drag runs through the script event bus.

Ground pickup runs through InteractionDispatcher, the default object operation keyed at -1, ObjTakePlugin, PlayerObjTakeValidator, ObjRepository and a prepared inventory addition. The plugin verifies capacity before starting and again before removal. Commit publishes PlayerInvChangedEvent through a world-local interceptor. The wine timer listens for net acquisitions. Item-specific operations retain precedence. Revision 243 Take also appears on the keg (10885, op1) and giant bones (30898, op4). Giant bones op3 is Bury.

PvNCombatScript binds distinct default NPC approach and operation events and the spell approach components from ScriptContext. Click and retaliation use the same operation resolver. The revision 243 dump has 4,130 Attack options on op2, 13 on op1, one on op3 and two on op5. Preserve NPC-specific precedence. Component 218:112 (Monster Examine) has a dedicated Lunar handler despite its cache combat classification. It runs at approach range. NpcCombatLogoutScript releases references through the world logout event.

InstancesModule supplies a world-local InstanceManager and kill, damage and death contributions. Five boss scripts use InstanceScript.startup(context). Encounter callbacks run between NPC and player main. GameModule supplies one MapClock per world to GameCycle, InstanceManager, InstanceScript and hooks. InstanceTickScript reclaims rooms on GameLifecycle.LateCycle after clock advance. Logout publishes before saving the exit tile.

Each world binds RegionRepository and RegionRegistry to its GameMapLoader. PlayerBuildAreaProcessor reads zone copies from the same registry. Dynamic handles release through the allocating registry. BossInstanceRegistry receives five specs from InstanceScript.startup. Room creation copies the spec before controller edits.

ToaPartyListScript owns the grouping board and party interfaces in content/raids/toa/party. The injected ToaPartyManager holds the world lobby and raid links. Current, viewed and applied parties are player state. InterfaceState records modal events. ResumePauseButtonHandler checks the live player, modal and slot before resuming a suspended party interaction.

engine/coroutine holds typed and predicate suspensions using Python generators. Player and Npc inherit one transient active_coroutine from PathingEntity. Activation, resume, cancellation and launch_beside run in engine/game/entity/pathing_entity.py. ProtectedAccess rejects an unexpected enabled chat component by ending that interaction. ProtectedAccess owns chat choices, both chatheads, messages, object boxes and destroy confirmation. Skills and ToA use the same launcher. DialogsPlugin cancels on logout. BrowserWidgetActions checks chat-slot mounts and event masks from native output. Packet 12 decodes the null subcomponent as -1.

The world MapClock drives api/game_process/player/{player_input,player_main,player_login}_process.py. Both login event paths and input set current_map_clock. Main sets processed_map_clock and advances eligible continuations before callbacks. PathingEntity owns the transient deadline. Python expresses Kotlin’s same-named delay field and function as an integer field and a module function. ProtectedAccess.delay checks the main modal and coroutine on resume. NpcWorld updates both visible and respawning NPC clocks. Tests in tests/test_entity_clocks.py exercise the 49→50 input boundary, queue order, suspension, modal replacement, failure isolation and separate worlds.

PathingEntity owns slot_id, INVALID_SLOT (-1) and is_slot_assigned. PlayerSession delegates to its Player. Npc takes the inherited slot first. NpcWorld.prepare_updates freezes the slot in NpcUpdate.index for NpcInfoState and net/npc_codecs.py. NativeClientR243.player_index and PlayerInfoState.local_index are transport values. InstanceManager.player_index maps names to rooms. None owns an entity slot.

engine/game/entity/{npc/npc_uid,player/player_uid}.py implement signed 32-bit values with 16/16 and 11/21 bit splits. tests/test_entity_uid.py exercises assign_uid, clear_uid and resolution against isolated injected lists. These contracts have no live registry producers yet. The packed identity can repeat for the same type or low UUID bits in a reused slot. Preserve existing lifetime checks until upstream cancellation and cleanup are verified.

## Next Immediate Task

**A1 is open. Restore engine/map/zone as the first prerequisite of the object registry.**

1. Trace OpenRune ZoneGrid, ZoneKey, their doc tests and CoordGrid. Check ZoneObjMap, ZoneUpdateMap, NpcRegistry, PlayerRegistry, PathingEntity and PlayerZoneUpdateProcessor. ObjRepository needs ObjRegistry, which needs a zone index and observer updates. Python currently uses tuple keys in engine/game/{npc_world,zone_updates}.py and engine/process/player_zone_update_processor.py. The routefinder has its own bit order. Keep its contract separate.
2. Restore the packed zone types and apply them through actual NPC range and snapshot queries, player zone visibility and browser ground item filtering. Trace login, movement, boarding, reset, despawn and slot reuse. Test boundaries, local coordinates, invalid translations, levels, observers and separate worlds. Preserve wire bytes. Run tests/test_cycle_post_tick.py, test_protocol_rebuild.py, test_protocol_observers.py, test_entity_clocks.py, test_instance_lifecycle.py, test_web_browser_ticks.py, test_web_npc_update_decoder.py and test_architecture.py. Recheck cache boot, native login, JSON saves and browser login.
3. Then trace the prerequisites for api/registry/zone/ZoneUpdateMap and ZoneUpdateList, including ZoneUpdateTransformer, ZoneProt, ZoneObjMap and the game Obj model. Compare the global engine/game/loc_world.py queue, direct ToA and Vorkath callers and engine/process/player_zone_update_processor.py. Require world-local injection, delivery to each observer once and cleanup after the last observer. Recheck ObjRegistry and ObjRepository before moving loot delivery.

Revisit the map-square types in `447c1687` only with an engine consumer. Evaluate `8f4311ad` independently for optional browser imports during server-only discovery. Do not reintroduce deployment changes.

**Before assigning live UIDs**, trace OpenRune's CharacterAccountApplier and AccountLoadResponseHook for identity and timing. Compare `api/account/character/{character_repository,character_data,character_applier}.py`, `api/account/loader/account_loader.py` and `net/player_registry.py`. The JSON path lacks a stable numeric character ID. Resolve its ownership before using player UIDs. Preserve older saves and prove identity survives reconnect independently of slot. Check duplicate sessions, failed login and single-save logout. For NPCs trace visType, transmog and setRespawnValues against NpcWorld and content/bosses/zulrah/mechanics.py, which mutates type_id. Test assignment on add and respawn, retention while hidden and invalidation on deletion.

**Before populating the entity lists**, verify collision, ZoneKey, zone maps and activity in api/registry/{npc,player} against NpcWorld, api/game_process/player/player_login_process.py, engine/process/player_logout_process.py and net/player_registry.py. Require one live owner, distinct domain and transport functions and no stale references or parallel populated lists. Test destroy on permanent deletion after slot and UID release, distinct from hide. Recheck EntityLifecycleProcess before moving respawn. Only wire PlayerIdShuffleProcess once all player phases use the same membership.

**Recheck ProtectedAccessContextFactory.** Python's launcher lacks the factory. Verify each of the 17 services, including collision, areas, alignment, interactions, music, market, hit processing and teleport validation. Require fresh lazy contexts, explicit empty-context failure and world isolation. Keep callback and launcher differences open until their dependencies exist.

**Prerequisites for the bank tutorial, in dependency order.** Resolve earlier API and injection requirements first. Restore the specific B1, B2 and C1 dependencies below without marking those wider stages complete.

1. **Entity and coroutine lifecycle.** Compare `GameCoroutine`, `GameCoroutineSuspension`, resume conditions and `PathingEntity` with `engine/coroutine/game_coroutine.py` and `engine/game/entity/pathing_entity.py`. Verify entity ownership, typed and predicate suspension, delayed tick advancement, replacement, cancellation and logout. A side action launched beside a suspended action must preserve the original action and delay.
2. **Interface ownership and close order.** Trace `UserInterfaceMap` and `PlayerMainProcess` against `api/player_output/interfaces.py`, `api/player_output/ui_api.py` and `api/game_process/player/player_main_process.py`. Verify modal and overlay mounts, component permissions and queued closure after coroutine advancement and face refresh, before modal closure and engine queues. Check replacement and duplicate close requests.
3. **Protected access and input.** Compare `ProtectedAccessLauncher`, `ProtectedAccess.pauseButton`, `MessageConsumerProvider`, `InterfaceEvents` and `ResumePauseButtonHandler` with `api/player/protect/`, `api/player_output/dialogs.py`, `api/net/rsprot/handlers/` and `net/browser_widget_actions.py`. Check launch, launchBeside and launchLenient. OpenRune queues the enabled modal or overlay target **before** resuming. Python currently checks only modals in the new handler and closes chat in `_chat_reply` cleanup. Prove the order through encoded input and the player tick. Reject stale, disabled and replayed replies.
4. **Recheck existing consumers.** Exercise ToA, skill menus, chat and confirmations through their normal entry points. Compare registration, ownership, timing and cleanup again. Record remaining gaps under their owning stages. Do not extend a temporary callback path to new consumers.

**Blocked until the prerequisites above pass · Bank tutorial overlay (664).** Trace upstream BankOpenScript and BankTutorialScript.begin/selectTutorial through PlayerInterfaceExtensions, InterfaceEvents, ProtectedAccess.pauseButton, ProtectedAccessLauncher.launchBeside, ResumePauseButtonHandler and the queued UI close phase. Compare content/interfaces/bank/{bank,bank_tutorial}, api/player_output/{dialogs,interfaces,ui_api}, api/player/protect, api/net/rsprot/handlers, engine/game/entity/pathing_entity.py and net/browser_widget_actions.py. The tutorial opens a bank main modal and screenhighlight overlay. Track the overlay and masks, allow page navigation on Op1 sub 9 while suspended, and resume only on enabled 664:9 sub -1. Verify page bounds, Finish, X, Esc, movement, disconnect and replay. Ensure the bank reopens once with inventory actions and tab state intact. Exercise two isolated banks through encoded packets in tests/test_bank_tutorial.py and tests/test_protocol_interfaces.py.

Then migrate content/skills/construction/construction.py (212, 458), rooms/portal_nexus.py (17) and api/sailing/boat_lifecycle.py (934). Trace cache-defined permissions for room selection, furniture slots, nexus rows, boat selection and friend boarding. Remove _PURPOSE_CALLBACKS world captures. Locate all consumers with `git grep -nE 'PAUSEBUTTON_HANDLERS|register_pausebutton_handler|handle_resume_pausebutton' -- '*.py'`. Require current player, mounted target and event checks through both clients before deleting the remaining global fallback.

Continue through skills, commands and remaining content. Locate remaining consumers with `git grep 'def startup(self, context, server)' -- api content`. Require startup(context) everywhere and delete signature inspection in server/shared/loader/plugin_script_loader.py. Recheck upstream GameServer.loadScripts, PluginScriptLoader, ScriptContext, GameModule and the relevant gameplay modules before closing A1. Require no broad server injection, isolated registries, no duplicate callbacks and failed construction before any script starts.

## Remaining Ordered Work

Work in order, resolving discovered prerequisites before dependants. Recheck each slice against upstream after testing.

Establish API contracts and ownership, then injection and composition, then discovery, registration and events. Follow with engine and world lifecycle, networking and sessions, remaining API systems, content integration and final verification. If an earlier task requires a later primitive, trace and restore that specific prerequisite before resuming the task.

- **A0, ongoing inventory control.** Expand each group above as touched, mapping callers, binding, lifetime, counterpart and test. Keep tests/test_architecture.py strict. Delete resolved exceptions, never accept new ones. Trace dynamic lookups and callbacks separately.
- **A1, remaining gameplay service contracts.** Compare api/death and api/death_plugin with upstream api/death, api/death-plugin, api/drop-table and api/drop-table-plugin, api/bosses/runtime/EncounterRegistry, content/drops DropsModule, NpcDropTableKillHook, LootDelivery and PetRewards. Finish typed contexts, area and random services, repository, loot events and tracker. Verify no service lookup or duplicate delivery, including pet, suppression, extras, empty rolls, death charge, instance drops and slot reuse.
- [ ] **A2 · Define shared API boundaries.** Trace OpenRune `api/registry`, `api/repo`, `api/player`, `api/npc`, `api/script` and `api/player-output`. Compare Python player, NPC, inventory and output dependencies. Identify which objects own state, which expose operations and which are transport adapters. Document and test the interfaces the engine and network steps need. **Done when** a representative gameplay operation runs against real domain state without a socket, browser gateway or full GameServer.
- [ ] **A3 · Remove the first API-to-content dependencies.** Address `api/skills/gathering_loc.py` and its pet award, then `api/cheat/commands.py` and pouch repair. Trace `PetSkillingScript`, the actual gathering publisher and the runecrafting command owner first. Use the matching event, service or content script. Defer timer and sailing changes to D1 and D3. **Done when** each action fires once, works with its optional handler absent where supported, and has no concrete content import in the API.

### B · Engine and world lifecycle

- [ ] **B1 · Separate engine primitives from API processes.** Compare OpenRune `engine/game`, `events`, `plugin`, `coroutine`, `interact`, `map`, `routefinder` and `objtx` with Python `engine/`. Trace event keys, registration conflicts, suspension, cancellation and queue ownership. Inspect `engine/game/ground_obj.py`, NPC world state and interaction dispatch for shared mutable state. Move game-specific orchestration to the matching API owner. **Done when** event, queue, interaction and object lifetimes are tested across two worlds and all engine dependencies match upstream.
- [ ] **B2 · Align process ownership and order.** OpenRune owns `GameCycle` in `api/game-process` and `GameProcess` in `engine/game`. Trace Python `api/game_process/game_cycle.py`, `api/game_process/player/player_post_tick_process.py`, `engine/process/` and callbacks installed by GameServer. Extract one phase at a time. Locate equivalent work before creating a process, especially world main, NPC pre-tick, player ID shuffle, controller processing and boat movement. **Done when** a production-cycle trace proves this order and exactly one clock advance.

| Point | OpenRune order from GameCycle.kt |
|---|---|
| Start | StartCycle → world main → NPC pre-tick → player ID shuffle |
| Input | Player input → route requests |
| Simulation | NPC main → controller main → player main |
| Membership | Player logout → player login |
| Clock | Map clock advances → LateCycle |
| Output | World post-tick → player post-tick → EndCycle |

- [ ] **B3 · Verify state visibility and cleanup.** Trace player and NPC update preparation, zones, build areas and observer reads. Compare the corresponding OpenRune processes and protocol boundary. **Done when** two observers see the same pending hit and movement, masks clear once after the last required read, and logout, login, region changes and slot reuse leave no stale state.

### C · Network, sessions and output

- [ ] **C1 · Separate protocol and gameplay.** Trace OpenRune `api/net/rsprot/NetworkModule`, `RspService`, `ConnectionHandler`, `handlers/MessageHandler` and `api/game-process` input processing. Classify Python `net/` file by file as transport, codec, adapter, application service or gameplay. Follow one interface click through framing, decode, queue, handler and script. **Done when** the transport can decode and enqueue without executing content, with unchanged revision-243 packet fixtures.
- [ ] **C2 · Align session lifetime and login.** Compare `PlayerSession`, `api/player/player.py`, `net/player_registry.py` and the login/logout processes with OpenRune `engine/game/entity/Player`, connection handling and account services. Establish one owner for authentication, player state, registry membership, save, disconnect and cleanup. **Done when** login failure, reconnect, same-tick logout/login and duplicate disconnect cannot duplicate a player or save twice.
- [ ] **C3 · Remove browser-specific gameplay dispatch.** Start with the welcome screen shared by `api/game_process/player/player_input_process.py` and `net/browser_server.py`. Then address settings, world map and boat catalogue access. Trace native and browser routes to the same API operation. Preserve browser-only encoding and existing data. **Done when** both entry paths respect welcome gating, Play runs once, settings and map still load, and transport imports no content.
- [ ] **C4 · Verify outbound ownership.** Compare `api/player_output/`, observer updates, session output, masks, rebuilds and zone codecs against OpenRune `api/player-output` and RSProt integration. **Done when** domain code requests output through the correct API and golden packet bytes, ordering and observer visibility remain stable.

### D · Apply the verified pattern to every remaining API family

For each row, trace the OpenRune owner first, migrate one responsibility, switch its callers, remove the replaced path and run its tests. Reconcile the complete A0 inventory after every row.

| Order | Python scope | Reference and acceptance check |
|---|---|---|
| D1 | Stats, regeneration, mechanics, skills, item charges | Trace `StatRegenScript`, soft timers and equipment ownership. Remove the skillcape import from `api/stats/player_regen.py`. Verify timer cadence, login, interruption and equipment changes. |
| D2 | Combat, spells, specials, NPCs, bosses and death | Trace `api/combat`, `weapons`, `specials`, `hit-plugin`, `death`, `death-plugin` and drop hooks. Follow attack selection → activation and payment → hit → retaliation → death. Verify casts, failed attacks, timed hits, fightback, loot and no double payment. Keep existing profiles and data. |
| D3 | Sailing, areas, instances and world callbacks | Audit all seven sailing API files importing content and the helm callback in GameServer. Establish shared type ownership and the correct movement phase. Verify passengers, deck updates, persistence and instance teardown. Resolve unmatched extensions against upstream ownership. |
| D4 | Accounts, banking, inventory, market, social, music, commands and interfaces | Compare the matching API, plugin and content owners. Verify inventory rollback, JSON save compatibility, login hooks, packet registration and duplicate handling. |
| D5 | API use of definitions, configuration, cache and utilities | Check ownership, access and lifetimes at the existing Python boundaries. Preserve formats, datasets, startup, cache selection and shutdown. |

- **D6 · Content integration.** Trace all remaining content packages and plugin-owned definitions against OpenRune content, including instance scripts, skills, interfaces and item plugins. Remove manual bridges and prove automatic discovery, registration and execution for each family.
- **E · Final review.** Rebuild the graph, reconcile every file, and prove automatic discovery of a script, multi-handler hook and keyed interaction. Require invalid bindings to fail before connections. Complete all verification below.

## Unresolved Architectural Discrepancies

- 28 direct content imports across 13 files remain. tests/test_architecture.py records symbols and multiplicity including local imports, plus two computed imports in the scanner. api/bosses/spec/effect.py imports PlayerSession under TYPE_CHECKING. Keep type-only boundaries distinct from runtime edges.
- Static absolute-import inspection of the root/API/engine/network/server files found no unconditional top-level cycle. Including local runtime imports yields four cyclic groups. Start at api/bosses/runtime/boss_combat.py (6 modules), api/combat/combat_formulas/combat_attributes.py (9), api/config/refs.py and api/player_output/interfaces.py (2), and api/player_output/output.py, boat_manager, ground_obj and loc_world (4). Check relative imports, hidden dependencies and callbacks during each migration.
- Existing process globals include ground objects outside loot delivery, legacy pausebutton handlers, live boats and static ships, api/player_output effect sessions assigned by GameServer, DSL resolution, stackability and production task registration. Two successful boots only establish the paths tested. Trace all reads and cleanup in A1–B3.
- A1/D1 must replace skill startup mutations and session modifier references with upstream api/stats xpmod and levelmod contributions, including MiningModule. B1 must compare custom route goals with upstream interaction and route requests. Preserve duplicate checks and exact-tile precedence.

- A1/B2 · GameCycle.tick publishes typed StartCycle, LateCycle and EndCycle. PlayerPostTickProcess publishes UpdateInfo. Verify saturation, order, login and instance expiry with tests/test_map_clock.py, tests/test_cycle_*.py and tests/test_instance_lifecycle.py. Restore injected process construction, world main, shuffle, player phases, controller and observer ownership. The scheduler still lives in GameCycle. Trace MainGameProcess.preShutdown and WorldUpdateProcess.triggerUpdate for pendingShutdown ordering on the authoritative player list. Exercise that ordering through Python_RS shutdown. Compare GameProcess and MainGameProcess for cadence, Startup, Shutdown, task cleanup and failure paths. LocWorld still records the upcoming cycle for reverts.
- A1/B1 · GameModule binds NpcList, PlayerList and ControllerList lazily. PlayerModule provides ShuffledPlayerList over the same player slots. tests/test_entity_list.py covers reservations, exhaustion, iteration and two-world injection. These lists are not populated in production yet. GameServer._players stores sessions and NpcWorld removes despawned NPCs from its dictionary. OpenRune keeps hidden NPC slots until deletion. PlayerLoginProcess currently cycles through 1..2047 without checking occupancy. Reconcile that with PlayerList capacity 2047 and padding 1 before admission changes. Controller processing still uses an event.
- A1 · GameModule installs api/core/CoreModule with PlayerModule and RandomModule. Constructor hints retain Annotated qualifiers. Each injector provides GameRandom and a separate CoreRandom stream. tests/test_game_random.py checks construction, bounds and seed isolation. Python uses its standard seeded generator. The pinned five-value overload uses an exclusive bound of four. CoordGrid implements packed coordinates, validation and translation required here. Complete square, bounds and translation overloads with the map owners. No live random consumer has been switched. Check missing gameplay bindings in CoreModule and remaining manual assembly in GameServerModule.
- A1 · engine/events now separates keyed, unbound and suspend handlers. EngineQueueEvents uses the suspend map via on_protected_event. tests/test_event_bus.py exercises receiver resumption, cancellation, duplicate keys, module removal and independent worlds. No live queue consumer yet. Migrate string tags, keyword payloads, publish_claimable and subscribe_if_absent to typed events as each owner is restored. Construction still replaces generic staircase handlers in the keyed map. Restore LocInteractions type/content precedence before removing that override. Reconcile map ownership for external reloads and verify callbacks after unloading.
- A1 · EntityHitModule declares the damage set. Restore NpcHitpointsFloorHook and the modifier and processor bindings with their dependencies. InstanceNpcDamageContributor still delegates to manager.record_damage and only checks NPC membership. Trace InstanceAttributes.currentInstanceId before moving attribution to the hook. Preserve rejection of foreign and replaced slots. Compare PlayerDeath.cleanup order and the missing death, PvP and player hook sets with DeathDropHooksModule and PlayerModule. GameServerModule still declares the empty NPC attack set pending real content contributions.
- A1 · Check script construction, activation, context ownership and teardown against the supported standalone lifecycle. Verify callbacks are released on shutdown. Keep additional deployment modes outside scope.
- A1/B1 · EngineQueueCache tracks only registration. Trace api/script and script-advanced EngineQueueScriptEventExtensions, engine/game EngineQueueList, api/game-process PlayerEngineQueueProcessor and ProtectedAccessLauncher. Implement player-owned queues, observation, access protection, labelled precedence, default fallback and cancellation at the correct phase. Test appends during iteration and two isolated worlds.
- A1/C1 · Replace command declaration scanning via globals(), broad handler closures and direct input branch with upstream script-owned registrations and network handler bindings. Compare CheatHandlerBuilder permissions, logging, argument handling and error feedback. Preserve quoted arguments and aliases during migration. Confirm ::loc reaches the loc command and ::coords reaches position. Verify malformed input and autocomplete never execute commands.

- A1/B1/C1 · Compare ProtectedAccessLauncher launch, launchBeside and launchLenient with coroutine and UI state. The launch gate handles synchronous held, drag and worn actions and suspended modal interactions. Compare access checks during delays, replacement and shutdown. Trace SubOpHandler, overlay and modal masks, held option validation, worn event subscribers, interruption, delayed inputs and per-slot resends. Verify native and browser menu numbering before changing held consumers.
- B1/C1 · Item-on-scenery clicks reach InteractionDispatcher._handle_locobj from PlayerInputProcess. Compare MessageConsumerProvider, OpLocTHandler and LocTInteractions. Restore injected placement lookup, mounted interface and TgtLoc permission checks, typed approach and operation selection, pending action cancellation and RouteRequestLoc ordering. Verify missing placements, delayed input, revoked masks and stale inventory slots on both transports. The browser test verifies receipt. Check interaction completion separately.
- A1/D4 · Replace combat-owned equipment logic and label-based wear defaults with upstream inventory operations, wear_op_index and transaction services. Check metadata, stack behaviour and rollback. Reconcile equipment stats enum 2776 separately.

- A1 · NpcDeathHooks still dispatches before despawn. Pinned NpcDeath.deathWithDrops despawns or deletes first. Verify NpcRepository, live player membership, damage attribution and remains before changing order. The kill context still carries legacy defs instead of a tracker ID. The consume context needs duration and ObjRepository. LootDelivery uses GroundObjRegistry directly, with no ownership, reveal or expiry. Compare PlayerLootEvents, LootSource, prepare/received batches, destinations, collection log and tracker. Restore PetRewards follower, insurance and random dependencies, preserving Python data. Test tests/test_combat_plugin_boot.py and test_zulrah_encounter.py with both normal and relocated loot. Keep legacy fallback until existing data is covered.
- A1/A2/B1 · Complete ObjRepository and registry ownership for add, reveal, expiry, scheduled drops, deletion and observer updates. Migrate the remaining global registry readers. Compare GroundItemHooks contributions and the upstream player and repository module bindings. Verify two native observers receive exactly the required zone updates.
- B1/D4 · engine/objtx and api/invtx cover strict pickup additions. Complete other transaction operations, commit interception, virtual storage, inventory routing, slot selection and change events for other consumers. Replace direct mutations as their callers migrate. Compare cooking WineEvents soft timers before migrating the existing fermentation rules in D1.

- A1/D2 · Trace outstanding PvN dependencies against AttackStyles, AttackTypes, PlayerAttackManager, WildernessPjTimer, bulwark style and queue checks, NPC visibility and delayed state, PvP interruption producers, attack validation contributions and revalidation at execution. Check hook outcomes and timing again with real content. Preserve spell requirements before target checks. Reconcile NPC logout ownership and timing with upstream account and entity lifecycles.

- A1/B3 · RegionRegistry still uses a single fixed-size slot pool. Trace small-to-large fallback, world entity slots, protect/unprotect, inactive cleanup, border collision, placement failure, and rebuild scheduling against RegionRepository, RegionRegistry and BuildAreaUtils. Complete RegionTemplate and Region ownership, including construction preview and sailing cleanup. Remove direct server.region_repo reads and handle back-references when switching callers.
- A1/D3 · Compare instance_menus, instance_settings and instance_session with InstanceCreateScript, InstanceObjectHookRegistry, settings rows, InstanceSpec, InstanceAreaResolver and InstanceSession. Restore the settings and area split. Check owner rejoin, code and friend access, fees and refunds, timers, room swap, grace and respawns. Audit the player.instance_manager lookup in ToA and multiway checks.

- A1/D6 · Complete ToA parity against ToaPartyManager, ToaLobbyParty, ToaPartySettings, ToaInvocation and ToaPartyListScript. Trace saved personal settings and presets, friend and completion filters, confirmation on changing parties, viewer refresh, blocked applications, and lobby HUD visibility. Compare raid entry, party lock, member departure and disposal with ToaRaidManager. Migrate the controller still in content/bosses/toa and check delayed callbacks on teardown.

- A1/D1 · Compare content/skills/skilling_menu.py and its callers against content/skills/utils SkillingMenu.kt, CookingEvents, CraftingWorker, SmeltingScript, CannonBallScript and potion events. Reconcile remaining fixed quantity limits in fletching, magic, milk and cocktails, smelting ingredient modifiers, label padding and per-skill availability. Replace captured callback entry points with protected skill actions when B1 queues support suspension. Preserve production validation and cancellation.
- D1/D5 · OpenRune cooking_vars.toml and gamevals.toml define permanent server-only quantity varp 64480. PlayerVarps and the character varp segment currently carry server-only IDs in saves. Verify permanent lifetime and transmission through existing Python definitions and JSON saves. Keep varp 2673 client-visible and test saving, login and reset with older saves.

## Temporary Migration Mechanisms Awaiting Removal

- A1/C2 · GameServer directly constructs CharacterRepository and AccountSavingService. Check injection and lifecycle ownership while keeping JSON as the storage contract. AccountLoader applies player state and varps on opposite sides of login packet initialization. Trace each registered PersistenceSegment and preserve its keys, application order and after_varps behaviour, including sailing. Test failed logins, old saves and exactly one save on disconnect.

- A1/B1/C1 · The active script is still accessed through PlayerSession delegation. Entity launch functions are module-level. Registries do not yet drive destroy. Player processes still carry session, login packet and input handler responsibilities. Match the admission order in AccountLoadResponseHook through the JSON loader. Complete OrbsScript clock delivery and the player phase split. Restore injected NpcPreTickProcess and NpcMainProcess with NpcList. NpcWorld still uses a dictionary snapshot, respawn queue and separate combat pass. Check callback mutation, disconnect on player error, NPC deletion on error and the shared exception handler. Replace FIFO action callbacks in engine/game/player_queue.py with PlayerQueueList categories and PlayerQueueProcessor, including same-cycle appends and protection. Player and NPC classes remain outside engine/game/entity. Replace DialogsPlugin logout cancellation and ui_api._interrupt_suspended_script at their upstream lifecycle boundaries. Reconcile UI queue-close ordering and replace open_modal_ifaces with InterfaceState. Complete general packet registration, overlay permissions and launchBeside/launchLenient.
- A1/D4 · api/player_output/dialogs.py still adapts callback callers to ProtectedAccess.with_protected_access. Convert callers to suspended actions using injected context. Migrate count, name, string and object input. Compare upstream alignment, pagination, animation choice, chat log types, messagebox reset, destroy parameters and chatbox initialization. Check visibility and script 924 before removing the explicit layout calls. Verify delayed prompts after closing main interfaces.

- A1/B2 · Replace the controller_main and instance_player_logout event bridges, player.instance_manager reference, private NpcWorld spawning, GameServer hook assignments, post-despawn wave cleanup and manager._tick reads in InstanceEncounter and Vorkath/Zulrah mechanics with corresponding upstream services and execution paths. Check collision injection on lifecycle hooks. DeathCharge and ToaPartyManager still receive a clock callback pending comparison with each upstream player clock consumer. BotScript still drives bots outside player membership. Keep controller timing, ToA pre-exit processing and disconnected kills covered.

- The PvN service still calls combat_scripts/combat_pvn.py for swing and magic helpers. CombatSystem builds equipment and NPC definitions, and special implementations access the world via EquipCtx. Move these dependencies into the corresponding services. Retire interaction keep_alive, the Attack label fallback, shared NPC slot indexes and NPC logout scan once upstream continuation, typed trigger routing and entity ownership are in place.

- Distant pickup uses InteractionState.action_state to resume a static operation on the next tick. Replace this with the protected delay lifecycle in B1. Recheck distance, interruption and revalidation at the actual queue phase. Move Take label resolution out of engine dispatch when typed operation routing is available. Retain the two revision-specific operations and reject unrelated op3 actions.

- GameServerModule.bind_inventory adapts combat EquipCtx operations through callables. Bank and equipment stats access WornInteractions through GameServer pending constructor migration. Remove these bridges, the generic held submenu fallback and the extra close_interfaces argument when upstream access and interaction owners are restored.

- The optional server argument on 70 startup implementations and the loader signature check, standalone special registry and its API import of server/shared loader, callback bindings for clock and inventory, and partial manual GameServer assembly.
- Server-held hook dispatcher, legacy drop fallback, optional encounter lookups, NPC deletion callback and direct encounter registration. Move these to corresponding services, events and plugins while retaining data and behaviour. No stage closes with a temporary mechanism.

## Outstanding Verification

- Verify native and browser chatheads, message and object pages, destroy confirmation, portal amulet choices and busy indicators. Two 2796 worlds with synthetic sessions and mocked output exercised encoded packet 12 through the input queue, a message then a choice, invalid slots, replay, cross-world rejection and second-page logout. Check a real multi-page flow including movement and logout during the second page. Confirm repeated valid replies cannot apply an inventory operation twice.

- Interface 270 tests use encoded packet 12, replay native open, event and close packets in BrowserWidgetActions and exercise movement, replacement, disconnect and reconnect. Verify the chatbox layout, script 2046, amounts, remembered cooking quantity, production timing and interruption in both live clients. Check chatbox initialization and the layout hook after opening a modal. Verify changing workbench categories and an unavailable selection returning to the menu.

- ToA tests use encoded replies through packet 12. Two 2796 worlds exercised matching player names, party creation, application, acceptance, entry, leader disconnect, exit coordinates and final cleanup with synthetic sessions and mocked writers. Verify a live grouping board, settings, raid HUD, party roster changes and reconnect on both clients. Browser pause-button forwarding still restricts eligible interfaces.

- Two cache-backed worlds created and freed separate KBD rooms and different rotated zone copies at the same coordinates. Still verify native and browser entry, collision, raid logout, exit saves, private fees, NPC death and delayed encounter transitions across clients and world shutdown.

- Two cache-backed worlds exercised approach, operation, auto-retaliation and Wind Strike (218:11). The probes mocked movement, swing or spell effects and XP, using the real rune and spell attack managers for payment. Check real clients for line of sight, one cast per click, autocast repeat, Monster Examine, hit timing, NPC response, logout and invalid targets.

- Two cache-backed worlds exercised OPOBJ dispatch and interaction processing for coins (995), keg (10885), giant bones (30898), and unfermented wines (1995, 20752) with movement and packet output mocked. Verify actual routing to an open tile and an obstructed pickup, reset and sequence 832, sound 2582, inventory updates, competing pickup and both clients' ground views in-game.

- Set PYTHON_RS_CHROMIUM to a working executable and PYTHON_RS_TEST_CACHE to the same 2796 directory as OSRS_CACHE_2796. Run memory-heavy groups separately. Concurrent core and browser runs can exhaust memory. Include `tests` on PYTHONPATH for bank fixtures. Use the test dependencies in `web/README.md` for the full suite. Full discovery at this baseline imports websockets in browser and protocol tests. Run the native startup and JSON probes separately in a cryptography-only environment. Repeat full discovery in groups before sign-off. Chromium 158 exercises login, Play, Escape, inventory, logout and reconnect. For item 946 on scenery including fireplace 24970, require both a fresh WebSocket frame and the matching server log in either order.

- Two concurrent cache-2796 servers accepted the same name in slot 1 over loopback NativeClientR243. Logging out of one left the other live. Reconnect used slot 2. The cryptography-only probe verified a JSON save, wrong-password rejection (3) and reconnect. Persistent identity remains open. A separate loopback login exercised a protected delay, a movement packet on expiry (flag reset 137), resume before queue, logout and a clean reconnect. Verify interactive native and browser login, welcome, fishing, agility and helm approaches, outfit bonuses, NPC retaliation, hitsplats, ordinary and instance loot, pet ownership, logout and reconnect. Check two observers, simultaneous active worlds and shutdown. No interactive gameplay sign-off yet.
- Cache boot checks covered two native GameServer instances, isolated delivery of deterministic coin rolls through process_deaths for spawned NPCs, and each production tick loop emitting StartCycle(0), LateCycle(1), UpdateInfo(1), EndCycle(1). Recheck full phase order with players in B2. Verify environment-dependent cases before sign-off.

## Testing and Publishing Requirements

Run focused behavioural and architectural regressions, then relevant suites. Update tests encoding replaced architecture while preserving behavioural assertions. Investigate failures, missing and duplicate registrations, ordering changes, stale imports and cycles. Use the extracted 2796 directory for OSRS_CACHE_2796. Run two real GameServer instances in one process. Compare counts, services, normal entry points and tick traces. Keep runtime-generated prices out of commits.

```bash
git status -sb
git fetch origin rev243_testing
git log --oneline HEAD..origin/rev243_testing
git -C ../OpenRune-Server rev-parse HEAD
python -m unittest tests.test_pvn_combat_script tests.test_npc_combat_ownership tests.test_magic_content_discovery tests.test_weapon_attack_animations
python -m unittest tests.test_ground_obj_interaction tests.test_inv_transactions
python -m unittest tests.test_inventory_scripts tests.test_bank_worn tests.test_deposit_box_interface tests.test_web_inventory tests.test_fishing_action
python -m unittest tests.test_architecture tests.test_injector tests.test_script_context tests.test_protocol_inputs tests.test_api_plugin_discovery tests.test_combat_plugin_boot tests.test_combat_content_discovery
python -m unittest tests.test_game_coroutine tests.test_map_clock tests.test_entity_uid tests.test_entity_list tests.test_event_bus tests.test_game_random
python -m unittest tests.test_protected_dialogs tests.test_skilling_menu tests.test_magic_content_discovery tests.test_toa_party tests.test_protocol_input tests.test_bank_tutorial tests.test_sailing_workbench
python -m unittest tests.test_region_registry tests.test_protocol_rebuild tests.test_sailing_cache_definitions tests.test_shipyard_services tests.test_sailing_boarding
python -m unittest tests.test_instance_lifecycle tests.test_boss_content_discovery tests.test_zulrah_encounter
python -m unittest tests.test_cycle_clock_and_logout tests.test_cycle_login tests.test_cycle_npc_combat tests.test_cycle_post_tick tests.test_zone_snapshot
python -m unittest tests.test_protocol_boundary tests.test_protocol_input tests.test_protocol_session tests.test_web_welcome_login tests.test_web_browser_ticks
python -m unittest discover -s tests
git diff --check
```

### Post-implementation comparison and stage completion

Apply these checks to each stage, including work resumed from an earlier commit. Reuse the checklist. Record evidence for open work in the relevant sections and completed work in the commit message.

- [ ] Exercise the normal entry point and focused architectural and behavioural regressions. Check startup, service isolation, registration counts, lifecycle and execution order where affected. Distinguish automated, simulated and live checks. Record failures, skips and outstanding in-game verification.
- [ ] After testing, reopen the pinned OpenRune sources and retrace both paths. Compare module placement, symbols, ownership, dependency direction, bindings, lifetimes, event order, cancellation and cleanup. Inspect existing consumers for drift, including code outside the diff. Explain any unavoidable language difference.
- [ ] Confirm all prerequisites and acceptance checks for the stage pass. Remove its superseded implementations, temporary bridges and redundant dependencies. If an in-scope difference or required check remains, keep the stage open and name the first unresolved prerequisite. Fix it and repeat the comparison before advancing.
- [ ] Refresh this plan with the change. Inspect remote changes again, commit related work together, push only to `rev243_testing` without overwriting concurrent work and verify the remote SHA and changed files. Publish verified, runnable partial work with its unfinished scope clearly recorded. Leave no completed implementation uncommitted or unpushed.

## Session Continuity Requirements

After each stage and before ending each session, refresh current state, reference commits, exact next task, files, owners, dependencies, acceptance checks, regressions, skips and in-game gaps. Remove finished tasks and obsolete guidance. Retain standing instructions and every open API and engine discrepancy and bridge. Use Git for history. No separate handover is needed.

Read the resulting Next Immediate Task as a fresh session would. Check that its first action is unblocked, every known prerequisite precedes its consumers, and the files, upstream symbols and checks are sufficient to resume without chat history. If the task is blocked, put the blocking work first.

## Final Completion Criteria

Require verified parity for every in-scope API and engine module, gameplay process, plugin and network responsibility. Remove temporary bridges and superseded paths. Verify the full suite, isolated worlds, both transports, cancellation, logout, save/reload and shutdown. Require unchanged standalone launch commands, configuration, JSON compatibility, cache handling and lightweight runtime. The retained Python systems are part of the acceptance criteria. Resume gameplay data migration separately after sign-off.

### After verified parity, before integration into main

On `rev243_testing`, remove the entire marked temporary OpenRune block from the root `AGENTS.md`, preserving all unrelated instructions and concurrent edits. Check the proposed integration diff for leftover restoration-only directives. Retire active migration instructions in this plan and retain the verified references and final evidence. Commit and verify that cleanup on `rev243_testing`. Removing the override does not authorize a push or merge to `main`. Integration is a separate decision.
