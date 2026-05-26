from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[3] / "data"
CHAT_HISTORY_PATH = DATA_DIR / "chat-history.json"
USER_MEMORY_PATH = DATA_DIR / "user-memory.json"
AI_MEMORY_PATH = DATA_DIR / "ai-memory.json"
EPISODIC_MEMORY_PATH = DATA_DIR / "episodic-memory.json"
