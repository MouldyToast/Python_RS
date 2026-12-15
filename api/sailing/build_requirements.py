"""Adapt existing sailing build records to the common recipe validator."""

from api.skills.build_requirements import BuildRequirements
from api.stats.stats import STAT_CONSTRUCTION, STAT_SAILING


def sailing_requirements(sailing, construction, materials, required_unlocks=()):
    return BuildRequirements(((STAT_SAILING, sailing), (STAT_CONSTRUCTION, construction)),
                             materials, required_unlocks)
