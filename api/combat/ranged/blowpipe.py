"""The item state and shot costs owned by TSPS ToxicBlowpipe.plugin.js."""

from dataclasses import dataclass
import random

from api.combat.ranged.ammo_recovery import avas_recovery
from api.combat.ranged.ranged_data import DART_AMMUNITION, load_ranged_registrations
from engine.game.item import item_meta, item_stack

_registrations = load_ranged_registrations()
_config = _registrations["blowpipe"]
LIMIT = _config["capacity"]
SCALES = _config["scaleItem"]["id"]
STATE_KEY = "toxic-blowpipe"
REJECTED_POISONED_DARTS = tuple(row["id"] for row in _config["rejectedPoisonedDarts"])

# Preserve the original plugin's ascending dart-strength registration order.
_dart_rows = sorted(
    (row for row in _registrations["ammunition"] if "blowpipeStrength" in row),
    key=lambda row: row["blowpipeStrength"],
)
DARTS = {
    row["id"]: (row["blowpipeStrength"], DART_AMMUNITION[row["id"]].projectile_id)
    for row in _dart_rows
}
if DARTS.keys() != DART_AMMUNITION.keys():
    raise ValueError("Blowpipe dart strengths must cover the registered base darts")


@dataclass(frozen=True)
class Blowpipe:
    empty: int
    charged: int
    name: str
    uses_scales: bool
    venomous: bool
    attack_bonus: int
    strength_bonus: int


def _load_pipes():
    pipes = {}
    for kind in _config["kinds"]:
        for variant in kind["pairs"]:
            pipe = Blowpipe(
                variant["empty"]["id"], variant["charged"]["id"], kind["name"],
                kind["usesScales"], kind["venomous"], kind["attackBonus"], kind["strengthBonus"],
            )
            for item_id in (pipe.empty, pipe.charged):
                if item_id in pipes:
                    raise ValueError(f"Duplicate blowpipe registration: {item_id}")
                pipes[item_id] = pipe
    return pipes


PIPES = _load_pipes()


@dataclass(frozen=True)
class BlowpipeState:
    scales: int = 0
    dart_id: int = -1
    dart_count: int = 0

    @classmethod
    def read(cls, item):
        if item is None or item[0] not in PIPES:
            return cls()
        meta = item_meta(item)
        raw = meta.get(STATE_KEY) if isinstance(meta, dict) else None
        if not isinstance(raw, dict):
            return cls()
        dart = raw.get("dartId")
        count = raw.get("dartAmount")
        scales = raw.get("scales")
        if not isinstance(dart, int) or dart not in DARTS or not isinstance(count, int) or count <= 0:
            dart, count = -1, 0
        return cls(min(LIMIT, max(0, scales)) if isinstance(scales, int) else 0,
                   dart, min(count, LIMIT))

    def write(self, item):
        pipe = PIPES[item[0]]
        scales = self.scales if pipe.uses_scales else 0
        meta = dict(item_meta(item) or {})
        if scales or self.dart_count:
            meta[STATE_KEY] = {
                "scales": scales,
                "dartId": self.dart_id if self.dart_count else -1,
                "dartAmount": self.dart_count,
            }
            return item_stack(pipe.charged, 1, meta)
        meta.pop(STATE_KEY, None)
        return item_stack(pipe.empty, 1, meta)

    def ready(self, pipe):
        return self.dart_count > 0 and (self.scales > 0 or not pipe.uses_scales)


def readiness_message(item):
    pipe = PIPES[item[0]]
    state = BlowpipeState.read(item)
    if pipe.uses_scales and state.scales <= 0:
        return "You must recharge your Toxic blowpipe using some Zulrah scales."
    if state.dart_count <= 0:
        return f"You must load darts into the {pipe.name}."
    return None


def spend_shot(session, worn_slot, item, *, equip_ctx=None):
    """Commit a fired shot after the roll while the fired pipe is still worn."""
    from api.player_output.output import _msg

    if session.worn[worn_slot] is not item:
        return False
    pipe = PIPES[item[0]]
    state = BlowpipeState.read(item)
    recovery = avas_recovery(session.worn[1], session.worn[4])
    darts = state.dart_count - (not recovery or random.randrange(100) >= recovery)
    scales = state.scales - (pipe.uses_scales and random.randrange(3) != 0)
    next_state = BlowpipeState(scales, state.dart_id, darts)
    updated = next_state.write(item)
    session.worn[worn_slot] = updated
    if darts == 0:
        _msg(session, f"Your {pipe.name} has run out of darts!")
    if pipe.uses_scales and scales == 0:
        _msg(session, "Your Toxic blowpipe has run out of scales!")
    if not next_state.ready(pipe) and equip_ctx is not None:
        from api.inv_plugin.combat_equipment_ops import after_equipment_change
        after_equipment_change(equip_ctx, session)
    return next_state.ready(pipe)
