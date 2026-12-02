from __future__ import annotations

import httpx

from database import SessionLocal

from .clients.chatdoc import XfyunChatDocClient
from .clients.spark_router import XfyunSparkRouter
from .config import XfyunSettings
from .pipeline import KnowledgePipeline
from .publisher import IntegrationPublisher
from .repository import KnowledgeRepositoryStore
from .retriever import KnowledgeRetriever
from .subject_assignment import SubjectAssignmentService


class KnowledgeServices:
    def __init__(self):
        settings = XfyunSettings.from_env()
        self.settings = settings
        self.session = SessionLocal()
        self.chatdoc_http = httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=20.0))
        self.spark_http = httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=20.0))
        self.chatdoc = XfyunChatDocClient(settings, self.chatdoc_http)
        self.spark = XfyunSparkRouter(settings, self.spark_http)
        self.repository = KnowledgeRepositoryStore(self.session)
        self.categories = self.repository.categories
        self.assignment = SubjectAssignmentService(self.repository, self.chatdoc)
        self.publisher = IntegrationPublisher(self.session)
        self.retriever = KnowledgeRetriever(SessionLocal, self.chatdoc)
        self.pipeline = KnowledgePipeline(
            self.repository,
            self.chatdoc,
            self.spark,
            self.publisher,
            concurrency=2,
        )

    async def close(self) -> None:
        await self.pipeline.stop_workers()
        await self.chatdoc_http.aclose()
        await self.spark_http.aclose()
        self.session.close()


_services: KnowledgeServices | None = None


def get_knowledge_services() -> KnowledgeServices:
    global _services
    if _services is None:
        _services = KnowledgeServices()
    return _services


async def close_knowledge_services() -> None:
    global _services
    services, _services = _services, None
    if services:
        await services.close()
