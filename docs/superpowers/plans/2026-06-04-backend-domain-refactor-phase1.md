# Backend Domain Refactor Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extract conversation history persistence and history-facing service code into domain and infrastructure modules without breaking current imports.

**Architecture:** Keep runtime behavior stable while introducing a clearer boundary: conversation domain code depends on an abstract history repository shape, and the current JSON-backed implementation lives under infrastructure. Existing `app.services.*` modules remain as compatibility facades during the migration.

**Tech Stack:** Python 3, FastAPI service modules, Pydantic models, `unittest`

---

### Task 1: Add failing tests for new module entry points

**Files:**
- Create: `services/api/tests/test_conversation_refactor_phase1.py`

- [ ] **Step 1: Write the failing tests**

```python
from app.domains.conversation.history import ConversationHistoryService
from app.infrastructure.persistence.json.chat_history_repository import (
    JsonChatHistoryRepository,
)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_conversation_refactor_phase1`
Expected: `ModuleNotFoundError` for one of the new modules

- [ ] **Step 3: Write minimal implementation**

Create the new modules and export the expected symbols while preserving current behavior.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests.test_conversation_refactor_phase1`
Expected: `OK`

### Task 2: Move JSON chat history implementation under infrastructure

**Files:**
- Create: `services/api/app/infrastructure/persistence/json/chat_history_repository.py`
- Modify: `services/api/app/services/memory/memory_store.py`

- [ ] **Step 1: Write the failing test**

Add an assertion that `JsonChatHistoryRepository.get_recent_turns()` preserves the current pending-turn filtering rules.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_conversation_refactor_phase1 tests.test_chat_history_behavior`
Expected: failure because the new repository does not yet implement the behavior

- [ ] **Step 3: Write minimal implementation**

Move the current chat history behavior into `JsonChatHistoryRepository`, then re-export `ChatHistoryStore` and `chat_history_store` from the legacy module.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests.test_conversation_refactor_phase1 tests.test_chat_history_behavior`
Expected: `OK`

### Task 3: Move history-facing conversation helpers under domain

**Files:**
- Create: `services/api/app/domains/conversation/history.py`
- Modify: `services/api/app/services/chat.py`

- [ ] **Step 1: Write the failing test**

Add an assertion that `ConversationHistoryService.abort_pending_turn()` returns the unchanged UI history when the latest message is a pending user turn.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_conversation_refactor_phase1`
Expected: failure because the service behavior is not yet implemented

- [ ] **Step 3: Write minimal implementation**

Implement the service with `get_history_for_ui()` and `abort_pending_turn()`, then make the legacy `app.services.chat` functions delegate to it.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests.test_conversation_refactor_phase1`
Expected: `OK`

### Task 4: Verify runtime compatibility

**Files:**
- Modify: `services/api/app/services/memory/memory_context.py`
- Modify: `services/api/app/services/chat.py`

- [ ] **Step 1: Keep legacy imports working**

Legacy modules must continue exporting the same public names used by routers and task runners.

- [ ] **Step 2: Run compatibility verification**

Run: `python -m compileall app tests`
Expected: compile succeeds without import errors

- [ ] **Step 3: Run broader verification**

Run: `npm run build`
Expected: desktop build succeeds
