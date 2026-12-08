# TSPS post-login welcome screen

Use revision 243 and cache 2777. The pinned reference is [TSPS 50f1ef12f](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22). Browser startup creates the widgets and CS2 loaders through `OsrsClient.initCache`. Interface and script groups and the VM's config definitions use the binary cache transport.

## Call chain and remaining work

| Operation | Pinned TSPS callers and owners | Python_RS integration |
| --- | --- | --- |
| Bootstrap and welcome root | `server/src/main/typescript/elvarg/net/NetworkBuilder.ts` emits login and calls `sendPlayerBootstrap`. `server/plugins/interface/WelcomeScreen.plugin.js` queues `showWelcomeScreen`, sends root 378, then the Play flag, message of the week, banner flag and script 1207. The plugin bypasses new accounts, bots, mobile and Wilderness logins. | Adapt after the synchronous bootstrap in `engine/process/player_login_process.py` with a browser session boundary. Use the existing server APIs and carry ordered updates through `net/browser_server.py`, the active `python -m web` transport. The root translation in `net/browser_gateway.py` belongs to the separate gateway. |
| Open and load | `client/network/packet/ServerBinaryDecoder.ts` emits the open-root widget payload. `client/game/OsrsClient.ts` dispatches `setRootInterface`. `client/widgets/WidgetManager.ts` loads the group through `WidgetLoader.loadWidgetGroup` and calls `layoutWidgets`, `triggerOnLoad`, then `layoutWidgets` again. | Dispatch from `web/network/packet/ServerBinaryDecoder.js` and `web/game/OsrsClient.js`. Preserve packet order across asynchronous root loads, listener execution and property updates. Carry status and mounts from the gameframe bootstrap into the root transition. |
| Schedule events | TSPS calls `WidgetTransmitProcessor.triggerInitialVarTransmitForGroup` after opening the root. The 20 ms client tick processes widget timers and varp transmits. | When root packet dispatch is connected, call the initial transmit entry point after initialization. Drive the JavaScript timer and transmit passes from the client tick, and route login varps into the VM's `VarManager`. |
| Present and interact | `client/widgets/gl/widgetsOverlayFactory.ts:createWidgetsOverlay` wires the manager to `client/ui/devoverlay/WidgetsOverlay.ts`. `client/render/render/frame/render.ts` clears the presented world image for root 378 and continues applying map data. `client/game/widgets/WidgetInputController.ts` uses `input/widgetClickInput.ts` and `input/widgetShortcutInput.ts`, which call the common widget action routing in `OsrsClient` and `WidgetActionRouter.ts`. | Add the separate widget pass and frame mask under the matching paths. Keep `app.js` scene preparation and `MapManager` readiness independent from the root lifetime. Port the widget action sender under `web/network/serverConnection/outgoing/widgets.js`. |
| Restore | `NetworkBuilder.ts` emits `player:widget-action` before dispatch. `WelcomeScreen.escape` converts the Escape component operation to Play; `play` consumes visibility, sends `encodeGameframeBootstrap`, then emits `gameframe:ready`. | Route through `engine/process/player_input_process.py:_handle_if_button` and the existing event bus after current-root and option validation. Replay the normal gameframe bootstrap for Play and Escape, preserving the existing scene build. |

### Revision 243 packet boundary

| Packet | Revision 243 producer or consumer |
| --- | --- |
| `IF_OPENTOP` (114) | `build_if_open_top` writes `p2_alt3(interface_id)`. |
| `IF_SETTEXT` (100) | `build_if_set_text` writes big-endian packed component ID followed by a terminated string. |
| `IF_SETEVENTS_V2` (46) | `build_if_set_events_v2` writes `p4_alt2(events1)`, `p2_alt2(start)`, little-endian component ID, `p2_alt1(end)`, and little-endian events2. Resolve first-op permission using `IfEvent` and the native client mask split. |
| `RUNCLIENTSCRIPT` (86) | Use the revision-243 `run_client_script` API and decode its descriptor and arguments at the browser boundary. Banner script 1207 has four int arguments and one object argument in cache 2777. |
| `IF_BUTTONX` (36) | `decode_if_buttonx` reads big-endian packed component ID, two unsigned shorts (65535 for absent sub or object), and an unsigned op byte. TSPS's outgoing button-op IDs require adaptation at this boundary. |

### Cache inputs for the VM and overlay

- Cache 2777 group `3/378` contains 85 IF3 files. Root `378:0` invokes script 312. The Escape component is `378:3`, Play is `378:72`, Play text is `378:77`, message-of-the-week text is `378:6`, and banner is `378:76`. Play hover uses script 2810 and its operation runs script 489. The static tree uses container, text, rectangle, sprite and model widgets.
- Script 312 invokes dodger initialization (4729), account last-login, messages and credit procedures, and banner initialization (1188). It registers the account transmit listeners (1034, 1362, 2215, 2217), selects the device-specific label (1971) and binds Escape via `IF_SETOPKEY` (2350). Use the dump's component names and packed records for these arguments.
- Scripts 1188 and 1207 use struct 781 to resolve banner component IDs. Script 1207 installs the banner sprite, label and event listeners. TSPS supplies custom sprite 30000. Cache 2777 contains the ordinary client's fallback sprite 1104, `welcomescreen_banner_default`, which TSPS documents as the revision-appropriate asset with op `Play`.

## Verified CS2 execution

`OsrsClient.executeWidgetOnLoad` calls `executeScriptListener`, which runs `Cs2Vm.runScriptEvent`. The JavaScript port resolves the packed scripts and their direct `INVOKE` dependencies before the synchronous run. The VM selects the active and dot widgets, substitutes event arguments, and calls the same families of opcode handlers as the pinned TypeScript.

`tests/test_web_cs2_welcome.py` uses Chromium and cache 2777 through the browser HTTP server. It verifies script 312 sets the Play label and Escape shortcut, script 4220 changes the loading spinner model's zoom, varps 261 and 1781 update the last-login and inbox text, and script 1207 sets the cache banner and removes the spinner children. It also checks Play hover, mouse leave, the Play opcode's sound callback, and cancellation of a pending event on session reset.

## Acceptance

Verify desktop first and returning logins, reference bypasses, immediate and delayed Play, Escape, repeated clicks, disconnect and reconnect. In Chromium verify that root 378 stays visible and interactive while the world image is masked and map work progresses. Confirm the gameframe arrives through the same action path for both Play and Escape and reuses the prepared scene.
