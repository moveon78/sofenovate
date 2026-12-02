from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from database import (
    KnowledgeDocument,
    KnowledgeDocumentChunk,
    KnowledgeRepository,
)
from .errors import KnowledgeError


@dataclass(frozen=True)
class RetrievedKnowledge:
    content: str
    score: float
    citation: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "content": self.content,
            "score": self.score,
            "citation": self.citation,
        }


class KnowledgeRetriever:
    def __init__(self, session_factory, chatdoc):
        self.session_factory = session_factory
        self.chatdoc = chatdoc

    def _scope(
        self,
        user_id: int,
        *,
        subject: str | None = None,
        document_ids: list[int] | None = None,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        session = self.session_factory()
        try:
            query = session.query(KnowledgeDocument).filter(
                KnowledgeDocument.user_id == user_id,
                KnowledgeDocument.deleted_at.is_(None),
                KnowledgeDocument.remote_file_id.is_not(None),
            )
            if subject:
                query = query.filter(KnowledgeDocument.subject == subject)
            if document_ids:
                query = query.filter(KnowledgeDocument.id.in_(document_ids))
            documents = query.all()
            repositories = {
                repository.id: repository.remote_repo_id
                for repository in session.query(KnowledgeRepository)
                .filter(KnowledgeRepository.id.in_([doc.repository_id for doc in documents]))
                .all()
            } if documents else {}
            scope = [
                {
                    "id": document.id,
                    "file_id": document.remote_file_id,
                    "file_name": document.file_name,
                    "subject": document.subject,
                    "repository_id": document.repository_id,
                }
                for document in documents
            ]
            repo_ids = sorted(
                {
                    repositories.get(document.repository_id)
                    for document in documents
                    if repositories.get(document.repository_id)
                }
            )
            return scope, repo_ids
        finally:
            session.close()

    async def search(
        self,
        *,
        user_id: int,
        query: str,
        subject: str | None = None,
        document_ids: list[int] | None = None,
        top_n: int = 6,
    ) -> list[RetrievedKnowledge]:
        scope, repo_ids = self._scope(
            user_id, subject=subject, document_ids=document_ids
        )
        if not scope:
            return []
        try:
            hits = await self.chatdoc.hybrid_search(
                query,
                repo_ids=repo_ids,
                file_ids=[item["file_id"] for item in scope],
                top_n=max(1, min(top_n, 20)),
            )
        except KnowledgeError:
            return self._search_persisted_chunks(scope, query, top_n)
        by_remote = {item["file_id"]: item for item in scope}
        session = self.session_factory()
        try:
            results: list[RetrievedKnowledge] = []
            for hit in hits:
                document = by_remote.get(hit.file_id)
                if not document:
                    continue
                chunk = None
                if hit.chunk_index is not None:
                    chunk = (
                        session.query(KnowledgeDocumentChunk)
                        .filter_by(
                            document_id=document["id"],
                            chunk_index=hit.chunk_index,
                        )
                        .first()
                    )
                results.append(
                    RetrievedKnowledge(
                        content=hit.content,
                        score=hit.score,
                        citation={
                            "document_id": document["id"],
                            "file_name": document["file_name"],
                            "subject": document["subject"],
                            "chunk_index": hit.chunk_index,
                            "source_key": chunk.source_key if chunk else None,
                            "excerpt": (chunk.content if chunk else hit.content)[:320],
                        },
                    )
                )
            return results or self._search_persisted_chunks(scope, query, top_n)
        finally:
            session.close()

    def _search_persisted_chunks(
        self, scope: list[dict[str, Any]], query: str, top_n: int
    ) -> list[RetrievedKnowledge]:
        """Keep node details readable when remote ChatDoc retrieval is unavailable."""
        document_map = {item["id"]: item for item in scope}
        if not document_map:
            return []
        normalized_query = re.sub(r"\s+", "", str(query or "").lower())
        terms = set(re.findall(r"[a-z0-9_]+|[\u4e00-\u9fff]{2,}", normalized_query))
        session = self.session_factory()
        try:
            chunks = (
                session.query(KnowledgeDocumentChunk)
                .filter(KnowledgeDocumentChunk.document_id.in_(list(document_map)))
                .all()
            )
            ranked: list[tuple[float, KnowledgeDocumentChunk]] = []
            for chunk in chunks:
                text = str(chunk.content or "")
                normalized_text = re.sub(r"\s+", "", text.lower())
                score = 100.0 if normalized_query and normalized_query in normalized_text else 0.0
                score += sum(8.0 for term in terms if term and term in normalized_text)
                ranked.append((score, chunk))
            ranked.sort(key=lambda item: (item[0], -int(item[1].chunk_index or 0)), reverse=True)
            results: list[RetrievedKnowledge] = []
            for score, chunk in ranked[:max(1, min(top_n, 20))]:
                document = document_map.get(chunk.document_id)
                if not document:
                    continue
                results.append(
                    RetrievedKnowledge(
                        content=str(chunk.content or ""),
                        score=score,
                        citation={
                            "document_id": document["id"],
                            "file_name": document["file_name"],
                            "subject": document["subject"],
                            "chunk_index": chunk.chunk_index,
                            "source_key": chunk.source_key,
                            "excerpt": str(chunk.content or "")[:320],
                        },
                    )
                )
            return results
        finally:
            session.close()

    def resolve_references(
        self, user_id: int, file_references: dict[str, list[int]]
    ) -> list[dict[str, Any]]:
        if not file_references:
            return []
        session = self.session_factory()
        try:
            documents = (
                session.query(KnowledgeDocument)
                .filter(
                    KnowledgeDocument.user_id == user_id,
                    KnowledgeDocument.remote_file_id.in_(list(file_references)),
                    KnowledgeDocument.deleted_at.is_(None),
                )
                .all()
            )
            by_remote = {document.remote_file_id: document for document in documents}
            citations = []
            for remote_file_id, indexes in file_references.items():
                document = by_remote.get(remote_file_id)
                if not document:
                    continue
                for index in indexes:
                    chunk = (
                        session.query(KnowledgeDocumentChunk)
                        .filter_by(document_id=document.id, chunk_index=index)
                        .first()
                    )
                    citations.append(
                        {
                            "document_id": document.id,
                            "file_name": document.file_name,
                            "chunk_index": int(index),
                            "source_key": chunk.source_key if chunk else None,
                            "excerpt": chunk.content[:320] if chunk else "",
                        }
                    )
            return citations
        finally:
            session.close()
