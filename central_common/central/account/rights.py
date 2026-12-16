from __future__ import annotations

from enum import Enum


class Rights(Enum):
    NONE = 0, 0
    MOD = 1, 2
    ADMINISTRATOR = 2, 3

    @property
    def client_code(self) -> int:
        return self.value[0]

    @property
    def level(self) -> int:
        return self.value[1]

    def is_at_least(self, other: Rights) -> bool:
        return self.level >= other.level

    def is_higher_than(self, other: Rights) -> bool:
        return self.level > other.level

    def is_lower_than(self, other: Rights) -> bool:
        return self.level < other.level

    def is_one_of(self, *privileges: Rights) -> bool:
        return self in privileges

    def for_wire(self, realm_dev_mode: bool = False) -> Rights:
        return Rights.ADMINISTRATOR if realm_dev_mode else self

    def wire_name(self, realm_dev_mode: bool = False) -> str:
        effective = self.for_wire(realm_dev_mode)
        return "" if effective is Rights.NONE else effective.name

    def satisfies_gate(self, required: Rights) -> bool:
        return self.is_at_least(required)

    @classmethod
    def from_level(cls, level: int) -> Rights:
        return next((entry for entry in cls if entry.level == level), cls.NONE)

    @classmethod
    def parse(cls, name: str) -> Rights:
        normalized = name.strip().upper()
        if normalized == "ADMIN":
            return cls.ADMINISTRATOR
        return cls.__members__.get(normalized, cls.NONE)

    @classmethod
    def from_rights_column(cls, raw: str | None) -> Rights:
        if not raw or not raw.strip():
            return cls.NONE
        return max(map(cls.parse, raw.split(",")), key=lambda entry: entry.level)
