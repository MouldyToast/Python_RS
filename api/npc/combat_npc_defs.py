"""
combat_npc_defs.py — NPC combat stat database (SeqDurations,
NpcCombatDef, NpcCombatDefs).  Loads from per-NPC content files
(content/npcs, injected by api.npc.npc_content_loader) +
rsmod_npcs.toml + dump.seq.  Sitting D: npc_combat_data.json is a
build-time intermediate (scraper -> generator) and no longer ships
to the server.

Extracted from combat.py Phase 2a.
"""

__all__ = [
    "DEFAULT_ATTACKRATE",
    "DEFAULT_NPC_RESPAWN_TICKS",
    "FALLBACK_DEATH_TICKS",
    "HUMANOID_ATTACK_ANIM",
    "HUMANOID_BLOCK_ANIM",
    "HUMANOID_DEATH_ANIM",
    "NPC_ATTACK_RANGE",
    "NPC_SPELL_ATTACK_RANGE",
    "NpcCombatDef",
    "NpcCombatDefs",
    "SeqDurations",
    "ranged_defence_bonus",
    "_ensure_npc_hp",
]


import json
import logging
import math
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from api.parsers.rsmod_toml import _parse_rsmod_toml

logger = logging.getLogger("rsprox.combat")

# Canonical home: combat_commons (Merge 7 dedup). The old combat_core
# import cycle through combat_formulas is gone — post-Merge-1 types.py
# imports only stdlib. Names stay re-exported in __all__ for existing
# importers (boss_combat imports NPC_SPELL_ATTACK_RANGE from here).
from api.combat.combat_commons import (
    DEFAULT_ATTACKRATE, HUMANOID_ATTACK_ANIM, HUMANOID_BLOCK_ANIM,
    HUMANOID_DEATH_ANIM, NPC_ATTACK_RANGE, NPC_SPELL_ATTACK_RANGE,
)

# Canonical copies (npc_death.py's duplicates were deleted in Merge 1;
# these two live HERE per the audit — do not dedup):
FALLBACK_DEATH_TICKS = 3
DEFAULT_NPC_RESPAWN_TICKS = 100

# Cache obj params used by _build (canonical home: combat_equipment):
from api.combat.combat_weapon.combat_equipment import (
    PARAM_ATTACK_MAGIC, PARAM_ATTACK_RANGED, PARAM_ATTACKRATE,
    PARAM_DEATH_DROP, PARAM_DEFENCE_CRUSH, PARAM_DEFENCE_MAGIC,
    PARAM_DEFENCE_RANGED, PARAM_DEFENCE_SLASH, PARAM_DEFENCE_STAB,
    PARAM_MAGIC_STRENGTH, PARAM_MELEE_STRENGTH, PARAM_RANGED_STRENGTH,
)
PARAM_RETREAT = 65422           # param.retreat — HP threshold below which
                                # NPCs retreat instead of retaliating
NPC_RANGED_DEFENCE_PATH = Path(__file__).resolve().parents[2] / "data" / "definitions" / "tsps_npc_ranged_defence.json"


@cache
def _npc_ranged_defence():
    with NPC_RANGED_DEFENCE_PATH.open(encoding="utf-8") as source:
        groups = json.load(source)["groups"]
    return {npc_id: (group["light"], group["standard"], group["heavy"])
            for group in groups for npc_id in group["npcIds"]}


def melee_defence_bonus(defs, npc, attack_type):
    override = (getattr(npc, "defence_bonus_overrides", None) or {}).get(attack_type)
    return defs.defence_bonus(attack_type) if override is None else override


def magic_defence_bonus(defs, npc=None):
    override = (getattr(npc, "defence_bonus_overrides", None) or {}).get("magic")
    return defs.def_magic if override is None else override


def ranged_defence_bonus(defs, attack_type):
    """Read the selected NPC ranged defence, with standard as the fallback."""
    if attack_type == "light":
        bonus = getattr(defs, "def_ranged_light", None)
    elif attack_type == "heavy":
        bonus = getattr(defs, "def_ranged_heavy", None)
    else:
        bonus = None
    return defs.def_ranged if bonus is None else bonus


# ===========================================================================
# Seq durations — dump.seq delayN fields -> tick length per seq id
# ===========================================================================

class SeqDurations:
    def __init__(self, dumps_path):
        self.path = Path(dumps_path) / "config" / "dump.seq"
        self.ticks = {}

    def load(self):
        if not self.path.exists():
            logger.warning(f"combat: {self.path} missing — death delays "
                           f"fall back to {FALLBACK_DEATH_TICKS} ticks")
            return self
        cur_id = None
        delays = []
        with open(self.path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if line.startswith("// ") and line[3:].isdigit():
                    if cur_id is not None:
                        self.ticks[cur_id] = self._tick_duration(delays)
                    cur_id = int(line[3:])
                    delays = []
                elif line.startswith("delay") and "=" in line:
                    k, _, v = line.partition("=")
                    if k[5:].isdigit() and v.lstrip("-").isdigit():
                        delays.append(int(v))
        if cur_id is not None:
            self.ticks[cur_id] = self._tick_duration(delays)
        logger.info(f"combat: {len(self.ticks)} seq durations loaded")
        return self

    @staticmethod
    def _tick_duration(delays):
        """rsmod SeqType.kt tickDuration() — exact port."""
        valid = list(delays)
        while valid and valid[-1] > 30:
            valid.pop()
        buffer = 5 if len(valid) != len(delays) else 0
        ms = (sum(valid) + buffer) * 20
        return max(1, math.ceil(ms / 600.0))

    def get(self, seq_id, default=FALLBACK_DEATH_TICKS):
        return self.ticks.get(seq_id, default)


# ===========================================================================
# NPC combat data — dump.npc + rsmod_npcs.toml + combat DB + seq-prefix
# ===========================================================================

@dataclass
class NpcCombatDef:
    npc_id: int
    name: str = "?"
    attack: int = 1
    defence: int = 1
    strength: int = 1
    hitpoints: int = 1
    def_stab: int = 0
    def_slash: int = 0
    def_crush: int = 0
    melee_strength: int = 0
    attack_melee: int = 0
    attackrate: int = DEFAULT_ATTACKRATE
    attack_type: str = "crush"
    ranged: int = 1
    magic: int = 1
    attack_ranged: int = 0
    attack_magic: int = 0
    ranged_strength: int = 0
    magic_strength: int = 0
    def_magic: int = 0
    def_ranged: int = 0
    attack_style: str = "melee"
    attack_range: int = NPC_ATTACK_RANGE
    attack_anim: int = HUMANOID_ATTACK_ANIM
    block_anim: int = HUMANOID_BLOCK_ANIM
    death_anim: int = HUMANOID_DEATH_ANIM
    attack_sound: int = None
    defend_sound: int = None
    death_sound: int = None
    drop_obj: int = None
    drops_always: list = None
    drops_weighted: list = None
    respawn_ticks: int = DEFAULT_NPC_RESPAWN_TICKS
    retreat_hp: int = 0             # param.retreat — HP at or below which
                                    # this NPC retreats (0 = never retreat)
    anim_source: str = "humanoid-fallback"
    def_ranged_light: int | None = None
    def_ranged_heavy: int | None = None

    def defence_bonus(self, attack_type):
        return {"stab": self.def_stab, "slash": self.def_slash,
                "crush": self.def_crush}.get(attack_type, 0)


class NpcCombatDefs:
    """Lazy per-type combat defs. PRIMARY SOURCE (Sitting D,
    file-first) is the per-NPC content files: content/npcs/*.py cards
    injected at startup by api.npc.npc_content_loader onto
    .file_stats / .file_cards. Resolution per field:

      anims/sounds   rsmod_npcs.toml (hand-verified authority) ->
                     file card attack/block/death_anim + *_sounds ->
                     seq-name prefix convention from readyanim ->
                     humanoid 422/424/836
      attack_type    rsmod_npcs.toml attack_type (hand-verified) ->
                     card attack_style when it IS a melee type
                     (stab/slash/crush) -> crush
      attack_style   melee if the resolved attack_type came from data;
                     else card attack_style first keyword -> melee
      attackrate     cache param_14 -> card attack_rate -> 4
      respawn        toml respawn_rate -> card respawn -> default
      levels         dump.npc native fields -> per-NPC file stats -> 1
      bonuses        cache params (3/4/10/12/65, def 0/1/2) ->
                     card bonuses attbns/strbns/amagic/mbns/arange/
                     rngbns/dstab/dslash/dcrush/dmagic/drange
      drops          api.npc.drop_roll.DROP_TABLES (loader duty (c),
                     consumed by the kill hook — not built here) ->
                     param_46 obj (default bones)
    """

    def __init__(self, entity_defs, npcs_toml_path, seq_names,
                 obj_names):
        self.defs = entity_defs
        self.toml = _parse_rsmod_toml(npcs_toml_path, "npc")
        self.seq_names = seq_names
        self.obj_names = obj_names
        # Per-NPC file overlays (loader duty (a)): populated by
        # api.npc.npc_content_loader from content/npcs/*.py.
        #   file_stats — `stats` dicts, keys attack/strength/defence/
        #                hitpoints/magic/ranged (sitting 2)
        #   file_cards — the rest of the combat card (sitting D):
        #                attack_style/attack_rate/respawn/bonuses/
        #                anims/sounds consumed by _build, plus inert
        #                fields (aggressive, slayer, immunities,
        #                poisonous, max_hit, ...) for later sittings
        self.file_stats = {}
        self.file_cards = {}
        self._cache = {}
        self._attack_prefixes = sorted(
            n for n in seq_names if "_attack" in n)

    def get(self, npc_id):
        d = self._cache.get(npc_id)
        if d is None:
            d = self._build(npc_id)
            self._cache[npc_id] = d
        return d

    def _seq(self, name):
        return self.seq_names.get(name)

    def _seq_prefix_lookup(self, prefix, kind):
        exact = self._seq(f"{prefix}_{kind}")
        if exact is not None:
            return exact
        if kind == "block":
            # Also check _defend and unarmed block naming variants
            for alt_suffix in ("_defend", "_unarmedblock", "_unarmed_def"):
                alt = self._seq(f"{prefix}{alt_suffix}")
                if alt is not None:
                    return alt
        if kind == "attack":
            # Check unarmed punch first (canonical NPC default per
            # OpenRune param.attack_anim = seq.human_unarmedpunch)
            unarmed = self._seq(f"{prefix}_unarmedpunch")
            if unarmed is not None:
                return unarmed
            want = f"{prefix}_attack"
            for n in self._attack_prefixes:
                if n.startswith(want):
                    return self.seq_names[n]
        return None

    def _build(self, npc_id):
        d = NpcCombatDef(npc_id=npc_id)
        e = self.defs.npcs.get(npc_id)
        if e is None:
            logger.warning(f"combat: npc {npc_id} has no dump.npc entry")
            return d
        t = self.toml.get(e.sym_name, {})
        fc = self.file_cards.get(npc_id) or {}
        fb = fc.get("bonuses") if isinstance(fc.get("bonuses"), dict) \
            else {}

        def _fci(key):
            v = fc.get(key)
            return v if isinstance(v, int) else 0

        def _fcb(key):
            v = fb.get(key)
            return v if isinstance(v, int) else 0

        fs = self.file_stats.get(npc_id) or {}

        def _fsi(key):
            v = fs.get(key)
            return v if isinstance(v, int) else 0

        d.name = e.name
        d.attack = e.get_int("attack", 0) or _fsi("attack") or 1
        d.defence = e.get_int("defence", 0) or _fsi("defence") or 1
        d.strength = e.get_int("strength", 0) or _fsi("strength") or 1
        d.hitpoints = max(1, e.get_int("hitpoints", 0)
                          or _fsi("hitpoints") or 1)
        d.ranged = e.get_int("ranged", 0) or _fsi("ranged") or 1
        d.magic = e.get_int("magic", 0) or _fsi("magic") or 1
        d.def_stab = e.param_int(PARAM_DEFENCE_STAB) or _fcb("dstab")
        d.def_slash = e.param_int(PARAM_DEFENCE_SLASH) or _fcb("dslash")
        d.def_crush = e.param_int(PARAM_DEFENCE_CRUSH) or _fcb("dcrush")
        d.melee_strength = (e.param_int(PARAM_MELEE_STRENGTH)
                            or _fcb("strbns"))
        d.attack_melee = t.get("attack_melee", 0) or _fcb("attbns")
        d.attack_ranged = e.param_int(PARAM_ATTACK_RANGED) or _fcb("arange")
        d.attack_magic = e.param_int(PARAM_ATTACK_MAGIC) or _fcb("amagic")
        d.ranged_strength = (e.param_int(PARAM_RANGED_STRENGTH)
                             or _fcb("rngbns"))
        d.magic_strength = (e.param_int(PARAM_MAGIC_STRENGTH)
                            or _fcb("mbns"))
        d.def_magic = e.param_int(PARAM_DEFENCE_MAGIC) or _fcb("dmagic")
        d.def_ranged = e.param_int(PARAM_DEFENCE_RANGED) or _fcb("drange")
        ranged = _npc_ranged_defence().get(npc_id)
        if ranged is not None:
            d.def_ranged_light, standard, d.def_ranged_heavy = ranged
            if standard is not None:
                d.def_ranged = standard
        d.attackrate = (e.param_int(PARAM_ATTACKRATE, 0)
                        or _fci("attack_rate") or DEFAULT_ATTACKRATE)
        d.respawn_ticks = (t.get("respawn_rate", 0) or _fci("respawn")
                           or DEFAULT_NPC_RESPAWN_TICKS)
        # R4 — OpenRune param.retreat (65422, default -1 → 0 for "never")
        _retreat = e.param_int(PARAM_RETREAT, -1)
        d.retreat_hp = max(0, _retreat)

        style_raw = str(fc.get("attack_style") or "").lower()
        if "attack_type" in t:
            d.attack_type = str(t["attack_type"]).lower()
            d.attack_style = "melee"
        else:
            for mt in ("stab", "slash", "crush"):
                if mt in style_raw:
                    d.attack_type = mt
                    break
            hits = [(style_raw.find(k), s) for k, s in
                    (("magic", "magic"), ("rang", "ranged"),
                     ("melee", "melee"), ("stab", "melee"),
                     ("slash", "melee"), ("crush", "melee"))
                    if k in style_raw]
            d.attack_style = min(hits)[1] if hits else "melee"
        d.attack_range = t.get(
            "attack_range",
            NPC_ATTACK_RANGE if d.attack_style == "melee"
            else NPC_SPELL_ATTACK_RANGE)

        # File drop tables live in api.npc.drop_roll.DROP_TABLES
        # (loader duty (c)); the kill hook checks them first. param_46
        # is the fallback for NPCs without a file table —
        # drops_always/drops_weighted stay None (the legacy JSON rows
        # path died with Sitting D; combat_pvn's field fallbacks are
        # untouched and simply never fire).
        drop_name = e.params.get(f"param_{PARAM_DEATH_DROP}", "bones")
        if drop_name != "null":
            d.drop_obj = self.obj_names.get(drop_name)
            if d.drop_obj is None:
                logger.warning(f"combat: npc {npc_id} drop obj "
                               f"'{drop_name}' not in obj.sym")

        def _fc_sound(key):
            v = fc.get(key)
            if isinstance(v, list) and v:
                tail = str(v[0]).rpartition("synth_")[2]
                if tail.isdigit():
                    return int(tail)
            return None
        # Toml first (hand-verified authority). The scraper used to
        # bake the same toml overrides into the JSON as
        # anim_source="rsmod-toml", so the ordering flip preserves
        # every resolved anim value; only the anim_source string
        # changes ("rsmod-toml" -> "npcs.toml" — both accepted by the
        # spell_caster builder's toml-authority check).
        if "attack_anim" in t:
            d.attack_anim = t["attack_anim"]
            d.block_anim = t.get("defend_anim", d.block_anim)
            d.death_anim = t.get("death_anim", d.death_anim)
            d.attack_sound = t.get("attack_sound")
            d.defend_sound = t.get("defend_sound")
            d.death_sound = t.get("death_sound")
            d.anim_source = "npcs.toml"
            return d
        if isinstance(fc.get("attack_anim"), int):
            d.attack_anim = fc["attack_anim"]
            if isinstance(fc.get("block_anim"), int):
                d.block_anim = fc["block_anim"]
            if isinstance(fc.get("death_anim"), int):
                d.death_anim = fc["death_anim"]
            d.attack_sound = _fc_sound("attack_sounds")
            d.defend_sound = _fc_sound("block_sounds")
            d.death_sound = _fc_sound("death_sounds")
            d.anim_source = "file-card"
            return d

        ready = e.readyanim or ""
        prefix = None
        for suffix in ("_ready", "_walk"):
            if ready.endswith(suffix):
                prefix = ready[: -len(suffix)]
                break
        # Skip seq-prefix lookup for 'human' prefix: all human_attack_*
        # sequences are weapon-specific player anims (salamander, etc.).
        # Humanoid NPCs correctly fall through to HUMANOID_ATTACK_ANIM
        # defaults, matching OpenRune param 65500 default (422).
        if prefix and prefix != "human":
            atk = self._seq_prefix_lookup(prefix, "attack")
            blk = self._seq_prefix_lookup(prefix, "block")
            dth = self._seq_prefix_lookup(prefix, "death")
            if atk is not None or dth is not None:
                d.attack_anim = atk if atk is not None else d.attack_anim
                d.block_anim = blk if blk is not None else d.block_anim
                d.death_anim = dth if dth is not None else d.death_anim
                d.anim_source = f"seq-prefix '{prefix}'"
                return d
        logger.debug(f"combat: npc {npc_id} '{d.name}' anims -> humanoid "
                     f"fallback (readyanim={ready!r})")
        return d

# ===========================================================================
# Engagement helpers (moved from api/npc/npc_death at Merge 1)
# ===========================================================================

def _ensure_npc_hp(npc_combat, npc):
    """Lazy hp init on first engagement. Caller passes self.npc_combat."""
    if npc.max_hp <= 0:
        defs = npc_combat.get(npc.type_id)
        npc.max_hp = defs.hitpoints
        npc.hp = defs.hitpoints
