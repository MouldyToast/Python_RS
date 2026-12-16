from collections.abc import Generator
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from engine.coroutine.resume.resume_condition import ResumeCondition

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class GameCoroutineSuspension(Generic[T]):
    continuation: Generator[ResumeCondition[Any], T, None]
    condition: ResumeCondition[T]
