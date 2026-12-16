class BlockAccessFlag:
    NORTH = 0x1
    EAST = 0x2
    SOUTH = 0x4
    WEST = 0x8
    DIRECTIONS = NORTH | EAST | SOUTH | WEST
    ALL_APPROACHES = 0x1F
