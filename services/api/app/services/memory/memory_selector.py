from __future__ import annotations

from app.services.memory.models import MemoryEntry

TIER_ORDER = {
    "identity": 0,
    "habit": 1,
    "preference": 1,
    "style": 1,
    "event_recent": 2,
    "context": 2,
    "capability": 2,
    "event_old": 3,
    "boundary": 3,
}


def effective_priority(entry: MemoryEntry, current_round: int) -> int:
    age = max(0, current_round - entry.last_mentioned_round)
    age_penalty = min(15, age // 10)
    recency_boost = 8 if age <= 3 else (4 if age <= 10 else 0)
    habit_boost = 0
    if entry.category == "habit" and entry.habit_strength is not None:
        habit_boost = int(entry.habit_strength * 10)
    raw = entry.priority + age_penalty - recency_boost - habit_boost
    return max(1, min(99, raw))


def _char_len(entries: list[MemoryEntry]) -> int:
    return sum(len(e.content) for e in entries)


def select_memories(
    entries: list[MemoryEntry],
    current_round: int,
    max_entries: int,
    max_chars: int,
) -> list[MemoryEntry]:
    active = [e for e in entries if e.status == "active"]
    if not active:
        return []

    ranked = sorted(
        active,
        key=lambda e: (TIER_ORDER.get(e.category, 9), effective_priority(e, current_round)),
    )

    selected: list[MemoryEntry] = []
    used_ids: set[str] = set()

    def add(entry: MemoryEntry) -> bool:
        if entry.id in used_ids:
            return False
        if len(selected) >= max_entries:
            return False
        if _char_len(selected) + len(entry.content) > max_chars and selected:
            return False
        selected.append(entry)
        used_ids.add(entry.id)
        return True

    identities = [e for e in ranked if e.category == "identity"]
    habits = [e for e in ranked if e.category == "habit"]
    for e in identities:
        add(e)
    for e in habits[: max(2, len(habits))]:
        add(e)

    tier1_budget = int(max_chars * 0.5)
    tier2_budget = int(max_chars * 0.3)
    tier3_budget = int(max_chars * 0.2)

    def fill(candidates: list[MemoryEntry], budget: int) -> None:
        for e in candidates:
            if len(selected) >= max_entries:
                break
            if _char_len(selected) >= budget:
                break
            add(e)

    tier1 = [e for e in ranked if e.category in ("habit", "preference", "style")]
    tier2 = [e for e in ranked if e.category in ("event_recent", "context", "capability")]
    tier3 = [e for e in ranked if e.category in ("event_old", "boundary")]

    fill(tier1, tier1_budget)
    fill(tier2, tier2_budget)
    fill(tier3, tier3_budget)

    return sorted(selected, key=lambda e: effective_priority(e, current_round))
