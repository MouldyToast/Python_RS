# TSPS post-login welcome screen

Use revision 243 and cache 2777. The pinned reference is [TSPS 50f1ef12f](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22). The JavaScript cache and root layout port is in `web/widgets/`, `web/game/cs2/ClientScriptLoader.js`, and `web/rs/cs2/Script.js`. Browser startup creates the loaders through `OsrsClient.initCache`. Cache indices 3 and 12 use the existing binary group transport.

## Call chain and remaining work

| Operation | Pinned TSPS callers and owners | Python_RS integration |
| --- | --- | --- |
| Bootstrap and welcome root | `server/src/main/typescript/elvarg/net/NetworkBuilder.ts` emits login and calls `sendPlayerBootstrap`. `server/plugins/interface/WelcomeScreen.plugin.js` queues `showWelcomeScreen`, sends root 378, then the Play flag, message of the week, banner flag and script 1207. The plugin bypasses new accounts, bots, mobile and Wilderness logins. | Adapt after the synchronous bootstrap in `engine/process/player_login_process.py` with a browser session boundary. Use the existing server APIs and carry ordered updates through `net/browser_server.py`, the active `python -m web` transport. The root translation in `net/browser_gateway.py` belongs to the separate gateway. |
| Open and load | `client/network/packet/ServerBinaryDecoder.ts` emits the open-root widget payload. `client/game/OsrsClient.ts` dispatches `setRootInterface`. `client/widgets/WidgetManager.ts` loads the group through `WidgetLoader.loadWidgetGroup` and calls `layoutWidgets`, `triggerOnLoad`, then `layoutWidgets` again. | Dispatch from `web/network/packet/ServerBinaryDecoder.js` and `web/game/OsrsClient.js`. Preserve packet order across asynchronous root loads, listener execution and property updates. Carry status and mounts from the gameframe bootstrap into the root transition. |
| Execute | `OsrsClient.executeWidgetOnLoad` loads through `client/game/cs2/ClientScriptLoader.ts`, then `executeScriptListener` calls `client/rs/cs2/Cs2Vm.ts:runScriptEvent`. The VM splits listener arguments, substitutes event values and sets the event's widget context for the run. | Connect `WidgetManager.onLoadListener` to the matching JavaScript VM path. Include cache definitions, listener registration, dynamic children, variable updates and shortcut binding reached from group 378. Resolve async cache dependencies before dependent root updates. |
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
- Scripts 1188 and 1207 use struct 781 to resolve banner component IDs. Script 1207 installs the banner sprite, label and event listeners. TSPS supplies sprite 30000 from its custom asset set. Resolve the banner asset for the revision-243 cache boundary before wiring the server update.
- A cache traversal from scripts 312, 1188, 1207, 2810, 273, 489, 1034, 1362, 2215 and 2217 followed their direct `INVOKE` instructions. It reaches flow control, varps, varbits, varcs, dynamic widgets, layout queries, event registrations, text, audio, enum and struct params, and device and viewport queries. This is a static closure across branches. Verify desktop execution and dynamically registered callbacks through the VM to establish the required runtime subset.

## Acceptance

Verify desktop first and returning logins, reference bypasses, immediate and delayed Play, Escape, repeated clicks, disconnect and reconnect. In Chromium verify that root 378 stays visible and interactive while the world image is masked and map work progresses. Confirm the gameframe arrives through the same action path for both Play and Escape and reuses the prepared scene.
