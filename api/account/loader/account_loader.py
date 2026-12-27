"""api/account/loader/account_loader.py — load-or-create at login.

rsmod equivalent: the AccountLoaderService/pipeline `append` (existing
character) vs `create` (new character) split — collapsed to the
offline shape: one repository read, one applier, no async service.

Login flow (persistence_arc_plan_v1.md, Sitting S-C):
  hook 1 — after combat_system.init_session, BEFORE send_login_packets:
      loaded = loader.load(session.username)
      loader.apply_entity(session, loaded)
    Entity segments (coords/hp/stats/worn/music_mode/autocast/charges)
    land before send_login_packets so its packet builders read the
    restored state. The varp segment is deliberately skipped:
    send_login_packets opens with pv.reset() + the login varp template
    (UI defaults, music unlocks, clientcode varps, quest template) and
    would wipe anything applied earlier.
  hook 2 — AFTER send_login_packets + sync_run_varp_login:
      loader.apply_varps(session, loaded)
    Loaded values overwrite the just-applied template in the live
    PlayerVarps; set_varp's change detection means only the player's
    diffs from the template are dirtied for the follow-up flush.

New characters: load() returns None, both apply calls no-op, and the
login defaults stand — init_session containers plus the varp template,
whose quest_completion_varps block is thereby the new-character varp
defaults (returning characters overwrite it with their saved diffs).
"""

import logging

from api.account.character.character_applier import CharacterApplier

logger = logging.getLogger("rsprox.account")


class AccountLoader:
    def __init__(self, repository, applier=None, persistence_registry=None):
        self.repository = repository
        self.applier = applier if applier is not None else CharacterApplier()
        self.persistence_registry = persistence_registry

    def load(self, username):
        """Save dict for username, or None (new character)."""
        d = self.repository.load(username)
        if d is None:
            logger.info(f"'{username}': no save on disk — new character, "
                        f"login defaults stand")
        else:
            # The first build is sent before entity and varp restoration.
            if self.persistence_registry is not None:
                position = self.persistence_registry.login_position(d)
                if position is not None:
                    x, z, level = position
                    d = dict(d, cur_x=x, cur_z=z, cur_level=level)
            logger.info(f"'{username}': save loaded "
                        f"(pos {d.get('cur_x')},{d.get('cur_z')},"
                        f"{d.get('cur_level')}, hp {d.get('hp')})")
        return d

    def apply_entity(self, session, save_dict):
        """Hook 1 — entity segments only (varps excluded)."""
        if save_dict is None:
            return []
        applied = self.applier.apply(session, save_dict, varps=False)
        # Plugin persistence segments load after the core entity
        # segments, still inside hook 1 — BEFORE send_login_packets —
        # so segment state (e.g. SocialState) is restored before the
        # login packet builders / session_login subscribers read it.
        if self.persistence_registry is not None:
            self.persistence_registry.load_all(session, save_dict)
        if applied:
            logger.info(f"'{getattr(session, 'username', '?')}': applied "
                        f"{', '.join(applied)}")
        return applied

    def apply_varps(self, session, save_dict):
        """Hook 2 — restore live varps, then reconcile dependent segments."""
        if save_dict is None:
            return False
        applied = self.applier.apply_varps(session, save_dict)
        if self.persistence_registry is not None:
            self.persistence_registry.after_varps(session, save_dict)
        return applied
