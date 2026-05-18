from abc import ABC, abstractmethod
from typing import Any

from axiombench.generators.base import InternalStructure


class BaseSolver(ABC):
    @abstractmethod
    def solve(self, structure: InternalStructure) -> Any:
        """Compute the deterministic answer from the internal structure."""
        ...
