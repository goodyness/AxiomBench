from abc import ABC, abstractmethod
from typing import Any

from axiombench.generators.base import InternalStructure


class BaseVerifier(ABC):
    @abstractmethod
    def verify(self, structure: InternalStructure, solver_answer: Any) -> bool:
        """Independently confirm the solver's answer. Returns True iff correct."""
        ...
