"""Read-only knowledge catalogs and the synthetic SQLite adapter."""

from .repository import (
    SYNTHETIC_CATALOG_VERSION,
    KnowledgeRepository,
    SyntheticKnowledgeRecord,
    synthetic_knowledge_repository,
)
from .sqlite_repository import SqliteSyntheticKnowledgeRepository, create_synthetic_catalog

__all__ = [
    "SYNTHETIC_CATALOG_VERSION",
    "KnowledgeRepository",
    "SyntheticKnowledgeRecord",
    "synthetic_knowledge_repository",
    "SqliteSyntheticKnowledgeRepository",
    "create_synthetic_catalog",
]
