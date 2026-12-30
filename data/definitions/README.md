# Shared gameplay definitions (revision 243 / cache 2796)

Shared definitions belong here rather than in individual combat plugins.
Item and NPC data can also be used by equipment, player appearance, the
network encoders and other systems. Combat-specific behaviour belongs in
the relevant combat modules, not in the definition files.

See the [combat plan](../../docs/plans/combat.md) for special attack migration,
data discrepancies, NPC review and live verification. Historical comparisons
are [recorded separately](../../docs/evidence/combat-definitions.md).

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

### Attack animation and sound resolution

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

### Weapon categories, attack speed and reach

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

All five importers use TSPS `083efe0615f4aea3bfe443362b3546dd647bd43d`.
The checks resolve 1,847 stances, 2,225 blocks and 1,245 weapons across 53
interfaces. Of 1,975 right-hand candidates, 75 failed name checks and 53
lacked rows. The default movement or block remains meaningful for unmatched
equipment. Positive offhands take precedence even when the weapon has a block.
Insect nets use spear styles and turn 821 in both directions. Powered staff
magic children 0, 1 and 3 have no generic swing.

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

### Selection and payment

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
