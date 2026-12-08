"""api/account/character/character_applier.py — apply loaded segments.

rsmod equivalent: CharacterDataStage.Applier (+ CharacterStatApplier
as the per-segment pattern).

Invoked at login AFTER the default containers exist
(session.varps = PlayerVarps(...) and combat_system.init_session())
and BEFORE send_login_packets — the applier overwrites the initialized
defaults with the loaded segments, so the login packets are built from
the restored state (persistence_arc_plan_v1.md, Sitting S-C hook).

The applier-not-entity rule (settled contract): this is the ONLY place
loaded varp values touch a live PlayerVarps — via set_varp(), which
also marks them dirty so the normal login flush sends them to the
client. The Player entity never constructs protocol objects — it only
produces the save dict (to_save_dict); every dict→session conversion
happens here.

New-character path: apply(session, None) is a no-op returning [] —
the init_session defaults (+ the quest_completion_varps template,
wired in Sitting S-C) stand.
"""

from engine.game.inv import get_inv
from engine.game.item import item_stack
from api.account.character.character_data import (
    CharacterAutocastData,
    CharacterCoreData,
    CharacterInvsData,
    CharacterObjChargesData,
    CharacterStatData,
    CharacterVarpData,
    parse_save_dict,
)

_CORE_FIELDS = ("spawn_x", "spawn_z", "spawn_level",
                "cur_x", "cur_z", "cur_level",
                "running", "hp", "max_hp", "music_mode")


class CharacterApplier:
    """Applies a save dict's segments to a live session. Stateless."""

    def apply(self, session, save_dict, varps=True):
        """Apply every segment present in save_dict to session.
        Returns the applied segment class names (login log line).
        save_dict None (new character) → no-op, [].

        varps=False skips the varp segment — the login split
        (Sitting S-C): entity segments apply BEFORE send_login_packets
        (its packet builders read stats/worn/coords/music_mode), but
        send_login_packets opens with pv.reset() + the login varp
        template, so loaded varps must apply AFTER it via
        apply_varps() or they'd be wiped."""
        applied = []
        for seg in parse_save_dict(save_dict):
            if not varps and isinstance(seg, CharacterVarpData):
                continue
            if isinstance(seg, CharacterCoreData):
                self._apply_core(session, seg)
            elif isinstance(seg, CharacterStatData):
                self._apply_stats(session, seg)
            elif isinstance(seg, CharacterInvsData):
                self._apply_invs(session, seg)
            elif isinstance(seg, CharacterObjChargesData):
                session.obj_charges = dict(seg.charges)
            elif isinstance(seg, CharacterAutocastData):
                self._apply_autocast(session, seg)
            elif isinstance(seg, CharacterVarpData):
                self._apply_varps(session, seg)
            else:                                   # pragma: no cover
                raise TypeError(f"no applier for segment {type(seg).__name__}")
            applied.append(type(seg).__name__)
        return applied

    def apply_varps(self, session, save_dict):
        """Apply ONLY the varp segment — the post-send_login_packets
        half of the login split. set_varp's change detection means
        values identical to the login template produce no dirty entry:
        only the player's diffs from the template get flushed."""
        for seg in parse_save_dict(save_dict):
            if isinstance(seg, CharacterVarpData):
                self._apply_varps(session, seg)
                return True
        return False

    # ── per-segment appliers ───────────────────────────────────────────

    def _apply_core(self, session, seg):
        for f in _CORE_FIELDS:
            val = getattr(seg, f)
            if val is not None:
                setattr(session, f, val)

    def _apply_stats(self, session, seg):
        """Restore {stat_id: [level, centi_xp]} — the loader restores
        vis (== base until boosts exist; CharacterStatApplier.kt sets
        current from vis the same way). max_hp is NOT derived here:
        it's the persisted base-hp slot in the core segment.

        Behavior note (justified addition): player_info_state.combat_level
        is only written at init_session and on stat change — without a
        recompute here, a restored player shows the default combat
        level to other clients until a stat changes. Guarded on the
        protocol state existing so offline tests need no protocol
        objects; live sessions always carry player_info_state."""
        session.stats = {row.stat: [row.vis_level, row.fine_xp]
                         for row in seg.rows}
        # Backfill any new stats not in the saved data (e.g. stat 24
        # "unreleased" added when NUM_STATS went 24→25).
        from api.stats.stats import NUM_STATS
        for _sid in range(NUM_STATS):
            if _sid not in session.stats:
                session.stats[_sid] = [1, 0]
        pis = getattr(session, "player_info_state", None)
        if pis is not None:
            from api.combat.combat_formulas.combat_formulas import combat_level
            pis.combat_level = combat_level(session.stats)

    def _apply_invs(self, session, seg):
        """[rsmod CharacterInventoryApplier.apply] — getOrPut the
        container, write the stored slots.

        clear() first because we apply onto init_session's defaults,
        where rsmod applies onto a fresh map. Without it, a container
        that had items at login keeps any slot the save doesn't
        mention."""
        for data in seg.invs:
            inv = get_inv(session, data.inv_id)
            inv.clear()
            for row in data.rows:
                inv[row.slot] = item_stack(row.obj, row.count, row.meta)

    def _apply_autocast(self, session, seg):
        if seg.saved is not None:
            session.saved_autocast = dict(seg.saved)
        # defensive may be meaningfully None (never toggled) — only a
        # non-None value overwrites; a None leaves the fresh default.
        if seg.defensive is not None:
            session._autocast_defensive = seg.defensive

    def _apply_varps(self, session, seg):
        """Push loaded varp values into the LIVE PlayerVarps via
        set_varp — values land in the map AND the dirty set, so the
        normal flush machinery sends them after VARP_RESET at login."""
        varps = session.varps
        for varp_id, value in seg.varps.items():
            varps.set_varp(varp_id, value)
