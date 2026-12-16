# OpenRune-Server: engine/routefinder/src/main/kotlin/org/rsmod/routefinder/flag/DirectionFlag.kt
NORTH = 0x1
EAST = 0x2
SOUTH = 0x4
WEST = 0x8
SOUTH_WEST = WEST | SOUTH
NORTH_WEST = WEST | NORTH
SOUTH_EAST = EAST | SOUTH
NORTH_EAST = EAST | NORTH
