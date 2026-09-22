"""Read-only knowledge fixtures used by the phase 5 backend."""

from .repository import (
    SYNTHETIC_CATALOG_VERSION,
    KnowledgeRepository,
    SyntheticKnowledgeRecord,
    synthetic_knowledge_repository,
)

__all__ = [
    "SYNTHETIC_CATALOG_VERSION",
    "KnowledgeRepository",
    "SyntheticKnowledgeRecord",
    "synthetic_knowledge_repository",
]
