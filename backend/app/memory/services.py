"""Composition root for persistent memory services."""

from dataclasses import dataclass

from backend.app.memory.database import SQLiteDatabase

from backend.app.memory.sqlite_repository import (
    SQLiteConversationRepository,
)

from backend.app.memory.memory_repository import (
    SQLiteMemoryRepository,
)

from backend.app.memory.summary_repository import (
    SQLiteSummaryRepository,
)

from backend.app.memory.short_term import ShortTermMemory
from backend.app.memory.long_term import LongTermMemory
from backend.app.memory.retrieval import MemoryRetriever
from backend.app.memory.summarizer import MemorySummarizer
from backend.app.memory.privacy import ConversationLifecycle

from backend.app.orchestration.orchestrator import AIOrchestrator


@dataclass(frozen=True, slots=True)
class MemoryServices:

    short_term: ShortTermMemory

    long_term: LongTermMemory

    retriever: MemoryRetriever

    summarizer: MemorySummarizer

    summaries: SQLiteSummaryRepository

    lifecycle: ConversationLifecycle


def build_memory_services(
    database: SQLiteDatabase,
    conversations: SQLiteConversationRepository,
    orchestrator: AIOrchestrator
) -> MemoryServices:

    memory_repository = SQLiteMemoryRepository(
        database
    )

    summary_repository = SQLiteSummaryRepository(
        database
    )

    return MemoryServices(

        short_term=ShortTermMemory(
            conversations
        ),

        long_term=LongTermMemory(
            memory_repository
        ),

        retriever=MemoryRetriever(
            memory_repository
        ),

        summarizer=MemorySummarizer(
            conversations,
            summary_repository,
            orchestrator.provider,
            token_budget=(
                orchestrator.pipeline.token_budget
            )
        ),

        summaries=summary_repository,

        lifecycle=ConversationLifecycle(
            conversations
        )
    )
