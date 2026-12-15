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
The 568 entries without a cache finding still need live reach, ownership and
playback checks. A registered generic skill handler can be a fallback for a
verb. Check the reported skill loc registrations before treating it as the
owner of a specific placement.
[TSPS catalog][catalog] · [Python_RS travel tables][python-data]

The initial import is complete. `content/world/loc_teleports.py` loads the
unmodified upstream JSON and matches the exact placement, slot and object ID.
The catalog and swap definitions are stored with the TSPS license. The
loader is ready for the runtime integration in step 2.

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

The Python_RS dispatcher currently queues a keyed ID handler ahead of a generic
option-text handler. Some legacy transport handlers own the entire ID and
option even if their destination lookup fails for the clicked tile. Separate
those compatibility claims from content-owned claims so captured travel can
match one placement and yield the others. Reuse the existing reach and
presence checks and the `loc_route` event for explicit approach tiles.
[Python_RS dispatcher][dispatcher] · [TSPS travel dispatch][runtime] · [TSPS climb order][climbing]

## Implementation sequence

2. **Ship captured travel and ladder precedence.** Start with the verified
   fixtures below. Validate the physical `base_id` and live menu variant
   together before dispatching a multiloc. Port `destinationFor` and
   `travel`, including `sides`
   selection, the captured arrival-to-click tick adjustment, animation, sound,
   messages, fade and minimap restoration. Add `loc-teleports:arrived` after a
   successful move. Use Python_RS player queues and `telejump` so the normal
   movement, zone and client update phases run. Guard delayed actions across
   death, logout, displacement and instance changes. Release movement and
   clear overlays on cancellation. Verify click- and answer-tick behavior
   separately. Multiway remains driven by `multiway.json` in the player
   phase after movement. [TSPS travel playback][playback] · [Python_RS player phase][player-phase]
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

## First runtime verification

The listed clicked locs and destination tiles were checked in cache 2796.
The packed collision map has a clear destination floor for each. Replay
each through revision-243 OPLOC and the player tick before enabling it.

| Fixture | Clicked loc and option | TSPS destination in Python_RS coordinates |
| --- | --- | --- |
| Eagles’ Peak cave | `19790` Enter at `(2328, 3494, 0)` | `(1994, 4983, 3)` with the tunnel message |
| Waterbirth ice cave | `8930` Enter at `(2542, 3740, 0)` | `(2545, 10143, 0)` |
| Araxyte cave entrance | `42594` Enter at `(3656, 3408, 0)` | `(3679, 9797, 0)` with animation, sound and fade |
| Mount Karuulm cave exit | `34514` Exit at `(1311, 10185, 0)` | `(1311, 3808, 0)`, an inferred TSPS landing |

Add a captured stair with an exact override and a nearby uncaptured use of
the same ID. Confirm wrong tile, plane, option and stale variant yield
correctly. Confirm a refusal or cancelled trip emits no arrival event.
Regression coverage includes Wilderness multiway changes on arrival,
Lumbridge multi-floor stairs, Varrock gates and the Al Kharid toll and gate
crossing, including manual close on closable gates.
[TSPS route data][catalog] · [Python_RS climb tests][climb-tests] · [Python_RS door and gate tests][door-tests]

The import check and all 20 focused catalog, audit, door, gate and climb tests
passed with cache 2796. [TSPS capture sync][sync] · [TSPS license][license]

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
[dispatcher]: https://github.com/MouldyToast/Python_RS/blob/93ad3c50ba67d8ba6d9aa646931c7dd1bcf0ee71/engine/interact/interaction_dispatcher.py#L420-L481
[player-phase]: https://github.com/MouldyToast/Python_RS/blob/93ad3c50ba67d8ba6d9aa646931c7dd1bcf0ee71/engine/process/player_main_process.py
[kbd]: https://github.com/MouldyToast/Python_RS/blob/93ad3c50ba67d8ba6d9aa646931c7dd1bcf0ee71/content/bosses/kbd/instance.py
[climb-tests]: https://github.com/MouldyToast/Python_RS/blob/93ad3c50ba67d8ba6d9aa646931c7dd1bcf0ee71/tests/test_climb_links.py
[door-tests]: https://github.com/MouldyToast/Python_RS/blob/93ad3c50ba67d8ba6d9aa646931c7dd1bcf0ee71/tests/test_doors_and_gates.py
