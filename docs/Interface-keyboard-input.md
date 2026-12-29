# Restoring chat after an interface closes

Revision 243, cache 2796. A menu can consume keyboard shortcuts while chat
keeps its draft. When the last such menu closes, the next typed character
should extend that draft. A live amount or name prompt keeps its own input.

For the chat listener, scrolling, click-through and outgoing messages, see
[chat and keyboard input](Python_RS-WebGL-Interfaces.md#chat-and-keyboard-input).

## The Big Tree Space path

1. In building mode, Build on loc 15362 resolves to `BIG_TREE_SPACE`.
   [Construction](../content/skills/construction/construction.py) opens
   interface 458, sends script 1404 for each entry, then 1406 with flatpack
   mode off. The menu grants pause buttons on component 458:2.
2. Script 1406 uses 1631 to bind the numbered options to 1632 and calls
   `chatdefault_stopinput` (2157). It sets `snapshot_open` (varc 11) and
   uses 927(0) to remove the chat listener from 162:0. The chat draft is
   varc string 335. Giving the canvas browser focus cannot reinstall a listener.
3. A valid selection goes through the pause button grant and
   [register_modal_pausebutton](../api/player_output/dialogs.py). It closes
   the main modal before construction checks materials or starts work.
   Invalid or revoked slots leave the menu in control. Close, walking,
   replacement and house teardown also reach main interface cleanup.
4. [UI output](../api/player_output/ui_api.py) releases the claim after the
   menu's own cleanup. The last release sends `RUNCLIENTSCRIPT` 2158. The
   native client runs 4079 → 927(1), enabling chat script 73 and clearing
   varc 11. Logout discards ownership without sending a chat restore.
5. The browser bridge forwards `IF_OPENSUB`, `RUNCLIENTSCRIPT`, event
   grants and `IF_CLOSESUB` through the existing revision-243
   [decoder](../web/network/packet/ServerBinaryDecoder.js).
   [OsrsClient](../web/game/OsrsClient.js) serializes these with local input.
   [ChatKeyboard](../web/game/widgets/input/ChatKeyboard.js) tracks actual
   calls to 2157. Local `IF_CLOSE` can precede the server response. The
   final unmount restores 2158 and redraws the draft with 223. The server
   echo observes the cleared flag. A replacement runs its own onLoad after
   the previous group closes.

## Scope and ownership

| Input path | Where ownership starts and ends |
| --- | --- |
| Furniture 458 and boat selection 934 | Python requests `keyboard=True` for the build and boat pickers. Boat inventory and minimap cleanup still precede restoration. The browser sees the actual 1406 or 8621 shortcut branch. |
| Portal nexus 17 | Desktop picker initialization calls 2672 → 2674. Configuration 19 and the mobile picker do not claim chat. |
| Canoe maps 952/953, chartering 72, fossil mushtrees 608, pendant 879, number pad 888, bug report 156 and tutorial name 558 | These cache interfaces stop input during onLoad. The main and floater helpers recognize these groups. The browser records their source widget. |
| All Settings 134 | Search acquires input, including when initialized in search mode. Ending a search clears the two search varbits. A category change can release input while the window stays open. |
| Collection 621, League Tasks 657 and combat achievement bosses 716 | The browser follows search widget events, including a release from inside a still-mounted interface. |
| Jewellery box 590 and numbered menus 187/947 | Server scripts 1685, 217 and 9142 have no source widget. The browser maps a call to 2157 back to the mounted menu. An unnumbered menu leaves chat alone. |

The table includes cache interfaces exercised independently of gameplay
content. Loading a widget in a test does not add the corresponding world
interaction. For new Python menus that enable shortcuts conditionally,
pass `keyboard=True` only when enabling them. For a search that can finish
in place, pair `claim_keyboard` with `release_keyboard`. Keep the original
close callback. Avoid a second direct send of 2158.

The browser ignores lookup-only groups and retains owners moved with the
gameframe. It rechecks the session, root, chat group, active owners and
prompt state after asynchronous script loading. While `meslayermode`
(varc 5) is positive, the prompt retains input. Its own close script 299
reinstalls chat. Server-side input dialogs defer a pending restore until
they finish. This preserves choices, drafts and normal chat submission.

## Reference and checks

Compared with [TSPS d65615dd890c258880469645c3357c580baf9449](https://github.com/RSPSApp/tsps/tree/d65615dd890c258880469645c3357c580baf9449).
Its construction House, Menu, Nexus and JewelleryBox plugins restore 2158
on close, as does BoatSelection. Its client WidgetInputController handles
Settings and restores 458 with varc 11, 927(1) and 223. Python_RS shares
the close path across owners and keeps the cache's numbered shortcuts.
TSPS also accepts chat while the furniture list is open. Python_RS keeps
the existing shortcut behaviour until close. TSPS Settings uses wrapper
4020 around 2157. Python_RS keeps its direct 2157 packet.
[OpenRune's menu close script](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/interfaces/menu/src/main/kotlin/org/rsmod/content/interfaces/menu/MenuCloseScript.kt)
also pairs release with close and describes the two packet orders.

The browser tests use the packed cache. Menu 947 needs array resize (8023),
the pendant uses model orthographic mode (1111), and collection search sets
shortcut repeat metadata (2352). These setup operations run after chat has
been suspended, so a failed setup can leave a partially initialized menu.

Run `python -m tools.verify tests.test_web_chat_cs2 tests.test_construction tests.test_teleport tests.test_protocol_interfaces.SettingsSidePackets tests.test_sailing_boarding.BoatSelectionPackets tests/test_web_widget_root.mjs tests/cs2-vm.test.mjs`.
Use `python -m tools.verify --full` for the full login and regression suite.

For a quick manual check, type part of a message, open Build Big Tree Space,
then close it and type another letter. Repeat with Escape enabled, a valid
numbered choice, walking away and another window replacing the menu.
The draft should survive, the number should select only the menu option,
and the next letter should appear exactly once.
