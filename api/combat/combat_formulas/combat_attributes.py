"""
combat_attributes.py — NPC, spell/staff, and ranged combat attribute
enums and collectors (Merge 5 of the combat file consolidation;
formerly combat_npc_attributes.py + combat_spell_attributes.py +
combat_ranged_attributes.py, Phase 6 of the magic port).

Mirrors OpenRune api/combat/combat-formulas
attributes/{CombatNpcAttributes, CombatSpellAttributes,
CombatStaffAttributes, CombatRangedAttributes}.kt and
attributes/collector/{CombatNpcAttributeCollector,
CombatMagicAttributeCollector, CombatRangedAttributeCollector}.kt.

Adaptation notes (engine differences, per the porting conventions):
- Collectors return a plain set of enum members (Kotlin EnumSet);
  ``X in attributes`` reads identically at every consumer.
- ``random`` is an explicit parameter like the Kotlin — pass Python's
  ``random`` module; tests inject a seeded/fake one.
  GameRandom.randomBoolean(n) == ``random.randrange(n) == 0``.
- NPC collect() takes the NPC's cache EntityDef (dump.npc) — the
  Kotlin NpcServerType. Callers resolve it via npc.defn (set at spawn)
  or entity_defs.npcs.get(type_id); None is tolerated (no attributes
  beyond hp/slayer collect).
- Most trigger params are OpenRune server overlays absent from
  vanilla dump.npc (ids >= 65392 below); EntityDef.param_int reads 0
  for absent params so those attributes simply never collect until the
  defs are augmented — full-port-costs-nothing rule. Vanilla params
  that DO carry cache data: draconic=190 (the param_190=1 dragonfire
  flag), golem=1178, kalphite=1353.
- elemental_weakness_type uses param-or-None (Kotlin paramOrNull):
  weakness ids start at wind=0, so an absent param must NOT read as a
  wind weakness.
- slayer_task: rsprox has no slayer state; callers pass False (the
  isSlayerTask helper in pvn_magic_accuracy is stubbed accordingly).
- Wilderness attribute: OpenRune carries a TODO for the area check
  too — omitted here, enum member kept for the formulas that read it.
- rsprox has no skull-icon system: the ForinthrySurge trigger
  (isForinthrySurgeSkull) can never collect — stubbed False with the
  check left in place for when skulls land.
- Prayer/buff varbits are vanilla ids from osrs-dumps varbit.sym; an
  unset varbit reads 0 through session.varps.get_varbit, so absent
  systems (Mark of Darkness, Charge) simply never collect —
  full-port-costs-nothing rule.
- Spell classification reuses the MagicSpellChecks port living in
  combat_commons (is_wind_spell etc., keyed by MagicSpell.obj).
- Chinchompa fuse detection requires the weapon's cache category;
  rsprox carries ``weapon_fx.category`` which is "Chinchompas" for all
  three chin variants — matching OpenRune's
  ``isCategoryType("category.chinchompa")``.
- CorpBaneWeapon: omitted from the ranged collector for now — no corp
  content; enum member kept for the max-hit operations (the
  modifyPostSpec Corp reduction reads its absence).
"""

__all__ = [
    "CombatMagicAttributeCollector",
    "CombatNpcAttributeCollector",
    "CombatNpcAttributes",
    "CombatRangedAttributeCollector",
    "CombatRangedAttributes",
    "CombatSpellAttributes",
    "CombatStaffAttributes",
]

from enum import Enum, auto

from api.combat.combat_weapon.combat_equipment import (
    WEARPOS_FRONT, WEARPOS_HANDS, WEARPOS_HAT, WEARPOS_LEFTHAND,
    WEARPOS_LEGS, WEARPOS_RIGHTHAND, WEARPOS_RING, WEARPOS_TORSO,
)
from api.combat.combat_commons import (
    Spellbook,
    is_bind_spell, is_bolt_spell, is_demonbane_spell, is_earth_spell,
    is_fire_spell, is_god_spell, is_water_spell, is_wind_spell,
)
from api.player.worn.equipment_checks import (
    is_ahrim_set, is_crystal_body, is_crystal_bow, is_crystal_helm,
    is_crystal_legs, is_dragon_hunter_crossbow, is_smoke_staff,
    is_tumekens_shadow, is_twisted_bow,
)


# ===========================================================================
# Shared helpers / constants (deduplicated across the three sources)
# ===========================================================================

def _item_id(item):
    return item[0] if item is not None else None


# --- gear obj ids shared by the spell/staff and ranged collectors
# (osrs-dumps symbols/obj.sym) ----------------------------------------------

_AMULET_OF_AVARICE = 22557      # wild_cave_amulet
_SALVE_AMULET_EI = 12018        # nzone_salve_amulet_e (salve (ei))
_SALVE_AMULET_I = 12017         # nzone_salve_amulet (salve (i))

# Item cache params (OpenRune param.rscm; OpenRune server overlays —
# vanilla cache reads 0 via EquipmentDefs.param, graceful-absence rule):
_PARAM_SLAYER_HELM_IMBUED = 65427
_PARAM_BLACKMASK_IMBUED = 65453


# ===========================================================================
# NPC attributes (formerly combat_npc_attributes.py)
# ===========================================================================

class CombatNpcAttributes(Enum):
    SlayerTask = auto()
    Wilderness = auto()
    Revenant = auto()
    Undead = auto()
    Demon = auto()
    Draconic = auto()
    Kalphite = auto()
    Golem = auto()
    Leafy = auto()
    Rat = auto()
    DemonbaneResistance = auto()
    Size2 = auto()
    Size3 = auto()
    Size4 = auto()
    Size5OrMore = auto()
    Shade = auto()
    Vampyre = auto()
    TormentedDemonUnshielded = auto()
    CorporealBeast = auto()
    Xerician = auto()
    Amascut = auto()
    QuarterHealth = auto()
    WindWeakness = auto()
    WaterWeakness = auto()
    EarthWeakness = auto()
    FireWeakness = auto()


# NPC cache params (OpenRune param.rscm ids; "overlay" = OpenRune
# server-side custom param, absent from vanilla dump.npc):
PARAM_DRACONIC = 190                    # vanilla (dragonfire flag)
PARAM_GOLEM = 1178                      # vanilla
PARAM_KALPHITE = 1353                   # vanilla
PARAM_AMASCUTNPC = 65392                # overlay
PARAM_ELEMENTAL_WEAKNESS_TYPE = 65404   # overlay
PARAM_ELEMENTAL_WEAKNESS_PERCENT = 65405  # overlay
PARAM_TD_SHIELD_ACTIVE = 65423          # overlay
PARAM_TORMENTED_DEMON = 65424           # overlay
PARAM_SHADE = 65425                     # overlay
PARAM_DEMONBANE_RESISTANT = 65426       # overlay
PARAM_LEAFY = 65430                     # overlay
PARAM_RAT = 65431                       # overlay
PARAM_DEMON = 65432                     # overlay
PARAM_REVENANT = 65433                  # overlay
PARAM_UNDEAD = 65434                    # overlay
PARAM_XERICIAN = 65393                  # overlay

# constants.elemental_weakness_* (OpenRune Constants.kt):
ELEMENTAL_WEAKNESS_WIND = 0
ELEMENTAL_WEAKNESS_WATER = 1
ELEMENTAL_WEAKNESS_EARTH = 2
ELEMENTAL_WEAKNESS_FIRE = 3

_WEAKNESS_ATTRIBUTE = {
    ELEMENTAL_WEAKNESS_WIND: CombatNpcAttributes.WindWeakness,
    ELEMENTAL_WEAKNESS_WATER: CombatNpcAttributes.WaterWeakness,
    ELEMENTAL_WEAKNESS_EARTH: CombatNpcAttributes.EarthWeakness,
    ELEMENTAL_WEAKNESS_FIRE: CombatNpcAttributes.FireWeakness,
}

# type.isCategoryType("category.vampyres"): the empirical vanilla
# vampyre category is 1454 (all 12 vyrewatch_elite_* / sentinel
# variants in dump.npc carry category=category_1454; OpenRune's
# category.rscm assigns its own custom id 408 server-side). The
# attribute is collected for parity but is not consumed by any magic
# formula (OpenRune's Efaritay/silver mods carry a TODO there too).
_CATEGORY_VAMPYRES = "category_1454"

_CORP_BEAST_SYM = "corp_beast"          # npc id 319


def _param_or_none(npc_def, param_id):
    """Kotlin paramOrNull — None when the param is absent (vs
    param_int's 0 default, which would alias wind weakness)."""
    if npc_def is None:
        return None
    raw = npc_def.params.get(f"param_{param_id}")
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


class CombatNpcAttributeCollector:
    def collect(self, npc_def, curr_hp, max_hp, slayer_task,
                in_toa=False):
        attributes = set()

        if in_toa:
            attributes.add(CombatNpcAttributes.Amascut)

        if curr_hp < max_hp // 4:
            attributes.add(CombatNpcAttributes.QuarterHealth)

        if slayer_task:
            attributes.add(CombatNpcAttributes.SlayerTask)

        # OpenRune TODO(combat): "In wilderness" area check — omitted.

        if npc_def is None:
            return attributes

        size = npc_def.get_int("size", 1)
        if size == 2:
            attributes.add(CombatNpcAttributes.Size2)
        elif size == 3:
            attributes.add(CombatNpcAttributes.Size3)
        elif size == 4:
            attributes.add(CombatNpcAttributes.Size4)
        elif size >= 5:
            attributes.add(CombatNpcAttributes.Size5OrMore)

        weakness = _WEAKNESS_ATTRIBUTE.get(
            _param_or_none(npc_def, PARAM_ELEMENTAL_WEAKNESS_TYPE))
        if weakness is not None:
            attributes.add(weakness)

        param = npc_def.param_int
        if param(PARAM_REVENANT) != 0:
            attributes.add(CombatNpcAttributes.Revenant)
        if param(PARAM_UNDEAD) != 0:
            attributes.add(CombatNpcAttributes.Undead)
        if param(PARAM_DEMON) != 0:
            attributes.add(CombatNpcAttributes.Demon)
        if param(PARAM_DEMONBANE_RESISTANT) != 0:
            attributes.add(CombatNpcAttributes.DemonbaneResistance)
        if param(PARAM_DRACONIC) != 0:
            attributes.add(CombatNpcAttributes.Draconic)
        if param(PARAM_KALPHITE) != 0:
            attributes.add(CombatNpcAttributes.Kalphite)
        if param(PARAM_GOLEM) != 0:
            attributes.add(CombatNpcAttributes.Golem)
        if param(PARAM_LEAFY) != 0:
            attributes.add(CombatNpcAttributes.Leafy)
        if param(PARAM_RAT) != 0:
            attributes.add(CombatNpcAttributes.Rat)
        if param(PARAM_SHADE) != 0:
            attributes.add(CombatNpcAttributes.Shade)

        if npc_def.category == _CATEGORY_VAMPYRES:
            attributes.add(CombatNpcAttributes.Vampyre)

        if (param(PARAM_TORMENTED_DEMON) != 0
                and not param(PARAM_TD_SHIELD_ACTIVE)):
            attributes.add(CombatNpcAttributes.TormentedDemonUnshielded)

        if npc_def.sym_name == _CORP_BEAST_SYM:
            attributes.add(CombatNpcAttributes.CorporealBeast)

        if param(PARAM_XERICIAN) != 0:
            attributes.add(CombatNpcAttributes.Xerician)

        if param(PARAM_AMASCUTNPC) != 0:
            attributes.add(CombatNpcAttributes.Amascut)

        return attributes


# ===========================================================================
# Spell / staff attributes (formerly combat_spell_attributes.py)
# ===========================================================================

class CombatSpellAttributes(Enum):
    StandardBook = auto()
    WindSpell = auto()
    WaterSpell = auto()
    EarthSpell = auto()
    FireSpell = auto()
    BindSpell = auto()
    MagicDart = auto()
    SlayerStaffE = auto()
    ChaosGauntlets = auto()
    BoltSpell = auto()
    ChargeSpell = auto()
    SmokeStaff = auto()
    SalveAmuletI = auto()
    SalveAmuletEi = auto()
    AmuletOfAvarice = auto()
    ForinthrySurge = auto()
    BlackMaskI = auto()
    DragonHunterWand = auto()
    DragonHunterLance = auto()
    DragonHunterCrossbow = auto()
    RevenantWeapon = auto()
    WaterTome = auto()
    EarthTome = auto()
    FireTome = auto()
    SunfireRunePassive = auto()
    EfaritaysAid = auto()
    MarkOfDarkness = auto()
    Demonbane = auto()
    PurgingStaff = auto()
    AhrimPassive = auto()
    BrimstonePassive = auto()


class CombatStaffAttributes(Enum):
    SalveAmuletI = auto()
    SalveAmuletEi = auto()
    AmuletOfAvarice = auto()
    ForinthrySurge = auto()
    BlackMaskI = auto()
    TumekensShadow = auto()
    RevenantWeapon = auto()
    BrimstonePassive = auto()


# --- magic gear obj ids (osrs-dumps symbols/obj.sym) -----------------------

_MAGIC_DART = 4176              # 50_magic_dart (spell obj)
_DAMNED_AMULET = 12851          # damned_amulet (Amulet of the damned)
_BRIMSTONE_RING = 22975         # brimstone_ring
_VAMPYRE_RING = 21140           # vampyre_ring (Efaritay's aid)
_SLAYER_STAFF_E = 21255         # slayer_staff_enchanted
_CHAOS_GAUNTLETS = 777          # gauntlets_of_chaos
_DRAGON_HUNTER_WAND = 30070     # dragonhunter_wand
_DRAGON_HUNTER_LANCE = 22978    # dragonhunter_lance
_PURGING_STAFF = 29594          # purging_staff
_TOME_OF_WATER = 25574          # tome_of_water
_TOME_OF_EARTH = 30064          # tome_of_earth
_TOME_OF_FIRE = 20714           # tome_of_fire

_REVENANT_WEAPONS = frozenset({
    27665,  # wild_cave_accursed_charged (Accursed sceptre)
    27679,  # wild_cave_accursed_charged_recol
    22555,  # wild_cave_sceptre_charged (Viggora's chainmace family)
    27788,  # wild_cave_sceptre_charged_recol
})

# Buff varbits (osrs-dumps symbols/varbit.sym — vanilla):
_VARBIT_MARK_OF_DARKNESS = 12406    # buff_mark_of_darkness_disabled
_VARBIT_CHARGE_SPELL = 12356        # buff_charge_spell_disabled


class CombatMagicAttributeCollector:
    """CombatMagicAttributeCollector.kt. `equipment` = EquipmentDefs
    (for the imbued-black-mask item params); gear identity checks read
    session.worn directly."""

    def __init__(self, equipment):
        self.equipment = equipment

    # -- spellCollect -------------------------------------------------------
    def spell_collect(self, session, spell_obj, spellbook, used_sunfire,
                      random):
        attributes = set()

        if spellbook is Spellbook.Standard:
            attributes.add(CombatSpellAttributes.StandardBook)

        if is_wind_spell(spell_obj):
            attributes.add(CombatSpellAttributes.WindSpell)
        elif is_water_spell(spell_obj):
            attributes.add(CombatSpellAttributes.WaterSpell)
        elif is_earth_spell(spell_obj):
            attributes.add(CombatSpellAttributes.EarthSpell)
        elif is_fire_spell(spell_obj):
            attributes.add(CombatSpellAttributes.FireSpell)
        elif is_bind_spell(spell_obj):
            attributes.add(CombatSpellAttributes.BindSpell)
        elif spell_obj == _MAGIC_DART:
            attributes.add(CombatSpellAttributes.MagicDart)

        helm = session.worn[WEARPOS_HAT]
        body = session.worn[WEARPOS_TORSO]
        legs = session.worn[WEARPOS_LEGS]
        weapon = session.worn[WEARPOS_RIGHTHAND]
        amulet = session.worn[WEARPOS_FRONT]

        has_improved_ahrim_passive = (
            is_ahrim_set(helm, body, legs, weapon)
            and _item_id(amulet) == _DAMNED_AMULET)
        if has_improved_ahrim_passive and random.randrange(4) == 0:
            attributes.add(CombatSpellAttributes.AhrimPassive)

        ring = session.worn[WEARPOS_RING]
        if _item_id(ring) == _BRIMSTONE_RING and random.randrange(4) == 0:
            attributes.add(CombatSpellAttributes.BrimstonePassive)

        if session.varps.get_varbit(_VARBIT_MARK_OF_DARKNESS) == 1:
            attributes.add(CombatSpellAttributes.MarkOfDarkness)

        if _item_id(weapon) == _SLAYER_STAFF_E:
            attributes.add(CombatSpellAttributes.SlayerStaffE)

        gloves = session.worn[WEARPOS_HANDS]
        if _item_id(gloves) == _CHAOS_GAUNTLETS:
            attributes.add(CombatSpellAttributes.ChaosGauntlets)

        if is_bolt_spell(spell_obj):
            attributes.add(CombatSpellAttributes.BoltSpell)

        charge_buff_cooldown = session.varps.get_varbit(_VARBIT_CHARGE_SPELL)
        if is_god_spell(spell_obj) and charge_buff_cooldown > 0:
            attributes.add(CombatSpellAttributes.ChargeSpell)

        if is_demonbane_spell(spell_obj):
            attributes.add(CombatSpellAttributes.Demonbane)

        if is_smoke_staff(weapon):
            attributes.add(CombatSpellAttributes.SmokeStaff)

        if self._is_forinthry_surge_skull(session):
            attributes.add(CombatSpellAttributes.ForinthrySurge)

        self._collect_amulet(amulet, attributes, CombatSpellAttributes)

        if self._has_imbued_black_mask(helm):
            attributes.add(CombatSpellAttributes.BlackMaskI)

        weapon_id = _item_id(weapon)
        if weapon_id == _DRAGON_HUNTER_WAND:
            attributes.add(CombatSpellAttributes.DragonHunterWand)
        elif weapon_id == _DRAGON_HUNTER_LANCE:
            attributes.add(CombatSpellAttributes.DragonHunterLance)
        elif is_dragon_hunter_crossbow(weapon):
            attributes.add(CombatSpellAttributes.DragonHunterCrossbow)
        elif weapon_id in _REVENANT_WEAPONS:
            attributes.add(CombatSpellAttributes.RevenantWeapon)
        elif weapon_id == _PURGING_STAFF:
            attributes.add(CombatSpellAttributes.PurgingStaff)

        shield_id = _item_id(session.worn[WEARPOS_LEFTHAND])
        if shield_id == _TOME_OF_WATER:
            attributes.add(CombatSpellAttributes.WaterTome)
        elif shield_id == _TOME_OF_EARTH:
            attributes.add(CombatSpellAttributes.EarthTome)
        elif shield_id == _TOME_OF_FIRE:
            attributes.add(CombatSpellAttributes.FireTome)

        if is_fire_spell(spell_obj) and used_sunfire:
            attributes.add(CombatSpellAttributes.SunfireRunePassive)

        if _item_id(ring) == _VAMPYRE_RING:
            attributes.add(CombatSpellAttributes.EfaritaysAid)

        return attributes

    # -- staffCollect -------------------------------------------------------
    def staff_collect(self, session, random):
        attributes = set()

        ring = session.worn[WEARPOS_RING]
        if _item_id(ring) == _BRIMSTONE_RING and random.randrange(4) == 0:
            attributes.add(CombatStaffAttributes.BrimstonePassive)

        if self._is_forinthry_surge_skull(session):
            attributes.add(CombatStaffAttributes.ForinthrySurge)

        amulet = session.worn[WEARPOS_FRONT]
        self._collect_amulet(amulet, attributes, CombatStaffAttributes)

        helm = session.worn[WEARPOS_HAT]
        if self._has_imbued_black_mask(helm):
            attributes.add(CombatStaffAttributes.BlackMaskI)

        weapon = session.worn[WEARPOS_RIGHTHAND]
        if is_tumekens_shadow(weapon):
            attributes.add(CombatStaffAttributes.TumekensShadow)
        elif _item_id(weapon) in _REVENANT_WEAPONS:
            attributes.add(CombatStaffAttributes.RevenantWeapon)

        return attributes

    # -- shared helpers -----------------------------------------------------
    @staticmethod
    def _collect_amulet(amulet, attributes, enum_cls):
        """Avarice > Salve(ei) > Salve(i) — mutually exclusive chain,
        identical for spell and staff collectors."""
        amulet_id = _item_id(amulet)
        if amulet_id == _AMULET_OF_AVARICE:
            attributes.add(enum_cls.AmuletOfAvarice)
        elif amulet_id == _SALVE_AMULET_EI:
            attributes.add(enum_cls.SalveAmuletEi)
        elif amulet_id == _SALVE_AMULET_I:
            attributes.add(enum_cls.SalveAmuletI)

    def _has_imbued_black_mask(self, helm):
        """ItemServerType.hasImbuedBlackMaskAttribute — item params
        blackmask_imbued / slayer_helm_imbued (OpenRune server overlays;
        vanilla cache reads 0, so this collects only if the obj defs
        are augmented)."""
        helm_id = _item_id(helm)
        if helm_id is None:
            return False
        return (self.equipment.param(helm_id, _PARAM_BLACKMASK_IMBUED) != 0
                or self.equipment.param(helm_id, _PARAM_SLAYER_HELM_IMBUED)
                != 0)

    @staticmethod
    def _is_forinthry_surge_skull(session):
        """constants.isForinthrySurgeSkull(player.skullIcon) — rsprox
        has no skull-icon state; always False until skulls land."""
        return False


# ===========================================================================
# Ranged attributes (formerly combat_ranged_attributes.py)
# ===========================================================================

class CombatRangedAttributes(Enum):
    Heavy = auto()
    ShortFuse = auto()
    MediumFuse = auto()
    LongFuse = auto()
    CrystalBow = auto()
    CrystalHelm = auto()
    CrystalLegs = auto()
    CrystalBody = auto()
    RevenantWeapon = auto()
    DragonHunterCrossbow = auto()
    ScorchingBow = auto()
    AmuletOfAvarice = auto()
    ForinthrySurge = auto()
    SalveAmuletI = auto()
    SalveAmuletEi = auto()
    BlackMaskI = auto()
    TwistedBow = auto()
    RatBoneWeapon = auto()
    CorpBaneWeapon = auto()


# --- ranged gear obj ids (osrs-dumps symbols/obj.sym) ---

_RAT_BONE_BOW = 28794           # rat_bone_bow
_SCORCHING_BOW = 29591          # scorching_bow

_REVENANT_RANGED_WEAPONS = frozenset({
    22550,  # wild_cave_bow_charged (Craw's bow)
    27655,  # wild_cave_webweaver_charged (Webweaver bow)
})


class CombatRangedAttributeCollector:
    """CombatRangedAttributeCollector.kt — collects the set of active
    ranged modifier flags from the player's worn equipment and the
    current attack type/style.

    ``equipment`` = the combat system's equipment accessor (for
    weapon_fx lookup and imbued-black-mask item params)."""

    def __init__(self, equipment):
        self.equipment = equipment

    def collect(self, session, attack_type, attack_style):
        """attack_type: "light"/"standard"/"heavy"/None (from the
        weapon stance); attack_style: "accurate"/"rapid"/"longrange".
        Both come from the ranged swing — matching OpenRune's
        RangedAttackType/RangedAttackStyle enums."""
        attributes = set()

        if attack_type == "heavy":
            attributes.add(CombatRangedAttributes.Heavy)

        weapon = session.worn[WEARPOS_RIGHTHAND]
        wid = _item_id(weapon)

        # Chinchompa fuse (OpenRune: isCategoryType("category.chinchompa"))
        fx = self.equipment.weapon_fx(wid) if wid is not None else None
        if fx is not None and fx.category == "Chinchompas":
            fuse = {
                "accurate": CombatRangedAttributes.ShortFuse,
                "rapid": CombatRangedAttributes.MediumFuse,
                "longrange": CombatRangedAttributes.LongFuse,
            }.get(attack_style)
            if fuse is not None:
                attributes.add(fuse)

        # Crystal bow / Bow of Faerdhinen
        if is_crystal_bow(weapon):
            attributes.add(CombatRangedAttributes.CrystalBow)

        helm = session.worn[WEARPOS_HAT]
        if is_crystal_helm(helm):
            attributes.add(CombatRangedAttributes.CrystalHelm)

        body = session.worn[WEARPOS_TORSO]
        if is_crystal_body(body):
            attributes.add(CombatRangedAttributes.CrystalBody)

        legs = session.worn[WEARPOS_LEGS]
        if is_crystal_legs(legs):
            attributes.add(CombatRangedAttributes.CrystalLegs)

        # Forinthry Surge skull — rsprox has no skull system; False
        if self._is_forinthry_surge_skull(session):
            attributes.add(CombatRangedAttributes.ForinthrySurge)

        # Amulet chain (Avarice > Salve(ei) > Salve(i) — mutually exclusive)
        amulet_id = _item_id(session.worn[WEARPOS_FRONT])
        if amulet_id == _AMULET_OF_AVARICE:
            attributes.add(CombatRangedAttributes.AmuletOfAvarice)
        elif amulet_id == _SALVE_AMULET_EI:
            attributes.add(CombatRangedAttributes.SalveAmuletEi)
        elif amulet_id == _SALVE_AMULET_I:
            attributes.add(CombatRangedAttributes.SalveAmuletI)

        # Imbued black mask / slayer helm (i) — item param check
        if self._has_imbued_black_mask(helm):
            attributes.add(CombatRangedAttributes.BlackMaskI)

        # Weapon-specific passives (mutually exclusive per OpenRune when-chain)
        if is_twisted_bow(weapon):
            attributes.add(CombatRangedAttributes.TwistedBow)
        elif _item_id(weapon) in _REVENANT_RANGED_WEAPONS:
            attributes.add(CombatRangedAttributes.RevenantWeapon)
        elif is_dragon_hunter_crossbow(weapon):
            attributes.add(CombatRangedAttributes.DragonHunterCrossbow)
        elif wid == _SCORCHING_BOW:
            attributes.add(CombatRangedAttributes.ScorchingBow)
        elif wid == _RAT_BONE_BOW:
            attributes.add(CombatRangedAttributes.RatBoneWeapon)

        return attributes

    def _has_imbued_black_mask(self, helm):
        """ItemServerType.hasImbuedBlackMaskAttribute — same as magic
        collector."""
        helm_id = _item_id(helm)
        if helm_id is None:
            return False
        return (self.equipment.param(helm_id, _PARAM_BLACKMASK_IMBUED) != 0
                or self.equipment.param(helm_id, _PARAM_SLAYER_HELM_IMBUED)
                != 0)

    @staticmethod
    def _is_forinthry_surge_skull(session):
        """rsprox has no skull-icon state — always False."""
        return False
