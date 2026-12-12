from dataclasses import dataclass


@dataclass(frozen=True)
class Phase:
    place: str
    form: str
    steps: tuple


OPENING = Phase('middle', 'green', (
        ('clouds', (2269, 3069, 2272, 3069)),
        ('clouds', (2263, 3070, 2266, 3069)),
        ('clouds', (2273, 3072, 2273, 3075)),
        ('clouds', (2263, 3076, 2263, 3073)),
    ))

CLOSING = Phase('middle', 'green', (
        ('ranged', 5),
        ('wait', 1),
        ('clouds', (2269, 3069, 2272, 3069)),
        ('clouds', (2263, 3070, 2266, 3069)),
        ('clouds', (2273, 3072, 2273, 3075)),
        ('clouds', (2263, 3076, 2263, 3073)),
    ))

ROTATIONS = (
    (
        Phase('middle', 'red', (
            ('melee',),
        )),
        Phase('middle', 'blue', (
            ('magic', 4),
        )),
        Phase('south', 'green', (
            ('ranged', 5),
            ('snakeling', (2263, 3076)),
            ('snakeling', (2263, 3073)),
            ('clouds', (2263, 3070, 2266, 3069)),
            ('clouds', (2272, 3069, 2273, 3072)),
            ('snakeling', (2273, 3075)),
            ('snakeling', (2273, 3078)),
        )),
        Phase('middle', 'red', (
            ('melee',),
        )),
        Phase('west', 'blue', (
            ('magic', 5),
        )),
        Phase('south', 'green', (
            ('clouds', (2269, 3069, 2272, 3069)),
            ('clouds', (2263, 3070, 2266, 3069)),
            ('clouds', (2263, 3073, 2263, 3076)),
            ('snakeling', (2272, 3071)),
            ('snakeling', (2273, 3075)),
            ('snakeling', (2273, 3077)),
            ('snakeling', (2273, 3072)),
        )),
        Phase('south', 'blue', (
            ('magic', 5),
            ('snakeling', (2263, 3070)),
            ('clouds', (2266, 3069, 2269, 3069)),
            ('snakeling', (2263, 3076)),
            ('clouds', (2272, 3069, 2273, 3072)),
            ('snakeling', (2263, 3073)),
        )),
        Phase('west', 'green', (
            ('jad', 'ranged', 10),
            ('clouds', (2263, 3070, 2266, 3069)),
            ('clouds', (2269, 3069, 2272, 3069)),
            ('clouds', (2263, 3073, 2263, 3076)),
            ('clouds', (2273, 3072, 2273, 3075)),
        )),
        Phase('middle', 'red', (
            ('melee',),
        )),
    ),
    (
        Phase('middle', 'red', (
            ('melee',),
        )),
        Phase('middle', 'blue', (
            ('magic', 4),
        )),
        Phase('west', 'green', (
            ('clouds', (2273, 3072, 2272, 3069)),
            ('clouds', (2273, 3075, 2273, 3078)),
            ('clouds', (2269, 3069, 2266, 3069)),
            ('wait', 1),
            ('snakeling', (2266, 3069)),
            ('snakeling', (2263, 3070)),
            ('snakeling', (2263, 3073)),
            ('snakeling', (2263, 3076)),
        )),
        Phase('south', 'blue', (
            ('magic', 5),
            ('snakeling', (2263, 3076)),
            ('snakeling', (2263, 3073)),
            ('clouds', (2263, 3070, 2266, 3069)),
            ('clouds', (2272, 3069, 2273, 3072)),
            ('snakeling', (2273, 3075)),
            ('snakeling', (2273, 3078)),
        )),
        Phase('middle', 'red', (
            ('melee',),
        )),
        Phase('east', 'green', (
            ('ranged', 5),
        )),
        Phase('south', 'blue', (
            ('magic', 5),
            ('snakeling', (2263, 3070)),
            ('clouds', (2266, 3069, 2269, 3069)),
            ('snakeling', (2263, 3076)),
            ('clouds', (2272, 3069, 2273, 3072)),
            ('snakeling', (2263, 3073)),
        )),
        Phase('west', 'green', (
            ('jad', 'ranged', 10),
            ('clouds', (2263, 3070, 2266, 3069)),
            ('clouds', (2269, 3069, 2272, 3069)),
            ('clouds', (2263, 3073, 2263, 3076)),
            ('clouds', (2273, 3072, 2273, 3075)),
        )),
        Phase('middle', 'red', (
            ('melee',),
        )),
    ),
    (
        Phase('east', 'green', (
            ('ranged', 5),
            ('snakeling', (2273, 3078)),
            ('snakeling', (2273, 3075)),
            ('snakeling', (2273, 3072)),
        )),
        Phase('middle', 'red', (
            ('clouds', (2273, 3078, 2273, 3075)),
            ('snakeling', (2273, 3072)),
            ('clouds', (2272, 3070, 2269, 3069)),
            ('snakeling', (2266, 3069)),
            ('clouds', (2263, 3070, 2263, 3073)),
            ('snakeling', (2263, 3076)),
            ('melee',),
        )),
        Phase('west', 'blue', (
            ('magic', 5),
        )),
        Phase('south', 'green', (
            ('ranged', 5),
        )),
        Phase('east', 'blue', (
            ('magic', 5),
        )),
        Phase('middle', 'green', (
            ('clouds', (2273, 3078, 2273, 3075)),
            ('clouds', (2273, 3072, 2272, 3069)),
            ('clouds', (2269, 3069, 2266, 3069)),
            ('snakeling', (2263, 3070)),
            ('snakeling', (2263, 3076)),
            ('snakeling', (2263, 3073)),
        )),
        Phase('west', 'green', (
            ('ranged', 5),
        )),
        Phase('middle', 'blue', (
            ('magic', 5),
            ('clouds', (2263, 3076, 2263, 3073)),
            ('clouds', (2263, 3070, 2266, 3069)),
            ('snakeling', (2269, 3069)),
            ('snakeling', (2272, 3069)),
            ('snakeling', (2273, 3072)),
        )),
        Phase('east', 'green', (
            ('jad', 'magic', 10),
        )),
        Phase('middle', 'blue', (
            ('snakeling', (2263, 3076)),
            ('snakeling', (2263, 3070)),
            ('snakeling', (2263, 3072)),
            ('snakeling', (2273, 3078)),
        )),
    ),
    (
        Phase('east', 'blue', (
            ('snakeling', (2272, 3069)),
            ('snakeling', (2273, 3078)),
            ('snakeling', (2273, 3075)),
            ('snakeling', (2273, 3072)),
            ('magic', 6),
        )),
        Phase('south', 'green', (
            ('ranged', 4),
            ('clouds', (2263, 3070, 2269, 3069)),
            ('clouds', (2266, 3069, 2272, 3069)),
        )),
        Phase('west', 'blue', (
            ('snakeling', (2263, 3076)),
            ('snakeling', (2263, 3073)),
            ('snakeling', (2266, 3069)),
            ('snakeling', (2269, 3069)),
            ('magic', 4),
        )),
        Phase('middle', 'red', (
            ('melee',),
            ('clouds', (2263, 3070, 2269, 3069)),
            ('clouds', (2266, 3069, 2272, 3069)),
        )),
        Phase('east', 'green', (
            ('ranged', 4),
        )),
        Phase('south', 'green', (
            ('snakeling', (2263, 3076)),
            ('snakeling', (2263, 3073)),
            ('snakeling', (2263, 3070)),
            ('snakeling', (2273, 3072)),
            ('snakeling', (2273, 3075)),
            ('snakeling', (2273, 3078)),
            ('wait', 1),
            ('clouds', (2273, 3075, 2273, 3078)),
            ('clouds', (2272, 3069, 2273, 3072)),
            ('clouds', (2269, 3069, 2266, 3069)),
        )),
        Phase('west', 'blue', (
            ('magic', 5),
            ('snakeling', (2263, 3076)),
            ('snakeling', (2263, 3073)),
            ('snakeling', (2263, 3070)),
            ('snakeling', (2266, 3069)),
        )),
        Phase('middle', 'green', (
            ('ranged', 5),
        )),
        Phase('middle', 'blue', (
            ('magic', 4),
            ('clouds', (2263, 3073, 2266, 3069)),
            ('clouds', (2263, 3070, 2263, 3076)),
            ('clouds', (2269, 3069, 2272, 3069)),
        )),
        Phase('east', 'green', (
            ('jad', 'magic', 8),
        )),
        Phase('middle', 'blue', (
            ('snakeling', (2263, 3076)),
            ('snakeling', (2263, 3073)),
            ('snakeling', (2273, 3075)),
            ('snakeling', (2273, 3078)),
        )),
    ),
)


ROTATION_PHASES = tuple(
    tuple(f"rotation_{rotation + 1}_phase_{index + 1}" for index in range(len(phases)))
    for rotation, phases in enumerate(ROTATIONS)
)
