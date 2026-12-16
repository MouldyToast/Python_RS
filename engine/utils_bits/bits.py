"""Fixed-width integer operations shared by engine value types."""


def int32(value: int) -> int:
    return (value + (1 << 31)) % (1 << 32) - (1 << 31)
