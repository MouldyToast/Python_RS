from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ResumePauseButtonInput:
    component: tuple[int, int]
    subcomponent: int
