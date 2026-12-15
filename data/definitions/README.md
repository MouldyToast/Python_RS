# Shared gameplay definitions (revision 243 / cache 2796)

Shared definitions belong here rather than in individual combat plugins.
Item and NPC data can also be used by equipment, player appearance, the
network encoders and other systems. Combat-specific behaviour belongs in
the relevant combat modules, not in the definition files.

## Item gameplay

- `tsps_weapon_attacks.json` and `tsps_weapon_stances.json`: validated
  TSPS imports, with original import metadata and importer checks.
- `item-gameplay-legacy.json`: existing Python_RS equipment fallback data,
  **not** another TSPS import. It consolidates the former
  `weapon_attack_data.py`, `ammo_projectile_data.py`, `bas_anim_data.py`
  and `defend_anim_data.py` tables into 1,525 item records, indexed by ID
  and dump symbol through `api/parsers/item_gameplay_definitions.py`.
  All 175 duplicated legacy special-ammo records now use these same rows;
  33 rows carry the former special table's `doubleLaunchGraphic` field.

The catalogue retains all raw values including -1 sentinels. A record's
`weaponFx.blockAnim` is distinct from its top-level `blockAnim`: the old
weapon FX and equipped-item defence resolvers used independent inputs.
`baseAnimations` is ordered ready, turn, forward, backward, left, right,
run. The resolver determines when to fill gaps from defaults. Missing
fields mean there was no corresponding legacy entry.

TSPS reference: `80200dc6603bd6290ab834d4b818394429abaaea` (main at the time of this change).
`server/data/definitions/item-gameplay.json` is consumed by
`game/definition/ItemDefinition.ts`; combat reads item and weapon
profiles through `WeaponProfile.ts` and `Player.getAttackAnim` /
`getBlockAnim`, while appearance is consumed by the player session.
The catalogue follows this separation of shared item data and gameplay
consumers; it does not claim that legacy Python_RS records are TSPS
records or that their schemas are identical.

Python_RS maintains the existing runtime order:

- `EquipmentDefs.weapon_fx` reads legacy raw FX before applying existing
  TSPS interface, ranged, attack speed and block overrides.
- `EquipmentDefs.weapon_attack_animation` uses TSPS resolution first and
  falls back to the existing FX stance.
- `EquipmentDefs.ammo_fx` uses Ascension and imported ammunition first,
  then the legacy entry.
- `resolve_bas` uses imported gender-specific and standard appearance
  sequences before the legacy BAS and default unarmed BAS.
- `resolve_defend_anim` checks offhand then main hand, TSPS block then
  legacy block for each item, finally the unarmed default.

The original legacy records are preserved intentionally, including those
currently superseded by TSPS imports. Coverage and field-by-field
precedence must be checked before removing any of them.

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

## Powered staff definitions

`powered-staves.json` owns the existing built-in casting configuration
for the five families that use `content/items/powered_staff.py`:
Tridents (four ordered recipes), Sanguinesti staff, Warped sceptre, Eye of
Ayak and the Accursed/Thammaron's sceptres. It contains 34 distinct weapon
IDs (30 registered built-in variants and four autocasting sceptre forms)
and 10 resource IDs, charge limits and costs, full-trident variants,
charge storage keys, cast animations, graphics, sounds, projectile
parameters and simple profile overrides. It references the existing
engine magic projectile preset rather than duplicating it.
`api/parsers/powered_staff_definitions.py` loads the definitions once.
The built-in staff profiles stay distinct from the generic item combat
interface/appearance profiles.

TSPS reference: `189997cfebbc4fb77bbbb58ede30253942d258b1`.
`server/plugins/items/Trident.plugin.js`, `SanguinestiStaff.plugin.js`,
`WarpedSceptre.plugin.js`, `EyeOfAyak.plugin.js` and
`AccursedSceptre.plugin.js` call `PoweredStaff.js:definePoweredStaff`
and register their resolvers with PluginManager.
`game/content/combat/CombatFactory.ts:getMethod` consults the registered
resolvers after an explicit spell click; `PoweredStaff.js:resolve`
selects the staff's built-in method. Its `canAttack/start/hits` consume
the charge and spell profile, `spellFor` supplies the cast visuals, and
`attackSpeed/attackDistance` use the configured speed and range.
Weapon-specific callbacks retain ownership of the landed-hit effects
and item operations.

Python_RS still registers the same handlers through each item plugin
and WeaponRepository. `combat_pvn._player_attack_mode` reads the
registered staff's range before autocast; `attack_magic_staff` dispatches
to the registered MagicWeapon. `PoweredStaff.attack` validates and
consumes the charge, sets delay, sends the cast, rolls accuracy and
damage and queues the landed hit in the original order. Derived full
trident/refillable mapping order, autocasting sceptre exclusion, last
charge retain/swap, metadata, resource restriction, refunds, special
dispatch, and weapon-specific formulas/callbacks are unchanged.

The catalogue is an extraction of the current Python_RS port, not an
import of newer TSPS behavior. The 5,794-record before/after snapshot
matched all 30 built-in weapon handlers, 210 keyed and eight unbound
event registrations, profile values, damage bases, projectile timing
and charge/metadata conversions. All item, sequence, spot-animation
and synth references resolve in the revision-243 dump and packed cache
2796 indexes.

## Remaining consolidation

Audit the separate Tumeken's shadow and Zorya's tome casts and other
weapon-specific static parameters, NPC combat definitions, and the
remaining legacy fallback tables. Check each field's active callers
and precedence before retiring records; keep executable combat behaviour
in the corresponding modules.
