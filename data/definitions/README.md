# Shared gameplay definitions (revision 243 / cache 2796)

Shared definitions belong here rather than in individual combat plugins.
Item and NPC data can also be used by equipment, player appearance, the
network encoders and other systems. Combat-specific behaviour belongs in
the relevant combat modules, not in the definition files.

## Item gameplay

- `tsps_weapon_attacks.json` and `tsps_weapon_stances.json`: validated
  TSPS imports, with original import metadata and importer checks.
- EquipmentDefs.weapon_fx supplies category, speed and reach.
- Weapon animations and sounds use the selected fight style, item definition
  and combat profiles. Spell handlers supply their own cast effects.
- `EquipmentDefs.ammo_fx` uses only registered ammunition and aliases.
- `resolve_bas` checks the gender-specific and standard imported sequences,
  then uses the default human movement set. Transformations and temporary
  overrides remain in `PlayerInfoState.render_animations`.
- `resolve_defend_anim` selects a positive offhand ID, otherwise the main
  hand. Only the selected item's block is read. Missing definitions use 424.

### Phase C animation and sound resolution

Against TSPS 083efe0615f4aea3bfe443362b3546dd647bd43d, the remaining
973 raw animation and sound rows and their loader were removed. The
unused object TOML source was also retired. The NPC TOML remains in use.

- WeaponInterfaceManager.assign selects a valid combat button or the lowest
  available child. An item without an interface uses the unarmed styles.
  Cache buttons with no validated damage type can supply presentation only.
- Player.getAttackAnim checks the item profile, the equipped item's own
  attackAnim for the selected type, the interface profile and finally the
  fight style. Target-specific NPC sequences take precedence within a profile.
  The Echo venator bow shares the base profile and sound but has no attackAnim
  of its own, so its shortbow sequence is 426. The original bow uses 9858.
- Player.getAttackSound honours explicit silence, then falls back from item
  to interface to fight style. RangedCombatMethod uses the selected fire
  sound or SHOOT_ARROW. Dark bow uses 3734 for one arrow and 3731 for two.
- Powered staff styles have no generic swing. Registered casts supply their
  own effects. The training dummy previews those effects without attacking
  or spending charges.

The comparison covered 1,261 distinct IDs across the retired and imported
sets, all four buttons, both target types and the corresponding sounds.
Cache 2796 contained all 74 attack sequences and 33 sounds checked.

### Phase C categories, attack speed and reach

Reference TSPS 083efe0615f4aea3bfe443362b3546dd647bd43d. The attack
importer now includes each interface's speed alongside the category and
validated styles. Player.getBaseAttackSpeed uses WeaponProfiles.attackSpeed
with the interface speed as fallback. The order is item profile, positive
cache param 14, interface profile, then interface speed. Rapid and spell
adjustments remain with their combat methods. The three mjolnirs use six
ticks even though the cache specifies five. Weapons.Gauntlet.js explicitly
sets four ticks for its six halberds and five for its six bows.

ItemDefinitionLoader and WeaponInterfaceManager.assign leave the retired
13080–13101 stages on the unarmed defaults. The first eleven previously
had local records. CrystalHalberd.plugin.js excludes these stages from its
charge pairs. The 22 validated HALBERD items instead use the two-tile
profile from WeaponProfile.ts. CombatRange.reaches uses projectile clipping
for extended melee, while one-tile melee still needs an open shared edge.
The PvN approach range and final swing check both use this distinction.

The previous 48 speed, 70 reach and 11 category fields have been removed.
Powered staff fallback distances read cache param 13. Spell and charge
handlers retain their own range decisions. The later animation and
sound migration removed the remaining fallback arrays.

### Earlier Phase C import refresh

All five importers now use TSPS 083efe0615f4aea3bfe443362b3546dd647bd43d.
The two NPC source files were identical at both pins. The three generated
NPC datasets changed only in provenance. Cache 2796 checks covered the
imported item IDs and stance, block and attack sequences.

The refresh added five movement sets and changed five. There are 1,847
stance records, 2,225 blocks and 1,245 weapons across 53 interfaces. The
powered staff interface has validated magic children 0, 1 and 3 with
animation zero in TSPS. Its category is available independently of the
spell's animation. No placeholder sequence is exported.

At that point, 957 of 984 legacy rows used validated interfaces,
16 used the unarmed default and 11 still stored a category. This includes the seven routing corrections listed below. The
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

## NPC gameplay

`tsps_npc_bolt_defences.json`, `tsps_npc_ranged_defence.json` and
`tsps_npc_status_immunities.json` hold validated NPC definition imports.

## Special attacks and bolt effects

- The server discovers 11 special attack registrations from the
  crossbow, ballista, magic bow, Dark Bow, blowpipe, Accursed sceptre,
  Eye of Ayak and Eclipse atlatl handlers. These own 31 equipped item IDs
  including LMS copies 23611, 27186 and 23630.
  Snapshot costs 550 tenths of a percent, or 500 for item 12788.
  Powershot only registers equipped variants 859 and 10284.
- `special-attacks-legacy.json` retains 77 profiles, 232 registrations,
  nine item animation overrides and four Sweep arc colour sets.
  `api/combat/combat_weapon/special_attack_registry.py` combines both
  sources for the combat tab and dispatcher, rejecting duplicate owners.
- `enchanted-bolts.json`: the existing active TSPS-derived bolt
  configuration, moved without changing its contents.
  The unused older `BOLT_PROC_EFFECTS` table was removed (it even
  disagreed on ruby and onyx graphics); the live configuration is the
  single source for bolt proc effects.

### Adding combat content

GameServer uses one `PluginScan` across `api/` and `content/` for modules,
NPC definitions and scripts. Concrete `PluginModule` classes bind services
before NPC data resolution. Concrete `PluginScript` classes start once
after services are ready. Import and startup failures abort boot.
Both packages support namespace directories. Integration fixtures are excluded.

The combat tab and combat system share the server's `SpecialAttackRegistry`.
Standalone tools filter the same scan to combat definitions. Use the
`special_attack_adjust_cost` event to adjust `event.cost` for a player
without mutating a profile. Costs use tenths of a percent, as does varp 300.

For NPC kills, bind an `NpcDeathKillHook` from a content module as in
`content/skills/magic/death_charge.py`. Higher priority runs first.
DropsModule supplies shared tables and binds NpcDropTableKillHook.
Register extra drops and consumption hooks on `server.npc_death_hooks`.
The `npc_death` broadcast follows kill hooks and despawn.

References for this architecture and Death Charge are OpenRune-Server
`bdf9e5514d7e318223038d85ce466e652d4e9ac5` (PluginClasspathScan,
PluginScriptLoader, NpcDeath, LootDelivery and SpecialAttackEnergy) and
TSPS `f7168ddd02c117c199902964804a7b9fae6e1679` (NPCDeathTask and
ArceuusSpells). The revision 243 cast uses varbits 12138, 12411 and
16269 and spot animations 1854/1855 or 3288/3289. The TSPS footprint
range and charge timing are covered in `tests/test_combat_plugin_boot.py`.

Put a special in `content/combat/specials/` beside its gate and attack
functions. Define the `CombatSpecial` in that file and expose it through
a plugin defined in the same module. For example, after defining `SPECIAL`:

```python
from api.combat.combat_weapon.special_attack_registry import SpecialAttackPlugin


class ExampleSpecialPlugin(SpecialAttackPlugin):
    special = SPECIAL
```

Use `WeaponHooks` on that class for additional combat stages. For passive
equipment behaviour, define a `WeaponEffectPlugin` with `items` and
`effects = WeaponEffects(...)` beside the item implementation in
`content/items/`. The existing weapon repository still handles full
weapon implementations.

No central import list or dispatcher edit is needed. Duplicate ownership
raises a startup error. The nine older custom methods use
`LegacySpecialPlugin` in `content/combat/special_attacks.py` until their
profiles and payment logic migrate. Remove the corresponding adapter
and old JSON rows together when converting a method. Keep the original
behaviour covered in `tests/test_combat_content_discovery.py` and the
relevant item tests.

### Remaining special attack audit

Phase D comparison against TSPS `d23a56ae564b13b01c608516611040adcc9c2306`
covered the 94 registrations loaded by `server/plugins/combat/SpecialAttacks.plugin.js`.
Of the original 263 Python registrations, 186 matched direct item IDs
and 24 more matched potential LMS aliases by name, model, slot and category.
The remaining 53 need review against other plugins and item aliases.
Four energy discrepancies remain for separate handler review (Python to
TSPS in tenths of a percent) — 22634 (250 to 500), 29577 and 33200
(300 to 350), and 33255 (5 to 0). None belong to the 11 migrated methods.

Like TSPS `CombatSpecial.assign` and `CombatFactory.getMethod`, the tab
and attack path resolve the equipped item through one index. For migrated
methods, `content/combat/spec_attacks.py` gives explicit casts priority
and checks affordability before the method validates ammunition, charges
or armour. Insufficient energy disarms the special. A rejected method
spends nothing and leaves it armed. A successful swing stays armed through
the roll and disarms after the method finishes.

Condemn uses the built-in staff for both charged forms. Soul Rend plays
10313, 10322, 10319 and 10311 at delays 21, 81, 108 and 122. Its profile
now records impact sound 3533 and drops the unused attack sound 10329.
Eclipse checks the full set before consuming burn and never spends ammo.

### Dark Bow and blowpipes

Compared with TSPS `f7168ddd02c117c199902964804a7b9fae6e1679`, including
`DarkBow.SpecialAttack.js`, `RosewoodBlowpipe.SpecialAttack.js`,
`ToxicBlowpipe.SpecialAttack.js` and the loaded method in
`items/ToxicBlowpipe.plugin.js`. The shared registry replaces the three
name-based dispatch entries and their separate ammo gates.

- Dark Bow (nine items) spends 550 tenths and fires two arrows. The
  ammunition supplies the launch graphic, including 1385 for amethyst.
  Other listeners hear the release at the target. Both impact sounds
  follow their own flights. The BH variant 27853 adds two to each
  minimum and rolls from that minimum. Dragon arrows retain the 48 cap.
  The TSPS broad-arrow effect is conditional. Its ranged weapon data
  excludes broad arrows from the Dark Bow ammo list.
- Toxic Siphon (12926 and 28688) uses animation 876, dart sound 2696
  and sound 800 delayed 32 cycles. It spends 500 tenths after the sounds
  and rolls before spending the loaded dart. Venom precedes healing
  for half the uncapped roll on impact. The old profile's normal attack
  animation 5061 and unused target graphic 1043 are removed.
- Rapid Burst (31583) spends 250 tenths before the normal launch, then
  applies sequence 13145 and graphic 3486. Two rolls share one quiver
  dart. TSPS also lists 31584, a bank placeholder in revision 243.

The packed cache check covered all 31 registered items, profile assets,
Dark Bow ammunition and special effects, and loaded dart graphics.
All 263 costs and item mappings match the pre-migration catalogue.
Next, review Division and its charged and uncharged variants against TSPS.
Convert its existing discovered adapter in place and retain the normal item effects.

Other items retain their dedicated or generic dispatch.
Armadyl and Zaryte use the same
profile visual IDs as the registry; Soulreaper's registered item IDs
also come from it. Sweep's positional selection lives in
`content/combat/specials/dragon_halberd.py` and remains after the item
override in the generic melee pipeline. The underlying sweep behavior
(including the unverified corrupted halberd colour) is unchanged.

## Ranged registrations and weapon profiles

Reference TSPS `a29c01a769cea3029e05a7c20fdcfd1481c3f291`. These are
maintained shared definitions, separate from the pinned generated imports.

- `ranged-registrations.json` contains 145 distinct ammunition rows, 214
  weapons in 95 compatibility groups and 103 explicit ammunition aliases.
  All nine plain dart registrations share their graphics with normal
  ammunition. Poisoned throws resolve through the weapon group. Loaded
  pipes keep their plugin data and the Rosewood quiver gate checks raw
  dart IDs. Ascension bolts stay in their own five-item view.
- `weapon-profiles.json` contains 105 item overrides, 15 interfaces and ten
  shot descriptions. Item overrides precede interface and registered
  projectile families. Darts start at 142 quarter-units, other ordinary
  throws at 163. Both use delay 32 and five cycles per tile.
- TSPS `CombatFactory.getMethod` resolves `RangedData.ts` before choosing
  ranged combat. `RangedWeapon.getSelfAmmo` checks the complete weapon ID
  group. A single allowed ammunition type by itself does not imply a
  weapon-slot shot. Python_RS `shot_ammo` returns the paying slot, the
  actual worn stack and the flight ID for normal and generic special shots.
  Poisoned dragon knives 22806, 22808 and 22810 have direct graphic 697
  but throw the base knife's projectile 28 and pay the poisoned stack.
- `combat_pvn.swing_ranged` follows `RangedCombatMethod.start/finished`.
  It validates the registration, launches profile shots, rolls while
  ammunition is still worn, then pays and schedules ground items for
  landing. `CombatFactory.decrementAmmo` uses a 20% break rate and Ava's
  recovery. Chinchompas are always spent without a floor drop. Dedicated
  specials keep their own payment points. Powershot follows
  `MagicLongbow.SpecialAttack.js` with draw 250, projectile 249 and sound
  2536. The magic composite bow adds a tick to its special.
- `CrystalBow.ts` defines stages 4214–4223 and 11749–11758. The counter
  stays on the bow and advances after 250 shots. The final stages become
  4212 and 11748. Static bows and Gauntlet bows do not consume quiver
  items. Craw's bow and Webweaver require the positive item metadata
  counters from `RevenantWeapons.plugin.js` and `WebweaverBow.plugin.js`.
  Their inventory charging interfaces are outside this ammo migration.
- The five items 4236, 7170, 11708, 22333 and 23357 have no TSPS ranged
  registration. Their tab no longer grants them ranged shots. The LMS
  copies 23601 and 27157 match 9185 and 22804 by cache name, model, slot
  and category. Empty crystal and blowpipe variants retain explicit gates.

### Migration checks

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

This covers ammunition and projectile selection. Chinchompa area damage,
fuse accuracy, encounter-specific plugins and the remaining per-special
mechanics require separate gameplay verification.

## Blowpipe and ammunition recovery

The existing `ranged-registrations.json` also owns:
- The nine loaded-dart strengths on their original ammunition rows; each
  projectile is still resolved from the shared dart registration.
- Three blowpipe empty/charged pairs (six item IDs), grouped by toxic
  or Drygore kind with their existing attack and strength bonuses,
  scale and venom flags, the existing capacity and scale item, and the
  ordered 27 rejected poisoned-dart IDs.
- The original 18 Ava recovery cape registrations (60%, 72%, 80%)
  and 55 metallic interfering torso IDs. The latter exactly match
  the TSPS interference symbols in the revision-243 dump. Existing
  registrations resolving to unwieldable placeholders are preserved;
  this extraction does not expand or correct the cape list.

TSPS reference: `189997cfebbc4fb77bbbb58ede30253942d258b1`.
`server/plugins/items/ToxicBlowpipe.plugin.js` owns base dart
strengths, pipe variants, charge state and the registered ammo handler.
It consults `CombatFactory.ammoRecovery`, which calls
`PluginManager.rangedAmmoRecovery`; the recovery plugin is registered
by `server/plugins/items/AvasAccumulator.plugin.js` using
`server/plugins/items/data/avas-metallic-interference.json`.
`CombatFactory.decrementAmmo` uses the same recovery callback for
ordinary quiver shots. Python_RS retains the earlier port's order:
`combat_pvn.swing_ranged` validates the pipe, resolves the loaded dart
and equipment bonuses, queues the hits, then calls
`api/combat/ranged/blowpipe.py:spend_shot` to pay the fired item.
`content/items/toxic_blowpipe.py` owns the unchanged loading and
unloading handlers. `ranged_ammo.spend_quiver_shot` and
`blowpipe.spend_shot` still call `ammo_recovery.avas_recovery`.
The persistence key, charged/empty state logic, ordered 123 plugin
registrations, recovery roll order, scale roll, and ground drop timing
are unchanged. This is data extraction, not a port of newer TSPS cape
perks, special rules, or additional blowpipe behaviour.

## Equipment predicate groups

`equipment-groups.json` owns the existing 22 groups used by equipment
checks (83 explicit revision-243 item IDs and 11 crystal-weapon IDs
inherited from the shared ranged registrations). It covers Smoke
staves, charged Shadow, dragon hunter crossbows, twisted bow,
charged crystal bows and armour, Void, Ahrim's and Virtus. The
immutable groups are loaded once by
`api/parsers/equipment_group_definitions.py`; the charged Shadow item
handler reads the same definition. The predicates in
`api/player/worn/equipment_checks.py` still take the same worn-slot
values, and the ranged/magic attribute collectors, formula operations,
equipment bonus display and training dummy remain their consumers.

TSPS reference: `189997cfebbc4fb77bbbb58ede30253942d258b1`.
`formula/AccuracyFormulasDpsCalc.ts` and `formula/DamageFormulas.ts`
in `game/content/combat/` call the modifier dispatchers in
`EquipmentEffects.ts`. The plugins in `server/plugins/items/`
register the crystal armour and Void modifiers
(`CrystalArmour.plugin.js:wornPieces/bonus`,
`VoidEquipment.plugin.js:voidSetForStyle/effectiveLevel/magicDamageBonus`).
`server/plugins/combat/EquipmentEffects.plugin.js` registers the
SmokeStaves, DragonHunter and VirtusRobes equipment effect modules;
these resolve the weapon or armour through their shared GearChecks
helpers. `AccuracyFormulasDpsCalc.ts` and `CombatFactory.ts` also
call PluginManager's ranged roll/max-hit modifiers, including
`TwistedBow.plugin.js`. `CombatFactory.ts` emits the player-dealt-damage
event consumed by `BarrowsEquipment.plugin.js`, which checks
`Barrows.ts:hasDamnedSet/hasFullSet` for Ahrim's.
`game/model/equipment/BonusManager.ts` calls PluginManager's bonus
providers, including `TumekensShadow.plugin.js:shadowBonuses`.

This is a data-only extraction of the existing Python_RS implementation.
TSPS uses broader name/variant checks in some effects. In particular,
its mixed regular/elite Void damage handling, pristine Barrows set
recognition, and Virtus spell-only display semantics differ from the
current Python_RS behavior. These differences are intentionally not
corrected during this move. The before/after snapshot matched for all
35,080 item/empty/unknown IDs, 701,600 single-item predicate evaluations,
and the combined Ahrim/Void checks, collectors and equipment bonus
paths (41,413 snapshot records).

## Remaining consolidation

Audit other weapon-specific static parameters, NPC combat definitions, and
the remaining legacy fallback tables. Check each field's active callers
and precedence before retiring records; keep executable combat behaviour
in the corresponding modules.
