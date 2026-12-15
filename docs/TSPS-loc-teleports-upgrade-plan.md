# TSPS location travel upgrade

Target Python_RS `rev243_testing`, client revision 243 and OpenRS2 cache **2796**.
The Python_RS baseline is `93ad3c5`. The upstream reference is TSPS
`d0aa2a861628479b101aed64be1f8954cf89e5f0`. Use that commit for the initial
import and record the upstream commit for each later sync. [TSPS reference][tsps]

## Cache 2796 import and audit

| Check | Result |
| --- | ---: |
| Imported TSPS travel entries | 620 |
| Raw cache placements with the exact object ID and action in the catalogued slot | 553 |
| Entries with the source ID on the catalogued tile and Python_RS logical plane | 581 |
| Additional entries whose source ID is explained by a TSPS loc swap | 3 |
| Entries whose option is verified on a multiloc variant | 40 |
| Source placements requiring review | 36 |
| Routes with at least one tile blocked or outside an allocated collision zone | 41 |
| Entries with a placement or collision finding | 52 |

The original comparison found 250 of the 553 directly matched entries whose
ID and action are absent from `loc_transitions.json`, `climb_connections.json`
and `teleportation_levers.json`. The audit also follows multiloc variants
and TSPS's swap records and distinguishes packed planes from the server map's
logical planes. All catalogued option slots matched either on the source ID
or a variant. Every referenced sequence, sound, quest, varbit, item and
dialogue NPC resolved through the revision-243 data used by the audit.
The runtime rollout starts with the five verified entries listed below.
A registered generic skill handler can be a fallback for a
verb. Check the reported skill loc registrations before treating it as the
owner of a specific placement.
[TSPS catalog][catalog] · [Python_RS travel tables][python-data]

The initial import is complete. `content/world/loc_teleports.py` loads the
unmodified upstream JSON and matches the exact placement, slot and object ID.
The catalog and swap definitions are stored with the TSPS license.

Run from the Python_RS root. Omit `--check` to refresh the vendored files
from the pinned commit. `--owners` boots the server offline and adds the
currently registered handler candidates for each row.

```sh
python -m tools.import_tsps_loc_teleports --tsps ../tsps --cache /path/to/cache2796 --check --owners --report loc-teleports-audit.json
```

## Interaction ownership

| Click | Order |
| --- | --- |
| Quest, boss, agility, minigame or area interaction | Let its content handler claim the click first. Audit by placement and option when an ID is shared. |
| Captured cave, tunnel or other general travel | Claim the exact placement and option, including the live object ID. Evaluate its requirements and play the entry at normal interaction reach. |
| Ladder or staircase | Ask content first, then try the exact captured entry before showing the generic direction prompt or asking `ClimbLinks` for a destination. |
| Door or trapdoor | Let an exact captured travel or swap claim the click before generic door mechanics. Ordinary swing, clipping and manual close stay with the door system. |
| Click without a captured entry | Let the owning generic handler run. During migration, retain the current map and recording fallbacks for uncovered travel. |

The Python_RS dispatcher queues explicitly keyed interactions first. Legacy
transitions register in a fallback tier, so a capture claims its placement
before a generic transition can take the same ID and option. The ladder handler
emits `ladders:climb` before opening a direction prompt or looking up a map
link. The captured handler uses the same reach and presence checks as the
usual OPLOC path. When a catalogued multiloc resolves to a visible variant,
both its physical placement and the player's active variant are checked.
[Python_RS dispatcher][dispatcher] · [TSPS travel dispatch][runtime] · [TSPS climb order][climbing]

## Implementation sequence

3. **Add requirements, prompts and swaps.** Follow TSPS `play` ordering for
   varbits, quests, skill and Slayer requirements, equipment, tied items,
   refusal messages and confirmation or warning screens. Reuse Python_RS
   dialogue and varbit APIs. Port `loc-swaps.json` with physical swaps and
   per-player multiloc state as its own data, using the existing loc world
   and door operations. Add item-on-loc and login restoration where the
   rows require them. Verify the H.A.M. trapdoor's lock owner, Waterbirth's
   warning, and Araxxor's gates and side-specific tunnels before enabling
   those rows. Port the Karuulm elevator's authored sequence separately from
   its exit. [TSPS behavior and examples][behavior]
4. **Resolve remaining coverage and retire superseded rules.** Measure
   exact coverage through the normal dispatcher and audit every legacy rule
   before deleting it. Retire a rule once captured travel, a map link or its
   content owner covers its supported placements. Keep KBD instance levers
   with their boss script. Migrate Wilderness lever behavior through the
   TSPS `Levers` reference when working on those rules. TSPS map-editor warps
   are an independent feature. [TSPS levers][levers] · [Python_RS KBD owner][kbd]

## Runtime pilot

The pilot follows TSPS `destinationFor` and `travel` from the pinned commit.
The Python_RS player queue plays the captured animation, sound, messages and
fade with the same offset from the handler tick. `loc-teleports:arrived`
fires after `telejump` succeeds. The minimap and movement lock clear after
playback or cancellation. The browser mounts the cache's fade interface 174
and runs CS2 948 with the same arguments as the native client. At Araxyte
arrival, the normal player tick reads `multiway.json` and sets varbit 4605
on the arrival tick. [TSPS travel playback][playback] · [Python_RS player phase][player-phase]

| Fixture | Clicked loc and option | Destination | Ticks after handler |
| --- | --- | --- | ---: |
| Eagles’ Peak cave | `19790` Enter at `(2328, 3494, 0)`, visible variant `19926` | `(1994, 4983, 3)`, with the tunnel message | 0 |
| Waterbirth ice cave | `8930` Enter at `(2542, 3740, 0)` | `(2545, 10143, 0)` | 1 |
| Araxyte cave entrance | `42594` Enter at `(3656, 3408, 0)` | `(3679, 9797, 0)`, with animation, sound and fade | 4 |
| Mount Karuulm cave exit | `34514` Exit at `(1311, 10185, 0)` | `(1311, 3808, 0)`, an inferred TSPS landing | 2 |
| Lithkren staircase | `32113` Climb at `(3549, 10469, 0)` | `(3549, 10468, 0)` ↔ `(3549, 10473, 0)`, selected by approach side | 1 |

Cache 2796 regression tests replayed the pilot through revision-243 OPLOC
and the normal player tick. The uncaptured Lithkren placement with ID
`32113` at `(3549, 10410, 0)` still opens the standard direction prompt.
The tests also cover stale variants, explicitly keyed content, cancelled
movement, minimap restoration before logout saves, and answer-tick timing.
Varrock gates, Al Kharid toll and gate crossing, manual close, Lumbridge
stairs and Wilderness multiway continue to pass their focused tests.
[TSPS route data][catalog] · [Python_RS climb tests][climb-tests] · [Python_RS door and gate tests][door-tests]

The pinned import check and 29 focused Python tests passed with cache 2796.
All 15 focused browser widget and frame tests passed. A Chromium probe using
the packed widget and CS2 confirmed that the overlay filled the viewport,
faded to black and back, and closed. End-to-end browser traversal still
needs a live login run.
[TSPS capture sync][sync] · [TSPS license][license]

[tsps]: https://github.com/RSPSApp/tsps/tree/d0aa2a861628479b101aed64be1f8954cf89e5f0
[catalog]: https://github.com/RSPSApp/tsps/blob/d0aa2a861628479b101aed64be1f8954cf89e5f0/server/plugins/world/data/loc-teleports.json
[runtime]: https://github.com/RSPSApp/tsps/blob/d0aa2a861628479b101aed64be1f8954cf89e5f0/server/plugins/world/LocTeleports.plugin.js#L697-L745
[playback]: https://github.com/RSPSApp/tsps/blob/d0aa2a861628479b101aed64be1f8954cf89e5f0/server/plugins/world/LocTeleports.plugin.js#L319-L363
[climbing]: https://github.com/RSPSApp/tsps/blob/d0aa2a861628479b101aed64be1f8954cf89e5f0/docs/climbing.md
[sync]: https://github.com/RSPSApp/tsps/blob/d0aa2a861628479b101aed64be1f8954cf89e5f0/server/scripts/sync-loc-teleports.cjs
[license]: https://github.com/RSPSApp/tsps/blob/d0aa2a861628479b101aed64be1f8954cf89e5f0/LICENSE
[behavior]: https://github.com/RSPSApp/tsps/blob/d0aa2a861628479b101aed64be1f8954cf89e5f0/docs/loc-teleports.md
[levers]: https://github.com/RSPSApp/tsps/blob/d0aa2a861628479b101aed64be1f8954cf89e5f0/server/plugins/objects/Levers.plugin.js
[python-data]: https://github.com/MouldyToast/Python_RS/tree/93ad3c50ba67d8ba6d9aa646931c7dd1bcf0ee71/data/transports
[dispatcher]: ../engine/interact/interaction_dispatcher.py
[player-phase]: https://github.com/MouldyToast/Python_RS/blob/93ad3c50ba67d8ba6d9aa646931c7dd1bcf0ee71/engine/process/player_main_process.py
[kbd]: https://github.com/MouldyToast/Python_RS/blob/93ad3c50ba67d8ba6d9aa646931c7dd1bcf0ee71/content/bosses/kbd/instance.py
[climb-tests]: https://github.com/MouldyToast/Python_RS/blob/93ad3c50ba67d8ba6d9aa646931c7dd1bcf0ee71/tests/test_climb_links.py
[door-tests]: https://github.com/MouldyToast/Python_RS/blob/93ad3c50ba67d8ba6d9aa646931c7dd1bcf0ee71/tests/test_doors_and_gates.py
