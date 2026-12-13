# Phase 3 — interface input and world interactions

Testing branch rev243_WebGL_Protocol only. Baseline a40ad303b346f14d4397cbbc5068cabae19985c8.
Python 3.12.16, Node 24.24.0, revision 243, cache 2796 configured. No local DAT2 or live capture.

## Dispatch order

PlayerInputProcess preserves interaction ownership, movement, core interfaces,
remaining built-ins and finally the plugin registry. The core interface bindings
resolve in net/protocol.py. PacketHandlerRegistry still rejects duplicate plugin
registration and raw fallback handlers retain their signature. The adapter decodes
only after selecting the plugin. Unregistered name and long dialogs remain unhandled.
A malformed direct button input still queues logout and stops the current batch.

| Incoming operation | Opcode / size | Consumer |
|---|---|---|
| IF_BUTTON, IF_BUTTONX | 28 / 4, 36 / 9 | Welcome gate, inventory recheck, button bus, varp flush |
| IF_SUBOP | 82 / 10 | Validate inventory and convert held op and submenu index |
| IF_BUTTOND, IF_BUTTONT | 14 / 16, 95 / 16 | Component pair subscribers before fallback |
| CLOSE_MODAL, RESUME_P_COUNTDIALOG | 7 / 0, 58 / 4 | Close UI or consume the pending count callback |
| RESUME_PAUSEBUTTON, RESUME_P_STRINGDIALOG | 12 / 6, 11 / VAR_BYTE | Registered dialog handlers |
| RESUME_P_OBJDIALOG, IF_SCRIPT_TRIGGER | 10 / 2, 52 / VAR_SHORT | Grand Exchange selection and shipyard build |
| World options, targeting and examines | 37 bindings in net/interaction_codecs_r243.py | InteractionDispatcher checks delay before decoding and routes by kind and operation |

The browser uses outgoing/widgets.js, relay_input, NativeClientR243 and
net/client_encoders.py. The bridge validates the UI context. The server validates
live inventory slots in queue order. Legacy IF_BUTTON, script trigger and dialog
replies lack dedicated browser writers. Test vectors for these enter server dispatch.

## Reference checks

OpenRune 599c8b77b8c9ad8965535d91b90a00c35521a8e5 MessageConsumerProvider
and OpLocHandler normalize different packet variants for gameplay. TSPS main
96b345bed5c3f86cdd2b278d8abd5cacd8ceebed outgoing/widgets.ts and MenuAction.ts
provide client context. The byte references are rsprox ff7f31d0ab2bb50f6d17955cbf714ef71923eafa
and RsProt e780c51395c4ef7dc648662b57507f72c87124d7 desktop 243.

All 48 names, opcodes and sizes match both GameClientProtId and GameClientProt
tables. Nine symbols changed. The 15-byte opcode 109 is OPLOCT_V2 and the
16-byte opcode 108 is OPLOCT_V3 (24-bit loc). Use native.oploct for the latter.
The other names are EXAMINE_LOC, EXAMINE_LOC_V2, EXAMINE_NPC, EXAMINE_OBJ_V2,
OPNPCT_V2, OPOBJT_V2 and OPPLAYERT_V2. The entire client size table is unchanged.
No gameplay files needed edits for the naming correction.

Eleven test_protocol_input tests cover synthetic wire vectors, both loc ID widths,
plugin precedence, callbacks, error policy and JS through ISAAC framing into a
queued inventory swap. Seed 243 comparisons with the baseline matched 4,300
decodes and 1,050 native writes. Discovery ran 238 tests. The same 13
test_web_asset_workers errors (CacheScenes.cache_metadata) and nine skips remain.
Live gameplay, cache-backed UI and plugin-specific end-to-end behavior remain unverified.

Next is Phase 4. Start with varp dirty insertion order and inventory writes.
Include remaining plugin packets such as world map click and teleport in the audit.
