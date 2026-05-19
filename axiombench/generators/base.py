from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class InternalStructure:
    """Marker base for all internal problem structures."""
    pass


class BaseGenerator(ABC):
    @abstractmethod
    def generate_structure(self, **params) -> InternalStructure:
        """Build the internal problem structure. No natural language yet."""
        ...

    @abstractmethod
    def render_prompt(self, structure: InternalStructure) -> str:
        """Convert the internal structure to a natural-language prompt."""
        ...

    @abstractmethod
    def get_difficulty_inputs(self, structure: InternalStructure) -> dict[str, Any]:
        """Return the raw inputs needed by Difficulty_Scorer for this domain."""
        ...

    def render_reference_code(self, structure: InternalStructure) -> str | None:
        """Return executable reference code for the solution if applicable."""
        return None
