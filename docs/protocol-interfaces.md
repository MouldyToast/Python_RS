# Outbound interface packets

Testing branch only, rev243_WebGL_Protocol at ed94b57309fc27a6a28e41574dbf468125fd850d.
Use this branch for subsequent slices pending merge approval.

OpenRune 599c8b77b8c9ad8965535d91b90a00c35521a8e5 PlayerInterfaceExtensions
selects the translated target and grants before client.write. Checked revision
243 RsProt e780c51395c4ef7dc648662b57507f72c87124d7 IfOpenSubEncoder and
IfSetEventsV2Encoder against rsprox ff7f31d0ab2bb50f6d17955cbf714ef71923eafa
server packet tables and decoders.

| Server packet | Fixed size | Fields in wire order |
|---|---|---|
| IF_OPENSUB (1) | 7 | p2 group, p4 packed target, p1Alt3 mode |
| IF_SETEVENTS_V2 (46) | 16 | p4Alt2 flags, p2Alt2 first, p4Alt1 packed component, p2Alt1 last, p4Alt1 op mask |

net/protocol.py selects each packet. net/interface_codecs.py owns payloads.
The API retains bytes-only helpers for tools and tests. Login, welcome, UI,
combat tab, journal, sailing and commands keep their send timing and state.
Login and welcome share gameframe_flag_packets. Grant selection stays in refs.
No renderer changes. TSPS main 96b345bed5c3f86cdd2b278d8abd5cacd8ceebed
ServerBinaryDecoder.ts delivers open_sub and set_flags_range to OsrsClient.ts.
Python_RS relay_ticks forwards the native payload to ServerBinaryDecoder.js.
OsrsClient.js mounts the group or applies both masks over an inclusive range.

Four test_protocol_interfaces tests cover synthetic reference bytes, signed
mask boundaries, login up to player_login, modal close callbacks, welcome
restoration and native relay through the JS decoder. A seeded comparison
(Random 243, 10,000 cases per encoder) matched all previous payloads.
Discovery ran 227 tests with the same 13 CacheScenes.cache_metadata errors
and nine cache-dependent skips as before. No live captures or DAT2 available.
Interface input is covered in [protocol-input.md](protocol-input.md).
