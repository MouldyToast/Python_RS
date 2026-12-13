# TSPS post-login welcome screen

Use revision 243 and cache 2777. The pinned reference is [TSPS 50f1ef12f](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22). Browser startup creates the widgets and CS2 loaders through `OsrsClient.initCache`. Interface and script groups and the VM's config definitions use the binary cache transport.

## Call chain

| Operation | Pinned TSPS callers and owners | Python_RS integration |
| --- | --- | --- |
| Bootstrap and welcome root | `NetworkBuilder.ts` sends the normal bootstrap before `WelcomeScreen.plugin.js` opens root 378, sets the Play flag and message of the week, then sets the banner flag and runs script 1207. | `net/browser_server.py` schedules `content/interfaces/welcome_screen.py` at the first native tick boundary. New accounts and mobile or geographical Wilderness logins bypass the sequence. Native logins use their existing bootstrap. |
| Present and interact | `widgetsOverlayFactory.ts` wires `WidgetsOverlay.ts` to the tree renderer. The frame renderer clears the world image for root 378 as scene work continues. The click and shortcut handlers share `WidgetActionRouter.ts`. | The matching JavaScript modules draw root 378 in a separate WebGL pass and apply cache-defined Escape bindings and hit rectangles. The scene's final color is masked under the overlay while the normal readiness wait continues. |
| Restore | `WelcomeScreen.escape` converts Escape into Play. The Play handler consumes visibility, restores the gameframe mounts and flags through `encodeGameframeBootstrap`, then emits `gameframe:ready`. | The bridge sends a revision-243 `IF_BUTTONX`. `player_input_process.py` validates the welcome action, restores the root and existing mounts and reissues the revision-243 component grants, then publishes Play for either component. The client reveals the ready scene after the restored root and both chat mounts have initialized. |

### World preparation and Play

Pinned TSPS `OsrsClient` starts `prepareInitialScene` on the first local player sync. `camera2.markMapDataLoaded` completes the loading requirement once the map grid and player ground are valid. The game frame then presents root 378 over the live, masked scene. `WelcomeScreen.play` restores the gameframe root and mounts on the same session.

Python_RS waits for the resident scene before exposing root 378. Play and Escape keep the same scene and game container while the restored root and chat mounts initialize. The title renderer stays hidden after Welcome becomes active. The widget canvas presents the restored root after its full draw, following `WidgetsOverlay.presentOverlayCanvas` in TSPS. This keeps the previous Welcome frame hidden while the gameframe redraw is queued.

The initial TSPS bootstrap mounts the gameframe, spellbook, inventory and equipment, and sends the skill snapshot, run energy and prayer state before Welcome. Python_RS already sends its native bootstrap before root 378. TSPS keeps loaded widget instances in `WidgetManager.setRootInterface`, then replays root and mount listeners as the gameframe is restored. Python_RS retains those instances and their prepared onLoad scripts in the session, while removing their active mounts and clearing root-specific flags. Explicit closes and session resets still discard the relevant runtime groups.

TSPS also initializes widget and item-icon rendering during cache startup. Python_RS constructs its widget overlay at that same stage. TSPS's `SdMapDataLoader` packs animated loc groups alongside the initial square; Python_RS now includes ordinary scenery tracks in the same worker result and installs them before the starting square is ready. The IndexedDB square contains those packed tracks so a cache hit can reuse the finished geometry and animation data. Existing instance builds already carry their animation tracks with their placement data.

### Revision 243 packet boundary

| Packet | Revision 243 producer or consumer |
| --- | --- |
| `IF_OPENTOP` (114) | `build_if_open_top` writes `p2_alt3(interface_id)`. |
| `IF_SETTEXT` (100) | `build_if_set_text` writes big-endian packed component ID followed by a terminated string. |
| `IF_SETEVENTS_V2` (46) | `build_if_set_events_v2` writes `p4_alt2(events1)`, `p2_alt2(start)`, little-endian component ID, `p2_alt1(end)`, and little-endian events2. Resolve first-op permission using `IfEvent` and the native client mask split. |
| `RUNCLIENTSCRIPT` (86) | Use the revision-243 `run_client_script` API and decode its descriptor and arguments at the browser boundary. Banner script 1207 has four int arguments and one object argument in cache 2777. |
| `IF_BUTTONX` (36) | `decode_if_buttonx` reads big-endian packed component ID, two unsigned shorts (65535 for absent sub or object), and an unsigned op byte. TSPS's outgoing button-op IDs require adaptation at this boundary. |
| `CLOSE_MODAL` (7) | The browser sends the empty native packet when Escape closes a modal. `player_input_process.py` routes it to `if_close`, which emits the native `IF_CLOSESUB` packets. |
| `VARP_SMALL` (83), `VARP_LARGE` (90), `VARP_RESET` (73) | `PlayerVarps.flush` writes `p1_alt1(value) + p2_alt3(id)` or `p4_alt3(value) + p2_alt2(id)`. The empty reset packet clears varp storage without firing listeners. |

### Cache inputs for the VM and overlay

- Cache 2777 group `3/378` contains 85 IF3 files. Root `378:0` invokes script 312. The Escape component is `378:3`, Play is `378:72`, Play text is `378:77`, message-of-the-week text is `378:6`, and banner is `378:76`. Play hover uses script 2810 and its operation runs script 489. The static tree uses container, text, rectangle, sprite and model widgets.
- Script 312 invokes dodger initialization (4729), account last-login, messages and credit procedures, and banner initialization (1188). It registers the account transmit listeners (1034, 1362, 2215, 2217), selects the device-specific label (1971) and binds Escape via `IF_SETOPKEY` (2350). Use the dump's component names and packed records for these arguments.
- Scripts 1188 and 1207 use struct 781 to resolve banner component IDs. Script 1207 installs the banner sprite, label and event listeners. TSPS supplies custom sprite 30000. Cache 2777 contains the ordinary client's fallback sprite 1104, `welcomescreen_banner_default`, which TSPS documents as the revision-appropriate asset with op `Play`.

## Verified CS2 execution

`OsrsClient.executeWidgetOnLoad` calls `executeScriptListener`, which runs `Cs2Vm.runScriptEvent`. The JavaScript port resolves the packed scripts and their direct `INVOKE` dependencies before the synchronous run. The VM selects the active and dot widgets, substitutes event arguments, and calls the same families of opcode handlers as the pinned TypeScript.

`tests/test_web_cs2_welcome.py` uses Chromium and cache 2777 through the browser HTTP server. It verifies script 312 sets the Play label and Escape shortcut, script 4220 changes the loading spinner model's zoom, varps 261 and 1781 update the last-login and inbox text, and script 1207 sets the cache banner and removes the spinner children. It also checks Play hover, mouse leave, the Play opcode's sound callback, and cancellation of a pending event on session reset.

The active browser relay preserves native packet order. `ServerBinaryDecoder.js` decodes root, text, flags, script arguments and varps. `OsrsClient` queues those updates through the asynchronous root and script loads while world packets continue independently. Its root-open path runs initial varp callbacks and starts the 20 ms timer and transmit passes. The Chromium test delays the root load and checks that following updates apply after opening. Also covered are initial varps, script and timer cancellation on reset, and the gameframe root transition.

## Live verification

`tests/test_web_welcome_login.py` boots the real native and browser servers with isolated saves. With cache 2777 it checks first-login and mobile bypass, a returning desktop login, a painted cache Play button on a black world frame, duplicate click suppression, Escape, and the native root sequence `161 → 378 → 161` after both actions. It also verifies that a returning account can equip an item and use Knife on Logs after the gameframe is restored.

The widget port covers the IF3 draw types used by the welcome group. Widget model previews handle the welcome group's untextured models. The banner uses cache sprite 1104 and its Play operation.

The resizable root 161 also mounts Combat Options (group 593) at component 76 when the gameframe opens. The port follows TSPS `WidgetManager.openSubInterface`, `WidgetTransmitProcessor` and `WidgetActionRouter`. Cache scripts 7592, 7593 and 7603 read worn inventory 94 and DB table 78 to determine the weapon name, stance labels and icons. Stance and auto-retaliate operations use the existing revision-243 `IF_BUTTONX` path. `tests/test_web_combat_options.py` verifies the mount, unarmed and equipped styles, live inventory and varp updates, and close with cache 2777.

For root 161, Combat Options uses cache stone 161:59 and icon 161:66. The shared root lifecycle binds this control along with the other thirteen stones. Escape selects Inventory, and clicking the selected Combat Options tab again keeps it open in this layout. Reopening the pane processes inventory and varp changes received while it was hidden.

Combat level follows the TSPS `OsrsClient` skill subscription. Revision-243 stat updates carry XP and current level. The client derives base levels from XP, calculates combat level, and writes varc 52 and varbit 13027. Cache script 7593 updates component 593:4 on the wilderness-statistics varp transmit.

Special Attack uses cache scripts 327, 187 and 189. Enum 906 and worn slots 3 and 5 determine which bars draw. Varps 300 and 301 drive the displayed energy and armed colour. The browser routes the single bar (593:41) and main-hand bar (593:57) to the existing native special handler.

Rondache uses the offhand button 593:67 in the dual-bar layout and the ordinary special button 593:41 when the shield supplies the only special. The server paths follow TSPS `Rondache.EquipmentEffects.js`, `Rondache.SpecialAttack.js` and `CombatSpecial.activate`. The NPC hit processor credits damage prevented by Rondache after protection prayers and before the HP cap, up to 20 charges in varbit 16438. Shield Slam validates the engaged NPC and melee reach, spends all charges, plays sequence 15108 and spot animation 4422, and queues the hit for the next tick. The offhand action preserves special energy, the main-hand armed state and the normal attack delay.

Autocast uses components 593:23 and 593:28 and replaces 593 with group 201 in the same pane. Script 235 runs on load and builds the picker via script 2098, selector varp 664 and spell enum 1986. `WidgetActionRouter` forwards the dynamic spell slot on 201:1 through revision-243 `IF_BUTTONX`. The server validates the spell and restores Combat Options. Cancel uses slot 0 and preserves the previous selection, as in TSPS `Autocasting.handleWidgetAction`. The browser publishes the TSPS autocast mode (4) while varp 108 indicates an active spell. Selecting a melee stance clears the spell and restores the native stance.

The resizable gameframe also mounts Inventory (group 149) at 161:79. Cache script 6007 creates the 28 slots from the inventory definition. Scripts 6010 and 6011 update them on inventory and varp transmits. The JavaScript port of TSPS `ItemIconRenderer` renders revision-243 item models, including count variants and note overlays. The server validates the item ID and slot before forwarding the revision-243 `IF_BUTTONX` used by Wield, Drop, and other native held operations.

Inventory reordering follows the TSPS drag and release handlers. Script 6007 sets the drag dead time and movement threshold, 6063 shows the empty slots during the drag, and 6013 finishes the drop and hides empty slots again. The overlay draws the dragged item above the inventory at half opacity. A short click keeps the operation chosen at pickup. A drop outside the grid cancels the move.

The browser predicts a valid swap after the release listener and sends the source and target slot and item IDs through revision-243 `IF_BUTTOND` (14). The native handler checks both slots and returns the full backpack even if an item changed before the drop. Matching snapshots confirm predictions in order. An intervening authoritative update corrects the displayed inventory.

Inventory item-on-item use follows TSPS `widgets/menu/utils` through `widgetPrimaryAction`, `WidgetActionRouter` and `widgetActionHandlers`. Cache script 6011 supplies the Use verb and target priority. Use enters shared client selection state and draws the selected item with outline level 2. While selected, the target offers only Use and Cancel. Clicking the source again cancels, and using another item sends both slots and item IDs via revision-243 `IF_BUTTONT` (95). The native handler validates both slots before emitting the held-item event. Verified in Chromium with cache 2777 by using Knife on Logs and observing the server open the fletching menu.

Inventory Shift-click follows TSPS `applyShiftClickDrop` in `widgets/menu/utils`. Cache script 7431 reads varbit 11556 from varp 1055 and invokes opcode 3117 to enable it. The settings bootstrap uses the TSPS default of enabled and restores saved varps afterward. With Shift held, the menu promotes the operation from the item's cache definition and keeps its original widget op for `IF_BUTTONX`. A selected item retains the Use action. Cache 2777 verifies the normal Drop action and Druid pouch's Fill override.

Inventory item submenus follow TSPS `widgets/menu/utils`, `ui/menu/MenuBridge`, `widgets/gl/choose-option` and `WidgetActionRouter`. Cache script 7779 installs object sub-operations on each parent operation. MenuBridge keeps each cache row's index when it hides blank entries. The submenu opens beside its parent and flips left when the right edge would overflow. The router passes the one-based sub-operation to CS2 before the revision-243 bridge sends the zero-based row in `IF_SUBOP` (82). The native Inventory handler validates the slot and item ID before dispatching the existing content event.

Inventory item use on static scenery follows TSPS `SceneRaycaster`, `render/interact/check` and `OsrsClient.useSelectedItemOnFromMenu`. The installed square supplies the original loc anchor. The raycaster visits tile columns, resolves the current form, and tests the five-pixel-padded projected bounds of the indexed model faces before sorting hits front-to-back. A primary click sends the base loc ID and tile with the selected Inventory item and slot through revision-243 `OPLOCT_V3` (108). The native walk-to path rechecks the selected item on arrival.

Ordinary animated scenery uses the installed loc animation tracked at its original map anchor. `SceneRaycaster.getLocModelMesh` uses the displayed frame for legacy animations, frame zero for active skeletal sequences, and the rest model when a sequence finishes, following TSPS. The square publishes the active sequence and source frame at the loc’s fine position. The picker samples the footprint centre and requests the pose directly from the cache model loader. Cache 2777 verification uses the ordinary Lumbridge fireplace (24970 at 3205,3221).

Instance scenery targets use the rebuilt map's destination placement, as in TSPS `WebGLMapSquare.getRenderBaseTileX/Y` and `SceneRaycaster`. The instance loader supplies the rotated destination placements to the square's shared loc index. The raycaster uses the installed instance animation state with the same legacy-frame and skeletal-frame-zero rules, and sends the destination coordinates through the existing `OPLOCT_V3` path. Cache 2777 coverage uses a rotated Flower (1187) and Fireplace (24970) in a server-allocated instance. Coverage follows the instance renderer's existing subset of static and animated loc models.

## Stock resizable side frame and tab handover

Use revision 243, cache 2777 and [TSPS 50f1ef12f](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22). Root 161 now runs the cache's complete side-frame lifecycle and renders the stock two-row side panel. The native packet order and the default group for each tab are documented below.

| Path | Pinned TSPS caller and consumer | Python_RS revision-243 path |
| --- | --- | --- |
| Login and Welcome | `NetworkBuilder` and `WelcomeScreen.plugin.js` call `encodeGameframeBootstrap`. It sends the root, parent mounts, nested Journal and Chat Channel mounts, flags, then 876. | `player_login_process.py` sends the native gameframe mounts, grants, login plugin packets and scripts. `welcome_screen.play` replays the tracked mounts and grants while keeping the initialized native varps. `ServerBinaryDecoder` queues the existing root, open, close, flags and script packets through `inboundUi` and `OsrsClient`. |
| Lifecycle | `OsrsClient.mountSubInterface` calls `WidgetManager.openSubInterface`: mount and lay out, run onLoad, lay out again, run resize and subchange, then initial var transmit. | The matching modules process root 161 onLoad 901 and its listeners. The root callback 903 calls 908 and 912 on both open and close, using `IF_HASSUB` to enable stones and icons. A lookup group promotes into the native mount, a same-group reopen retains widgets, and closing a parent recursively closes nested mounts. |
| Rendering | `WidgetsOverlay` draws widget roots through `renderWidgetTreeGL`, visiting static children, dynamic children and mounted roots in order. | The overlay draws the cache's 161:34 gameframe's 161:97 side-menu subtree, including backing 38, columns 39–40, trim 41 and 57, rows 42 and 58, and content container 73. It keeps paint independent of pointer capture. Script-set capture flags cover the frame, while the transparent chat history still draws through the separate render canvas. |
| Selection | `WidgetActionRouter` runs onOp before checking the widget's transmit flags. `OsrsClient.switchToTab` shares the same script path with Escape. | Script 901 uses display enum 1130 and enums 1137, 1138, 1139 and 1141 for panes, stones, icons and labels. The stone's 914 → 71 → 916 path selects a single pane, changes varc 171 and applies the cache-selected sprite. Script 1213 handles the side modal. Component actions still use the native revision-243 flag mask and `IF_BUTTONX`. |

Python_RS mounts Quests (399) inside Journal shell 629 at 629:43, where TSPS opens Summary (712) by default. The Journal login plugin registers its nested mount in the native UI state so the existing Welcome replay restores it after the parent shell. Python_RS mounts group 7 directly at 161:83. TSPS uses a group 707 shell with group 7 nested at 707:7. The native direct mount is visible and leaves the shell and channel switch workflow for the tab-specific pass.

### All Settings

TSPS `88c79235cd948192dfbebf65e34b370077ffb717` binds `settings_side:settings_open` (116:32) to `openAllSettings` in `server/plugins/interface/Settings.plugin.js`. The widget action sends `IF_BUTTONX`. The server opens group 134 as a modal on `toplevel_osrs_stretch:mainmodal` (161:16) and then grants operations for the dynamic children with `IF_SETEVENTS_V2`. Python_RS owns the opener, side controls and modal actions in `content/interfaces/settings_plugin.py`. It grants categories, rows and dropdowns after the open packet, in TSPS order, with the row range derived from the revision-243 catalog. The browser admits the opener through the relay and mounts the modal through `OsrsClient.mountSubInterface` and `WidgetManager.openSubInterface`.

Cache 2796's `settings:universe` (134:1) runs 3826. Proc 3827 builds the window, search bar and category tabs, then proc 3840 builds the active category from cache enums and structs. The shared widget renderer draws those children. The browser routes 134:24 category selection, 134:11 search, 134:20 rows and 134:29 dropdown choices through the native action path. The settings plugin sends search varps before scripts 2157 and 2158. `WidgetManager.closeSubInterface` notifies `WidgetInputController.onInterfaceClosed` after subchange, restoring the chat keyboard with 2158 when a different modal replaces All Settings.

The settings group had been mounting without drawing in the production overlay. The full and partial `WidgetsOverlay` passes now traverse mounted targets outside their existing gameframe subtrees and include those modal hit rectangles in the capture region. This mirrors TSPS's mounted-child traversal in `renderWidgetTreeGL`. The display category also needs native login script 626 to seed camera zoom limits and opcode 3217 for device-option ranges.

TSPS `Settings.plugin.js` sends the `settings:catalog` enum override on login and before All Settings opens. The browser relay sends the same data before group 134, without adding a packet to the revision-243 native protocol. `GamemodeContentStore` provides the override to CS2 enum reads, counts and key lists. Cache 2796's Chat enum 1561 gains struct 4452 at browser slot 62. The server resolves both category and search rows from the corresponding catalog.

Device options follow TSPS `game/settings/allSettingsClient`. Scripts 2791, 3861→3966→5193, 6073 and 7881 drive FPS caps, the Performance draw-distance setting, fullscreen and the AFK timeout. Only the view-distance slider's click stack persists a draw-distance choice. Script 3966 also writes screen brightness, with TSPS's 0.5–1.0 exponent applied to the WebGL scene shader. The standalone icon, minimap and world-map palette refreshes, interface scaling, and custom colour, volume-release and keybinding paths still need their TSPS wiring.

Verified the open packet over a real local revision-243 browser socket backed by cache 2796. The production widget overlay was then exercised with those packets and cache scripts, including a pointer hit on 116:32, 208 visible modal hit rectangles, the added dialogue row, FPS, the view-distance slider, fullscreen option state, brightness and AFK timeout. Actual GPU presentation and browser fullscreen permission behavior were outside that harness.

### Resizable root 161 tab map

| Tab | Stone | Icon | Pane | Visible native group | Open tab-specific work |
| --- | --- | --- | --- | --- | --- |
| Combat Options | 59 | 66 | 76 | 593, autocast 201 | Existing stance, special and autocast paths covered |
| Skills | 60 | 67 | 77 | 320 | Skill tooltips and guide actions |
| Journal | 61 | 68 | 78 | 629 + 399 | Summary and Tasks, page switching, quest detail actions |
| Inventory | 62 | 69 | 79 | 149 | Existing item models, drag, menus and Use paths covered |
| Worn Equipment | 63 | 70 | 80 | 387 | Equipment operations and the equipment-statistics and price-checker windows |
| Prayer | 64 | 71 | 81 | 541 | Levels, points, prayer toggles and widget flags |
| Magic | 65 | 72 | 82 | 218 | Spellbook selector, availability and targeting |
| Chat Channel | 43 | 50 | 83 | 7 | Shell, channel switching and live channel snapshots |
| Account | 44 | 51 | 84 | 109 | Account data and button actions |
| Friends | 45 | 52 | 85 | 429 | Friend and ignore snapshots, status and actions |
| Logout | 46 | 53 | 86 | 182 | World Switcher actions |
| Settings | 47 | 54 | 87 | 116 | Settings defaults, persistence and script updates |
| Emotes | 48 | 55 | 88 | 216 | Unlock state, emote grid grants and action handling |
| Music | 49 | 56 | 89 | 239 | Unlock state, track menu and playback control |

The table lists child IDs on root 161. The cache supplies icon frames and active variants. Journal, Chat Channel, Prayer and Magic can also change labels and icons through the root var-transmit script.

The Skills cache listener now reads XP through `STAT_XP`. A Chromium cache-2777 packet check sent Attack XP 1154 and a current level of 15 while Skills was hidden. On reopening, the two cache-generated labels showed current level 15 and base level 10.

Worn Equipment reads worn inventory 94 through `wear_updateslot`. A second Chromium check equipped item 1323 while the pane was hidden. Opening it showed the item in the weapon slot and the cache's Remove option, with `IF_SETOUTLINE` handled by the shared widget opcode module.

### Shared frame verification

The native login fixture ran in Chromium with cache 2777 at 1000 × 640 on first login and 1120 × 680 after Welcome → Play. Both runs painted the backing, columns and trim, loaded both rows of icon textures and clicked all 14 stones. Each click showed its mounted group, with one visible pane and one selected stone. Both runs kept Music open on a repeat click, selected Inventory on Escape, closed a side modal through native `CLOSE_MODAL`, and restored Skills after a native close and remount.

The live fixture passed the Welcome Play and Escape transitions, Inventory actions after Play, and chat typing, painted history and command feedback on both logins. The focused Combat Options, Inventory, welcome CS2 and chat CS2 suites also passed. The chat checks cover scrolling and pointer pass-through to the world. The Node widget-root and world-menu checks passed.

### Logout action

The cache's Logout control at 182:8 runs `logout_op` (970) through the shared `WidgetActionRouter`. CS2 opcode 5630 calls the client's logout callback, and `network/serverConnection/login` sends a logout request. This follows pinned TSPS through `OsrsClient.performLogout`, `sendLogout`, and the server's tick-time logout decision. The Python_RS bridge translates the request to revision-243 `IF_BUTTONX` (36), using op 1 and the absent slot and item sentinels. The native button handler checks the same 16-tick combat window and sends the refusal as `MESSAGE_GAME` (119). On approval it sends `LOGOUT` (85) and queues the native save and removal phase. The browser receives the approval and clears the session on socket close before returning to the title screen.

The cache-2777 Chromium fixture clicks the Logout stone and the existing cache button. It checks the combat refusal, retries after the combat window, and checks server approval, cleared widgets and a clean return to the title screen.

### Remaining tab work

For each open tab, trace the first missing update or action through its pinned TSPS handler and the revision-243 native producer or dispatcher. Test one real state update while the pane is hidden and verify it on reopening. Keep the native login and Welcome mount order and use the shared widget path for tooltips, actions and rendering.

The browser relay forwards the Welcome, Inventory, Combat Options and autocast widget operations, along with the cache's logout request. Wire the other tabs' actions through their native grants and validated dispatchers as each tab is ported. Script 876 reaches the enhanced highlighting setup, where script 6687 still calls unsupported opcode 7040. The side frame, cache selection and tab mounts use the root lifecycle independently of that enhanced feature.

### Scenery interaction parity

The renderer updates `MapManager.visibleMaps`, advances the installed loc frames through `render/render/tick` and `WebGLMapSquare.updateAnimatedLocs`, then invokes `WebGLOsrsRenderer.checkInteractions` from the frame before drawing. `render/render/interact/check` converts the captured click through `menu2.screenToRay`, reads the world-space hits from `SceneRaycaster` and invokes the Use entry. `OsrsClient.useSelectedItemOnFromMenu` dispatches it through the revision-243 browser transport. The raycaster gets the destination origin from `WebGLMapSquare` for both ordinary and rebuilt squares.

The pinned caller chain is `render/render/interact/check.ts` → `SceneRaycaster.collectTileHits` → `PlaneResolver.resolveInteractionPlaneForLocal` → `WebGLMapSquare.getLocIdsAtLocal` and `getLocTypeRotsAtLocal`. The matching JavaScript uses the controlled player's raw plane or the map's interaction-plane override. `SdMapDataLoader` builds the parallel arrays from source placements in scene tile order, including bridge demotion, and `RenderDataWorker` ships them with each square. The terrain cache format invalidates old payloads. Focused tests cover overlapping planes, loc ID 0, packed rotation, bridge surface preservation, bridge-column promotion, and the map override. Chromium with cache 2777 verified the level-1 pier rail 814 and floor decoration 799 at (3231, 3261) in the installed plane-0 bridge tile. The same run dispatched Knife-on-scenery clicks for ordinary static and animated locs and for the rotated Flower and Fireplace in the instance.

From the anchor query, pinned TSPS calls `SceneRaycaster.getResolvedLocType`, `LocType.transform`, `animatedLocAt`, `getLocModelMesh`, and `LocModelLoader.getModelAnimated`. The JavaScript picker uses each click’s live scenery varbits and varps, keeps the map ID and parent footprint, and finds animation state by placed or drawn ID, fine position and plane. It requests frame zero before animation installation, the current source frame for legacy sequences, frame zero for skeletal sequences, and the rest model after completion. It tests both faces of double wall decorations and uses the model AABB if all its faces are hidden. The old draw-range picking buffers have been removed and the terrain cache format has been bumped.

`OsrsClient.initCache` provides the cache loaders. Python_RS’s cache reads are asynchronous, so the interaction pass captures the click ray, form and frame before requesting missing meshes. A superseded click or scene replacement invalidates the pending dispatch. Chromium with cache 2777 verifies that varbit 1766 resolves Draynor’s rift 11355 to form 11354 and that sequence 3174 frame 5 differs from frame zero. Focused tests cover the parent footprint, the drawn ID lookup, double decorations, completed animations and stale clicks.

Live add and delete follow the pinned `network/serverConnection/handlers/inboundWorld.ts` → `OsrsClient.onLocAddChange/onLocDel` → `WebGLOsrsRenderer` → `render/render/locs.ts` and `locs2.ts` path. The renderer keeps added locs and removed cache slots and passes both into the scene build. Ordinary replacements match shape and rotation. Instance replacements match the template shape across rotations. Replaying the same add preserves the replacement state. A native zone reset clears that zone before the persistent replay, and the deferred initial instance build sees updates from the rebuild batch.

The browser relay takes the revision-243 root-world build base from the native login or rebuild. It forwards `UPDATE_ZONE_PARTIAL_FOLLOWS` (42), `UPDATE_ZONE_FULL_FOLLOWS` (112), both add forms (4 and 43), and `LOC_DEL` (15) in native order. The zone and loc offsets are decoded in `ServerBinaryDecoder` using the producers in `engine/game/loc_world.py`. Modified squares bypass the source-square cache. Rebuilds consume the same updated placements for geometry and the installed picking index. Chromium with cache 2777 verified native add and delete of Flower 1187 at (3208, 3219), including a Knife click through native dispatch. The same run verified a persistent Flower replay in the first installed instance scene after a rebuild.

Forced root-world animation follows `inboundWorld.ts` → `OsrsClient.onLocAnim` → `WebGLOsrsRenderer` → `render/render/locs2.ts` and `render/loc/LocAnimated.ts`. Native `LOC_ANIM` (26) encodes a zone coordinate, shape, rotation and a sequence, so the browser matches the slot when the packet arrives without a loc ID. The prepared rope sequence 497 for locs 23131 and 23132 stays at rest until the exact slot receives the packet. The other sequences pass through loc overrides into rendering and picking. Sequence -1 displays the rest model and a looping override persists until changed or reset.

Ordinary animation overrides reuse decoded square placements. A finite override gets its playback window from WebGL installation because the browser can finish cache reads and geometry asynchronously after the packet. Instance overrides use the existing instance rebuild path. The byte fixtures cover the native producer's field order and the -1 sentinel. Focused tests cover exact prepared slot matching, one-shot expiry, and overrides on the placed multiloc before its form is resolved. Chromium with cache 2777 verified sequence 497 on a spawned rope 23131 without a square rebuild, stopping and restoring Fireplace 24970 at (3205, 3221), and forcing sequence 478 on the rotated Fireplace in an instance.

Open parity gaps for this path

- Port instance ownership through `doInstanceSceneBuild` and `replaceSceneWithInstance`. Instance metadata currently travels through the existing 64-tile sections. Verify the full instance span, wall and decoration models, cross-boundary footprints, and animation carry-over in the replacement path.
- Route deck world entity locs and their animations through their owning scenes.
- Add actor and ground-item menu entries, spell targeting, fog and distance filtering, and specialised loc submenus and warp actions.


Item use on NPCs, players and ground items remains open. Tab-specific actions, other root layouts and the shared tooltip display remain open.

Door and gathering content call `engine/game/loc_world.py:swap_loc`. The browser receives the ordered delete and add through the zone stream. In pinned TSPS, `locs.ts:scheduleLocGeometryUpdate` selects the door or scenery group, `locs2.ts:scheduleLocReload` versions the square request, and `streaming2.ts` sends the selected groups to the loader. `map.ts:loadMapData` commits them to the existing `WebGLMapSquare` through its geometry refresh methods. Ordinary Python_RS squares follow that path. A mixed batch refreshes both groups. The resident terrain and NPC resources stay installed, and unchanged scenery keeps its prepared animation buffers and playback position. Picking data is committed with the new geometry.

Cache 2777 worker checks rotated Door 1535 and replaced Tree 1276 with stump 1342 in Lumbridge square (50, 50). They checked the updated placements, the absence of a terrain payload, and reuse of Fireplace 24970's animation geometry. Focused tests verify the newest request wins and the fireplace time continues across both update paths. Verification ran without drawing.


Instance swaps follow pinned TSPS `instance.ts:scheduleInstanceLocUpdate` through `streaming2.ts`, `SdMapDataLoader.ts` and the existing `WebGLMapSquare` geometry refresh methods. A door-only refresh reads template placements without loading their ordinary models. A loc-only refresh keeps neighbour lighting and reuses resident animation poses. The instance keeps its terrain, height map, NPC ownership and other geometry group during either refresh. Mixed groups and updates during a pending full build use TSPS's deferred full rebuild path. Python_RS still partitions the 104-tile instance into resident 64-tile squares.

A cache-2777 worker check transplanted rotated Lumbridge chunks to an instance, replaced Door 1535 with 1536 at (6431, 3221) and Tree 1276 with stump 1342 at (6417, 3245), and checked the installed loc table and buffer ownership without drawing. Fireplace 24970 kept its pose buffer and advanced across both swaps. Focused tests exercise superseded worker results, exit during a reload, and release of removed animation groups.


The shared world-input path follows pinned TSPS `game/InputManager.ts` → `render/render/frame/render.ts` → `render/render/interact/check.ts` → `menu2.ts`, `ui/menu/MenuEngine.ts` and `MenuAction.ts`. The scene canvas supplies primary and menu pick input while the widget overlay captures widget input. The frame captures the terrain tile and reads the posed loc hits. Entries use the live form's name and actions, the server's loc option flags, and the original placed loc ID and anchor. Menu order follows TSPS's reverse insertion and low-priority opcode pass. Option five stays under Walk here. The Choose Option renderer holds the captured entries until the menu closes, and the action sends the captured coordinates.

`outgoing/movement.js` uses the existing revision-243 `MOVE_GAMECLICK` route. `outgoing/interact.js` uses the browser relay and native `OPLOC1_V3` through `OPLOC5_V3`, or `EXAMINE_LOC_V2` for Examine. The native dispatcher owns walk-to and action validation. The revision-243 Examine reply is `MESSAGE_GAME` (119). The browser relay keeps it in native tick order. `ServerBinaryDecoder` decodes its smart type, optional name and CP1252 text, and `inboundUi` adds it to the session's `ChatHistoryStore`. Pinned TSPS takes inbound chat through `inboundUi.ts`, the chat subscription and `ChatHistoryStore`, then refreshes the cache chatbox through the chat transmit listener. Python_RS uses the server's chatbox 162 mount at 161:96 and private-chat 163 mount at 161:93.

Headless Chromium with cache 2777 selected Examine on Lumbridge tree 1278. The native interaction dispatcher sent packet 119 and the mounted cache chatbox drew “It's a Tree.” Focused coverage checks native tick order, CP1252 decoding, and history reset on logout.

The chat transmit path now follows pinned TSPS `ChatHistoryStore.addMessage` → `markChatTransmit` → `WidgetTransmitProcessor` → `onChatTransmit`. Server messages and CS2 `MES` share the session history. Cache 2777 script 925 binds opcode 2418, script 663 reads history with opcode 5031, and its newest-message selector 553 executes successfully through opcode 5030. Cache script 925 now initializes both the listener and the chat widgets. Listener 663 calls rebuildchatbox (84), rebuildpmbox (89) and chatalerts. Python_RS preloads 163 for CS2 lookup because 925 can reach its widgets before the native IF_OPENSUB arrives. The widget overlay draws the cache-generated rows. Native chat filter packets update the CS2 query state. Loaded friend and clan snapshots are still needed for live social state.

Headless Chromium with cache 2777 verifies that the mounted widgets create Examine and public-chat lines after a chat transmit and its deferred rebuild timer. The live Examine fixture also verified the native reply still reaches the browser.

Cache 2777 binds the chatbox keyboard listener at 162:0. The path follows TSPS `InputManager` → `widgetKeyboardInput` → cache script 73 → `chat_send` (5517) → `ChatOps.CHAT_SENDPUBLIC` (5008) → `outgoing/inventoryChat`. The native login's varbit 8119 enables typing, and the cache script owns input editing and submission. The browser bridge sends revision-243 `MESSAGE_PUBLIC` with the colour, effect, optional pattern, and Huffman-encoded text. Each browser observer consumes the chat blocks selected by the native `PLAYER_INFO` encoder at their original packet position. TSPS public-chat text normalization runs before the message reaches chat history and triggers the cache rebuild. Public chat overhead rendering, autochat, private and clan chat transport remain open.

TSPS runs the bound key listener against its resident scripts. Python_RS resolves its asynchronous cache dependencies when the widget group opens, keeps the prepared script graph with that group through Welcome, and reuses it during input. In a Chromium cache-2777 probe, the old path missed the parsed-script cache 159 times for a typical letter. The chat input and Backspace now execute without calling the script-tree loader even after its LRU is cleared. Enter continues through the cache's normal send script.

Headless Chromium with cache 2777 typed `pattern1z:wave:Cache chat testX`, removed the final character with Backspace and submitted with Enter. The native server decoded type 0, colour 14 and effect 1, and the mounted cache widgets drew the returned line.

Chat history scrolling follows TSPS `InputManager.WheelNotchCounter` → `WidgetInputController` → `widgetScrollWheelInput`. The wheel listener receives signed notches as `event_mousey`. Cache 2777 chatbox init 925 calls `scrollbar_vertical` (31), which binds wheel script 36 to history 162:59 and the track under scrollbar 162:560. The same cache binds arrow holds 32 and 33, track click 34 and thumb drag 35. Track clicks use `CC_DRAGPICKUP` (3109) to grab the thumb by its centre. Drag events use the track as the bounds and coordinate space. Script 37 updates the history position and thumb and records the position used by the next history rebuild.

Headless Chromium with cache 2777 verified one- and two-notch scrolling, repeated arrow input, track clicks and thumb dragging. A wheel event over the chat history is consumed by its widget listener, and a wheel event over open world reaches the scene canvas.

Returning from Welcome runs the same chat mount initialization as the first login. Pinned TSPS `OsrsClient.mountSubInterface` calls `WidgetManager.openSubInterface` before the initial var transmit. The open lays out cache 2777 group 162 and runs its onLoad 925. The initial transmit then runs 924 and its `chat_onsetupchange` procedure 113, which lays out and binds the tab controls to script 175 and refreshes the input line. Before this change, the tabs could look ready after Play and still have no click listeners because the restored gameframe no longer had the first login's pending varp changes. The prepared group 163 used by CS2 lookup becomes the mounted instance when its open packet arrives, matching TSPS's group reuse.

TSPS keeps chatbox:input (162:58) in the widget input surface when the transparent message area is click-through. The browser overlay now captures that input strip and keeps keyboard focus there. Cache 2777 resolves the tab and scrollbar sprites and the bitmap input font in the live client. With chatbox transparency enabled, the cache script builds the backdrop from rectangle widgets.

Chat history paint is independent of pointer hit testing. TSPS draws the message rows even when the transparent message area passes clicks to the world through `chatboxClickThrough`. Python_RS uses a separate render canvas and applies the pointer-region clip only to the input canvas. The live check verifies the server echo reaches a painted public-chat row. The cache-backed scrollbar check samples the newest and oldest message glyphs in the composed frame and confirms the scene still receives pointer hits through the message area.

Pinned TSPS `GameRenderer.init` wires the shared canvas to `InputManager.onContextMenu`, which unconditionally cancels the browser menu. Python_RS applies the same handler at the game viewport so the title, world canvas and widget input canvas share that protection. Widget and world menu routing still runs on the hit surface. The Chromium chatbox fixture checks real right-clicks over the chat input, world canvas and a title surface.

Chatbox commands follow TSPS script 73 → `ChatOps.DOCHEAT` (5020) → `sendChat` with the `::` prefix restored. The browser relay recognizes the prefix before public chat encoding and sends revision-243 `CLIENT_CHEAT` (91) as a terminated command string followed by execution flag 0. The native dispatcher returns command feedback through `MESSAGE_GAME`. The script loader follows TSPS's guarded `::bank` branch adjustment so the cache joke does not replace a command with public chat. Cache 2777 tests cover a quoted command and the bank branch, and the login check runs `::pos` and waits for the rendered position reply.

## Revision 243 resizable minimap

| Stage | Pinned TSPS caller and owner | Python_RS integration |
| --- | --- | --- |
| Rasterize | `game/worker/RenderDataWorker.ts` constructs `MinimapImageRenderer`. `render/loader/SdMapDataLoader.ts` asks `game/worker/MinimapData.ts` for a cropped, opaque PNG after building scene geometry. | The matching worker modules use cache 2777 tile flags, blended underlay HSL, overlay shapes and rotations, secondary colours and texture average HSL. `rs/map/MinimapImageRenderer.js` draws walls and cache map-scene sprites. The terrain cache stores the PNGs with the finished map square. |
| Install | `render/render/map.ts` calls `render/render/minimap.ts` on map load. Ordinary location updates refresh map-function icons. Door-only builds leave the minimap resources in place. | The existing square install and loc refresh call `registerMinimapData`. Config group 35 and loc opcodes 68 and 82 supply the sprite and element definitions. |
| Present | `widgets/gl/widgetsGl/renderWidgetTree.ts` handles content types 1338 and 1339. `widgets/gl/MinimapRenderer.ts` rotates terrain around the player, clips to the sprite mask and draws the upright markers. | Root 161's cache subtree `161:95` supplies frame 1177, map mask 1178 and compass mask 1179. The widget overlay uses native compass art, map-function sprites, actor and ground-item dots, and the destination flag. Transparent world areas remain outside pointer capture. |
| Interact | `WidgetManager.ts` applies varbit 6719. The widget click path converts mask-relative coordinates back to tiles and calls `MenuOpcode.WalkHere`. `widgetMinimapWheelInput.ts` owns wheel zoom. | Varp 1021 drives map and compass visibility and clickability. Click-to-walk uses the existing revision-243 `MOVE_GAMECLICK` bridge. Compass operations run cache script 1050 through the widget action path. The native `SET_MAP_FLAG_V2` reset clears the destination. |

Chromium with cache 2777 exercised the first login and Welcome → Play. The fixture checked a 256×256 worker PNG, clicked through the cache mask and observed the projected walk target, rejected the same click in state 1, and ran the compass menu and Look North. The Welcome root leaves the map prepared in the scene while the minimap is offscreen.

The instance worker generates one image per plane at the instance scene origin. That image installs with the complete set of destination meshes. A cache 2777 Chromium fixture with a template chunk checked one 416×416 image per plane for the 104-tile scene. The data-orb behaviors beyond the world-map control still need parity work. Social dot variants depend on the player and social data supplied by the browser session and still need live verification.


The revision-243 minimap update follows TSPS `88c79235cd` and OpenRS2 cache 2796. `renderWidgetTree` owns the draw order, the render and click masks, inverse click projection, and destination flag. `MinimapRenderer` owns the masked draw operations. The widget reads the current frame's interpolated player center and uses floor rounding when the inverse projection selects a tile.

Ordinary cache-backed images paint a bordered scene before `MinimapData` crops the RGB PNG. The worker extracts map icons from the same logical floor decorations and applies current scenery vars. `OsrsClient.getMinimapImage` requests a missing plane through `GameRenderer`, `RenderDataWorkerPool`, and `SdMapDataLoader`. Location-only updates can replace icons while the resident raster stays in place.

On a moving deck, the minimap uses the renderer's deck-to-world projection and floor 0. `WidgetsOverlay` compares the local and moving-dot signatures and asks `WidgetManager` to invalidate the minimap rectangle. Dot-only changes wait 100 ms and an idle map refreshes within 200 ms. The widget pass retains the HUD and recomposites intersecting widgets inside that rectangle. `renderWidgetTree` queues player, NPC and ground-item dots for `MinimapRenderer.flushDots`, which submits one batch per texture.

Native revision-243 `HINT_ARROW` (opcode 92, six bytes) passes from the relay through `ServerBinaryDecoder` and `authTick` to `HintArrow`. The minimap paints the blinking target after the center marker and before the destination flag. Cache 2796 supplies `mapmarker,1` and `mapedge,0`. Wire layout follows rsprox `ff7f31d`. World-space hint overlays have their own TSPS draw path.

The minimap's named markers use `TextureCache.getByNameToken` with the normalized cache sprite dimensions and offsets. Clientcode 1338 applies the widget's flips, outline and shadow to both its render and click masks. Clientcode 1339 takes its angle from `WidgetManager.updateCompassAngle` and draws the center-cropped compass through the mask. A disabled compass fills the horizontal spans from `widgetDrawRules.spriteMaskRows`.

The Ground Markers port follows TSPS `88c79235cd`. `ClientPluginManager.widgetOverlays` supplies overlays to `WidgetsOverlay.planWidgetOverlayRedraw`, which tracks signatures and previous coverage. The scene overlay runs below the widget tree and the minimap overlay runs above it. Both use the renderer's CSS-pixel coordinate space, with the framebuffer scale applied by the widget renderer.

Shift-right-click transforms the offered Walk here entry through `GroundMarkerPlugin.transformMenuEntries`. Markers use `groundMarker.region_*` storage and `worldPoint` template remapping. The cache's world-map orb (160:55 or 895:53) hosts sharing actions. This client uses browser dialogs for labels and confirmations, and its cache bitmap font for scene labels.

For bridge markers, the terrain picker caps root-world triangles at the player's plane and the roof limit, as in TSPS `render/render/terrain/pick`. Ground Markers stores the Walk here coordinates on the player's logical plane. `SceneGeometry.sceneTileHeight` chooses the bridge height plane once at the tile centre and samples all four corners on that plane.

TSPS `88c79235cd` builds pick triangles for all full squares from visible and hidden `SceneTileModel` faces in `render/loader/SdMapDataLoader`. The interaction check uses the nearest eligible triangle to populate Walk here, and Ground Markers uses those scene coordinates. Ordinary Python_RS squares now use the same authored tile picker as world-entity decks. The regression exercises an angled ray over a transparent bridge deck with water behind it and the visible-only exception for forced-ground overlays. With cache 2796 at the Falador bridge, the angled picker returned (3042, 3378) on transparent overlay 64. The same ray against rendered ground alone returned (3041, 3378).

## Revision 243 floating world-map controls

Pinned TSPS `NetworkBuilder.ts` routes world-map orb operation 2 through `PacketSender.toggleWorldMap`, which sends the player marker and mounts group 595 under the gameframe's floater. Python_RS uses the existing native revision 243 handlers. The browser forwards operation 2 on orb `160:55` and the close/legend operations on `595:4`, `595:38`, and `595:24` through `IF_BUTTONX`. Group 595's cache on-load script 1707 creates the controls. The browser uses the shared widget event, operation, and shortcut paths.

`WorldMapArea.js` reads cache 2777's index 19 details and composite-map records. `WorldMapController.js` publishes that state to `WorldMapOps.js` and applies the pending drag before the zoom and position cycle, as in TSPS. The main and overview surfaces are cache clientcodes 1400 and 1401 in `renderWidgetTree.js`. The overview uses the area's composite PNG. The main view draws the composite beneath the detailed terrain and the cache icons above it. Wheel zoom, overview presses, legend actions and the area selector use the cache's CS2 listeners.

With cache 2777, the live Chromium fixture opened the panel from the orb, zoomed by button and wheel, dragged unobstructed map ground, recentered from the overview, and closed with Escape and the frame X. The cache-backed widget fixture checked Ctrl+M, area-list opening, Lumbridge search submission and legend flashing. The login test covers the native orb and Escape packet round trip.

The browser uses the TSPS world-map coordinate projection and requires a double-click on the main map surface to teleport. The relay checks the native login's staff level and the map's open state before forwarding revision 243 `CLICKWORLDMAP` to the existing teleport handler. A focused cache 2777 run without rendering verified the destination tile and checked that single clicks, slow click pairs, drags and control clicks do not teleport.

The main view on `595:8` (clientcode 1400) requests visible squares at the target zoom through `WorldMapImageCache` → `RenderDataWorkerPool` → `RenderDataWorker` → `WorldMapTileJob` → `WorldMapArchiveRenderer`. The raster uses cache 2777 index 19's composite records to select the geography in index 18 and the ground PNG in index 20. Both use the destination region as the group and the area as the file. The worker draws the floor, shaped overlays on each plane, wall lines and map-scene sprites in TSPS order. The drawing path scales the best cached texture while the requested zoom loads. Overview clientcode 1401 continues to use the composite.

The pinned TSPS byte comparison matched Gielinor Surface regions (50, 50) and (51, 50) at three raster sizes. It also matched area files 32 (Kourend Underground) and 33 (Kebos Underground) in shared chunk region (20, 154). Chromium drew the Lumbridge region at 192×192 and 256×256 and verified zoom, drag, overview recentering, Escape, reopen and the close button. The cache transport uses the platform's deflate stream for the RGB PNG filter pass. All 2,163 cache 2777 ground images have the supported format.

The square worker now builds dynamic icons from geography decorations through `WorldMapArchiveRenderer.buildIcons`, including active scenery transforms and the first icon-bearing fallback. It uses cache 2777 map-element definitions and keeps source and display coordinates separate for remapped chunks. `WorldMapImageCache` installs worker icons on `WorldMapState` and retains them across zoom changes while any raster for that area and square remains cached. `WorldMapTileIcons` merges and deduplicates static and dynamic entries for the main map. The draw pass applies element and legend filters and uses the cache's sprites and zoom-dependent bitmap labels.

The pinned TSPS comparison matched the dynamic icon records for surface squares (50, 50) and (51, 50) and both area files for underground square (20, 154). In Chromium, Lumbridge element 41 at (3205, 3215) drew sprite 1487 on open and after zoom. The WebGL tests cover transform precedence, remapped coordinates, and icon eviction across zooms and areas.

Outstanding world-map parity includes plugin icon interactions. The browser's native fullscreen gameframe transition is also outside the floating-panel route used by pinned TSPS.
