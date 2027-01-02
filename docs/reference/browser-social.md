# Revision 243 browser social and private messaging

[Implementation order](../plans/browser-social.md) · [Replays, pins and gaps](../evidence/browser-social.md) · [Shared input](webgl-interfaces.md#chat-and-keyboard-input)

The native server checks private message eligibility. Presence still needs per-viewer
updates. The WebGL gateway consumes five packet types without forwarding them.
Always compare wire receipt and screen output separately.

## Current ownership

1. [Login](../../engine/process/player_login_process.py) restores entity segments through
   `AccountLoader.apply_entity` → `PersistenceRegistry.load_all` before `send_login_packets`.
   The initial rebuild can precede restoration. `SocialPlugin.startup` subscribes
   `session_login` (high priority), `session_engine_login` (after `fully_ready`)
   and `session_logout`, registers six messages and `SocialPersistence`. It is discovered
   as an API plugin. There is no separate native-only contact service.
2. [SocialState](../../api/social/social.py) belongs to the session.
   [Contacts](../../api/social/identity.py) indexes the first usable spelling
   of each key, up to 400 rows. It retains the ordered source entries,
   including duplicates and malformed data, separately from the usable
   index. A deliberate delete removes equivalent valid entries. The
   persistence segment preserves unknown fields, retaining malformed containers
   under unresolved keys. The server has no historical display-name source.
   Never derive a previous name from a login alias.
   Empty state omits the segment. The only durable private setting is
   chat_filter_private (13674, packed parent chat_filter_clan 1054, bits
   13–15). restore_private_filter reads the saved value before 66 even
   without a social segment. Missing defaults to On, invalid modes to Off.
   Login replays the field after reset before mounts, excludes the parent
   from the default baseline and reconciles after the full overlay. This
   preserves adjacent fields and unchanged nonzero settings across saves.
   Public and trade retain their login defaults. During play the validated
   handler updates the varbit and session mode before echoing 21/66. The
   ordinary dirty flush carries the parent. No extra per-tick writer.
3. [PlayerInputProcess](../../engine/process/player_input_process.py) handles the login gate
   and bounded input batch. [Protocol](../../net/protocol.py) binds `_SOCIAL` via
   `register_social_handler` and `_register_decoded`. [Codecs](../../net/social_codecs.py)
   convert payloads. The plugin mutates state and writes via `_send`. Direct tests of
   codecs alone miss readiness, tick order, logout and save failures.
4. [NativeClientR243.receive](../../net/native_client_r243.py) consumes complete frames
   including smart ISAAC opcodes. [relay_ticks](../../net/browser_server.py) collects
   ordered UI payloads as base64 until the tick. `_UI_PACKET_TYPES` omits
   **74, 29, 121, 69 and 6**. No downstream JS decoder can recover dropped frames.
   `relay_input` accepts `chat_filter` and a validated public `chat` envelope only
   for these features. No native bridge writer exists for the four list mutations or PM.
5. On every applicable snapshot the relay constructs two name tuples, sends
   `chatContacts` only on a change from the preceding pair (initially both empty).
   World, readiness and prior names cannot cross this path. [OsrsClientApp](../../web/game/OsrsClientApp.js)
   applies this before position, player copies and all `serverPackets`.
   [OsrsClient.setChatContacts](../../web/game/OsrsClient.js) makes arrays of `{name}`.
   `getChatContacts` feeds history, `applyServerPacket` suppresses ignored public speech,
   and [PlayerEcs](../../web/game/ecs/PlayerEcs.js) checks friends at draw time.
   List changes alone do not mark a redraw. CS2 `ctx.friendList` and the minimap read a
   different, unpopulated property. This is a partial projection and disconnected readers.
6. `resetSession` and disconnection drop contacts. `resetWidgetSession` replaces history,
   transmit counters, work queue, keyboard and VM, spreading the old context.
   `executeScriptListener` guards session, root, mount and listener identity after JS5 waits.
   Distinguish a change of root with transferred subinterfaces from a new account.
   Current widget work is queued, while public overhead attaches synchronously **before**
   movement copies. A queued list change overtaken by synchronous speech would be wrong.

## Wire contract

Directions are relative to the player. Numbers are decimal. B and S denote one- and
two-byte unsigned payload lengths, excluding their own bytes. Other sizes are fixed.
u1/u2/u3/i4 are big-endian unless marked LE. Z is NUL-terminated game CP1252.
H is `smart1or2` uncompressed CP1252 byte count, then Huffman bits from packed
10/1/0. The smart uses one byte below 128, otherwise u2 with bit 15 set.
`net/huffman.py` installs one validated table per world through the registry and
`PlayerInfoState`. Preserve [text and malformed-data boundaries](../evidence/cache-readers.md#runtime-and-wire-ownership).
No public colour, style or reverse transformation belongs in H itself.

### Text boundaries

[InputManager.keyDown](../../web/game/InputManager.js) separates key codes
from single UTF-16 characters. [StringOps](../../web/rs/cs2/handlers/StringOps.js)
matches `Cp1252Encoder.isCp1252PrintableChar` (`ki.ai(CB)Z`) for the
script test. It accepts 32–126, 160–255, € Œ — œ Ÿ. This is narrower than
the wire. [Game text](../../api/cache/text.py) follows
`Cp1252Encoder.encodeStringCp1252` (`ix.ax(Ljava/lang/CharSequence;S)[B`,
`dh.aj(Ljava/lang/CharSequence;II[BII)I`) and
`Cp1252Extension.decodeStringCp1252` (`go.ac([BIIB)Ljava/lang/String;`).
Counted data skips zero on read, replaces undefined extension bytes with ?
and maps unencodable UTF-16 units to ? on write, two for a supplementary
character. Z rejects embedded NUL. Test framing and typing independently.

`Huffman.compress` (`kw.ao([BII[BII)I`) and `decompress`
(`kw.al([BI[BIII)I`) use the game table, SHA-256
`779460467727aac19739d70d6b21afa911f01e1a66f7d826a2f0b79836111620`.
The native text reader `sq.at` bounds the count at 32767, advances by bytes
consumed and returns “Cabbage” on a caught decode exception. This is a
client fallback. Reject invalid client input on the server. The browser
Vorbis tree serves audio only.

### Client to server

The [catalogue](../../net/protocol_defs_r243.py) and pinned rsprox agree. Raw jx
fields are the injected ClientPacket constants. The owner column names the Python
consumer. `P` means [protocol social fixtures](../../tests/test_protocol_social.py),
`H` [packed chat controls](../../tests/test_smart_chat.py), `C`
[cache chat](../../tests/test_web_chat_cs2.py), `T` [browser ticks](../../tests/test_web_browser_ticks.py).
These indicate coverage of parts of a path, never full UI acceptance.

| Packet | ID / size / field | Ordered body | Owner, browser boundary and controls |
|---|---|---|---|
| FRIENDLIST_ADD | 88 B jx.dq | Z name | `decode_name → handle_friendlist_add` → 29. No 3605 or sender. P |
| FRIENDLIST_DEL | 70 B jx.cv | Z name | `handle_friendlist_del` removes silently. Native removes locally first. No 3606 or sender. P |
| IGNORELIST_ADD | 48 B jx.bm | Z name | `handle_ignorelist_add` → 74,121. No 3607 or sender. P |
| IGNORELIST_DEL | 89 B jx.da | Z name | `handle_ignorelist_del` → 74,121 even on a miss. No 3608 or sender. P |
| MESSAGE_PRIVATE | 27 S jx.bf | Z recipient, H text | `decode_private → handle_message_private` → 69,6 or feedback. No 5009 or sender. P,H |
| SET_CHATFILTERSETTINGS | 49 fixed 3 jx.bd | u1 public, u1 private, u1 trade | `decode_filters → handle_set_chatfiltersettings`. 5001 → `sendChatFilter` in [inventoryChat](../../web/network/serverConnection/outgoing/inventoryChat.js) → `chat_filter` → `set_chat_filter_settings`. P,C,T |
| MESSAGE_PUBLIC | 20 B jx.ai | u1 kind, colour, effect, pattern bytes for colours 13–20, H | Existing type 0 through `sendChat`, `message_public` and core input → player mask. Commands branch to CLIENT_CHEAT 91 B, Z command and flag. C,T,H |
| FRIENDCHAT_SETRANK | 26 B jx.bw | Z name, u1 rank + 128 | 3604 through `ac.ag(Ljava/lang/String;II)V`. Setup boundary only, no social handler |
| SEND_SNAPSHOT | 93 B jx.dd | Z name, u1 rule minus one, u1 mute | 5002 is report submission, separate from list edits. No social binding. Preserve the menu boundary |

Names use `decode_name`, which strips and also accepts an unterminated whole payload.
PM requires a terminator. The native writer reserves two bytes, writes the recipient
and compressed text, backfills body length and enqueues once. Missing delimiters
raise the existing input error and cause logout. Missing codec or text,
failed Huffman decode and blank trimmed text drop before
delivery. Diagnostics omit the body. Keep the existing 255 code point
limit. Only after passing the sender-list, online, self, identity and
target visibility gates does a successful write of 69 lead to 6 with
the target's displayed spelling. A raw 27 cannot change the sender's
mode. Packed 681 can explicitly send 49 before 5009.

### Server to client

[Client.processServerPackets](../evidence/browser-social.md#injected-controls)
(`client.jz(Ldo;B)Z`) dispatches the following ServerPacket fields.
[decodeServerPacket](../../web/network/packet/ServerBinaryDecoder.js) →
[handleInboundUi](../../web/network/serverConnection/handlers/inboundUi.js) handles
only the indicated native UI forms today.

| Packet | ID / size / field | Ordered body | Producer and effect |
|---|---|---|---|
| FRIENDLIST_LOADED | 74 fixed 0 jo.ch | empty | `loaded` at login and ignore refresh. **Marks loading** and transmits. Dropped. P |
| UPDATE_FRIENDLIST | 29 S jo.bg | Repeat to frame end. u1 equal to 1 enables previous-name merge, Z current, Z previous, u2 world, u1 rank, u1 properties, if world positive then Z world name, u1 platform, i4 flags, finally Z note for every row | `friends` at login, add and presence. Incremental merge, sort, ready even when empty, invalidate and transmit. Dropped. P |
| UPDATE_IGNORELIST | 121 S jo.ep | Repeat u1 kind, Z current. Exactly 4 removes without sending. Otherwise bit 0 enables merge, then Z previous, Z note | `ignores` emits only kind 0. Incremental merge and invalidate, no ready transition. Dropped. P |
| MESSAGE_PRIVATE | 69 S jo.cq | Z sender, u2 world, u3 counter, u1 player type, H text | `private` → recipient ring and history 3 or 7. Dropped. P,H |
| MESSAGE_PRIVATE_ECHO | 6 S jo.ab | Z recipient, H text | `echo` → type 6. No ID or crown. Dropped. P,H |
| CHAT_FILTER_SETTINGS | 21 fixed 2 jo.aa | u1 negated public, u1 trade | `filters` → `chat_filter_settings` → `applyChatFilter` assigns VM modes, marks chat. P,C,T |
| CHAT_FILTER_SETTINGS_PRIVATECHAT | 66 fixed 1 jo.cs | u1 private | `private_filter` → `chat_filter_private` → same JS path. Raw enum lookup can be null. P,C,T |
| MESSAGE_GAME | 119 B jo.em | smart type, u1 hasName, if 1 Z name, Z text | `game_message` for failures and other systems. `decodeMessageGame → addGameMessage` works. Missing named-sender ignore check before history. [Game messages](../../tests/test_web_game_message.mjs) |
| PLAYER_INFO_V2 | 32 S | per-observer update, chat mask 0x2000. LE u2 colour high/effect low, 128−type, negated auto flag, 128−H length, reversed H bytes each +128, then colour−12 pattern bytes for 13–20 | [encode_chat](../../net/player_masks.py) and [observer](../../net/player_resolution.py) record only committed updates. `player_public_chat` is keyed by player-info tick. Preserve this fast path. T,H |

Transformations wrap to the field width. Login sends 21(0,0) **before**
the plugin's 74 → 66 → 29 → 121. Friends initially carry world zero. After
readiness `notify_friends_login` walks both directions. Logout iterates ready logged-in
watchers and emits zero, queuing a failed watcher for logout on write error.
World 1, label `rsprox-py 1`, platform 8, empty previous names/notes and zero
rank, properties and flags are producer choices. `added=True` on new friends
sets the reader's merge flag with an empty previous name. No removal-by-omission.
The native list consumes but does not retain the world label, platform, flags or note.

### Interface dependencies

Reuse the [interface contract](webgl-interfaces.md) and existing routing. UID is
group << 16 plus child. A2/A3 on shorts are BE/LE with 128 added to the low
byte. On i4 they denote byte shifts (8,0,24,16)/(16,24,0,8). See
[framing](../../net/packet_framing.py), [mounts](../../net/interface_output.py),
[events](../../net/interface_codecs.py), [inputs](../../net/client_encoders.py),
[variables](../../net/state_codecs.py) and [scripts](../../net/script_codecs.py).

| Direction and packet | ID / size | Fields and boundary |
|---|---|---|
| Out IF_BUTTON, IF_BUTTONX | 28 / 4, 36 / 9 | UID alone, or UID, u2 slot, u2 object (ffff absent), u1 op. `widget_action` uses the latter after `BrowserWidgetActions.allows_action`. No list switch receiver |
| Out IF_SCRIPT_TRIGGER | 52 S | Current scalar writer uses ffff, A2 slot, A3 UID, A2 CRC, ZigZag variable integers. Keep trigger validation distinct from CS2-local ops |
| Out CLOSE_MODAL, RESUME_P_NAMEDIALOG | 7 / 0, 9 B | Empty or Z name respectively. Existing modal and name-dialog paths, separate from social Enter |
| In IF_SETTEXT, IF_SETHIDE | 100 S, 5 / 5 | UID, Z text or A3 UID, u1 hidden. Generic server updates, separate from script-built rows |
| In IF_OPENTOP, IF_OPENSUB | 114 / 2, 1 / 7 | A3 root, or u2 group, UID, 128−mount type. Login and gameframe → widget manager |
| In IF_MOVESUB, IF_CLOSESUB | 77 / 8, 79 / 4 | Destination UID then source, or UID. Relay folds contiguous moves into root transfers |
| In IF_SETEVENTS_V2 | 46 / 16 | A2 low mask, A2 first slot, LE UID, LE last slot, LE high mask. Keep dynamic slots and grants scoped to mount |
| In VARP_RESET, VARP_SMALL, VARP_LARGE | 73 / 0, 83 / 3, 90 / 6 | Empty, or signed byte +128 then A3 ID, or A3 value then A2 ID. VM and transmit tracker consume the base varp |
| In RUNCLIENTSCRIPT | 86 S | Z types, values in reverse order, i4 script ID. Scalar i4, Z or i8 and array forms as in `run_client_script`. Preserve asynchronous ordering |

The generic paths have interface, state, script and welcome fixtures. Neither an
IF_BUTTONX nor a name dialog substitutes for 88/70/48/89/27. Channel membership,
rank management, abuse reports and hopping are boundaries here.

## Injected state and script operations

Read [source identity and probes](../evidence/browser-social.md#injected-controls)
before using these names. `Interpreter.handleScriptOpcode` (`ou.ac(ILbm;ZI)I`)
routes to `CrmWidgetController.handleSocialOpcode` (`rf.bq(ILbm;ZI)I`) and
`Interpreter.handleChatOpcode` (`kb.bi(ILbm;ZI)I`). The cleaned static owner
is a search aid. The live system is `MayaAnimationCurveLoadWorker.friendSystem`
(`ej.fe:Lbp;`) with `state` (`bp.ab`), `friendsList` (`bp.aj:Lrq;`) and
`ignoreList` (`bp.ac:Lrb;`). Use logical values after field multipliers.

### Identity, readiness and changes

- `Username.cleanName` (`aar.at(Ljava/lang/CharSequence;Labr;I)Ljava/lang/String;`)
  trims space, NBSP, underscore and hyphen at the ends. Check the remaining
  UTF-16 length **before** removing disallowed characters. Ordinary `abr.ao`
  allows 1–12. Fold internal separators to underscore, allowed accents to base
  letters, ß to b, preserve # and square brackets. No output means invalid.
  [SocialSort](../../web/rs/cs2/SocialSort.js) preserves the three special characters.
  `PlayerType.stripModIcon` (`iz.hr(Ljava/lang/String;I)Ljava/lang/String;`)
  strips a recognized leading icon, as does the browser.
  The injected `MessageNode.onSet` hook additionally uses the suffix after the last
  closing tag. Keep display text separate from identity and never trust a client crown.
- `Nameable.setUsernames` (`sl.bk(Labj;Labj;I)V`) keeps current `sl.at` and
  previous `sl.ax`. `NameableContainer` indexes both (`sb.au`, `sb.ak`).
  `getByUsername` (`sb.bp`) checks current then previous. Addition/update finds the
  current key, optionally merges an old current row if flagged, removes an overlapping
  old row or reuses it, reindexes and displaces a conflicting previous alias.
  `removeByUsername` (`sb.yn(Lsb;Labj;S)Z`) requires a current key.
  The server and browser use the same comparison keys. Server account
  routing also requires a display-safe spelling (up to 12 permitted characters).
  [CharacterRepository.saved_usernames](../../api/account/character/character_repository.py)
  supplies the startup index. Check each saved username against its file
  key and fall back to the filename if unavailable. SocialPlugin registers
  admitted spellings in the same world-local index. One clean spelling
  associated with different account keys stays unavailable even when one
  owner logs out. No account files are merged or renamed. A 13–20 character
  browser login still works and never routes to a truncated social name.
  Membership tests recognize previous names in supplied client rows.
- `FriendSystem.markAsLoading` (`bp.af(I)V`) moves 0 → 1, including 2 → 1 on
  refresh. `readUpdate` (`bp.au(Lze;IB)V`) calls `FriendContainer.decode`
  (`rq.ap(Lze;II)V`), then sets state 2 and invalidates player, message and
  friends-chat caches. `IgnoreList.decode` (`rb.at(Lze;II)V`) plus
  `Client.invalidateIgnoreds` (`hz.gc(I)V`) does not set state 2. Invalid clean
  names throw in the native reader. Avoid partial browser publication on corrupt
  frames. `FriendSystem.clear` (`bp.as(Lbp;I)V`) resets state and lists.
- `FriendSystem.isFriendsListFull` (`bp.ar(I)Z`) and `isIgnoreListFull`
  (`bp.aw(I)Z`) use `Client.accountMembership` (`client.dw`, decoded with
  1920179021), **200/100** unless it equals 1, then **400/400**. Containers
  cap at 400 independently. Python `_login_ok` writes membership byte 1 after
  index. World membership and staff level are different fields.
- For valid add requests, check capacity, self, same list, opposite list, then
  emit once. No speculative insert. `FriendSystem.addFriend` (`bp.fy(Lbp;Ljava/lang/String;B)V`)
  and ignore add (`bp.ad(Ljava/lang/String;I)V`) cannot establish existence.
  `removeFriend` (`bp.ai(Ljava/lang/String;I)V`) and `removeIgnore`
  (`bp.aa(Ljava/lang/String;ZI)V`) remove before writing, invalidate cached
  predicates and mark successful changes. Server removal kind 4 passes false.
  There is no expiry duration in that record. Report form `snapshot_ignore` and
  spectator script 2202 are not evidence of timed ignores.
- `ChatPlayer.world` (`st.aj`), `rank` (`st.ab`), `worldChangeOrder` (`st.ac`)
  and property bits 2/1 (`rv.ao`, `rv.al`) govern order. First world is −1.
  Assign the next sequence on a change, negate first-offline order. Natural
  `Friend.compareToFriend` (`rv.ao(Lrv;B)I`) prefers local world, online,
  bit 2, bit 1, then ascending order online and descending offline. Ignore natural
  order is insertion index. `NameableContainer.addComparator` (`sb.cz`) extends
  only chainable orders. Name, natural and plain change-order comparisons terminate.
  `sort` (`sb.cm(I)V`) applies the chain. Flag 1 uses natural or ascending
  order, online first or local first. Other values reverse the selected rule.
  Online-only and local-only comparisons require both rows to qualify.
  Friend decode sorts at end.
- Existing rows changing world queue `PendingLogin` (`rf.al` name, `rf.at`
  signed short world, `rf.ao` whole seconds). Opposite zero/nonzero transitions
  for the matching name unlink and cancel. A positive-to-positive change also
  enters this logic. Fresh rows do not notify. `FriendSystem.processPendingLoginNotifications`
  (`bp.ay(Lbp;S)V`) runs on the client loop. The condition is strictly
  `time < floor(nowMs/1000) − 5`, then type 5, empty sender, login for positive,
  logout for zero, unlink. Initial offline then online from Python can manufacture
  a notice for an already present friend. Do not infer removal or rename cancellation
  beyond the actual deque operations.
- `TransmitTracker.markFriendSystemChanged` (`pi.aq(I)V`) stamps `pi.au`
  against `pi.at` for 74/29/121. Local removals also reach `rw.gs(B)V`.
  `Interpreter.handleWidgetSetOnListenerOpcode` (`ki.ad(ILbm;ZI)I`) consumes
  the explicit UID for 24xx, signature string, optional trigger count/IDs for Y,
  typed arguments in reverse and listener ID (−1 clears). 1420/2420 install
  `lw.gh`, 1418/2418 the separate chat listener. `WidgetInteractionHandler.processChildWidgets`
  (`pb.ju([Llw;IIIIIIIIIILwx;ILqe;)V`) compares the counter with `lw.ht` before
  advancing the widget watermark. [WidgetEventOps](../../web/rs/cs2/handlers/WidgetEventOps.js)
  installs both but [TransmitCycles](../../web/game/TransmitCycles.js) and
  [WidgetTransmitProcessor](../../web/game/widgets/WidgetTransmitProcessor.js) lack
  the friend producer and dispatch. Preserve dirty skipping and post-pass next-cycle scheduling.

### Opcode matrix

I and S are integer and string stack values, left to right in logical order.
Dash means none. The [packed call sites](../evidence/browser-social.md#packed-call-sites)
supply dependency and first-failure locations. Python_RS dispatch is
`Cs2Vm.executeInstructions` → `handlers/index.js` → [SocialOps](../../web/rs/cs2/handlers/SocialOps.js)
or [ChatOps](../../web/rs/cs2/handlers/ChatOps.js). [Opcodes](../../web/rs/cs2/Opcodes.js)
also lacks the missing edit and PM names. A numeric packed instruction
can still reach the unsupported-opcode error. TSPS columns refer to the
corresponding TypeScript files under `client/rs/cs2/handlers`.

| Code | In → out | Injected owner effect or packet | TSPS / Python_RS |
|---|---|---|---|
| 3600 | – → I | state 0 gives −2, 1 gives −1, ready gives count | Array length / optional array length defaults to zero, disconnected |
| 3601, 3622 | I → SS | indexed friend or ignore current then previous, empty pair when unavailable | Rows / absent |
| 3602, 3603 | I → I | indexed world or rank, fallback zero | Online flag gates world / absent |
| 3604 | S,I → – | rank via 26 | relation action / absent, channel setup only |
| 3605, 3606 | S → – | validated add 88 or local delete 70 | action / absent |
| 3607, 3608 | S → – | validated add 48 or local delete 89 | action / absent |
| 3609 | S → I | `isFriendedInternal` (`bp.an(Labj;ZI)Z`), self true, world not required | current-name scan / absent |
| 3621 | – → I | −1 until ready, then ignore count | array length / absent |
| 3623 | S → I | `isIgnored` (`bp.av(Labj;I)Z`), either alias | current-name scan / absent |
| 3628, 3639 | – → – | reset then apply friend order, separately | registered / absent |
| 3629–3633 | I → – each | flag equals 1. Natural zh, clean name zn, world ex, change ee, online eh | sort rules / absent |
| 3634–3638, 3656 | I → – each | online name es, online change et, local-world first ej, local name ev, local change ed, rank el respectively | sort rules / absent |
| 3640, 3643 | – → – | reset or apply ignore order | registered / absent |
| 3641, 3642 | I → – | natural zh or name zn, same flag convention | sort rules / absent |
| 3626, 3627 | I → I | friend or ignore relation of indexed channel member, zero if unavailable | member check / absent. Do not implement a channel here |
| 3318 | – → I | `Interpreter.handleClientInfoOpcode` (`pr.bu(ILbm;ZB)I`), `Client.world` (`client.cj`) | compare local world with reported world / [ClientOps](../../web/rs/cs2/handlers/ClientOps.js) always 301 |
| 5000, 5005, 5016 | – → I | public `client.ke`, private `li.kp` (null → −1), trade `client.ka` | both expose modes, JS defaults to zero |
| 5001 | III → – | set public/private/trade immediately, unknown private → Friends (1), send 49 | both send, Python_RS has fallback |
| 5002 | S,II → – | report 93, distinct from 3607 | TSPS sends report / absent |
| 5003, 5004 | II or I → 3I,3S | type and line → UID, or UID → type. Also cycle, relationship, name, prefix, text | both JS handlers return extended shape. No packed calls found |
| 5030, 5031 | II or I → 4I,4S | same plus empty string and zero. Missing message starts −1, other fields empty/zero | TSPS supports timestamp formatting, Python_RS adds empty string and epoch seconds |
| 5008 | I,S → – | public 20 | both send, Python_RS restricts browser type to 0 |
| 5009 | SS → – | recipient below text, send 27, no local echo | TSPS `sendPrivateMessage` / absent |
| 5015 | – → S | local display name or empty | both have name getters |
| 5017, 5018, 5019 | I → I | type size, newer UID, older UID. No neighbor → −1 | both history stores, Python_RS scans insertion order |
| 5020, 5021, 5022 | S → –, S → –, – → S | command, set trimmed lowercase filter, read filter | retain command and public filter paths |
| 5023, 5024, 5025 | S → – for 5023 | print for 5023. 5024/25 returned unhandled in injected chat dispatcher | JS timestamp setters/getters (I → –, – → I) are compatibility code. Do not use as PM proof |

3611–3620, 3624–25, 3644–55, 3657 and 5010 serve channel operations.
Python_RS has a subset of getters and optional channel sort calls. They do
not supply the friend's own contacts. Preserve the separate behavior of shared readers.

### Private history and filtering

`Client.processServerPackets` reads 69's header before decompressing. The key
is **(world × 4294967296) + counter**, with an eight-bit gap between fields. JS bitwise shifts truncate. Search all 100 slots of
`Client.crossWorldMessageIds` (`client.oh:[J`, index `client.oo`), shared with
other cross-world message branches. Duplicate, ignored sender or restricted area
(`client.dh`) skips insertion and text. Only an accepted message advances the ring
modulo 100. Zero-initialized slots matter. PlayerType `kx.aa` selects privileged
7 versus normal 3. `kx.aw` selects the icon, independent of privilege. Type
0 has none, types 1 and 2 use 0 and 1. Both are privileged. Only type 2
has `isUser` false. Types 3–18 use icons 2, 3, 10, 22, 41–49, 52, 55,
56 respectively and remain ordinary. **Private ignore applies even to staff.**
Echo 6 uses its own recipient, without that gate, icon or ring.

Both read compressed text (`sq.at(Lze;I)Ljava/lang/String;`), then
`StringUtils.toSentenceCase` (`ha.ad(Ljava/lang/String;B)Ljava/lang/String;`)
and `FontTypeFace.escapeBrackets` (`abq.ag(Ljava/lang/String;)Ljava/lang/String;`).
`Messages.addChatMessage` (`bq.ao(ILjava/lang/String;Ljava/lang/String;I)V` →
`mm.al(ILjava/lang/String;Ljava/lang/String;Ljava/lang/String;I)V`)
updates channel, UID index and order before chat transmit. History UIDs are
unrelated to PM counters. [ChatHistoryStore](../../web/rs/cs2/ChatHistory.js)
already bounds each type at 100 with newest line zero. Injected first UID
was 0, browser starts at 1. Retain `getNextUid`/`getPrevUid` direction
(`cy.ag(IB)I`/`gb.aq(II)I`). Relationship is current friend 1 before ignored 2
else 0, via `MessageNode.isFromFriend` (`cv.ac`) and `isFromIgnored` (`cv.pf`).
Invalidate after edits and redraw surviving lines. Suppressed arrivals cannot
be reconstructed by unignoring. Clearing a view is a script cutoff, not deletion.

For public speech `PlayerUpdateManager.readPlayerMaskUpdate` (`db.ak(Lzd;III)V`)
→ `PlayerSlot.applyOverheadChat` (`cf.ay(ILkx;ZLjava/lang/String;[BI)V`)
tests ignore only for `isUser` (`kx.ai`), plus area, appearance and hidden state.
Public substring suppression affects remote overhead. Public Friends uses an
actor predicate, distinct from history membership. `Player.checkIsFriend`
(`cz.ag(I)V`) uses `FriendSystem.isFriendAndHasWorld` (`bp.az(Labj;I)Z`).
`Client.drawPlayerDots` (`client.zx(Ldf;IILvg;FLkv;)V`) picks frame 3 before
team 4, friends chat 5, clan 6 or normal 2. There is no ignore dot.
[drawMinimapDots](../../web/widgets/gl/widgetsGl/renderWidgetTree.js) constructs
sets from VM context without checking world. Preserve projection and priority.
See [minimap](minimap-camera.md) and [overhead](webgl-actors.md#overhead-speech).

## Cross-project comparison

Use the [refreshed pins](../evidence/browser-social.md#inputs). Paths here are
relative to TSPS and OpenRune. Neither project was run as a live service.

### Browser and integration

- TSPS `client/game/OsrsClient.ts` subscribes to `subscribeFriendsChat`,
  calls `FriendLoginUpdates.update` before `orderSocialSnapshot`, stores
  copied arrays on the VM context and marks friend and clan transmit.
  The server sends a custom `FRIENDS_CHAT_UPDATE` including optional channel
  data via `client/network/packet/ServerBinaryDecoder.ts`. Reuse the
  change-driven redraw and sort approach. Replacing lists on receipt loses
  unchanged native rows, prior aliases, the loading state and local deletes.
- `client/game/chat/FriendLoginUpdates.ts` uses the correct strict seconds
  boundary, rewrites pending names and discards missing ones on snapshot
  replacement. `OsrsClient` drains and tests the setting before adding notices,
  clears on teardown. Use the native deque rules and packed display tests.
  The TSPS lowercased name and snapshot lifetime do not describe native keys.
- `client/rs/cs2/SocialSort.ts` and `handlers/SocialOps.ts` supply list access,
  actions and comparator registration. `handlers/ClientOps.ts` has its own
  world 301 convention except in switcher context. `client/widgets/gl/minimapMarkers.ts`
  uses list names. For Python_RS, reconcile actual world identity across
  login, 3318 and 29 and keep online checks for player dots.
- `client/rs/cs2/handlers/ChatOps.ts` → `sendPrivateMessage` and
  `sendFriendsChatAction` in `client/network/serverConnection/outgoing/inventoryChat.ts`
  → `ClientBinaryEncoder.ts` use custom messages. The sender trims and cuts
  recipient at 12 and sanitized text at 160. Its decoder delivers chat to
  `subscribeChatMessages` → `chatHistory.addMessage` → `markChatTransmit`.
  Python_RS has the latter history and transmit pattern. Keep it. Native
  encoding, duplicate check, crown and type decisions must precede it.
  The current public formatter interprets colour/effect prefixes, and gateway
  validation excludes the CP1252 extension range such as €. Reusing that
  envelope unchanged would lose private text. Preserve literal `::` and prefixes.
- The relevant TSPS widget technique is CS2 listeners, VM data, dirty
  transmit processing and `WidgetInputController.onInterfaceClosed`.
  Python_RS already has packed mounts, dynamic rows, chat/menu rendering and
  [keyboard guards](webgl-interfaces.md#keyboard-ownership). Use the actual
  [packed call sites](../evidence/browser-social.md#packed-call-sites).
  A name in a menu or a fabricated history row proves neither permission
  nor delivery.

### Server policy and failures

TSPS `server/src/main/typescript/elvarg/net/NetworkBuilder.ts` social dispatch
reaches `server/plugins/interface/FriendsList.plugin.js` and
`FriendsChatManager.js`. Check `server/src/main/typescript/elvarg/game/model/PlayerRelations.ts`
as well as the plugin. In OpenRune follow `api/net/src/main/kotlin/org/rsmod/api/net/`
from `rsprot/handlers` through `central/CentralSocialService.kt` to
`OpenRuneCentralWorldLink`. The remote service's final rules cannot be inferred
from the caller. Character ID, UID revalidation and explicit failure results
matter. A database or separate service is unnecessary for this local server.

| Decision | TSPS | Pinned OpenRune | Python_RS and conclusion |
|---|---|---|---|
| Login and presence | `sendSnapshot` projects visibility, `restorePanel`/`showPanel` restore 429/432 via 6516 | `CentralSocialClientPackets.kt` writes 74/66/29/121 with previous display names, real worlds and later presence | Initial zero worlds then unconditional reveals, even for hidden players. Compute per-viewer initial world and changed edges only |
| Names and list edits | `handleRelationAction` resolves `typedAccount`. Relations validate and use fixed 200/100 | `FriendListAddHandler`, `FriendListDeleteHandler` and ignore equivalents call central. `CentralSocialMessages.kt` includes missing, self, duplicate, full and privacy failures | Clean-key duplicates and self rejected, conflict/nonexistent still possible, flat 400 each, misses silent. Validate independently of the UI. Use actual account membership. Current 400 matches the login flag, not both modes |
| Ignore refresh | Complete projected lists | Successful ignore deletion requests a full social snapshot including 29 | `_send_full_ignore_snapshot` emits 74/121 alone. Use an incremental row and explicit removal, or a complete ready sequence with deletion reconciliation |
| Filters | `setChatFilters` updates modes, 13674 and affected viewers | `SetChatFilterSettingsHandler` awaits success then echoes 21/66. Blank and failed requests are distinct | Both routes validate integer modes 0–4/0–2/0–2 with valid_filters. Private mode restored before scripts. Watcher refresh pending |
| PM eligibility | `handlePrivateMessage` requires sender lists target. `canReceivePrivateMessageFrom` requires target visibility and no ignore. Offline-style denial. Off sender changed to Friends | `MessagePrivateHandler` trims to 255, passes sender crown. Service ignores blank input. Only Ok echoes. Ignored produces nothing, Failed uses social feedback | Sender must list target. Hidden, missing, ignored or ambiguous listed recipient gets the same 119 offline response to sender, no 69/6. Friends requires mutual membership |
| PM content | `deliverPrivateMessage` normalizes server-side with 160 limit, custom 3/6, no native duplicate key | `writeCentralPrivateMessage`, hour-seeded atomic counter and server-supplied crown | Python starts a process-global counter at 0, increments modulo 24 bits, skips internal 0 then adds world modulo 24 bits. First wire value 2 on world 1. No session persistence. Crown always 0. Inspect reconnect, wrap and simultaneous worlds before changing allocation. Native client owns decoding and normalization |
| Public and trade | Separate public recipient tests and trade settings | Filter handler transports all three preferences | Public is ordinary observer-mask traffic with client display and ignore checks. Trade filter affects packed history. No evidence that mode 49 alone enforces all gameplay trade requests. Do not conflate private eligibility with either |

[GameframeLoader](../../api/config/gameframe_loader.py) assigns tab 9 to 429.
The login process sets display-name flag 8119 to 1. TSPS additionally registers
the other-list stone, filter buttons, mount restoration, display-name changes
and a programmatic PM event in `FriendsList.plugin.js`. That event calls
`deliverPrivateMessage` directly. Its sender relationship check belongs to
the ordinary user action. No equivalent Python bot route was found.

[Instance access](../../api/instances/instance_manager.py) `_can_join`
returns true for the “friends” option. Its [menu](../../api/instances/instance_menus.py)
explicitly describes anyone. Construction also has an unavailable visit option.
Neither checks the list. Preserve these separate gameplay choices pending
an instance or housing decision.

PM and both invitation checks use `is_visible_to`. See
[sailing boarding](../../content/skills/sailing/sailing_gangplank.py).
They exclude ignored viewers. TSPS `isVisibleTo` uses mode and friendship
alone for presence. Python's login, add and logout paths currently bypass
both policies. The project owner selected sender-list membership,
offline-style rejection for ignored PMs and mode-based presence independent
of ignore. Keep the separate boarding restriction. These are explicit server decisions.
