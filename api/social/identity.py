"""Revision 243 social names are distinct from filesystem account keys."""

from api.account.character.character_repository import account_key

_SEPARATORS = " _-\xa0"
_FOLD = {ch: plain for plain, chars in (
    ("_", _SEPARATORS), ("a", "ÀÁÂÃÄàáâãä"), ("c", "Çç"), ("e", "ÈÉÊËèéêë"),
    ("i", "ÍÎÏíîï"), ("n", "Ññ"), ("o", "ÒÓÔÕÖòóôõö"), ("u", "ÙÚÛÜùúûü"),
    ("b", "ß"), ("y", "ÿŸ"),
) for ch in chars}
_FOLD.update({ch: ch.lower() for ch in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#[]"})


def clean_name(name):
    """Username.cleanName checks the UTF-16 length before filtering."""
    if not isinstance(name, str):
        return None
    text = name.strip(_SEPARATORS)
    if not 1 <= len(text) <= 12 or len(text) + sum(ord(c) > 65535 for c in text) > 12:
        return None
    return "".join(_FOLD.get(c, "") for c in text) or None


def display_key(name):
    """Never send malformed or markup-bearing account data as a name."""
    key = clean_name(name)
    if key and len(name) <= 12 and all(c in _FOLD for c in name):
        return key
    return None


class SocialNames:
    """One owner per clean spelling, including offline accounts. Fail closed on collisions."""

    def __init__(self):
        self.owners = {}

    def register(self, name):
        key = display_key(name)
        if key is None:
            return
        try:
            owner = account_key(name)
        except ValueError:
            return
        if self.owners.setdefault(key, owner) != owner:
            self.owners[key] = None

    def ambiguous(self, key):
        return key in self.owners and self.owners[key] is None


class Contacts:
    """Index usable rows while retaining original JSON entries and their order."""

    def __init__(self, entries=()):
        self._rows = {}
        self._saved = list(entries)
        for name in self._saved:
            key = display_key(name)
            if key and len(self._rows) < 400:
                self._rows.setdefault(key, name)

    def __iter__(self):
        return iter(self._rows.values())

    def __len__(self):
        return len(self._rows)

    def has(self, key):
        return key in self._rows

    def add(self, name):
        key = display_key(name)
        if not key or key in self._rows or len(self) >= 400:
            return False
        self._rows[key] = name
        self._saved.append(name)
        return True

    def remove(self, name):
        key = display_key(name)
        if key not in self._rows:
            return None
        self._saved = [entry for entry in self._saved if display_key(entry) != key]
        return self._rows.pop(key)

    def saved(self):
        return self._saved.copy()
