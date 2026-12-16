from dataclasses import dataclass

from engine.utils_bits.bits import int32


_MAX_INT = (1 << 31) - 1


@dataclass(slots=True, eq=False)
class MapClock:
    cycle: int = 0

    def tick(self) -> None:
        if self.cycle >= _MAX_INT:
            raise OverflowError("Map clock exhausted")
        self.cycle += 1

    def __mod__(self, cycles: int) -> int:
        remainder = abs(self.cycle) % abs(cycles)
        return -remainder if self.cycle < 0 else remainder

    def __add__(self, cycles: int) -> int:
        return int32(min(self.cycle + cycles, _MAX_INT))

    def __sub__(self, cycles: int) -> int:
        return int32(self.cycle - cycles)

    def __lt__(self, value: int) -> bool:
        return self.cycle < value

    def __le__(self, value: int) -> bool:
        return self.cycle <= value

    def __gt__(self, value: int) -> bool:
        return self.cycle > value

    def __ge__(self, value: int) -> bool:
        return self.cycle >= value
