# Shared gameplay definitions (revision 243 / cache 2796)

Shared definitions belong here rather than in individual combat plugins.
Item and NPC data can also be used by equipment, player appearance, the
network encoders and other systems. Combat-specific behaviour belongs in
the relevant combat modules, not in the definition files.

## Item gameplay

- `tsps_weapon_attacks.json` and `tsps_weapon_stances.json`: validated
  TSPS imports, with original import metadata and importer checks.
- `item-gameplay-legacy.json` holds 984 raw weapon FX and 175 ammunition
  definitions across 1,082 items, indexed by ID and dump symbol through
  `api/parsers/item_gameplay_definitions.py`. The special-ammo compatibility
  view shares these rows, including 33 with `doubleLaunchGraphic`.
  Raw `weaponFx.blockAnim` remains independent of the equipped block.
  Appearance and equipped defence no longer read this catalogue.

- `EquipmentDefs.weapon_fx` reads legacy raw FX before applying existing
  TSPS interface, ranged, attack speed and block overrides.
- `EquipmentDefs.weapon_attack_animation` uses TSPS resolution first and
  falls back to the existing FX stance.
- `EquipmentDefs.ammo_fx` uses Ascension and imported ammunition first,
  then the legacy entry.
- `resolve_bas` checks the gender-specific and standard imported sequences,
  then uses the default human movement set. Transformations and temporary
  overrides remain in `PlayerInfoState.render_animations`.
- `resolve_defend_anim` selects a positive offhand ID, otherwise the main
  hand. Only the selected item's block is read. Missing definitions use 424.

### Appearance and defence migration

Compared Python_RS `75d8863794ce41d55bf855541fad87904279420a` against TSPS
main `a29c01a769cea3029e05a7c20fdcfd1481c3f291`. The shared imports remain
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

- Insect nets 10010 and 11259 now use default movement
  `(808, 823, 819, 820, 821, 822, 824)` and block 424 instead of 430.
  The current TSPS names match the cache. Their effective sequences agree
  with the defaults, so no special import or local override is needed.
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

- `special-attacks-legacy.json`: 88 static profiles, 263 weapon-to-special
  registrations with energy costs in tenths of a percent, nine item
  animation overrides and four Sweep arc colour sets. The old Python
  tables are replaced by `api/parsers/special_attack_definitions.py` and
  `api/combat/combat_weapon/special_attack_registry.py`. Profiles,
  overrides and registration rows retain the existing Python_RS
  values; this is **not** a new TSPS import.
- `enchanted-bolts.json`: the existing active TSPS-derived bolt
  configuration, moved without changing its contents.
  The unused older `BOLT_PROC_EFFECTS` table was removed (it even
  disagreed on ruby and onyx graphics); the live configuration is the
  single source for bolt proc effects.
- `item-gameplay-legacy.json`: the existing legacy ammo catalogue is
  also the source for the compatibility lookup `get_ammo_projectile`.
  Normal ranged attacks still use the current TSPS `AMMUNITION`
  registrations and existing fallback order, not a new resolution path.

Reference TSPS commit: `189997cfebbc4fb77bbbb58ede30253942d258b1`.
In TSPS, `server/plugins/combat/SpecialAttacks.plugin.js` registers the
individual `specials/*.SpecialAttack.js` plugins. They register item IDs,
costs, traits and corresponding methods through `CombatSpecial.ts`;
`CombatSpecial.assign` selects the equipped item, and
`CombatFactory.getMethod` returns the registered method when a special
is active. This ownership is preserved in Python_RS: `combat_pvn` calls
`content/combat/spec_attacks.py`, which reads the static registry and
dispatches to the existing dedicated weapon handler or shared
`special_attack_manager` pipeline. Armadyl and Zaryte use the same
profile visual IDs as the registry; Soulreaper's registered item IDs
also come from it. Sweep's positional selection lives in
`content/combat/specials/dragon_halberd.py` and remains after the item
override in the generic melee pipeline. The underlying sweep behavior
(including the unverified corrupted halberd colour) is unchanged.

## Ranged registrations and weapon profiles

- `ranged-registrations.json`: the existing Python_RS RangedData port,
  shared by equipment, ranged ammo validation and consumption, projectile
  graphics, equipment checks, and weapon-specific handlers. Contains
  104 distinct ammunition rows (91 normal, 9 dart and 5 Ascension
  registrations; amethyst dart shares both normal and dart views), 60
  registered weapons in 30 compatibility groups, and 106 ammo aliases.
  It also records the existing unregistered dart and empty crystal bow
  exceptions. `api/combat/ranged/ranged_data.py` owns loading and alias
  resolution. Crystal-bow arrows, Ascension bolt graphics and Eclipse
  atlatl ammo now use these same records. Dart, normal and Ascension
  lookup boundaries are intentionally unchanged.
- `weapon-profiles.json`: 58 existing item profile rows, 14 interface
  profiles and 10 reusable shot descriptions. The data supplies reach,
  attack speed, attack-animation overrides, launch sound, defence type,
  damage source, bolt proc chance multiplier and projectile/timing
  parameters to `api/combat/weapon_profile.py`. Existing engine
  projectile presets remain referenced by name, not copied. Dark
  bow's two shots and single-arrow sound, and King's Barrage's special
  shot profile, keep their original values. The latter's old data-only
  item file is no longer needed.

TSPS reference: `189997cfebbc4fb77bbbb58ede30253942d258b1`.
`game/content/combat/ranged/RangedData.ts` owns
`Ammunition.getFor` and `RangedWeapon.getFor`;
`CombatFactory.getMethod` resolves these before selecting the combat
method. `method/impl/RangedCombatMethod.ts` resolves the weapon/ammunition
and reads `WeaponProfiles.ranged` for shot count and projectile timing.
In Python_RS, `combat_pvn.swing_ranged` still selects ammo slot,
validates ammo, resolves the profile, resolves graphics, starts the
animation and flight, then rolls hits and pays for ammo in the same
execution order. The profile resolver still uses item, interface and
registered projectile type in that order. Reach retains item override,
cache param, interface default precedence; animation retains item
profile, imported item override, interface profile, then fight style.
These files extract the existing port, not a new TSPS import.

The 95 normal-ammo overlaps with the older fallback catalogue are
intentional: 81 agree on travel/launch values and 14 dragon bolt rows
differ. Equipment still prefers Ascension and registered ammo, then
legacy symbols. The raw legacy data and its separate compatibility
lookup remain intact until removal is independently justified.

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
