"""Aggregate all per-room furniture & space definitions."""

from content.skills.construction.rooms.achievement_gallery import (
    FURNITURE_ACHIEVEMENT_GALLERY, SPACES_ACHIEVEMENT_GALLERY,
)
from content.skills.construction.rooms.bedroom import (
    FURNITURE_BEDROOM, SPACES_BEDROOM,
)
from content.skills.construction.rooms.chapel import (
    FURNITURE_CHAPEL, SPACES_CHAPEL,
)
from content.skills.construction.rooms.combat_room import (
    FURNITURE_COMBAT_ROOM, SPACES_COMBAT_ROOM,
)
from content.skills.construction.rooms.costume_room import (
    FURNITURE_COSTUME_ROOM, SPACES_COSTUME_ROOM,
)
from content.skills.construction.rooms.dining_room import (
    FURNITURE_DINING_ROOM, SPACES_DINING_ROOM,
)
from content.skills.construction.rooms.dungeon import (
    FURNITURE_DUNGEON, SPACES_DUNGEON,
)
from content.skills.construction.rooms.formal_garden import (
    FURNITURE_FORMAL_GARDEN, SPACES_FORMAL_GARDEN,
)
from content.skills.construction.rooms.games_room import (
    FURNITURE_GAMES_ROOM, SPACES_GAMES_ROOM,
)
from content.skills.construction.rooms.garden import (
    FURNITURE_GARDEN, SPACES_GARDEN,
)
from content.skills.construction.rooms.kitchen import (
    FURNITURE_KITCHEN, SPACES_KITCHEN,
)
from content.skills.construction.rooms.league_hall import (
    FURNITURE_LEAGUE_HALL, SPACES_LEAGUE_HALL,
)
from content.skills.construction.rooms.menagerie import (
    FURNITURE_MENAGERIE, SPACES_MENAGERIE,
)
from content.skills.construction.rooms.oubliette import (
    FURNITURE_OUBLIETTE, SPACES_OUBLIETTE,
)
from content.skills.construction.rooms.parlour import (
    FURNITURE_PARLOUR, SPACES_PARLOUR,
)
from content.skills.construction.rooms.portal_chamber import (
    FURNITURE_PORTAL_CHAMBER, SPACES_PORTAL_CHAMBER,
)
from content.skills.construction.rooms.portal_nexus import (
    FURNITURE_PORTAL_NEXUS, SPACES_PORTAL_NEXUS,
)
from content.skills.construction.rooms.quest_hall import (
    FURNITURE_QUEST_HALL, SPACES_QUEST_HALL,
)
from content.skills.construction.rooms.skill_hall import (
    FURNITURE_SKILL_HALL, SPACES_SKILL_HALL,
)
from content.skills.construction.rooms.study import (
    FURNITURE_STUDY, SPACES_STUDY,
)
from content.skills.construction.rooms.superior_garden import (
    FURNITURE_SUPERIOR_GARDEN, SPACES_SUPERIOR_GARDEN,
)
from content.skills.construction.rooms.throne_room import (
    FURNITURE_THRONE_ROOM, SPACES_THRONE_ROOM,
)
from content.skills.construction.rooms.treasure_room import (
    FURNITURE_TREASURE_ROOM, SPACES_TREASURE_ROOM,
)
from content.skills.construction.rooms.workshop import (
    FURNITURE_WORKSHOP, SPACES_WORKSHOP,
)


ALL_FURNITURE = {
    **FURNITURE_ACHIEVEMENT_GALLERY,
    **FURNITURE_BEDROOM,
    **FURNITURE_CHAPEL,
    **FURNITURE_COMBAT_ROOM,
    **FURNITURE_COSTUME_ROOM,
    **FURNITURE_DINING_ROOM,
    **FURNITURE_DUNGEON,
    **FURNITURE_FORMAL_GARDEN,
    **FURNITURE_GAMES_ROOM,
    **FURNITURE_GARDEN,
    **FURNITURE_KITCHEN,
    **FURNITURE_LEAGUE_HALL,
    **FURNITURE_MENAGERIE,
    **FURNITURE_OUBLIETTE,
    **FURNITURE_PARLOUR,
    **FURNITURE_PORTAL_CHAMBER,
    **FURNITURE_PORTAL_NEXUS,
    **FURNITURE_QUEST_HALL,
    **FURNITURE_SKILL_HALL,
    **FURNITURE_STUDY,
    **FURNITURE_SUPERIOR_GARDEN,
    **FURNITURE_THRONE_ROOM,
    **FURNITURE_TREASURE_ROOM,
    **FURNITURE_WORKSHOP,
}


ALL_SPACES = {
    **SPACES_ACHIEVEMENT_GALLERY,
    **SPACES_BEDROOM,
    **SPACES_CHAPEL,
    **SPACES_COMBAT_ROOM,
    **SPACES_COSTUME_ROOM,
    **SPACES_DINING_ROOM,
    **SPACES_DUNGEON,
    **SPACES_FORMAL_GARDEN,
    **SPACES_GAMES_ROOM,
    **SPACES_GARDEN,
    **SPACES_KITCHEN,
    **SPACES_LEAGUE_HALL,
    **SPACES_MENAGERIE,
    **SPACES_OUBLIETTE,
    **SPACES_PARLOUR,
    **SPACES_PORTAL_CHAMBER,
    **SPACES_PORTAL_NEXUS,
    **SPACES_QUEST_HALL,
    **SPACES_SKILL_HALL,
    **SPACES_STUDY,
    **SPACES_SUPERIOR_GARDEN,
    **SPACES_THRONE_ROOM,
    **SPACES_TREASURE_ROOM,
    **SPACES_WORKSHOP,
}
