from dataclasses import dataclass, field

from content.raids.toa.party.toa_invocation import EXCLUSIVE_GROUPS, INVOCATIONS, LEAGUES_GROUP


@dataclass
class ToaPartySettings:
    raid_level: int = 0
    kc_requirement: int = 0
    invocations: list[int] = field(default_factory=lambda: [0, 0, 0])

    @property
    def active_invocations(self):
        return _inv_count(self)

    def toggle(self, index):
        return _inv_toggle(self, index)

    def load(self, fields):
        self.invocations = _sanitize_invocations(fields)
        _recompute_raid_level(self)


def _inv_field_pos(bit):
    """param_1159 → (bitfield index, bit position)."""
    if bit > 61:
        return 2, bit - 62
    if bit > 30:
        return 1, bit - 31
    return 0, bit


def _inv_is_set(party, idx):
    bit = INVOCATIONS[idx][0]
    field, pos = _inv_field_pos(bit)
    return (party.invocations[field] >> pos) & 1


def _inv_count(party):
    return sum(1 for i in range(len(INVOCATIONS)) if _inv_is_set(party, i))


def _recompute_raid_level(party):
    party.raid_level = sum(
        INVOCATIONS[i][2] for i in range(len(INVOCATIONS))
        if _inv_is_set(party, i))


def _inv_toggle(party, idx):
    """Toggle invocation `idx`.  Activating a member of an exclusive
    tier ladder (groups 3/4/5/6) deactivates its siblings first.
    Returns False for refused toggles (leagues-only)."""
    bit, group, _level, _name = INVOCATIONS[idx]
    if group == LEAGUES_GROUP:
        return False
    field, pos = _inv_field_pos(bit)
    if _inv_is_set(party, idx):
        party.invocations[field] &= ~(1 << pos)
    else:
        if group in EXCLUSIVE_GROUPS:
            for j, (b2, g2, _l2, _n2) in enumerate(INVOCATIONS):
                if g2 == group and j != idx and _inv_is_set(party, j):
                    f2, p2 = _inv_field_pos(b2)
                    party.invocations[f2] &= ~(1 << p2)
        party.invocations[field] |= 1 << pos
    _recompute_raid_level(party)
    return True


def _sanitize_invocations(fields):
    """Mask loaded preset bitfields to bits that exist in the table,
    excluding leagues-only invocations."""
    masks = [0, 0, 0]
    for bit, group, _level, _name in INVOCATIONS:
        if group == LEAGUES_GROUP:
            continue
        field, pos = _inv_field_pos(bit)
        masks[field] |= 1 << pos
    return [fields[i] & masks[i] for i in range(3)]
