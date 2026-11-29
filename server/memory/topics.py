"""Memory topics: which ones the system prompt always carries, and how an entry is shown."""

from server.integrations.data_repo.schemas.memory import MemoryEntry

# Everything else stays out of the prompt and is read with read_memory when a question needs it.
CORE_TOPICS: tuple[str, ...] = ("identity", "career", "location", "languages", "preferences")


def memory_line(m: MemoryEntry) -> str:
    # The topic is shown so the model reuses the key when it writes a memory.
    label = f"{m.topic}, {m.type}" if m.topic else m.type
    return f"- {m.id} [{label}]: {m.text}"
