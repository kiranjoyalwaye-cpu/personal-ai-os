# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Bound optional model context; never modifies persisted records."""
from dataclasses import asdict

MAX_MEMORY_CHARS = 12000
MAX_GOAL_CHARS = 6000
MAX_IDENTITY_CHARS = 6000
MAX_PREVIOUS_OUTPUT_CHARS = 2000
MAX_ITEM_CHARS = 1500


def bounded_records(records, budget):
    """Retain record provenance while limiting the aggregate text sent."""
    result = []
    for record in records:
        if budget <= 0:
            break
        row = dict(record)
        text = row.get("text", "")
        row["text"] = text[:min(MAX_ITEM_CHARS, budget)]
        budget -= len(row["text"])
        result.append(row)
    return result


def bounded_identity(identity):
    """Only current traits are needed; history is not part of model context."""
    result = {}
    budget = MAX_IDENTITY_CHARS
    for key in ("preferences", "personality_hints", "long_term_characteristics"):
        traits = []
        for text in reversed(identity.get(key, [])):
            if budget <= 0:
                break
            value = text[:min(MAX_ITEM_CHARS, budget)]
            budget -= len(value)
            traits.append(value)
        result[key] = list(reversed(traits))
    return result


def saved_context(kernel, query):
    """Retrieve ranked, read-only memory and a bounded current context."""
    memories = kernel.memory.retrieve_relevant(limit=20, query=query, mark_accessed=False)
    return {
        "memories": bounded_records([asdict(m) for m in memories], MAX_MEMORY_CHARS),
        "goals": bounded_records(kernel.show_goals()[-50:][::-1], MAX_GOAL_CHARS),
        "identity": bounded_identity(kernel.show_identity()),
    }
