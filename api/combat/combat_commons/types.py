__all__ = [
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
    "UNARMED_BLOCK_ANIM",
    "VARBIT_AUTOCAST_DEFMODE",
    "VARBIT_AUTOCAST_SET",
    "VARBIT_AUTOCAST_SPELL",
    "WANDER_FREEZE_TICKS",
    "_inv",
    "ANIM_PRIO_ATTACK",
    "ANIM_PRIO_DEATH",
    "ANIM_PRIO_DEFEND",
    "FACE_RESET",
    "CombatState",
    "HitType",
    "HitImpact",
    "IncomingHit",
    "PendingHit",
    "cancel",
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
    "is_earth_spell",
    "is_fire_spell",
    "is_water_spell",
    "is_wind_spell",
]

from dataclasses import InitVar, dataclass, field
from enum import Enum, IntEnum
from typing import Callable, Optional

from engine.game.npc_activity import mark_pending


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
RANGED_CATEGORIES = {"Bow", "Crossbow", "Thrown", "Chinchompas"}
RANGED_STANCES = {0: "accurate", 1: "rapid", 3: "longrange"}
LONGRANGE_RANGE_BONUS = 2
MAX_ATTACK_RANGE = 10
MSG_NO_AMMO = "There is no ammo left in your quiver."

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
    target: InitVar[object]
    damage: int
    delay: int
    hit_type: int = HitType.MELEE
    on_land: Optional[Callable] = None
    venomous: bool = False
    splash: bool = False
    extra_splats: tuple[int, ...] = ()
    on_splats_land: Optional[Callable] = None
    poison_severity: int = 0
    defend_on_impact: bool = False
    target_index: int = field(init=False)
    target_life: tuple = field(init=False)

    def __post_init__(self, target):
        self.target_index = target.index
        self.target_life = (target, getattr(target, "spawn_generation", 0))

    def targets(self, npc):
        target, generation = self.target_life
        return target is npc and generation == getattr(npc, "spawn_generation", 0)


@dataclass(frozen=True)
class HitImpact:
    """Defer defence to landing. A positive roll triggers on_hit before HP loss."""

    penetration: int = 0
    on_hit: Callable[[object, int], None] | None = None

    def __post_init__(self):
        if not 0 <= self.penetration <= 100:
            raise ValueError("Prayer penetration must be between 0 and 100")


@dataclass
class IncomingHit:
    source: object
    damage: int
    land_tick: int
    hit_type: int = HitType.MELEE
    impact: HitImpact | None = None
    source_type: int = field(init=False)
    generation: int = field(init=False)

    def __post_init__(self):
        self.source_type = self.source.type_id
        self.generation = getattr(self.source, "spawn_generation", 0)


@dataclass
class CombatState:
    identity: object = field(default_factory=object, init=False, repr=False, compare=False)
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
    incoming_hits: list = field(default_factory=list)   # [IncomingHit, ...]
    engaged_npcs: dict = field(default_factory=dict)
    player_retaliate_queue: list = field(default_factory=list)
    anim_prio: int = 0
    ascension_last_shot_right: bool = False
    last_combat: int = 0
    aggressive_npc_life: tuple | None = None
    npc_contacts: dict[int, tuple] = field(default_factory=dict, init=False, repr=False)
    spell_cooldowns: dict[int, int] = field(default_factory=dict)
    charge_until: int = 0
    mark_of_darkness_until: int = 0
    death_charge_charges: int = 0
    ward_of_arceuus_until: int = 0
    poison_next_tick: int = 0
    poison_immune_until: int = 0
    venom_immune_until: int = 0
    dying_ticks: int = -1
    death_override: tuple[int, Callable] | None = None
    cast_spell: int = None
    zoryas_flow: object = None
    soulreaper_stacks: int = 0
    soulreaper_decay_tick: int = 0
    damage_taken: int = 0

    def remember_npc(self, npc):
        """Ownership can outlast engagement. Keep one life token per slot until logout."""
        life = getattr(npc, "life_id", None)
        if life is not None:
            self.npc_contacts[npc.index] = life

    def engage(self, npc):
        self.remember_npc(npc)
        mark_pending(npc)
        self.engaged_npcs[npc.index] = (npc, getattr(npc, "spawn_generation", 0))

    def release_npc(self, npc):
        current = self.engaged_npcs.get(npc.index)
        if current is None or current[0] is not npc or current[1] != npc.spawn_generation:
            return
        if not npc.dead and any(owner is self.identity for owner, _ in npc.retaliate_queue):
            return
        del self.engaged_npcs[npc.index]

    def live_engagements(self, world):
        for index, (npc, generation) in list(self.engaged_npcs.items()):
            if world.get(index) is not npc or npc.dead or npc.spawn_generation != generation:
                del self.engaged_npcs[index]
            else:
                yield npc

    def queue_npc_retaliation(self, npc, player_index, tick, delay=1, *, combat=True):
        self.engage(npc)
        npc.retaliate_queue.append((self.identity, tick + delay))
        npc.aggressive_player = player_index
        npc.aggressive_combat = self.identity
        if combat:
            npc.last_combat = max(npc.last_combat, tick)

    def record_npc_attack(self, npc, player_index, tick):
        self.remember_npc(npc)
        npc.last_attack = self.last_combat = tick
        npc.attacking_player = player_index
        npc.attacking_combat = self.identity
        self.aggressive_npc_life = npc.life_id
        self.queue_retaliation(npc, tick)

    def under_attack_from_other(self, npc, tick):
        return (self.last_combat + COMBAT_ACTIVECOMBAT_DELAY >= tick
                and self.aggressive_npc_life is not None and self.aggressive_npc_life != npc.life_id)

    def queue_retaliation(self, npc, tick):
        from engine.interact.interaction_state import NpcTarget

        self.player_retaliate_queue.append((NpcTarget(npc), tick + 1))

    def spell_ticks_left(self, varbit_id, tick):
        return max(0, self.spell_cooldowns.get(varbit_id, 0) - tick)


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
