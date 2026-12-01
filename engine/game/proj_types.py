"""Projectile presets, spotanim defaults, and flight timing."""

from typing import NamedTuple

__all__ = [
    "ProjAnim",
    "ProjAnimType",
    "PROJANIM_BY_ID",
    "PROJANIM_BY_NAME",
    "resolve_projanim",
    "PROJ_ARROW",
    "PROJ_BOLT",
    "PROJ_BY_NAME",
    "PROJ_MAGIC_SPELL",
    "PROJ_THROWN",
    "SPOT_BRONZE_ARROW_TRAVEL",
    "SPOT_CAST_HEIGHT",
    "SPOT_FAILEDSPELL_IMPACT",
    "SPOT_IMPACT_HEIGHT",
    "SPOT_LAUNCH_HEIGHT",
    "SPOT_WINDSTRIKE_CAST",
    "SPOT_WINDSTRIKE_IMPACT",
    "SPOT_WINDSTRIKE_TRAVEL",
    "proj_end_time",
    "proj_hit_delay",
]


class ProjAnimType(NamedTuple):
    start_height: int
    end_height: int
    delay: int
    angle: int
    length_adjustment: int
    progress: int
    step_multiplier: int


PROJ_MAGIC_SPELL = ProjAnimType(
    start_height=172,
    end_height=124,
    delay=51,
    angle=16,
    length_adjustment=-5,
    progress=64,
    step_multiplier=10,
)
PROJ_ARROW = ProjAnimType(
    start_height=163,
    end_height=146,
    delay=41,
    angle=15,
    length_adjustment=5,
    progress=11,
    step_multiplier=5,
)
PROJ_BOLT = ProjAnimType(
    start_height=155,
    end_height=146,
    delay=41,
    angle=5,
    length_adjustment=5,
    progress=11,
    step_multiplier=5,
)
PROJ_THROWN = ProjAnimType(
    start_height=163,
    end_height=146,
    delay=32,
    angle=15,
    length_adjustment=0,
    progress=11,
    step_multiplier=5,
)
PROJ_BY_NAME = {"arrow": PROJ_ARROW, "bolt": PROJ_BOLT,
                "thrown": PROJ_THROWN, "magic_spell": PROJ_MAGIC_SPELL}

SPOT_WINDSTRIKE_CAST = 90
SPOT_WINDSTRIKE_TRAVEL = 91
SPOT_WINDSTRIKE_IMPACT = 92
SPOT_BRONZE_ARROW_TRAVEL = 10
SPOT_CAST_HEIGHT = 92
SPOT_IMPACT_HEIGHT = 124
SPOT_FAILEDSPELL_IMPACT = 85
SPOT_LAUNCH_HEIGHT = 96

_PROJANIM_RSCM_IDS = {
    "arrow": 0, "bolt": 1, "chinchompa": 2, "thrown": 3,
    "doublearrow_one": 4, "doublearrow_two": 5, "magic_spell": 6,
    "magic_spell_low": 7, "iban_blast": 8, "vulnerability": 9, "stun": 10,
    "crumble_undead": 11, "enfeeble": 12, "confuse": 13, "bind": 14,
    "tumekens_shadow": 15, "dragonfire": 16,
}

PROJANIM_BY_NAME = {
    "arrow": PROJ_ARROW,
    "bolt": PROJ_BOLT,
    "chinchompa": ProjAnimType(
        start_height=163,
        end_height=146,
        delay=21,
        angle=15,
        length_adjustment=11,
        progress=11,
        step_multiplier=5,
    ),
    "thrown": PROJ_THROWN,
    "doublearrow_one": ProjAnimType(
        start_height=163,
        end_height=146,
        delay=41,
        angle=5,
        length_adjustment=5,
        progress=11,
        step_multiplier=5,
    ),
    "doublearrow_two": ProjAnimType(
        start_height=163,
        end_height=146,
        delay=41,
        angle=25,
        length_adjustment=14,
        progress=11,
        step_multiplier=10,
    ),
    "magic_spell": PROJ_MAGIC_SPELL,
    "magic_spell_low": ProjAnimType(
        start_height=172,
        end_height=0,
        delay=51,
        angle=16,
        length_adjustment=-5,
        progress=64,
        step_multiplier=10,
    ),
    "iban_blast": ProjAnimType(
        start_height=144,
        end_height=124,
        delay=60,
        angle=16,
        length_adjustment=-14,
        progress=64,
        step_multiplier=10,
    ),
    "vulnerability": ProjAnimType(
        start_height=144,
        end_height=124,
        delay=34,
        angle=16,
        length_adjustment=12,
        progress=64,
        step_multiplier=10,
    ),
    "stun": ProjAnimType(
        start_height=144,
        end_height=124,
        delay=52,
        angle=16,
        length_adjustment=-6,
        progress=64,
        step_multiplier=10,
    ),
    "crumble_undead": ProjAnimType(
        start_height=124,
        end_height=124,
        delay=46,
        angle=16,
        length_adjustment=0,
        progress=64,
        step_multiplier=5,
    ),
    "enfeeble": ProjAnimType(
        start_height=144,
        end_height=124,
        delay=48,
        angle=16,
        length_adjustment=-2,
        progress=64,
        step_multiplier=10,
    ),
    "confuse": ProjAnimType(
        start_height=144,
        end_height=124,
        delay=61,
        angle=16,
        length_adjustment=-15,
        progress=64,
        step_multiplier=10,
    ),
    "bind": ProjAnimType(
        start_height=180,
        end_height=0,
        delay=75,
        angle=16,
        length_adjustment=-29,
        progress=64,
        step_multiplier=10,
    ),
    "tumekens_shadow": ProjAnimType(
        start_height=250,
        end_height=124,
        delay=56,
        angle=32,
        length_adjustment=16,
        progress=40,
        step_multiplier=10,
    ),
    "dragonfire": ProjAnimType(
        start_height=43,
        end_height=31,
        delay=51,
        angle=15,
        length_adjustment=5,
        progress=250,
        step_multiplier=10,
    ),
}

PROJANIM_BY_ID = {
    _PROJANIM_RSCM_IDS[name]: config for name, config in PROJANIM_BY_NAME.items()
}


def resolve_projanim(name):
    """Resolve an OpenRune projanim name, RSCM ID, or inline flight tuple."""
    if isinstance(name, tuple):
        return name
    if isinstance(name, int):
        cfg = PROJANIM_BY_ID.get(name)
        if cfg is None:
            raise KeyError(
                f"projanim id {name} has no flight configuration")
        return cfg
    token = name.split(".", 1)[1] if name.startswith("projanim.") else name
    if token not in PROJANIM_BY_NAME:
        raise KeyError(
            f"unknown projanim name {name!r} — the vocabulary is "
            f"OpenRune projanim.rscm ({sorted(_PROJANIM_RSCM_IDS)})")
    return PROJANIM_BY_NAME[token]


class ProjAnim(NamedTuple):
    spotanim: int
    start_height: int
    end_height: int
    start_time: int
    end_time: int
    angle: int
    progress: int
    source_index: int
    target_index: int
    start_coord: tuple[int, int, int]
    end_coord: tuple[int, int, int]

    @classmethod
    def from_type(
        cls, cfg, *, spotanim, end_time, source_index, target_index,
        start_coord, end_coord,
    ):
        projectile_type = ProjAnimType(*cfg)
        return cls(
            spotanim=spotanim,
            start_height=projectile_type.start_height,
            end_height=projectile_type.end_height,
            start_time=projectile_type.delay,
            end_time=end_time,
            angle=projectile_type.angle,
            progress=projectile_type.progress,
            source_index=source_index,
            target_index=target_index,
            start_coord=start_coord,
            end_coord=end_coord,
        )


def proj_end_time(cfg, distance):
    """Return the flight end time in client cycles."""
    projectile = ProjAnimType(*cfg)
    return projectile.delay + projectile.length_adjustment + projectile.step_multiplier * distance


def proj_hit_delay(end_time):
    """Convert the flight end time to a hit delay in 30-cycle server ticks."""
    return 1 + end_time // 30
