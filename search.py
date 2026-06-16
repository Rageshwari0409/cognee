"""
search.py – LLM entity extraction, cognee GRAPH_COMPLETION search,
            and raw subgraph retrieval for visualisation.
"""
import logging
from typing import Any

import cognee
from cognee import SearchType
from cognee.infrastructure.databases.vector import get_vector_engine
from cognee.infrastructure.databases.graph import get_graph_engine
from cognee.infrastructure.llm.get_llm_client import get_llm_client


from schema import ExerciseEntities

logger = logging.getLogger("exercise_poc.search")

# ── Entity-extraction prompt ────────────────────────────────────────────────
ENTITY_EXTRACT_PROMPT = """\
You are an exercise-knowledge assistant.
Read the user question and extract ALL exercise-related entities.
Return ONLY valid JSON – no markdown fences, no extra commentary.

JSON schema (omit a key if the concept is not mentioned):
{{
  "name":         "<exact exercise name if mentioned>",
  "body_part":    "<body region – one of: waist | back | chest | arms | legs>",
  "category":     "<category – one of: waist | back | chest | arms | legs>",
  "equipment":    "<equipment – e.g. body weight | cable | barbell | dumbbell>",
  "muscle_group": "<primary muscle group – e.g. hip flexors | obliques | biceps | triceps>",
  "target":       "<target muscle – e.g. abs | lats | pectorals | biceps>",
  "level":        <difficulty 1-3 as integer, only if explicitly mentioned>
}}

User question: {question}
"""


async def extract_entities(question: str) -> ExerciseEntities:
    """
    Call the configured LLM with the entity-extraction prompt and
    return a validated `ExerciseEntities` Pydantic object.
    """
    llm    = get_llm_client()
    prompt = ENTITY_EXTRACT_PROMPT.format(question=question)
    logger.info("Running entity extraction for: '%s'", question)

    result: ExerciseEntities = await llm.acreate_structured_output(
        text_input    = prompt,
        system_prompt = "Extract exercise entities. Return valid JSON only.",
        response_model= ExerciseEntities,
    )
    logger.info("Extracted entities: %s", result.model_dump(exclude_none=True))
    return result


async def ask_question(question: str, dataset_name: str) -> list:
    """
    Run a GRAPH_COMPLETION search via cognee and return the raw results list.
    """
    logger.info("Running GRAPH_COMPLETION search: '%s'", question)
    results = await cognee.search(
        query_type = SearchType.GRAPH_COMPLETION,
        query_text = question,
        datasets   = [dataset_name],
    )
    logger.info("Search returned %d result(s)", len(results) if isinstance(results, list) else 1)
    return results


async def retrieve_subgraph(
    question: str,
    top_k: int = 5,
    collection: str = "Muscle_name",
) -> dict:
    """
    1. Vector-search `collection` with `question` → seed node IDs.
    2. Expand each seed to its 1-hop neighbours via `get_neighbors`.
    3. Filter the full edge list to only edges inside the subgraph.

    Returns:
        {
            "seed_ids": set[str],
            "nodes":    dict[str, dict],   # id -> properties
            "edges":    list[tuple],        # (src_id, tgt_id, rel_label)
        }
    """
    vector_engine = get_vector_engine()
    graph_engine  = await get_graph_engine()

    # Step 1 – vector search
    hits     = await vector_engine.search(collection, query_text=question, limit=top_k)
    seed_ids = {str(hit.id) for hit in hits}
    logger.info("Vector search seed IDs (%d): %s", len(seed_ids), seed_ids)

    # Step 2 – pull full graph
    nodes_raw, edges_raw = await graph_engine.get_graph_data()
    # nodes_raw: list of (id, props_dict)
    all_nodes: dict[str, dict] = {str(nid): props for nid, props in nodes_raw}

    # Step 3 – expand seeds to 1-hop neighbours
    subgraph_nodes: dict[str, dict] = {}
    for seed_id in seed_ids:
        if seed_id in all_nodes:
            subgraph_nodes[seed_id] = all_nodes[seed_id]
        for neighbour in await graph_engine.get_neighbors(seed_id):
            nid = str(neighbour["id"])
            subgraph_nodes[nid] = neighbour

    # Step 4 – filter edges
    relevant_ids = set(subgraph_nodes.keys()) | seed_ids
    relevant_edges = [
        e for e in edges_raw
        if str(e[0]) in relevant_ids and str(e[1]) in relevant_ids
    ]

    logger.info(
        "Subgraph: %d nodes, %d edges (seeds=%d)",
        len(subgraph_nodes), len(relevant_edges), len(seed_ids),
    )
    return {"seed_ids": seed_ids, "nodes": subgraph_nodes, "edges": relevant_edges}
