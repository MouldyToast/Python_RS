"""api/account/saver/account_saving_service.py — when + what to write.

rsmod equivalent: AccountSavingService.kt — minus the async executor,
request batching, per-request timeouts, retry counters, and
consecutive-failure backoff. That machinery is rsmod's answer to a
contended database under many simultaneous logouts; here one player
writes a few KB to a local JSON file, so the save is a synchronous
call inside the logout drain (persistence_arc_plan_v1.md, Sitting
S-B). If autosave-under-play ever makes write latency matter, the
async wrapper goes HERE — call sites just call save().

What it consumes: session.player.to_save_dict() — the Group P
contract. The service never reaches into entity fields itself; the
entity owns its snapshot, the repository owns the bytes.

Failure policy: a save failure must never break the logout drain
(the session still has to be popped/unregistered or the slot leaks),
so save() catches everything and logs. The previous save file stays
intact on any failure — the repository's atomic write guarantees a
torn write can't destroy it.
"""

import logging

from api.account.character.character_repository import CharacterRepository
from api.account.character.persistence_registry import PersistenceRegistry

logger = logging.getLogger("rsprox.account")


class AccountSavingService:
    def __init__(self, repository: CharacterRepository, persistence_registry: PersistenceRegistry):
        self.repository = repository
        self.persistence_registry = persistence_registry

    def save(self, session):
        """Persist the session's entity. Returns True on success.
        Exception-safe: failures are logged, never raised (the logout
        drain must complete its slot cleanup regardless)."""
        try:
            player = getattr(session, "player", None)
            if player is None:
                logger.warning(
                    f"save skipped: session for "
                    f"'{getattr(session, 'username', '?')}' has no entity")
                return False
            # Plugin persistence segments run BEFORE the core snapshot:
            # a segment may normalize entity state for saving (sailing
            # rewrites aboard instance coords to the dock anchor so the
            # core dict never holds instance space). Safe: save() runs
            # only at logout or shutdown — no autosave exists — so the
            # session is being torn down. save_all is exception-safe
            # per segment (never breaks the logout drain); merged in
            # alongside the core Group P fields, one top-level key per
            # segment. parse_save_dict ignores unknown keys, so core
            # loading is unaffected.
            seg_data = self.persistence_registry.save_all(session)
            d = player.to_save_dict()
            d.update(seg_data)
            baseline = getattr(session, "_login_varp_baseline", None)
            if baseline is not None and d.get("varps") is not None:
                # Diff-save: drop varps whose value matches the login
                # template baseline — the template is the single source
                # for those, and saving them would freeze this
                # session's template over future improvements. Varps
                # set/changed in play (settings, gameplay state) differ
                # from the baseline and persist.
                d["varps"] = {k: v for k, v in d["varps"].items()
                              if baseline.get(k) != v}
            # Credential metadata: the login handshake stashed the account's
            # password hash on the session (net role). It is not part of the
            # entity's to_save_dict() (game state), so merge it in here as a
            # top-level key. parse_save_dict ignores it on load.
            pw_hash = getattr(session, "password_hash", None)
            if pw_hash:
                d["password_hash"] = pw_hash
            self.repository.save(player.username, d)
            logger.info(f"Saved '{player.username}'")
            return True
        except Exception:
            logger.exception(
                f"save FAILED for "
                f"'{getattr(session, 'username', '?')}' — previous save "
                f"file (if any) is intact (atomic write)")
            return False
