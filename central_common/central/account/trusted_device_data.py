from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class TrustedDeviceData:
    device_id: int
    verified_at: datetime
