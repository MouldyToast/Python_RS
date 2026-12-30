# Combat definition migration controls

These comparisons describe different historical snapshots, in reverse order
within each family. See [current resolution](../../data/definitions/README.md)
for active precedence and [combat work](../plans/combat.md) for the remaining
review. Counts from the initial audit predate the import refresh and retirement
of the final animation and sound arrays in `74098e8f`.

## Phase C import refresh

All five importers used TSPS 083efe0615f4aea3bfe443362b3546dd647bd43d.
The two NPC source files matched the prior pin
`50f1ef12fb128611b8d75fec26337095021cef22`. The three generated
NPC datasets changed only in provenance. Cache 2796 checks covered the
imported item IDs and stance, block and attack sequences.

The refresh added five movement sets and changed five. There are 1,847
stance records, 2,225 blocks and 1,245 weapons across 53 interfaces. The
powered staff interface has validated magic children 0, 1 and 3 with
animation zero in TSPS. Its category is available independently of the
spell's animation. No placeholder sequence is exported.

At that point, 957 of 984 legacy rows used validated interfaces,
16 used the unarmed default and 11 still stored a category. This includes the seven routing differences listed below. The
painted shortbow has a combat tab but no ranged registration. The insect
nets use spear styles and turn sequence 821 in both directions.

Generic ranged specials use the resolved child and launch sound when the
special omits its own values. Dummy swings also use the shared selectors.
A four-button NPC attack probe of the 944 non-powered rows found the
following potential fallback calls, including unused buttons. These counts
measure resolver paths, not how often players can select each button.

| Buttons requiring fallback per row | Animation rows | Sound rows |
| --- | ---: | ---: |
| 0 | 647 | 647 |
| 1 | 263 | 263 |
| 2 | 0 | 0 |
| 3 | 2 | 1 |
| 4 | 32 | 33 |

The 40 powered rows were handled separately by the cast owners.

### Phase C initial field audit (before refresh)

Compared all 984 rows against Python_RS d60b0df, including all four style
buttons for hand items. The first migration preserved all observed results
apart from removing the unused block and projectile attributes.

| Legacy field | Rows retained | Resolution |
| --- | ---: | --- |
| blockAnim | 0 | Equipped defence selects the offhand or main hand directly. |
| projectileType | 0 | Shot registrations and profiles supply projectile data. |
| category | 76 | 908 matched validated interface categories. Seven other imports differed from Unarmed routing. |
| speed | 48 | 22 crystal bows, 11 crystal halberds, 3 other variants and 12 staff variants. The latter previously got their speed as a side effect of correcting category. |
| attackRange | 70 | 31 polearms and 39 powered weapons. Ranged profiles and the tome already own their distances. |
| anims, sounds | 984 | Per-button fallbacks after profile and style selection. Generic specials and the training dummy also read them directly. |

Of the 69 rows without an imported interface at the original pin, 65 have
right-hand actions. These include 40 powered weapon variants (including
uncharged copies), 11 crystal halberds, two butterfly nets and 12 utility
items such as lyres, falconry gloves and a torch. Wearability alone cannot
establish combat support. The two dummy dragon knives (22812, 22814) are
offhand items. The two null Heka records (25987, 25989) have no wear slot
or inventory actions. The seven differing imports are the white sword
6605 and six battle royale variants 20402, 20552, 20554, 20555, 20559, 21206.

### Appearance and defence migration

Compared Python_RS `75d8863794ce41d55bf855541fad87904279420a` against TSPS
main `a29c01a769cea3029e05a7c20fdcfd1481c3f291`. At that point the shared imports were
pinned to `50f1ef12fb128611b8d75fec26337095021cef22`. Importers check existing
stance, female stance and block IDs before writing.

TSPS `ItemDefinitionLoader.plugin.js` checks the cache name before applying
`item-gameplay.json`. Missing or mismatched rows retain `ItemDefinition`
defaults. `PlayerSession.createPlayerView` encodes the weapon's stand, walk
and run with default turns. `Combat` and `CombatFactory` call
`Player.getBlockAnim`, which selects the shield before reading its definition.
Cache 2796 config groups 10 and 12 contain the affected items and sequences.

After the earlier removal of 509 redundant stances and 1,143 redundant
blocks, the final four stances and 30 top-level blocks were retired.
All 30 now resolve to 424 when selected.

- Insect nets 10010 and 11259 initially used default movement
  `(808, 823, 819, 820, 821, 822, 824)` and block 424 instead of 430.
  The Phase C refresh above supersedes this movement result.
- Left hand 9898, 10826, 16890, 16891, 27550, 27551, 27553, 28807,
  29433 and 29435 previously used 1156. Other unlisted positive offhands
  also use 424 even when a weapon has its own block.
- Items 1410, 10888, 20473, 20483, 21865, 24619, 25625, 25633, 25987,
  25989, 27902, 27906, 27910, 27922, 28238, 28240, 28242 and 28244 have
  no equipment slot. Heka IDs 25987 and 25989 are named `Null` in the
  packed cache and now return default movement on direct lookup.

Across 382,032 equipment lookups only the four stance and 30 individual
block IDs changed. Eight of 70,160 appearance results changed across both
genders. Of 913,836 hand combinations, 19,780 changed for the ten former
shield exceptions, 16,992 for other unlisted positive offhands (including
the unknown-ID probe), and four for nets with no positive offhand.
Raw FX, attack styles, sounds, categories and ammunition were unchanged.

## Ranged migration checks

The first cleanup removed the unused special projectile view and 95 ammo
copies without changing any of 382,032 lookups. The 14 differing dragon
bolt variants retained their registered graphics. The following change
retired the final 80 legacy ammunition entries and the category and raw
projectile fallbacks. The remaining weapon FX were retired in Phase C.

Compared with `2b38231a43c6d7ab008df24317b2064e88f33e6c`, 45 additional
IDs resolve ammunition. Six existing direct values changed to match TSPS.
Mithril knives 866, 873, 5657 and 5664 use travel 215, bolt racks 4740
use 27, and Morrigan's javelin 22636 no longer launches graphic 1619.
Chinchompas 10033, 10034 and 11959 now route through ranged shots and
LMS dragon thrownaxe 21207 gains its registered weapon category and style.
All stance and defence results matched. Packed cache 2796 groups 10 and
13 were checked for registered items and graphics. The registration tests
cover 1,246 weapon and ammunition pairs, with separate charge checks.
