import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Azure OpenAI configuration
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "")
AZURE_OPENAI_KEY = os.getenv("AZURE_OPENAI_KEY", "")
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o-mini")
AZURE_OPENAI_EMBEDDING_DEPLOYMENT = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "")
AZURE_API_VERSION = os.getenv("AZURE_API_VERSION", "2024-12-01-preview")

# Optional audit model if the user wants to reproduce the rebuttal analysis.
AZURE_OPENAI_AUDIT_DEPLOYMENT = os.getenv("AZURE_OPENAI_AUDIT_DEPLOYMENT", AZURE_OPENAI_DEPLOYMENT)

# Core paper settings
SIMULATION_CONDITION = os.getenv("SIMULATION_CONDITION", "discussion").strip().lower()
TOTAL_ROUNDS = int(os.getenv("TOTAL_ROUNDS", "50"))
FIXED_TOPIC_LIST_PATH = Path(os.getenv("FIXED_TOPIC_LIST_PATH", str(DATA_DIR / "fixed_topics.json")))
FIXED_PERSONA_PATH = Path(os.getenv("FIXED_PERSONA_PATH", str(DATA_DIR / "personas.json")))
EXPORT_DIR = Path(os.getenv("EXPORT_DIR", str(DATA_DIR / "exports")))
EXPORT_DIR.mkdir(parents=True, exist_ok=True)
ENABLE_SQLITE_HISTORY = os.getenv("ENABLE_SQLITE_HISTORY", "0") == "1"

# Discussion dynamics
MAX_FREE_DIALOGUE_EVENTS = int(os.getenv("MAX_FREE_DIALOGUE_EVENTS", "150"))
MAX_SILENT_STEPS = int(os.getenv("MAX_SILENT_STEPS", "15"))
DISCUSSION_KMAX = int(os.getenv("DISCUSSION_KMAX", "5"))
DISCUSSION_WILLINGNESS_THRESHOLD = float(os.getenv("DISCUSSION_WILLINGNESS_THRESHOLD", "0.7"))
SHORT_TERM_BUFFER_L = int(os.getenv("SHORT_TERM_BUFFER_L", "10"))

# Memory / bounded context
CONTEXT_TOTAL_TOKEN_BUDGET = int(os.getenv("CONTEXT_TOTAL_TOKEN_BUDGET", "3600"))
CONTEXT_ROLE_ANCHOR_TOKENS = int(os.getenv("CONTEXT_ROLE_ANCHOR_TOKENS", "400"))
CONTEXT_SHORT_TERM_TOKENS = int(os.getenv("CONTEXT_SHORT_TERM_TOKENS", "1200"))
MEMORY_BLOCK_TOKEN_BUDGET = int(os.getenv("MEMORY_BLOCK_TOKEN_BUDGET", "1600"))
MEMORY_RETRIEVE_TOP_K = int(os.getenv("MEMORY_RETRIEVE_TOP_K", "30"))
MEMORY_LAMBDA = float(os.getenv("MEMORY_LAMBDA", "0.7"))
MEMORY_GAMMA = float(os.getenv("MEMORY_GAMMA", "0.1"))
COMMUNITY_MEMORY_DB_PATH = Path(os.getenv("COMMUNITY_MEMORY_DB_PATH", str(DATA_DIR / "community_memory.sqlite")))
ENABLE_MEMORY_FOR_DISCUSSION_AGENTS = os.getenv("ENABLE_MEMORY_FOR_DISCUSSION_AGENTS", "1") == "1"
STRICT_PAPER_ROSTER = os.getenv("STRICT_PAPER_ROSTER", "1") == "1"
REQUIRE_EMBEDDING_MEMORY = os.getenv("REQUIRE_EMBEDDING_MEMORY", "1") == "1"

# Generation parameters
TEMPERATURE_TOPIC = float(os.getenv("TEMPERATURE_TOPIC", "0.7"))
TEMPERATURE_PERFORMANCE = float(os.getenv("TEMPERATURE_PERFORMANCE", "0.9"))
TEMPERATURE_REVIEW = float(os.getenv("TEMPERATURE_REVIEW", "0.7"))
TEMPERATURE_AUDIENCE_POST = float(os.getenv("TEMPERATURE_AUDIENCE_POST", "0.8"))
TEMPERATURE_DIALOGUE = float(os.getenv("TEMPERATURE_DIALOGUE", "0.8"))
TEMPERATURE_SUMMARY = float(os.getenv("TEMPERATURE_SUMMARY", "0.3"))
TEMPERATURE_AUDIT = float(os.getenv("TEMPERATURE_AUDIT", "0.0"))

ROLE_MAX_TOKENS = {
    "topic_batch": int(os.getenv("MAX_TOKENS_TOPIC_BATCH", "2500")),
    "performance": int(os.getenv("MAX_TOKENS_PERFORMANCE", "2600")),
    "critic_review": int(os.getenv("MAX_TOKENS_CRITIC_REVIEW", "900")),
    "audience_post": int(os.getenv("MAX_TOKENS_AUDIENCE_POST", "500")),
    "free_dialogue": int(os.getenv("MAX_TOKENS_FREE_DIALOGUE", "400")),
    "thread_summary": int(os.getenv("MAX_TOKENS_THREAD_SUMMARY", "350")),
    "audit": int(os.getenv("MAX_TOKENS_AUDIT", "2000")),
}

# Runtime / UI controls
SPEED_SLOW = float(os.getenv("SPEED_SLOW", "2.0"))
SPEED_NORMAL = float(os.getenv("SPEED_NORMAL", "0.25"))
SPEED_FAST = float(os.getenv("SPEED_FAST", "0.0"))
DEFAULT_SPEED = SPEED_NORMAL
MAX_PARALLEL_CALLS = int(os.getenv("MAX_PARALLEL_CALLS", "6"))
