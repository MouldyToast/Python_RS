"""
types.py — merged combat-commons type/constant module (Merge 1 of the
combat file consolidation, combat_file_audit_v6).

Absorbs three former combat_commons modules plus the combat-animation
constants from the dissolved api/npc/npc_death.py:

  - combat_core.py   -> shared constants (hitmarks, unarmed anims,
                        ranges, autocast varbits) + _inv helper.
                        History: extracted from combat.py Phase 2a;
                        carved S1/S2/S3; hub closed at S3 cleanup.
  - combat_state.py  -> CombatState, HitType, PendingHit, IncomingHit,
                        cancel(). [OR: Player entity fields +
                        engine/game/hit.]
  - magic_types.py   -> pure magic/combat type definitions mirroring
                        OpenRune api/combat/combat-commons 1:1
                        (Spellbook, MagicSpell*, AttackStyle/Type
                        families, CombatStance, CombatAttack).
  - npc_death.py     -> ANIM_PRIO_ATTACK/DEFEND/DEATH + FACE_RESET
                        (combat animation constants — imported only by
                        combat files). The rest of npc_death moved to
                        api/npc/combat_npc_defs (_ensure_npc_hp) or was
                        inlined into combat_nvp (death/escape consts).

Kotlin's companion `get(id)` operators (return null on unknown value)
are mirrored as `get()` classmethods returning None; Kotlin's
`from(...)` converters are mirrored as `from_style()` / `from_type()`.

Zero imports from other combat modules — stdlib only (the one lazy
import in _inv reaches engine/game/inv at call time).
"""

__all__ = [
    # --- combat_core ---
    "AMMO_BREAK_SIDES",
    "AMMO_DROP_CHANCE",
    "COMBAT_ACTIVECOMBAT_DELAY",
    "DEFAULT_ATTACKRATE",
    "HEADBAR_HEALTH_30",
    "HEADBAR_SEGMENTS",
    "HITMARK_REGULAR_DAMAGE",
    "HITMARK_ZERO_DAMAGE",
    "HUMANOID_ATTACK_ANIM",
    "HUMANOID_BLOCK_ANIM",
    "HUMANOID_DEATH_ANIM",
    "LONGRANGE_RANGE_BONUS",
    "MAX_ATTACK_RANGE",
    "MSG_NO_AMMO",
    "NPC_AGGRESSION_RANGE",
    "NPC_ATTACK_RANGE",
    "NPC_MAX_RANGE",
    "NPC_SPELL_ATTACK_RANGE",
    "PLAYER_DEATH_ANIM_DELAY",
    "PLAYER_DEATH_FINISH_DELAY",
    "PLAYER_HEALTH_REGEN_INTERVAL",
    "PLAYER_HIT_SOUND_DELAY",
    "RANGED_CATEGORIES",
    "RANGED_STANCES",
    "SEQ_HUMAN_CASTSTRIKE",
    "SEQ_HUMAN_DEATH",
    "SYNTH_HUMAN_BLOCK_1",
    "SYNTH_HUMAN_HITS",
    "SYNTH_SPELLFAIL",
    "SYNTH_WINDSTRIKE_CAST",
    "SYNTH_WINDSTRIKE_HIT",
    "UNARMED_ANIMS",
    "UNARMED_BLOCK_ANIM",
    "UNARMED_SOUNDS",
    "VARBIT_AUTOCAST_DEFMODE",
    "VARBIT_AUTOCAST_SET",
    "VARBIT_AUTOCAST_SPELL",
    "WANDER_FREEZE_TICKS",
    "_inv",
    # --- npc_death (combat-anim constants) ---
    "ANIM_PRIO_ATTACK",
    "ANIM_PRIO_DEATH",
    "ANIM_PRIO_DEFEND",
    "FACE_RESET",
    # --- combat_state ---
    "CombatState",
    "HitType",
    "IncomingHit",
    "PendingHit",
    "cancel",
    # --- magic_types ---
    "AttackStyle",
    "AttackType",
    "CombatAttack",
    "CombatStance",
    "MagicAttackStyle",
    "MagicSpell",
    "MagicSpellType",
    "MeleeAttackStyle",
    "MeleeAttackType",
    "RangedAttackStyle",
    "RangedAttackType",
    "Spellbook",
    "is_bind_spell",
    "is_bolt_spell",
    "is_demonbane_spell",
    "is_earth_spell",
    "is_fire_spell",
    "is_god_spell",
    "is_water_spell",
    "is_wind_spell",
]

from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import Callable, Optional


# ===========================================================================
# combat_core — shared constants
# ===========================================================================

# Hitsplats:
HITMARK_REGULAR_DAMAGE = 16
HITMARK_ZERO_DAMAGE = 12

# Headbars:
HEADBAR_HEALTH_30 = 0
HEADBAR_SEGMENTS = 30

# Unarmed / humanoid defaults:
UNARMED_ANIMS = (422, 423, 422, 422)
UNARMED_SOUNDS = (2564, 2565, 2564, 2564)
UNARMED_BLOCK_ANIM = 424
DEFAULT_ATTACKRATE = 4
HUMANOID_ATTACK_ANIM = 422
HUMANOID_BLOCK_ANIM = 424
HUMANOID_DEATH_ANIM = 836

# NPC timing (respawn/death consts live in api/npc/combat_npc_defs):
WANDER_FREEZE_TICKS = 2

# NvP sounds:
SYNTH_HUMAN_BLOCK_1 = 511
SYNTH_HUMAN_HITS = (518, 519, 520, 521)
PLAYER_HIT_SOUND_DELAY = 20

# Combat state:
COMBAT_ACTIVECOMBAT_DELAY = 8

# NPC ranges (NPC_ESCAPE_* inlined into combat_nvp at Merge 1;
# FACE_RESET is defined in the npc_death section below):
NPC_MAX_RANGE = 7
NPC_ATTACK_RANGE = 1
NPC_AGGRESSION_RANGE = NPC_MAX_RANGE + NPC_ATTACK_RANGE
NPC_SPELL_ATTACK_RANGE = 10

# NvP placeholder FX — SEQ_/SYNTH_ halves; the SPOT_* ids/heights
# moved to engine/game/proj_types (S3 B):
SEQ_HUMAN_CASTSTRIKE = 711
SYNTH_WINDSTRIKE_CAST = 220
SYNTH_WINDSTRIKE_HIT = 221
SYNTH_SPELLFAIL = 227

# Ranged (SPOT_LAUNCH_HEIGHT moved to engine/game/proj_types — S3 B):
RANGED_CATEGORIES = {"Bow", "Crossbow", "Thrown"}
RANGED_STANCES = {0: "accurate", 1: "rapid", 3: "longrange"}
LONGRANGE_RANGE_BONUS = 2
MAX_ATTACK_RANGE = 10
AMMO_DROP_CHANCE = 5
AMMO_BREAK_SIDES = 5
MSG_NO_AMMO = "There is no ammo left in your quiver."

# Regen + player death (DEATH_RESPAWN_X/Z + JINGLE_DEATH_2 inlined
# into combat_nvp at Merge 1):
PLAYER_HEALTH_REGEN_INTERVAL = 100
PLAYER_DEATH_ANIM_DELAY = 2
PLAYER_DEATH_FINISH_DELAY = 6
SEQ_HUMAN_DEATH = 836

# Autocast varbits:
VARBIT_AUTOCAST_SET = 275
VARBIT_AUTOCAST_SPELL = 276
VARBIT_AUTOCAST_DEFMODE = 2668


def _inv(session):
    from engine.game.inv import _get_inv
    return _get_inv(session)

# ===========================================================================
# npc_death — combat animation priorities + face reset (Merge 1)
# ===========================================================================

# Face reset (clear face-entity lock):
FACE_RESET = -1

# Animation priority:
ANIM_PRIO_DEFEND = 1
ANIM_PRIO_ATTACK = 2
ANIM_PRIO_DEATH = 3


# ===========================================================================
# combat_state — per-session combat state (S3 chunk C)
# ===========================================================================

# ---------------------------------------------------------------------------
# Hit types — OpenRune game/hit/HitType.kt
# ---------------------------------------------------------------------------

class HitType:
    """Combat hit types. Integer IDs match OpenRune HitType enum ordinals."""
    TYPELESS = 0
    MELEE = 1
    RANGED = 2
    MAGIC = 3


@dataclass
class PendingHit:
    """A player hit queued against an NPC (player → NPC).
    OpenRune: queueHit(source, delay, HitType, damage, modifier)."""
    target_index: int           # NPC world-slot index
    damage: int                 # rolled damage (may be modified at landing)
    delay: int                  # server ticks until landing (1 for melee)
    hit_type: int = HitType.MELEE
    source_index: int = -1      # player index (for loot attribution)
    on_land: Optional[Callable] = None
                                # landing-time effect hook fired by
                                # apply_pending_hits AFTER _land_hit:
                                #   on_land(session, st, npc, damage,
                                #           tick)
                                # `damage` is the APPLIED damage (the
                                # roll capped to the hp the target had
                                # at landing). Never fires on fizzled
                                # hits (target dead/despawned before
                                # landing) — OSRS landing-time
                                # semantics for freeze/drain/heal.
    venom_target: tuple | None = None  # NPC and life captured at launch
    target_life: tuple | None = None   # Fired hit cannot land on a reused slot
    splash: bool = False            # Resolve magic effects without a damage splat
    extra_splats: tuple[int, ...] = ()
    on_splats_land: Optional[Callable] = None
    poison_severity: int = 0        # Enchanted bolt poison, in severity points
    defend_on_impact: bool = False


@dataclass
class IncomingHit:
    """An NPC hit queued against the player (NPC → player).
    OpenRune: queueHit(source, delay, HitType, damage)."""
    source_index: int           # NPC world-slot index
    damage: int                 # rolled damage
    land_tick: int              # absolute tick when the hit can land
    hit_type: int = HitType.MELEE


@dataclass
class CombatState:
    target_index: int = None
    action_delay: int = 0       # absolute tick of next allowed swing
                                # (OpenRune: player.actionDelay)
    skill_anim_delay: int = 0   # absolute tick of next skilling-anim
                                # re-trigger (rsmod skillAnimDelay).
                                # Distinct from action_delay on purpose:
                                # gather cycle is 3 ticks, the anim
                                # re-fires every 4, so it loops smoothly
                                # instead of restarting each swing.
    pending_hits: list = field(default_factory=list)   # [PendingHit, ...]
    deaths: list = field(default_factory=list)
    # --- NvP (Session B) ---
    incoming_hits: list = field(default_factory=list)   # [IncomingHit, ...]
    engaged_npcs: set = field(default_factory=set)
    # retaliate_queue removed in R4 — moved to npc.retaliate_queue
    player_retaliate_queue: list = field(default_factory=list)
    anim_prio: int = 0
    ascension_last_shot_right: bool = False
    # --- R3: combat tracking vars (OpenRune PlayerProperties.kt) ---
    last_combat: int = 0                # varp.lastcombat — tick when an NPC
                                        # last hit this player
    aggressive_npc_index: int = -1      # varp.aggressive_npc — NPC index
                                        # that last swung at this player
    # --- Real player death (Session C) ---
    dying_ticks: int = -1
    cast_spell: int = None
    zoryas_flow: object = None
    soulreaper_stacks: int = 0
    soulreaper_decay_tick: int = 0


def cancel(session):
    """Drop the combat target (walk clicks, teleports, other
    interactions). Queued hits still land — rsmod semantics."""
    st = getattr(session, "combat", None)
    if st is not None:
        st.cast_spell = None
        if st.target_index is not None:
            st.target_index = None
            session.player_info_state.set_face_entity(FACE_RESET)

# ===========================================================================
# magic_types — pure magic/combat type definitions (Phase 1 of magic port)
# ===========================================================================

# ---------------------------------------------------------------------------
# Spellbook.kt
# ---------------------------------------------------------------------------

class Spellbook(IntEnum):
    """Varbit-backed spellbook selector (varValue in OpenRune)."""
    Standard = 0
    Ancients = 1
    Lunars = 2
    Arceuus = 3

    @property
    def is_standard(self): return self is Spellbook.Standard
    @property
    def is_ancients(self): return self is Spellbook.Ancients
    @property
    def is_lunars(self): return self is Spellbook.Lunars
    @property
    def is_arceuus(self): return self is Spellbook.Arceuus

    @classmethod
    def get(cls, var_value):
        """Kotlin companion get(): None on unknown value."""
        try:
            return cls(var_value)
        except ValueError:
            return None


# ---------------------------------------------------------------------------
# MagicSpellType.kt
# ---------------------------------------------------------------------------

class MagicSpellType(IntEnum):
    Combat = 0
    Utility = 1
    Teleport = 2
    Other = 3

    @classmethod
    def get(cls, id):
        try:
            return cls(id)
        except ValueError:
            return None


# ---------------------------------------------------------------------------
# CombatStance.kt — combat-tab stance *selection* (varp 43 low bits).
# NOT the same as AttackStyle: weapons can repeat a style across stances
# (e.g. godsword stances 2+3 are both Aggressive with different types).
# ---------------------------------------------------------------------------

class CombatStance(IntEnum):
    Stance1 = 0
    Stance2 = 1
    Stance3 = 2
    Stance4 = 3

    @classmethod
    def get(cls, var_value):
        try:
            return cls(var_value)
        except ValueError:
            return None


# ---------------------------------------------------------------------------
# styles/AttackStyle.kt — id 0 reserved for "null".
# ---------------------------------------------------------------------------

class AttackStyle(IntEnum):
    ControlledMelee = 1
    AccurateMelee = 2
    AggressiveMelee = 3
    DefensiveMelee = 4
    AccurateRanged = 5
    RapidRanged = 6
    LongrangeRanged = 7
    AccurateMagic = 8
    LongrangeMagic = 9

    @property
    def is_ranged(self):
        return self in (AttackStyle.AccurateRanged,
                        AttackStyle.RapidRanged,
                        AttackStyle.LongrangeRanged)

    @property
    def is_magic(self):
        return self in (AttackStyle.AccurateMagic, AttackStyle.LongrangeMagic)

    @classmethod
    def get(cls, id):
        try:
            return cls(id)
        except ValueError:
            return None


class MagicAttackStyle(Enum):
    Accurate = 0
    Longrange = 1

    @classmethod
    def from_style(cls, style):
        if style is AttackStyle.AccurateMagic:
            return cls.Accurate
        if style is AttackStyle.LongrangeMagic:
            return cls.Longrange
        return None


class MeleeAttackStyle(IntEnum):
    """Varbit-backed (varValue in OpenRune)."""
    Controlled = 0
    Accurate = 1
    Aggressive = 2
    Defensive = 3

    @classmethod
    def from_style(cls, style):
        return {
            AttackStyle.ControlledMelee: cls.Controlled,
            AttackStyle.AccurateMelee: cls.Accurate,
            AttackStyle.AggressiveMelee: cls.Aggressive,
            AttackStyle.DefensiveMelee: cls.Defensive,
        }.get(style)


class RangedAttackStyle(Enum):
    Accurate = 0
    Rapid = 1
    Longrange = 2

    @classmethod
    def from_style(cls, style):
        return {
            AttackStyle.AccurateRanged: cls.Accurate,
            AttackStyle.RapidRanged: cls.Rapid,
            AttackStyle.LongrangeRanged: cls.Longrange,
        }.get(style)


# ---------------------------------------------------------------------------
# types/AttackType.kt — id 0 reserved for "null".
# ---------------------------------------------------------------------------

class AttackType(IntEnum):
    Stab = 1
    Slash = 2
    Crush = 3
    Magic = 4
    Light = 5
    Standard = 6
    Heavy = 7

    @property
    def is_ranged(self):
        return self in (AttackType.Light, AttackType.Standard, AttackType.Heavy)

    @property
    def is_magic(self):
        return self is AttackType.Magic

    @property
    def is_melee(self):
        return self in (AttackType.Stab, AttackType.Slash, AttackType.Crush)

    @classmethod
    def get(cls, id):
        try:
            return cls(id)
        except ValueError:
            return None


class MeleeAttackType(Enum):
    Stab = 0
    Slash = 1
    Crush = 2

    @classmethod
    def from_type(cls, type):
        return {
            AttackType.Stab: cls.Stab,
            AttackType.Slash: cls.Slash,
            AttackType.Crush: cls.Crush,
        }.get(type)


class RangedAttackType(Enum):
    Light = 0
    Standard = 1
    Heavy = 2

    @classmethod
    def from_type(cls, type):
        return {
            AttackType.Light: cls.Light,
            AttackType.Standard: cls.Standard,
            AttackType.Heavy: cls.Heavy,
        }.get(type)


# ---------------------------------------------------------------------------
# magic/MagicSpell.kt
#   obj:       spell dummy obj ID (int; OpenRune ItemServerType)
#   component: packed component int (OpenRune ComponentType)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class MagicSpell:
    obj: int
    name: str
    component: int
    spellbook: Optional[Spellbook]
    type: MagicSpellType
    max_hit: int
    level_req: int
    cast_xp: float
    obj_reqs: tuple = field(default=())  # tuple[MagicSpell.ObjRequirement, ...]

    @dataclass(frozen=True)
    class ObjRequirement:
        obj: int
        count: int
        worn_slot: Optional[int] = None


# ---------------------------------------------------------------------------
# CombatAttack.kt — sealed class hierarchy mirrored as a namespace class.
# `weapon` fields hold inventory slot tuples (id, count) as used by
# session.worn, or None (OpenRune InvObj?).
# ---------------------------------------------------------------------------

class CombatAttack:
    class PlayerAttack:
        pass

    class NpcAttack:
        pass

    @dataclass(frozen=True)
    class Melee(PlayerAttack):
        weapon: Optional[tuple]
        type: Optional[MeleeAttackType]
        style: Optional[MeleeAttackStyle]
        stance: CombatStance

    @dataclass(frozen=True)
    class Ranged(PlayerAttack):
        weapon: tuple
        type: Optional[RangedAttackType]
        style: Optional[RangedAttackStyle]

    class Magic(PlayerAttack):
        pass

    @dataclass(frozen=True)
    class Spell(Magic):
        weapon: Optional[tuple]
        spell: MagicSpell
        defensive: bool

    @dataclass(frozen=True)
    class Staff(Magic):
        weapon: tuple
        style: Optional[MagicAttackStyle]

    @dataclass(frozen=True)
    class NpcMelee(NpcAttack):
        type: Optional[MeleeAttackType]

    @dataclass(frozen=True)
    class NpcRanged(NpcAttack):
        type: RangedAttackType

    @dataclass(frozen=True)
    class NpcMagic(NpcAttack):
        max_hit: int


# ---------------------------------------------------------------------------
# magic/MagicSpellChecks.kt — spell dummy obj IDs from osrs-dumps obj.sym.
# Functions take the spell's obj ID (MagicSpell.obj).
# ---------------------------------------------------------------------------

_BOLT_SPELLS = frozenset({
    3281,   # 17_wind_bolt
    3285,   # 23_water_bolt
    3288,   # 29_earth_bolt
    3291,   # 35_fire_bolt
})

_GOD_SPELLS = frozenset({
    3309,   # 60_claws_of_guthix
    3310,   # 60_flames_of_zamorak
    3311,   # 60_saradomin_strike
})

_DEMONBANE_SPELLS = frozenset({
    20398,  # br_mithril_scimitar (Arceuus demonbane spell obj)
    20399,  # br_willow_bow
    20400,  # br_adamant_scimitar
})

_BIND_SPELLS = frozenset({
    3283,   # 20_bind
    3300,   # 50_snare
    3322,   # 79_entangle
})

_WIND_SPELLS = frozenset({
    3273,   # 01_wind_strike
    3281,   # 17_wind_bolt
    3294,   # 41_wind_blast
    3313,   # 62_wind_wave
    21876,  # 81_wind_surge
})

_WATER_SPELLS = frozenset({
    3275,   # 05_water_strike
    3285,   # 23_water_bolt
    3297,   # 47_water_blast
    3315,   # 65_water_wave
    21877,  # 85_water_surge
})

_EARTH_SPELLS = frozenset({
    3277,   # 09_earth_strike
    3288,   # 29_earth_bolt
    3302,   # 53_earth_blast
    3319,   # 70_earth_wave
    21878,  # 90_earth_surge
})

_FIRE_SPELLS = frozenset({
    3279,   # 13_fire_strike
    3291,   # 35_fire_bolt
    3307,   # 59_fire_blast
    3321,   # 75_fire_wave
    21879,  # 95_fire_surge
})


def is_bolt_spell(spell_obj):
    return spell_obj in _BOLT_SPELLS

def is_god_spell(spell_obj):
    return spell_obj in _GOD_SPELLS

def is_demonbane_spell(spell_obj):
    return spell_obj in _DEMONBANE_SPELLS

def is_bind_spell(spell_obj):
    return spell_obj in _BIND_SPELLS

def is_wind_spell(spell_obj):
    return spell_obj in _WIND_SPELLS

def is_water_spell(spell_obj):
    return spell_obj in _WATER_SPELLS

def is_earth_spell(spell_obj):
    return spell_obj in _EARTH_SPELLS

def is_fire_spell(spell_obj):
    return spell_obj in _FIRE_SPELLS
