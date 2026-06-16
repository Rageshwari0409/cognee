"""
config.py – Environment setup and cognee initialisation.
"""
import os
import pathlib
import logging
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
)
logger = logging.getLogger("exercise_poc.config")

# ── Load .env ──────────────────────────────────────────────────────────────
load_dotenv()

LLM_API_KEY = os.getenv("LLM_API_KEY", "")
if not LLM_API_KEY:
    raise EnvironmentError("LLM_API_KEY is not set. Add it to your .env file.")

os.environ["ENABLE_BACKEND_ACCESS_CONTROL"] = "false"
os.environ["COGNEE_SKIP_CONNECTION_TEST"]   = "true"
os.environ["LLM_API_KEY"]                   = LLM_API_KEY
os.environ["LLM_PROVIDER"]                  = "gemini"
os.environ["LLM_MODEL"]                     = "gemini/gemini-2.5-flash-lite"
os.environ["EMBEDDING_API_KEY"]             = LLM_API_KEY
os.environ["EMBEDDING_PROVIDER"]            = "gemini"
os.environ["EMBEDDING_MODEL"]               = "gemini/gemini-embedding-001"
os.environ["EMBEDDING_DIMENSIONS"]          = "768"

logger.info("Environment variables configured")

# ── Paths ──────────────────────────────────────────────────────────────────
DATA_DIR       = str(pathlib.Path("./.cognee_data").resolve())
SYSTEM_DIR     = str(pathlib.Path("./.cognee_system").resolve())
ARTIFACTS_DIR  = pathlib.Path("./.artifacts")
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

DATASET_NAME = "exercises_demo"


async def initialise_cognee(prune_all: bool = False) -> None:
    """
    Configure cognee paths and (optionally) wipe all stored data.
    Call once at application startup.
    """
    from cognee import config, prune
    from cognee.low_level import setup

    config.data_root_directory(DATA_DIR)
    config.system_root_directory(SYSTEM_DIR)
    logger.info("Cognee paths set → data=%s  system=%s", DATA_DIR, SYSTEM_DIR)

    if prune_all:
        await prune.prune_data()
        await prune.prune_system(metadata=True)
        logger.info("Cognee data and system pruned")

    await setup()
    logger.info("Cognee setup complete")
