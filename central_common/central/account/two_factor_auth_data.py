from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True, slots=True)
class TwoFactorAuthData:
    two_factor_secret: str | None = field(default=None, repr=False)
    two_factor_recovery_codes: str | None = field(default=None, repr=False)
    two_factor_confirmed_at: datetime | None = None

    @property
    def two_factor_confirmed(self) -> bool:
        return bool(self.two_factor_secret and self.two_factor_secret.strip()) and self.two_factor_confirmed_at is not None
