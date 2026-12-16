"""Apply account identity before LOGIN_OK, then gameplay and plugin state.

The initial rebuild uses the same snapshot as the account identity. Restore
containers after their defaults exist. Restore varps after login packets set
the client template, then reconcile the dependent plugin state.
"""

import logging

from api.account.character.character_applier import CharacterApplier
from api.account.character.character_repository import CharacterRepository
from api.account.character.main.character_account_applier import CharacterAccountApplier
from api.account.character.persistence_registry import PersistenceRegistry

logger = logging.getLogger("rsprox.account")


class AccountLoader:
    def __init__(self, repository: CharacterRepository, applier: CharacterApplier,
                 account_applier: CharacterAccountApplier, persistence_registry: PersistenceRegistry):
        self.repository = repository
        self.account_applier = account_applier
        self.applier = applier
        self.persistence_registry = persistence_registry

    def apply_account(self, player, username, save_dict):
        segment = self.repository.account_segment(username, save_dict)
        self.account_applier.apply(player, segment)

    def load(self, username):
        """Save dict for username, or None (new character)."""
        d = self.repository.load(username)
        if d is None:
            logger.info(f"'{username}': no save on disk — new character, "
                        f"login defaults stand")
        else:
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
        self.persistence_registry.after_varps(session, save_dict)
        return applied
