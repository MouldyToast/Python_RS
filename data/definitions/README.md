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

## Remaining consolidation

Audit weapon-specific static parameters (including blowpipe and Ava's
recovery data), other NPC combat definitions, and the remaining legacy
fallback tables. Check each field's active callers and precedence
before retiring records; keep executable combat behaviour in the
corresponding modules.
