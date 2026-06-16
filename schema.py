"""
schema.py – DataPoint node types (knowledge-graph schema) and
            Pydantic model for LLM entity extraction.
"""
from typing import List, Optional
from pydantic import BaseModel
from cognee.low_level import DataPoint


# ── Graph node types ────────────────────────────────────────────────────────

class Muscle(DataPoint):
    """A muscle or muscle group, e.g. 'abs', 'triceps', 'lats'."""
    name: str
    metadata: dict = {"index_fields": ["name"]}


class BodyPart(DataPoint):
    """A general body region, e.g. 'waist', 'back', 'chest'."""
    name: str
    metadata: dict = {"index_fields": ["name"]}


class Equipment(DataPoint):
    """Equipment used to perform an exercise, e.g. 'body weight', 'cable'."""
    name: str
    metadata: dict = {"index_fields": ["name"]}


class Category(DataPoint):
    """Exercise category, e.g. 'waist', 'back', 'chest'."""
    name: str
    metadata: dict = {"index_fields": ["name"]}


class MuscleGroup(DataPoint):
    """Primary muscle group, e.g. 'hip flexors', 'obliques', 'biceps'."""
    name: str
    metadata: dict = {"index_fields": ["name"]}


class ExerciseType(DataPoint):
    """
    Shared hub node so every Exercise connects to a common 'Exercise' type node.
    Instantiated once and reused across all exercises.
    """
    name: str = "Exercise"


class Exercise(DataPoint):
    """
    Core exercise node.

    Graph edges
    -----------
    belongs_to      -> BodyPart
    falls_under     -> Category
    requires        -> Equipment
    primary_group   -> MuscleGroup
    targets         -> Muscle          (primary target)
    works_secondary -> List[Muscle]    (secondary muscles)
    is_type         -> ExerciseType
    """
    exercise_id:     str
    name:            str
    level:           int
    instructions:    str

    belongs_to:      BodyPart
    falls_under:     Category
    requires:        Equipment
    primary_group:   MuscleGroup
    targets:         Muscle
    works_secondary: List[Muscle] = []
    is_type:         ExerciseType

    metadata: dict = {"index_fields": ["name", "instructions"]}


# ── LLM entity-extraction model ─────────────────────────────────────────────

class ExerciseEntities(BaseModel):
    """
    Structured output returned by the LLM entity-extraction prompt.
    All fields are optional – only extracted values are populated.
    """
    name:         Optional[str] = None
    body_part:    Optional[str] = None
    category:     Optional[str] = None
    equipment:    Optional[str] = None
    muscle_group: Optional[str] = None
    target:       Optional[str] = None
    level:        Optional[int] = None

    def to_search_terms(self) -> str:
        """Concatenate non-None values into a single search query string."""
        parts = [v for v in [
            self.name, self.body_part, self.category,
            self.equipment, self.muscle_group, self.target,
            str(self.level) if self.level else None,
        ] if v]
        return " ".join(parts)

    def as_display_dict(self) -> dict:
        return {k: v for k, v in self.model_dump().items() if v is not None}
