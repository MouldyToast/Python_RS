"""
combat_equipment.py — item/weapon definition classes (WeaponFx,
EquipmentDefs), weapon category stances, and equipment UI constants.
"""

__all__ = [
    "BUTTON_OP_EXAMINE",
    "BUTTON_OP_TO_HELD_OP",
    "CATEGORY_CHARGEBOW",
    "CATEGORY_STANCES",
    "CATEGORY_THROWING_WEAPON",
    "CLIENT_ONLY_WEARPOS",
    "DEFAULT_ATTACKRATE",
    "EQUIPMENT_STATS_ENUM_ID",
    "EQUIPMENT_STATS_SLOT_COMPONENTS_FALLBACK",
    "EquipmentDefs",
    "INV_WORN",
    "PARAM_ADDITIVE_RANGED_STRENGTH",
    "PARAM_ATTACKRANGE",
    "PARAM_ATTACKRATE",
    "PARAM_ATTACK_CRUSH",
    "PARAM_ATTACK_MAGIC",
    "PARAM_ATTACK_RANGED",
    "PARAM_ATTACK_SLASH",
    "PARAM_ATTACK_STAB",
    "PARAM_DEATH_DROP",
    "PARAM_DEFENCE_CRUSH",
    "PARAM_DEFENCE_MAGIC",
    "PARAM_DEFENCE_RANGED",
    "PARAM_DEFENCE_SLASH",
    "PARAM_DEFENCE_STAB",
    "PARAM_MAGIC_DAMAGE",
    "PARAM_MAGIC_STRENGTH",
    "PARAM_MELEE_STRENGTH",
    "PARAM_PRAYER_BONUS",
    "PARAM_RANGED_STRENGTH",
    "UNARMED_ANIMS",
    "UNARMED_BLOCK_ANIM",
    "UNARMED_SOUNDS",
    "WEAPON_CATEGORY_IDS",
    "WEAPON_CATEGORY_TEXT",
    "WEARPOS_ARMS",
    "WEARPOS_BACK",
    "WEARPOS_BY_NAME",
    "WEARPOS_FEET",
    "WEARPOS_FRONT",
    "WEARPOS_HANDS",
    "WEARPOS_HAT",
    "WEARPOS_HEAD",
    "WEARPOS_JAW",
    "WEARPOS_LEFTHAND",
    "WEARPOS_LEGS",
    "WEARPOS_QUIVER",
    "WEARPOS_RIGHTHAND",
    "WEARPOS_RING",
    "WEARPOS_TORSO",
    "WORN_CAPACITY",
    "WORN_ENUM_ID",
    "WORN_SLOT_COMPONENTS_FALLBACK",
    "WeaponFx",
    "worn_bonuses",
    "inventory_events_mask",
    "magic_damage_bonus_base",
    "offensive_magic_bonus",
    "offensive_magic_bonus_raw",
]


import logging
from dataclasses import dataclass
from pathlib import Path

from api.player.worn.equipment_checks import (
    is_elite_void_robe, is_elite_void_top, is_tumekens_shadow,
    is_void_gloves, is_void_mage_helm,
)
from api.combat.combat_weapon.ascension_crossbows import ASCENSION_BOLT_PROJECTILES, ASCENSION_CROSSBOWS
from api.combat.combat_weapon.weapon_attack_animations import (
    RangedFightStyle, attack_animation, block_animation, ranged_fight_style,
    weapon_category, weapon_fight_style, weapon_interface,
)
from api.combat.combat_weapon.weapon_attack_data import WEAPON_ATTACK_DATA
from api.combat.combat_weapon.ammo_projectile_data import AMMO_PROJECTILE_DATA
from api.combat.ranged.blowpipe import BlowpipeState, DARTS, PIPES
from api.combat.ranged.crystal_bow import INACTIVE_BOW_OF_FAERDHINEN
from api.combat.ranged.ranged_data import (
    AMMUNITION, EMPTY_CRYSTAL_BOW_COPIES, RANGED_WEAPONS, ROSEWOOD_BLOWPIPE,
    UNREGISTERED_DART_INTERFACES, ammunition_base_id,
)
from api.combat.weapon_profile import ITEM_ATTACK_SPEEDS, ranged_attack_distance
from content.items.zoryas_tome import TOME_IDS, ATTACK_RANGE as TOME_RANGE

logger = logging.getLogger("rsprox.combat")

# --- Wearpos/inventory constants — canonical home (S1 wearpos/bonus
# merge; combat_core re-exports these during the transition) ---

# OSRS worn container (dump.inv):
INV_WORN = 94
WORN_CAPACITY = 14

# Wearpos slots (rsmod engine/game/type/obj/Wearpos.kt):
WEARPOS_HAT = 0
WEARPOS_BACK = 1
WEARPOS_FRONT = 2
WEARPOS_RIGHTHAND = 3
WEARPOS_TORSO = 4
WEARPOS_LEFTHAND = 5
WEARPOS_ARMS = 6
WEARPOS_LEGS = 7
WEARPOS_HEAD = 8
WEARPOS_HANDS = 9
WEARPOS_FEET = 10
WEARPOS_JAW = 11
WEARPOS_RING = 12
WEARPOS_QUIVER = 13

WEARPOS_BY_NAME = {
    "hat": WEARPOS_HAT, "back": WEARPOS_BACK, "front": WEARPOS_FRONT,
    "righthand": WEARPOS_RIGHTHAND, "torso": WEARPOS_TORSO,
    "lefthand": WEARPOS_LEFTHAND, "arms": WEARPOS_ARMS,
    "legs": WEARPOS_LEGS, "head": WEARPOS_HEAD, "hands": WEARPOS_HANDS,
    "feet": WEARPOS_FEET, "jaw": WEARPOS_JAW, "ring": WEARPOS_RING,
    "quiver": WEARPOS_QUIVER,
}

CLIENT_ONLY_WEARPOS = {WEARPOS_ARMS, WEARPOS_HEAD, WEARPOS_JAW}

# Cache obj params (canonical home; combat_core re-exports):
PARAM_ATTACK_STAB = 0
PARAM_ATTACK_SLASH = 1
PARAM_ATTACK_CRUSH = 2
PARAM_ATTACK_MAGIC = 3
PARAM_ATTACK_RANGED = 4
PARAM_DEFENCE_STAB = 5
PARAM_DEFENCE_SLASH = 6
PARAM_DEFENCE_CRUSH = 7
PARAM_DEFENCE_MAGIC = 8
PARAM_DEFENCE_RANGED = 9
PARAM_MELEE_STRENGTH = 10
PARAM_PRAYER_BONUS = 11
PARAM_RANGED_STRENGTH = 12
PARAM_ATTACKRANGE = 13      # vanilla dump.obj attack-range param
                            # (shortbow param_13=7, tumekens_shadow
                            # param_13=8, matching live ranges)
PARAM_ATTACKRATE = 14
PARAM_DEATH_DROP = 46
PARAM_MAGIC_STRENGTH = 65
PARAM_MAGIC_DAMAGE = 299    # ITEM magic damage in 0.1% units (occult
                            # necklace param_299=50 = +5%) — NOT param 65,
                            # which is the NPC-side magic damage bonus
                            # (combat_core.PARAM_MAGIC_STRENGTH).

# Canonical home: combat_commons (Merge 7 dedup). The pre-Merge-1
# import-cycle reason for local copies is gone — post-Merge-1
# types.py imports only stdlib, so dataclass defaults can read these
# at definition time. Names stay re-exported in __all__ for existing
# importers.
from api.combat.combat_commons import (
    DEFAULT_ATTACKRATE, UNARMED_ANIMS, UNARMED_BLOCK_ANIM,
    UNARMED_SOUNDS,
    RANGED_CATEGORIES, RANGED_STANCES,
)

# Weapon categories (rsmod engine/game/type/obj/WeaponCategory.kt —
# names match objs.toml `weapon_category` values; ids feed varbit
# combat_weapon_category so the combat tab renders the right stances):
WEAPON_CATEGORY_IDS = {
    "Unarmed": 0, "Axe": 1, "Blunt": 2, "Bow": 3, "Claw": 4,
    "Crossbow": 5, "Salamander": 6, "Chinchompas": 7, "Gun": 8,
    "SlashSword": 9, "TwoHandedSword": 10, "Pickaxe": 11, "Polearm": 12,
    "Polestaff": 13, "Scythe": 14, "Spear": 15, "Spiked": 16,
    "StabSword": 17, "Staff": 18, "Thrown": 19, "Whip": 20,
    "BladedStaff": 21, "Banner": 25, "GodSword": 23, "PoweredStaff": 24,
    "Bludgeon": 27, "Bulwark": 28, "Partisan": 30,
    "ExtendingChainmace": 36,
}
# Melee categories that can use imported weapon types with the existing
# melee swing or a registered weapon implementation.
_MELEE_CATEGORIES_WITH_IMPORTED_STYLES = {
    category_id: name for name, category_id in WEAPON_CATEGORY_IDS.items()
    if category_id in (1, 2, 4, 9, 10, 11, 13, 15, 16, 17, 18, 20, 21, 25, 27, 30, 36)
}
_RANGED_CATEGORY_BY_PROJECTILE = {
    "arrow": "Bow", "bolt": "Crossbow", "thrown": "Thrown", "blowpipe": "Thrown",
}
WEAPON_CATEGORY_TEXT = {    # display names differing from the key
    "SlashSword": "Slash Sword", "TwoHandedSword": "2h sword",
    "StabSword": "Stab Sword", "GodSword": "2h sword",
    "BladedStaff": "Bladed Staff", "PoweredStaff": "Powered Staff",
    "ExtendingChainmace": "Extending Chain Mace",
}

# Per-category (attack_type, attack_style) for each of the 4 stances
# (varp 43 com_mode 0..3). None = stance unavailable for the category.
_T = ("stab", "slash", "crush")     # readability aliases below
CATEGORY_STANCES = {
    "Unarmed":        (("crush", "accurate"), ("crush", "aggressive"), None, ("crush", "defensive")),
    "Axe":            (("slash", "accurate"), ("slash", "aggressive"), ("crush", "aggressive"), ("slash", "defensive")),
    "Blunt":          (("crush", "accurate"), ("crush", "aggressive"), None, ("crush", "defensive")),
    "Claw":           (("slash", "accurate"), ("slash", "aggressive"), ("stab", "controlled"), ("slash", "defensive")),
    "SlashSword":     (("slash", "accurate"), ("slash", "aggressive"), ("stab", "controlled"), ("slash", "defensive")),
    "TwoHandedSword": (("slash", "accurate"), ("slash", "aggressive"), ("crush", "aggressive"), ("slash", "defensive")),
    "Pickaxe":        (("stab", "accurate"), ("stab", "aggressive"), ("crush", "aggressive"), ("stab", "defensive")),
    "Polearm":        (("stab", "controlled"), ("slash", "aggressive"), None, ("stab", "defensive")),
    "Polestaff":      (("crush", "accurate"), ("crush", "aggressive"), None, ("crush", "defensive")),
    "Scythe":         (("slash", "accurate"), ("slash", "aggressive"), ("crush", "aggressive"), ("slash", "defensive")),
    "Spear":          (("stab", "controlled"), ("slash", "controlled"), ("crush", "controlled"), ("stab", "defensive")),
    "Spiked":         (("crush", "accurate"), ("crush", "aggressive"), ("stab", "controlled"), ("crush", "defensive")),
    "StabSword":      (("stab", "accurate"), ("stab", "aggressive"), ("slash", "aggressive"), ("stab", "defensive")),
    "Staff":          (("crush", "accurate"), ("crush", "aggressive"), None, ("crush", "defensive")),
    "Whip":           (("slash", "accurate"), ("slash", "controlled"), None, ("slash", "defensive")),
    "BladedStaff":    (("stab", "accurate"), ("slash", "aggressive"), None, ("crush", "defensive")),
    "Banner":         (("stab", "accurate"), ("slash", "aggressive"), ("crush", "controlled"), ("stab", "defensive")),
    "Partisan":       (("stab", "accurate"), ("stab", "aggressive"), ("crush", "aggressive"), ("stab", "defensive")),
    "GodSword":       (("slash", "accurate"), ("slash", "aggressive"), ("crush", "aggressive"), ("slash", "defensive")),
    "Bludgeon":       (("crush", "aggressive"), ("crush", "aggressive"), ("crush", "aggressive"), None),
    "Bulwark":        (("crush", "accurate"), None, None, None),
    "ExtendingChainmace": (("crush", "accurate"), ("crush", "aggressive"), ("crush", "aggressive"), None),
    # non-melee categories — no melee stances:
    "Bow": (None,) * 4, "Crossbow": (None,) * 4, "Thrown": (None,) * 4,
    "Chinchompas": (None,) * 4, "Gun": (None,) * 4, "Salamander": (None,) * 4,
    "PoweredStaff": (None,) * 4,
}

# rsmod HeldOpScript.toHeldOp() — the client's IF_BUTTONX op index for
# inventory items is SHIFTED relative to the item's iop index.
BUTTON_OP_TO_HELD_OP = {2: 1, 3: 2, 4: 3, 6: 4, 7: 5}
BUTTON_OP_EXAMINE = 10

# rsmod InvOpenScript.onInvOpen — the exact IF_SETEVENTS event set for
# inventory:items (149:0) subs 0..27.
def inventory_events_mask(IfEvent):
    return (IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op4 | IfEvent.Op6
            | IfEvent.Op7 | IfEvent.Op10
            | IfEvent.TgtObj | IfEvent.TgtNpc | IfEvent.TgtLoc
            | IfEvent.TgtPlayer | IfEvent.TgtInv | IfEvent.TgtCom
            | IfEvent.Depth1 | IfEvent.DragTarget | IfEvent.Target)

# wornitems (387) wearpos -> component child, from cache enum 2775:
WORN_SLOT_COMPONENTS_FALLBACK = {
    0: 15, 1: 16, 2: 17, 3: 18, 4: 19, 5: 20,
    7: 21, 9: 22, 10: 23, 12: 24, 13: 25,
}
WORN_ENUM_ID = 2775

# equipment (84) wearpos -> component child, from cache enum 2776
# (equipment.if3 [slot0] onload=wear_initslots(enum_2776, true) — the
# parallel of enum 2775 for wornitems). Same wearpos set as above;
# wearpos 6/8/11 are CLIENT_ONLY_WEARPOS and have no layer. Verified
# against symbols/component.sym equipment:slot0..slot13 = 84:10..84:20.
EQUIPMENT_STATS_SLOT_COMPONENTS_FALLBACK = {
    0: 10, 1: 11, 2: 12, 3: 13, 4: 14, 5: 15,
    7: 16, 9: 17, 10: 18, 12: 19, 13: 20,
}
EQUIPMENT_STATS_ENUM_ID = 2776


# ===========================================================================
# Weapon / equipment data
# ===========================================================================

@dataclass
class WeaponFx:
    """Attack presentation per weapon (or unarmed defaults)."""
    anims: tuple = UNARMED_ANIMS
    sounds: tuple = UNARMED_SOUNDS
    block_anim: int = UNARMED_BLOCK_ANIM
    speed: int = DEFAULT_ATTACKRATE
    category: str = "Unarmed"
    proj_anim: str = None
    attack_range: int = 1


class EquipmentDefs:
    """Per-obj equip data: wearpos slots, bonuses, iops, weapon FX.

    Sources:
      dump.obj (via EntityDefs, patched to keep `param=` lines):
        wearpos / wearpos2 / wearpos3 (names), params 0-12 (bonuses),
        param 14 (attackrate), iop1..iop5
      weapon_attack_data.py (by obj sym_name): anims, sounds,
        block_anim, speed, category, proj_anim, range (969 weapons)
      ammo_projectile_data.py (by obj sym_name): travel/launch
        spotanims (175 ammo items)
    Speed priority: cache param 14 -> data-file speed -> 4.
    """

    def __init__(self, entity_defs):
        self.defs = entity_defs
        self._fx_cache = {}

    # -- wearpos ----------------------------------------------------------
    def wearpos(self, obj_id):
        """(wearpos1, wearpos2, wearpos3) as ints, None where absent."""
        d = self.defs.objs.get(obj_id)
        if d is None:
            return (None, None, None)
        out = []
        for key in ("wearpos", "wearpos2", "wearpos3"):
            name = d.raw.get(key)
            out.append(WEARPOS_BY_NAME.get(name) if name else None)
        return tuple(out)

    def is_two_handed(self, obj_id):
        """rsmod isTwoHanded: wearpos2 or wearpos3 == LeftHand(5)."""
        _, w2, w3 = self.wearpos(obj_id)
        return WEARPOS_LEFTHAND in (w2, w3)

    def iops(self, obj_id):
        d = self.defs.objs.get(obj_id)
        return d.iops if d is not None else {}

    def name(self, obj_id):
        d = self.defs.objs.get(obj_id)
        return d.name if d is not None else f"obj_{obj_id}"

    def examine(self, obj_id):
        return self.defs.get_examine("obj", obj_id)

    # -- bonuses ----------------------------------------------------------
    def param(self, obj_id, param_id, default=0):
        """Cache param off dump.obj (requires the entity_defs params patch)."""
        d = self.defs.objs.get(obj_id)
        if d is None:
            return default
        return d.param_int(param_id, default)

    def bonuses(self, obj_id):
        """{param_id: value} for params 0..12 (attack/def/str/prayer)."""
        return {p: self.param(obj_id, p) for p in range(13)}

    # -- weapon FX --------------------------------------------------------
    def weapon_fx(self, obj_id):
        """WeaponFx for a weapon obj (None obj_id = unarmed defaults)."""
        if obj_id is None:
            return WeaponFx()
        fx = self._fx_cache.get(obj_id)
        if fx is not None:
            return fx
        if obj_id == ASCENSION_CROSSBOWS:
            fx = WeaponFx(
                sounds=(2695,) * 4, category="Crossbow", proj_anim="bolt",
                speed=self.param(obj_id, PARAM_ATTACKRATE, 3),
                attack_range=ranged_attack_distance(
                    obj_id, weapon_interface(obj_id), self.param(obj_id, PARAM_ATTACKRANGE)),
            )
            self._fx_cache[obj_id] = fx
            return fx
        d = self.defs.objs.get(obj_id)
        row = WEAPON_ATTACK_DATA.get(d.sym_name) if d is not None else None
        if row is not None:
            raw_anims, raw_sounds, raw_block, raw_speed, category, proj, rng = row
            anims = tuple(a if a != -1 else UNARMED_ANIMS[i]
                          for i, a in enumerate(raw_anims))
            sounds = tuple(s if s != -1 else UNARMED_SOUNDS[i]
                           for i, s in enumerate(raw_sounds))
            block = raw_block if raw_block != -1 else UNARMED_BLOCK_ANIM
            # speed: cache param 14 -> data-file speed -> default
            speed = self.param(obj_id, PARAM_ATTACKRATE, 0)
            if speed <= 0:
                speed = raw_speed if raw_speed > 0 else DEFAULT_ATTACKRATE
            attack_range = rng if rng > 0 else 1
        else:
            anims = UNARMED_ANIMS
            sounds = UNARMED_SOUNDS
            block = UNARMED_BLOCK_ANIM
            speed = self.param(obj_id, PARAM_ATTACKRATE, 0)
            imported_category = weapon_category(obj_id)
            category = (_MELEE_CATEGORIES_WITH_IMPORTED_STYLES.get(imported_category, "Unarmed")
                        if speed > 0 else "Unarmed")
            speed = speed if speed > 0 else DEFAULT_ATTACKRATE
            proj = None
            attack_range = 1
        interface = weapon_interface(obj_id)
        if interface in ("STAFF", "BLADED_STAFF") and d is not None and d.iops.get(2) == "Wield":
            imported = _MELEE_CATEGORIES_WITH_IMPORTED_STYLES[weapon_category(obj_id)]
            if category != imported:
                category = imported
                speed = self.param(obj_id, PARAM_ATTACKRATE, 0) or (5 if interface == "STAFF" else 4)
        if interface in ("WARHAMMER", "POLESTAFF") and d is not None and d.iops:
            # The interface is independent of the cache's optional speed
            # param and of the legacy row (including LMS warhammer copies).
            imported = _MELEE_CATEGORIES_WITH_IMPORTED_STYLES[weapon_category(obj_id)]
            if category != imported:
                category = imported
                speed = self.param(obj_id, PARAM_ATTACKRATE, 0) or 6
        if interface == "BANNER" and d is not None and d.iops.get(2) in ("Wield", "Equip"):
            category = "Banner"
            speed = self.param(obj_id, PARAM_ATTACKRATE, 0) or 5
        ranged_weapon = RANGED_WEAPONS.get(obj_id)
        if ranged_weapon is not None:
            category = _RANGED_CATEGORY_BY_PROJECTILE[ranged_weapon.projectile_type]
            proj = ranged_weapon.projectile_type
        elif obj_id in PIPES:
            category = "Thrown"
            proj = None
        elif obj_id in EMPTY_CRYSTAL_BOW_COPIES:
            category = "Bow"
        elif obj_id in TOME_IDS:
            category = "PoweredStaff"
            attack_range = TOME_RANGE
        if category in RANGED_CATEGORIES:
            attack_range = ranged_attack_distance(
                obj_id, interface, self.param(obj_id, PARAM_ATTACKRANGE))
        speed = ITEM_ATTACK_SPEEDS.get(obj_id, speed)
        imported_block = 15141 if obj_id in TOME_IDS else block_animation(obj_id)
        fx = WeaponFx(anims=anims, sounds=sounds,
                      block_anim=block if imported_block is None else imported_block,
                      speed=speed, category=category,
                      proj_anim=proj, attack_range=attack_range)
        self._fx_cache[obj_id] = fx
        return fx

    def weapon_attack_animation(self, obj_id, com_mode, attack_type, *, against_npc):
        """Select the animation for the same combat button used by the swing."""
        fx = self.weapon_fx(obj_id)
        child = com_mode & 3
        if obj_id is not None:
            seq = attack_animation(obj_id, WEAPON_CATEGORY_IDS.get(fx.category),
                                   child, attack_type, against_npc)
            if seq is not None:
                return seq
        return fx.anims[child]

    def combat_tab_category(self, obj_id):
        """WeaponInterfaceManager assigns the tab independently of attack routing."""
        interface = weapon_interface(obj_id)
        # These variants still have a tab when RangedWeapon.getFor has no entry.
        if obj_id == INACTIVE_BOW_OF_FAERDHINEN or (obj_id in (28540, 31133) and interface == "SHORTBOW"):
            return "Bow"
        if interface == "BLOWPIPE" or obj_id in UNREGISTERED_DART_INTERFACES:
            return "Thrown"
        return self.weapon_fx(obj_id).category

    def ammo_fx(self, obj_id):
        """(travel_spot, launch_spot) for a quiver item — from
        ammo_projectile_data.py.  -1 in the data -> None here."""
        if obj_id in ASCENSION_BOLT_PROJECTILES:
            return ASCENSION_BOLT_PROJECTILES[obj_id], None
        ammunition = AMMUNITION.get(ammunition_base_id(obj_id))
        if ammunition is not None:
            return ammunition.projectile_id, ammunition.launch_graphic
        d = self.defs.objs.get(obj_id)
        row = AMMO_PROJECTILE_DATA.get(d.sym_name) if d is not None else None
        if row is None:
            return (None, None)
        travel, launch = row
        return (travel if travel != -1 else None,
                launch if launch != -1 else None)

    def melee_fight_style(self, obj_id, com_mode):
        category = self.weapon_fx(obj_id).category
        if not any(CATEGORY_STANCES.get(category, ())):
            return None
        style = weapon_fight_style(obj_id, WEAPON_CATEGORY_IDS[category], com_mode & 3)
        if style is not None and style.attack_type in ("stab", "slash", "crush"):
            return style
        return None

    def ranged_fight_style(self, obj_id, com_mode):
        fx = self.weapon_fx(obj_id)
        child = com_mode & 3
        style = ranged_fight_style(obj_id, WEAPON_CATEGORY_IDS.get(fx.category),
                                   child, fx.sounds[child])
        if style is not None:
            return style
        attack_type = "heavy" if fx.category == "Crossbow" else "standard"
        return RangedFightStyle(child, RANGED_STANCES.get(child, "accurate"),
                                attack_type, fx.sounds[child])

    def melee_attack_sound(self, obj_id, com_mode):
        if obj_id in (13652, 26708, 28039, 29577):  # TSPS dragon and burning claw item profiles
            return 4139
        style = self.melee_fight_style(obj_id, com_mode)
        if style is not None and style.sound is not None:
            return style.sound
        return self.weapon_fx(obj_id).sounds[com_mode & 3]

    def stance_type_style(self, obj_id, com_mode):
        """(attack_type, attack_style) for the wielded weapon + stance
        (varp 43 com_mode 0..3)."""
        style = self.melee_fight_style(obj_id, com_mode)
        if style is not None:
            return style.attack_type, style.xp_style
        fx = self.weapon_fx(obj_id)
        stances = CATEGORY_STANCES.get(fx.category)
        if stances is None:
            logger.warning(f"combat: unknown weapon category "
                           f"'{fx.category}' (obj {obj_id}) — crush/accurate")
            return ("crush", "accurate")
        pick = stances[com_mode & 3]
        if pick is None:
            for alt in stances:
                if alt is not None:
                    return alt
            logger.warning(f"combat: category '{fx.category}' has no "
                           f"melee stances (obj {obj_id}) — crush/accurate")
            return ("crush", "accurate")
        return pick


# ===========================================================================
# Worn offensive bonuses (Phase 6 of magic port)
# ===========================================================================
# Mirrors the magic slice of OpenRune api/player/bonus/WornBonuses.kt —
# this module is WornBonuses' rsprox home (migration_structure_v2:
# combat_core's wearpos/bonus chunk merges here).

# Worn additive ranged strength (OpenRune params.additive_ranged_strength;
# cache param 189). Post-rebalance worn pieces carry their ranged strength
# here instead of param 12 (e.g. necklace of anguish param_189=5) — OpenRune
# WornBonuses.calculate sums BOTH params into the one rangedStr total.
PARAM_ADDITIVE_RANGED_STRENGTH = 189

# OpenRune WornBonuses.calculate ignoreQuiverBonuses: while wielding a
# thrown weapon or a chargebow the quiver slot's bonuses are skipped
# entirely. Rev-239 cache categories (dump.obj `category=` + OpenRune
# gamevals category.rscm): throwing_weapon=24 (darts, knives,
# thrownaxes, blowpipe), chargebow=106 (crystal bow, bofa). Regular
# ammo bows (e.g. magic shortbow, category_64) are unaffected.
CATEGORY_THROWING_WEAPON = "category_24"
CATEGORY_CHARGEBOW = "category_106"


def _ignore_quiver_bonuses(equipment, session):
    """OpenRune usingChargebow || usingThrown, read off the wielded
    weapon's CACHE category (not the objs.toml weapon_category —
    rsmod's "Bow" taxonomy cannot distinguish chargebows from ammo
    bows)."""
    weapon = session.worn[WEARPOS_RIGHTHAND]
    if weapon is None:
        return False
    if weapon[0] == ROSEWOOD_BLOWPIPE:
        return False
    ranged_weapon = RANGED_WEAPONS.get(weapon[0])
    if weapon[0] in PIPES:
        return True
    if ranged_weapon is not None and (ranged_weapon.projectile_type == "thrown"
                                      or ranged_weapon.uses_weapon_slot_ammo(weapon[0])):
        return True
    d = equipment.defs.objs.get(weapon[0])
    return (d is not None
            and d.category in (CATEGORY_THROWING_WEAPON,
                               CATEGORY_CHARGEBOW))


def worn_bonuses(equipment, session):
    """Sum of params 0-12 over worn items -> {param_id: total}.
    Caller passes self.equipment explicitly. The ranged-strength
    bucket (param 12) also absorbs param 189 per OpenRune
    WornBonuses.calculate (additive_ranged_strength). The quiver slot
    is skipped entirely while wielding a thrown weapon or chargebow
    (OpenRune ignoreQuiverBonuses)."""
    totals = {p: 0 for p in range(13)}
    skip_quiver = _ignore_quiver_bonuses(equipment, session)
    for wearpos, item in enumerate(session.worn):
        if item is None:
            continue
        if skip_quiver and wearpos == WEARPOS_QUIVER:
            continue
        bonuses = equipment.bonuses(item[0])
        pipe = PIPES.get(item[0]) if wearpos == WEARPOS_RIGHTHAND else None
        if pipe is not None:
            state = BlowpipeState.read(item)
            if state.ready(pipe):
                bonuses[PARAM_ATTACK_RANGED] = pipe.attack_bonus
                bonuses[PARAM_RANGED_STRENGTH] = pipe.strength_bonus + DARTS[state.dart_id][0]
        for p, v in bonuses.items():
            totals[p] += v
        totals[PARAM_RANGED_STRENGTH] += equipment.param(
            item[0], PARAM_ADDITIVE_RANGED_STRENGTH)
    return totals


def offensive_magic_bonus_raw(equipment, session):
    """Raw sum of worn attack_magic (param 3), WITHOUT the Tumeken's
    multiplier.  Used by the accuracy formula layer when it needs to
    apply the multiplier conditionally (3x normal, 4x ToA). The
    quiver slot is skipped while wielding a thrown weapon or
    chargebow (OpenRune ignoreQuiverBonuses)."""
    total = 0
    skip_quiver = _ignore_quiver_bonuses(equipment, session)
    for wearpos, item in enumerate(session.worn):
        if item is None:
            continue
        if skip_quiver and wearpos == WEARPOS_QUIVER:
            continue
        total += equipment.param(item[0], PARAM_ATTACK_MAGIC)
    return total


def offensive_magic_bonus(equipment, session):
    """WornBonuses.offensiveMagicBonus: sum of worn attack_magic
    (param 3), tripled (int-truncated) while wielding Tumeken's shadow
    — the shadow's accuracy multiplier lives HERE in OpenRune, not in
    the accuracy formulas (its damage multiplier is separate, applied
    in MagicMaxHitOperations.modifyStaffBaseDamage)."""
    total = offensive_magic_bonus_raw(equipment, session)
    if is_tumekens_shadow(session.worn[WEARPOS_RIGHTHAND]):
        total = int(total * 3.0)
    return total


def magic_damage_bonus_base(equipment, session):
    """WornBonuses.magicDamageBonusBase: sum of worn magic_damage
    (param 299, 0.1% units) + the hidden +50 (5%) for the elite mage
    void set. Excludes the display-only Virtus additive and the
    Tumeken multiplier (both enforced conditionally in the combat
    formulas, per the OpenRune note)."""
    total = 0
    for item in session.worn:
        if item is None:
            continue
        total += equipment.param(item[0], PARAM_MAGIC_DAMAGE)
    wearing_elite_mage_void = (
        is_void_mage_helm(session.worn[WEARPOS_HAT])
        and is_elite_void_top(session.worn[WEARPOS_TORSO])
        and is_elite_void_robe(session.worn[WEARPOS_LEGS])
        and is_void_gloves(session.worn[WEARPOS_HANDS]))
    if wearing_elite_mage_void:
        total += 50
    return total
