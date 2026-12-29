# Combat migration and verification

Revision 243 · cache 2796. [Current ownership](../../data/definitions/README.md)
covers registration and attack selection. The [skills plan](Python_RS-Skills-Refactor.md)
owns S13–S14 and E1–E5 XP and kill credit. Keep special payment, equipment
effects and NPC definitions here.

## Payment and lifecycle

**Next — compare activation and payment before resuming Division.** Start at
[try_spec_attack](../../content/combat/spec_attacks.py). Trace explicit casts,
[registry](../../api/combat/combat_weapon/special_attack_registry.py) lookup,
`special_attack_adjust_cost`, varp 300, method validation, roll and landing.
Compare OpenRune `SpecialAttackEnergy`, modifiers and player operations at
the [project pin](../../AGENTS.md#setup-and-reference) with TSPS
`CombatSpecial` and `CombatFactory.getMethod` at
`f7168ddd02c117c199902964804a7b9fae6e1679`. Record timing differences
between registered and legacy methods, including insufficient energy,
ammunition or charges, rejection, armed state and interrupted attacks.

- Review existing plugin and hook ownership of NPC aggression, player
  death, hit effects and timers before moving equivalent callers. Keep
  discovery and kill hooks. Verify drops, pets, suppression and relocated
  Zulrah loot once. Respect the project constraints on new frameworks.
- [Death Charge](../../content/skills/magic/death_charge.py) reads
  `last_combat_pvp` but only a test sets it. Resolve the live producer and
  scroll unlock separately. Check normal and upgraded casts, 100-tick
  cooldown, 15% restoration and cap in game.

## Phase D specials

The combined baseline is 88 profiles and 263 equipped IDs. Eleven profiles
and 31 IDs have migrated. Nine custom methods still use the adapter among
77 legacy profiles and 232 IDs. Preserve nine animation overrides and four
Sweep colour sets until their replacement is proven.

1. [Division](../../content/combat/specials/tonalztics_of_ralos.py) already
   supplies hooks. Compare the TSPS Tonalztics special and item plugins,
   [charge owner](../../content/items/tonalztics_of_ralos.py) and
   `swing_ranged`. Verify 28919 (10916/2726), 28922 (10914/2725), cost
   500 tenths, 1.5 accuracy, damage reduction, charged second splat,
   projected defence, impact 2731 and effective Magic divided by eight
   per positive splat. Test final fired form, refund, empty charges, manual
   spell priority, miss, zero, two hits and respawn. Migrate in place only
   after establishing the payment point. Remove the two JSON registrations,
   profile and old adapter use together. Expect 76 profiles and 230 IDs left.
2. Review Dragon warhammer, dagger, claws, Saradomin, Bandos and Zamorak
   godswords, Osmumten’s fang and Soulreaper axe, then generic families.
   Preserve passive effects, persistence, shield precedence, ammo, charges,
   projectile timing, healing, drains and callbacks. Check Sweep direction,
   large targets and the unverified corrupted halberd colour.
3. Compare equipped aliases by cache name, model, slot and category. Check
   per-item overrides, other plugins and dynamic costs before changing values.
   Exclude notes and placeholders from new equipped registrations.

Phase D comparison against TSPS `d23a56ae564b13b01c608516611040adcc9c2306`
covered the 94 registrations loaded by `server/plugins/combat/SpecialAttacks.plugin.js`.
Of the original 263 Python registrations, 186 matched direct item IDs
and 24 more matched potential LMS aliases by name, model, slot and category.
The remaining 53 need review against other plugins and item aliases.
Four energy discrepancies remain for separate handler review (Python to
TSPS in tenths of a percent) — 22634 (250 to 500), 29577 and 33200
(300 to 350), and 33255 (5 to 0). None belong to the 11 migrated methods.

## Equipment and live checks

- Keep [import controls](../evidence/combat-definitions.md) separate from
  live support. Recheck remaining static parameters by item, style, target,
  wear requirements, speed, reach, clipping, moving pursuit, projectile,
  sound and effect recipients. Keep the validated profile and style order.
  Check mixed Void, pristine Barrows, Virtus spell display, Ava placeholders,
  powered casts, Craw’s and Webweaver charging without assuming parity.
- Verify Obligator and Zorya’s tome (34725/34727) turns at rest and after
  movement. Check both cast appearances, final charge, Flow hit, miss,
  refresh, switch and expiry. Verify Eclipse 6/8 and charged Tonalztics
  7/9 Rapid/Longrange boundaries, crossbow selection and Venator bounce
  timing in game. Existing handlers cover the base paths.
- Distinguish NPC and PvP timing, Eclipse panel effects, chinchompa area
  damage and fuse accuracy, encounter overrides, account-dependent Drygore
  rules, Rosewood quiver loading and missing Camphor/Ironwood registrations.
  Establish a reference and an actual caller before extending support.

## Phase E NPC definitions

Trace [NpcCombatDefs._build](../../api/npc/combat_npc_defs.py) through
[NPC content loading](../../api/npc/npc_content_loader.py), cache stats,
TOML, authored cards, sequence heuristics and defaults. Compare TSPS
`NpcDefinitionLoader.ts` and monster, variant, sound and immunity data.
Check zero versus absent, bonuses, style, max hit, defences, speed, reach,
hunt distance, respawn, movement and combat sequences, projectiles and
toxins. Keep existing bolt, immunity and ranged imports. Preserve boss
scripts, spawns, drops and [encounter ownership](../../content/bosses/README.md).

Review the generated [269 classification differences](../../content/npcs/_classification_diffs.txt)
as cache heuristic comparisons, [285 spell seeds](../../content/npcs/_inferred_spells.txt)
as hypotheses and [137 unresolved drop rows](../../content/npcs/_unresolved_drops.txt)
against current NPC files, variants and packed item IDs. These are rows,
not confirmed defects. The [skipped list](../../content/npcs/_skipped.txt)
has no data rows. Retire a fallback only after checking all consumers and
documenting exceptions.

## Verification

Compare the combined registry to its parent. Run the five `tools/import_tsps_*.py`
modules with `--tsps ../tsps --check` against the pinned inputs.
Check discovery, duplicates, both clients, failed actions, logout and
same-slot NPC replacement. Follow [project verification](../../AGENTS.md#verification-and-delivery).

```sh
python -m tools.verify tests.test_combat_plugin_boot tests.test_combat_content_discovery tests.test_tonalztics_of_ralos tests.test_special_attack_definitions tests.test_weapon_special_dispatch tests.test_ranged_special_timing tests.test_npc_combat_ownership
```
