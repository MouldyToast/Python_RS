"""
api/skills/skill_xp.py — the single XP entry point for all 24 skills.

Everything that awards XP goes through stat_advance(). That is what makes
the rate knobs, outfit bonuses, invisible level boosts and (eventually)
the level-up presentation apply everywhere at once instead of being
reimplemented per skill.

rsmod equivalents:
  api/player/.../stat/PlayerSkillXP.kt        addXP / checkLevelUp
  api/stats/xpmod/.../XpModifiers.kt          worn outfit percentages
  api/stats/levelmod/.../InvisibleLevels.kt   guild / spec level boosts

Unit convention: stat_advance takes FLOAT wiki xp (37.5 for an oak log).
stats._add_xp takes CENTI-xp. The conversion happens here, once, at the
boundary — skill tables are written in wiki units and never converted by
hand.
"""

__all__ = [
    "InvisibleLevels",
    "XpModifiers",
    "invisible_levels",
    "stat_advance",
    "xp_modifiers",
]

import logging

from config import XP_RATE, XP_RATE_OVERRIDES

logger = logging.getLogger("rsprox.skills")


# ───────────────────────────────────────────────────────────────
# Outfit XP bonuses (rsmod XpModifiers / WornXpModifiers)
# ───────────────────────────────────────────────────────────────

class XpModifiers:
    """Worn-equipment XP percentage bonuses.

    rsmod drives these off two obj params (xpmod_stat, xpmod_percent)
    written by its own cache editor. rsprox-py reads params read-only
    from dump.obj, so instead plugins register their outfit here at
    startup:

        xp_modifiers.register_outfit(STAT_WOODCUTTING, {
            "lumberjack_hat": 4, "lumberjack_top": 8,
            "lumberjack_legs": 6, "lumberjack_boots": 2,
        })

    Percentages are additive, matching the real game (full lumberjack =
    +20%, not compounding).
    """

    def __init__(self):
        self._outfits = {}      # {stat_id: {obj_id: percent}}

    def register_outfit(self, stat_id, pieces):
        """pieces: {obj_id: percent}. Ids must already be resolved."""
        table = self._outfits.setdefault(stat_id, {})
        for obj_id, percent in pieces.items():
            if obj_id in table:
                raise ValueError(
                    f"XP outfit piece {obj_id} registered twice for "
                    f"stat {stat_id}")
            table[obj_id] = percent

    def multiplier(self, session, stat_id):
        """1.0 + (sum of worn piece percentages / 100)."""
        table = self._outfits.get(stat_id)
        if not table:
            return 1.0
        worn = getattr(session, "worn", None)
        if not worn:
            return 1.0
        total = 0
        for entry in worn:
            if entry is None:
                continue
            total += table.get(entry[0], 0)
        return 1.0 + (total / 100.0) if total else 1.0


# ───────────────────────────────────────────────────────────────
# Invisible level boosts (rsmod InvisibleLevels / InvisibleLevelMod)
# ───────────────────────────────────────────────────────────────

class InvisibleLevels:
    """Additive level boosts that affect success ROLLS but not the
    displayed level: Woodcutting/Mining Guild +7, Dragon axe spec,
    Celestial ring, etc.

    Empty is fine — but the hook must exist from day one, because
    retrofitting it later means touching every driver's roll site.

        invisible_levels.register(STAT_WOODCUTTING, lambda s: 7 if in_guild(s) else 0)
    """

    def __init__(self):
        self._mods = {}         # {stat_id: [callable, ...]}

    def register(self, stat_id, fn):
        self._mods.setdefault(stat_id, []).append(fn)

    def get(self, session, stat_id):
        total = 0
        for fn in self._mods.get(stat_id, ()):
            try:
                total += fn(session)
            except Exception:
                logger.exception(
                    f"invisible level mod failed for stat {stat_id}")
        return total


xp_modifiers = XpModifiers()
invisible_levels = InvisibleLevels()


# ───────────────────────────────────────────────────────────────
# The XP entry point
# ───────────────────────────────────────────────────────────────

def stat_advance(session, stat_id, xp, mult=1.0):
    """Award `xp` (float, wiki units) in `stat_id`.

    Rate stack, all multiplicative:
        XP_RATE                       server-wide      (config.py)
        XP_RATE_OVERRIDES[stat_id]    per-skill        (config.py)
        session.xp_rate               per-player       (default 1.0)
        mult                          caller one-off
        outfit multiplier             worn equipment

    Returns the xp actually awarded, after rates.

    NOTE the rate applies to the XP, never to the level thresholds —
    the xp table stays vanilla. Scaling thresholds instead would desync
    level from xp and break every downstream calculation.
    """
    from api.stats.stats import _add_xp

    if xp <= 0:
        return 0.0
    rate = (XP_RATE
            * XP_RATE_OVERRIDES.get(stat_id, 1.0)
            * getattr(session, "xp_rate", 1.0)
            * mult
            * xp_modifiers.multiplier(session, stat_id))
    awarded = xp * rate
    before = session.stats[stat_id][0]
    _add_xp(session, stat_id, int(round(awarded * 100)))   # -> centi-xp
    after = session.stats[stat_id][0]
    if after > before:
        _levelup_present(session, stat_id, after)
    return awarded


def _levelup_present(session, stat_id, new_level):
    """TODO(levelup-presentation) — NOT IMPLEMENTED, DELIBERATELY STUBBED.

    Right now level-up is a chat message only (emitted by
    api/stats/stats._add_xp). The jingle, the level-up interface, the
    fireworks and the flashing stats-tab icon are all missing.

    rsmod is NOT a reference for this. PlayerSkillXP.checkLevelUp only
    calls engineQueueAdvanceStat(stat) and NOTHING in the rsmod tree
    consumes that event — BaseJingles.kt carries exactly three entries
    (death_jingle, death_jingle_2, emote_air_guitar) and no levelup
    handler exists. Do not go looking for it there again.

    Everything needed, already dug out and verified:

      INTERFACE 233 `levelup_display` — server-opened (no clientscript
      references it, so IF_OPENSUB + IF_SETTEXT from here):
          233:1  text1     233:2  text2     233:3  continue
          233:6  attack ... 233:53 woodcutting ... 233:57 sailing
          (one component per stat; all 24 present)

      JINGLE — MIDI_JINGLE is already declared in protocol_defs_r239 as
      (118, 5). rev-239 wire format, verified against rsprot
      protocol/osrs-239/.../MidiJingleEncoder.kt:
          p3(length_millis)    # unused by the modern client -> pass 0
          p2_alt3(jingle_id)
      3 + 2 = 5 bytes, matching the declared length. Both p3
      (protocol_defs_r239.py:358) and p2_alt3 (:398) already exist.
      >> UNKNOWN: the jingle id. jingle.sym is entirely unnamed
      (jingle_0..jingle_314), so this needs one live capture. It is the
      ONLY unknown left in this function.

      FIREWORKS (named in rsmod .data/symbols, no capture needed):
          seq 913  levelup_anim        spotanim 199  levelup_anim
          seq 7636 levelup_99_skill    spotanim 1388 levelup_99_anim
          seq 7637 levelup_max         spotanim 1389 levelup_max

      SETTING GATES — respect all four, do not unconditionally fire:
          20157 option_level_up_message_disabled
           4371 option_level_up_popup_list
          20158 option_level_up_chatbox_list
          20159 option_level_up_guide_list_disabled

      STATS-TAB FLASHING ICON — separate mechanism, easy to miss:
          levelup_list_<skill> varbits (20161+), packed into varps
          levelup_lists_a..d (5459-5462). Client procs
          levelup_list_setvar (9349) / getvar (9348) read them,
          levelup_list_flashicon (9338) animates. Server sets the bit;
          the client clears it when the player opens that skill.

    This is cosmetic and the framework does not depend on it. When it is
    implemented it lands HERE, and all 24 skills inherit it at once.
    """
    return
