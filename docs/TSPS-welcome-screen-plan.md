# TSPS post-login welcome screen

Use revision 243 and cache 2777. The pinned reference is [TSPS 50f1ef12f](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22). Browser startup creates the widgets and CS2 loaders through `OsrsClient.initCache`. Interface and script groups and the VM's config definitions use the binary cache transport.

## Call chain

| Operation | Pinned TSPS callers and owners | Python_RS integration |
| --- | --- | --- |
| Bootstrap and welcome root | `NetworkBuilder.ts` sends the normal bootstrap before `WelcomeScreen.plugin.js` opens root 378, sets the Play flag and message of the week, then sets the banner flag and runs script 1207. | `net/browser_server.py` schedules `content/interfaces/welcome_screen.py` at the first native tick boundary. New accounts and mobile or geographical Wilderness logins bypass the sequence. Native logins use their existing bootstrap. |
| Present and interact | `widgetsOverlayFactory.ts` wires `WidgetsOverlay.ts` to the tree renderer. The frame renderer clears the world image for root 378 as scene work continues. The click and shortcut handlers share `WidgetActionRouter.ts`. | The matching JavaScript modules draw root 378 in a separate WebGL pass and apply cache-defined Escape bindings and hit rectangles. The scene's final color is masked under the overlay while the normal readiness wait continues. |
| Restore | `WelcomeScreen.escape` converts Escape into Play. The Play handler consumes visibility, restores the gameframe mounts and flags through `encodeGameframeBootstrap`, then emits `gameframe:ready`. | The bridge sends a revision-243 `IF_BUTTONX`. `player_input_process.py` validates the welcome action, restores the root and existing mounts and reissues the revision-243 component grants, then publishes Play for either component. The client reveals the ready scene on the gameframe root packet. |

### Revision 243 packet boundary

| Packet | Revision 243 producer or consumer |
| --- | --- |
| `IF_OPENTOP` (114) | `build_if_open_top` writes `p2_alt3(interface_id)`. |
| `IF_SETTEXT` (100) | `build_if_set_text` writes big-endian packed component ID followed by a terminated string. |
| `IF_SETEVENTS_V2` (46) | `build_if_set_events_v2` writes `p4_alt2(events1)`, `p2_alt2(start)`, little-endian component ID, `p2_alt1(end)`, and little-endian events2. Resolve first-op permission using `IfEvent` and the native client mask split. |
| `RUNCLIENTSCRIPT` (86) | Use the revision-243 `run_client_script` API and decode its descriptor and arguments at the browser boundary. Banner script 1207 has four int arguments and one object argument in cache 2777. |
| `IF_BUTTONX` (36) | `decode_if_buttonx` reads big-endian packed component ID, two unsigned shorts (65535 for absent sub or object), and an unsigned op byte. TSPS's outgoing button-op IDs require adaptation at this boundary. |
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

For root 161, Combat Options uses cache stone 161:59 and icon 161:66. The Combat Options portion of script 901 installs the button's onOp using name enum 1141. Scripts 912 and 914 use display enum 1130 to enable and select the tab. As in TSPS `OsrsClient.switchToTab`, Escape selects Inventory, and clicking the selected Combat Options tab again keeps it open in this layout. Reopening the pane processes inventory and varp changes received while it was hidden.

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

Inventory item use on static scenery follows TSPS `SceneRaycaster`, `render/interact/check` and `OsrsClient.useSelectedItemOnFromMenu`. The installed square supplies the original loc anchor. The raycaster visits tile columns, resolves the current form, and tests the five-pixel-padded projected bounds of the indexed model faces before sorting hits front-to-back. A primary click sends the base loc ID and tile with the selected Inventory item and slot through revision-243 `OPLOCT_V2` (108). The native walk-to path rechecks the selected item on arrival.

Ordinary animated scenery uses the installed loc animation tracked at its original map anchor. `SceneRaycaster.getLocModelMesh` uses the displayed frame for legacy animations, frame zero for active skeletal sequences, and the rest model when a sequence finishes, following TSPS. The square publishes the active sequence and source frame at the loc’s fine position. The picker samples the footprint centre and requests the pose directly from the cache model loader. Cache 2777 verification uses the ordinary Lumbridge fireplace (24970 at 3205,3221).

Instance scenery targets use the rebuilt map's destination placement, as in TSPS `WebGLMapSquare.getRenderBaseTileX/Y` and `SceneRaycaster`. The instance loader supplies the rotated destination placements to the square's shared loc index. The raycaster uses the installed instance animation state with the same legacy-frame and skeletal-frame-zero rules, and sends the destination coordinates through the existing `OPLOCT_V2` path. Cache 2777 coverage uses a rotated Flower (1187) and Fireplace (24970) in a server-allocated instance. Coverage follows the instance renderer's existing subset of static and animated loc models.

### Scenery interaction parity

The renderer updates `MapManager.visibleMaps`, advances the installed loc frames through `render/render/tick` and `WebGLMapSquare.updateAnimatedLocs`, then invokes `WebGLOsrsRenderer.checkInteractions` from the frame before drawing. `render/render/interact/check` converts the captured click through `menu2.screenToRay`, reads the world-space hits from `SceneRaycaster` and invokes the Use entry. `OsrsClient.useSelectedItemOnFromMenu` dispatches it through the revision-243 browser transport. The raycaster gets the destination origin from `WebGLMapSquare` for both ordinary and rebuilt squares.

The pinned caller chain is `render/render/interact/check.ts` → `SceneRaycaster.collectTileHits` → `PlaneResolver.resolveInteractionPlaneForLocal` → `WebGLMapSquare.getLocIdsAtLocal` and `getLocTypeRotsAtLocal`. The matching JavaScript uses the controlled player's raw plane or the map's interaction-plane override. `SdMapDataLoader` builds the parallel arrays from source placements in scene tile order, including bridge demotion, and `RenderDataWorker` ships them with each square. The terrain cache format invalidates old payloads. Focused tests cover overlapping planes, loc ID 0, packed rotation, bridge surface preservation, bridge-column promotion, and the map override. Chromium with cache 2777 verified the level-1 pier rail 814 and floor decoration 799 at (3231, 3261) in the installed plane-0 bridge tile. The same run dispatched Knife-on-scenery clicks for ordinary static and animated locs and for the rotated Flower and Fireplace in the instance.

From the anchor query, pinned TSPS calls `SceneRaycaster.getResolvedLocType`, `LocType.transform`, `animatedLocAt`, `getLocModelMesh`, and `LocModelLoader.getModelAnimated`. The JavaScript picker uses each click’s live scenery varbits and varps, keeps the map ID and parent footprint, and finds animation state by placed or drawn ID, fine position and plane. It requests frame zero before animation installation, the current source frame for legacy sequences, frame zero for skeletal sequences, and the rest model after completion. It tests both faces of double wall decorations and uses the model AABB if all its faces are hidden. The old draw-range picking buffers have been removed and the terrain cache format has been bumped.

`OsrsClient.initCache` provides the cache loaders. Python_RS’s cache reads are asynchronous, so the interaction pass captures the click ray, form and frame before requesting missing meshes. A superseded click or scene replacement invalidates the pending dispatch. Chromium with cache 2777 verifies that varbit 1766 resolves Draynor’s rift 11355 to form 11354 and that sequence 3174 frame 5 differs from frame zero. Focused tests cover the parent footprint, the drawn ID lookup, double decorations, completed animations and stale clicks.

Open parity gaps for this path

- Port instance ownership through `doInstanceSceneBuild` and `replaceSceneWithInstance`. Instance metadata currently travels through the existing 64-tile sections. Verify the full instance span, wall and decoration models, cross-boundary footprints, and animation carry-over in the replacement path.
- Port live loc add, delete and forced animation updates, including updates that arrive with a rebuild.
- TSPS builds and prioritizes world menu entries in the interaction pass. Python_RS handles only the selected-item scenery branch and its revision-243 dispatch. World menus, other target kinds, and TSPS fog and distance filtering remain open.


The world context menu and item use on NPCs, players and ground items remain open. Other tabs, root layouts and the shared tooltip display remain open.
