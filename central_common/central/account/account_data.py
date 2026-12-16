from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from central_common.central.account.rights import Rights
from central_common.central.account.trusted_device_data import TrustedDeviceData
from central_common.central.account.two_factor_auth_data import TwoFactorAuthData


@dataclass(frozen=True, slots=True)
class CharacterData:
    character_id: int
    display_name: str | None
    previous_display_name: str | None
    display_name_changed_at_millis: int | None
    members: bool
    mod_level: str | None
    world_id: int | None
    coord_x: int
    coord_z: int
    coord_level: int
    varps: Mapping[int, int]
    created_at: datetime | None
    last_login: datetime | None
    last_logout: datetime | None
    muted_until: datetime | None
    banned_until: datetime | None
    run_energy: int
    xp_rate: float
    attrs: Mapping[str, Any]
    online_central_world_id: int | None = None
    online_session_heartbeat: datetime | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountData:
    account_id: int
    account_name: str
    rights: Rights
    email: str | None
    discord_id: int | None = None
    trusted_devices: tuple[TrustedDeviceData, ...] = ()
    two_factor_auth: TwoFactorAuthData = field(default_factory=TwoFactorAuthData)
    character_data: CharacterData
