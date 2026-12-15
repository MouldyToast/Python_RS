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

## Remaining consolidation

Special attack definitions/FX and weapon/item-specific behavior have not
been changed by this move. Audit their source, consumer and ownership
before extracting static records; retain executable combat behavior in
the corresponding modules.
