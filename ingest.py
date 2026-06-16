"""
ingest.py – Build DataPoint graph objects and load them into cognee
            using the BYOG (Bring Your Own Graph) pipeline pattern.
"""
import logging
from typing import Any

from cognee.pipelines import run_tasks, Task
from cognee.tasks.storage import add_data_points
from cognee.tasks.storage.index_graph_edges import index_graph_edges
from cognee.modules.data.methods import load_or_create_datasets

from schema import (
    Muscle, BodyPart, Equipment, Category, MuscleGroup,
    ExerciseType, Exercise,
)
from data import SAMPLE_EXERCISES

logger = logging.getLogger("exercise_poc.ingest")

# Singleton hub node shared by every Exercise
_EXERCISE_TYPE_NODE = ExerciseType()

# ── Node caches (deduplication) ─────────────────────────────────────────────
_cache: dict[tuple, Any] = {}


def _get(cls, name: str):
    """Return a cached node or create a new one."""
    key = (cls.__name__, name.strip().lower())
    if key not in _cache:
        _cache[key] = cls(name=name.strip().lower())
    return _cache[key]


def build_exercise_nodes(raw_list: list[dict] = None) -> list[Exercise]:
    """
    Convert raw exercise dicts into a list of `Exercise` DataPoint objects.
    Shared attribute values (same body_part, equipment, etc.) resolve to the
    same node instance so the graph is properly interlinked.
    """
    if raw_list is None:
        raw_list = SAMPLE_EXERCISES

    nodes: list[Exercise] = []
    for raw in raw_list:
        ex = Exercise(
            exercise_id     = raw["id"],
            name            = raw["name"],
            level           = raw["level"],
            instructions    = raw["instructions_en"],
            belongs_to      = _get(BodyPart,    raw["body_part"]),
            falls_under     = _get(Category,    raw["category"]),
            requires        = _get(Equipment,   raw["equipment"]),
            primary_group   = _get(MuscleGroup, raw["muscle_group"]),
            targets         = _get(Muscle,      raw["target"]),
            works_secondary = [_get(Muscle, m) for m in raw.get("secondary_muscles", [])],
            is_type         = _EXERCISE_TYPE_NODE,
        )
        nodes.append(ex)
        logger.info("Built Exercise node: '%s' (id=%s, level=%d)", ex.name, ex.exercise_id, ex.level)

    logger.info("Total Exercise nodes built: %d", len(nodes))
    return nodes


async def ingest_for_user(user: Any, dataset_name: str) -> list[Exercise]:
    """
    Load exercise DataPoints into cognee for the given user:
      1. Create / load the named dataset.
      2. Run `add_data_points` via the cognee pipeline.
      3. Call `index_graph_edges()` for fast graph traversal.

    Returns the list of Exercise nodes that were ingested.
    """
    exercise_nodes = build_exercise_nodes()

    datasets = await load_or_create_datasets([dataset_name], [], user)
    dataset  = datasets[0]
    logger.info("Dataset '%s' ready (id=%s)", dataset_name, dataset.id)

    pipeline = run_tasks(
        [Task(add_data_points)],
        dataset.id,
        exercise_nodes,
        user,
        "exercises_byog_pipeline",
    )
    async for status in pipeline:
        logger.info("Pipeline status: %s", status)

    await index_graph_edges()
    logger.info("Graph edges indexed — ingestion complete for user '%s'", user.email)

    return exercise_nodes
