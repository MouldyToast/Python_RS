"""api/account/character/persistence_registry.py — pluggable save/load
segments for character data.

OpenRune equivalent: CharacterDataStage.Pipeline registered via
addSetBinding<CharacterDataStage.Pipeline>() in CharacterModule.kt.

Each feature defines a PersistenceSegment subclass that knows how to
save and load its own data, registered during PluginScript.startup():

    class SocialPlugin(PluginScript):
        def startup(self, bus, server):
            server.persistence_registry.register(SocialPersistence())

Save files gain one top-level key per segment. Existing core keys
(stats, worn, debug_inv, varps, obj_charges, saved_autocast, ...)
continue through character_data.py/character_applier.py untouched —
parse_save_dict ignores unknown keys, so the two pipelines coexist in
the same file.

Wire-up (one-time, three_extension_points patch):
  save: AccountSavingService merges save_all(session) into
        player.to_save_dict() before repository.save.
  load: AccountLoader.apply_entity calls load_all(session, save_dict)
        after the core applier — still BEFORE send_login_packets, so
        segment state (e.g. SocialState) is restored before the login
        packet builders and session_login subscribers read it.
        AccountLoader.apply_varps calls after_varps following the later
        varp overlay, so dependent segments can reconcile against it.
"""
import logging

logger = logging.getLogger("rsprox.persistence")

__all__ = ["PersistenceSegment", "PersistenceRegistry"]


class PersistenceSegment:
    """Base class for a pluggable save/load data segment.

    OpenRune equivalent: CharacterDataStage.Segment +
    CharacterDataStage.Pipeline combined into one class (OpenRune
    separates them because Guice handles construction; we don't need
    that indirection).

    Subclasses set `key` (the JSON field name in the save file) and
    implement save() and load().
    """

    key: str = ""

    def save(self, session):
        """Extract this segment's data from the session for saving.
        Return None to skip (nothing to save).
        Return any JSON-serializable value (dict, list, etc.)."""
        raise NotImplementedError

    def after_varps(self, session, data):
        """Optional reconciliation after restored varps overwrite login defaults."""

    def load(self, session, data):
        """Apply loaded data to the session during login.
        `data` is whatever save() returned when the character was
        saved."""
        raise NotImplementedError


class PersistenceRegistry:
    """Collects PersistenceSegment instances from feature plugins."""

    def __init__(self):
        self._segments = []      # list[PersistenceSegment]

    def register(self, segment):
        if not segment.key:
            raise ValueError(
                f"{segment.__class__.__name__} has no key set")
        for existing in self._segments:
            if existing.key == segment.key:
                raise ValueError(
                    f"Persistence key '{segment.key}' already registered "
                    f"by {existing.__class__.__name__}")
        self._segments.append(segment)
        logger.info(f"  persistence segment: '{segment.key}' "
                    f"({segment.__class__.__name__})")

    def save_all(self, session):
        """Collect all plugin segment data for saving.
        Returns {key: data} to merge into the save dict. Exception-safe
        per segment: a broken segment loses only its own key (matches
        AccountSavingService's never-break-the-logout-drain policy)."""
        result = {}
        for seg in self._segments:
            try:
                data = seg.save(session)
                if data is not None:
                    result[seg.key] = data
            except Exception:
                logger.exception(
                    f"Persistence save error for '{seg.key}'")
        return result

    def login_position(self, save_dict):
        """Resolve an optional destination before REBUILD_LOGIN, without loading live state."""
        for segment in self._segments:
            if segment.key not in save_dict:
                continue
            resolve = getattr(segment, "login_position", None)
            if resolve is not None:
                try:
                    destination = resolve(save_dict[segment.key])
                except Exception:
                    logger.exception("Invalid login position for %s", segment.key)
                    continue
                if destination is not None:
                    return destination
        return None

    def load_all(self, session, save_dict):
        """Apply all plugin segment data from a save file. Segments
        whose key is absent are skipped (new character / feature added
        after the save was written)."""
        if not save_dict:
            return
        for seg in self._segments:
            if seg.key in save_dict:
                try:
                    seg.load(session, save_dict[seg.key])
                except Exception:
                    logger.exception(
                        f"Persistence load error for '{seg.key}'")

    def after_varps(self, session, save_dict):
        """Reconcile feature state against the final restored varp values."""
        if not save_dict:
            return
        for seg in self._segments:
            if seg.key in save_dict:
                try:
                    seg.after_varps(session, save_dict[seg.key])
                except Exception:
                    logger.exception(
                        f"Persistence varp reconciliation error for '{seg.key}'")
