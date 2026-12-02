from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from database import (
    GeneratedResource,
    KnowledgeDocument,
    KnowledgeDocumentChunk,
    KnowledgeEdge,
    KnowledgeNode,
    Question,
)

from .errors import KnowledgeError


@dataclass(frozen=True)
class PublishResult:
    resource_ids: list[int]
    question_ids: list[int]
    node_ids: list[int]
    edge_ids: list[int]


class IntegrationPublisher:
    """Idempotently exposes knowledge artifacts through existing platform tables."""

    def __init__(self, session: Session):
        self.session = session

    def _document(self, document_id: int, user_id: int) -> KnowledgeDocument:
        document = (
            self.session.query(KnowledgeDocument)
            .filter(
                KnowledgeDocument.id == document_id,
                KnowledgeDocument.user_id == user_id,
                KnowledgeDocument.deleted_at.is_(None),
            )
            .first()
        )
        if not document:
            raise KnowledgeError("knowledge document not found")
        return document

    def _chunks(self, document_id: int) -> dict[int, KnowledgeDocumentChunk]:
        return {
            chunk.chunk_index: chunk
            for chunk in self.session.query(KnowledgeDocumentChunk)
            .filter_by(document_id=document_id)
            .all()
        }

    @staticmethod
    def _citation_payload(
        item: dict[str, Any], chunks: dict[int, KnowledgeDocumentChunk]
    ) -> list[dict[str, Any]]:
        references = [int(value) for value in item.get("citations") or []]
        missing = [index for index in references if index not in chunks]
        if missing:
            raise KnowledgeError(f"citation references missing chunks: {missing}")
        return [
            {
                "chunk_index": index,
                "source_key": chunks[index].source_key,
                "excerpt": chunks[index].content[:240],
            }
            for index in references
        ]

    def publish_resources(self, document_id: int, user_id: int) -> list[int]:
        document = self._document(document_id, user_id)
        pack = dict(document.analysis or {}).get("learning_pack") or {}
        chunks = self._chunks(document_id)
        published: list[int] = []
        for index, item in enumerate(pack.get("resources") or []):
            source_key = f"knowledge:{document_id}:resource:{index}"
            resource = (
                self.session.query(GeneratedResource)
                .filter_by(user_id=user_id, source_key=source_key)
                .first()
            )
            if not resource:
                resource = GeneratedResource(user_id=user_id, source_key=source_key)
                self.session.add(resource)
            resource.resource_type = str(item.get("type") or "lecture_doc")
            resource.title = str(item.get("title") or f"{document.file_name} 学习资料")
            resource.content = str(item.get("content") or "")
            resource.tags = list(item.get("tags") or [])
            resource.difficulty = str(item.get("difficulty") or "medium")
            resource.subject = document.subject
            resource.topic = str(item.get("topic") or document.summary or document.file_name)[:255]
            resource.estimated_minutes = int(item.get("estimated_minutes", 8) or 8)
            resource.safety_status = "passed"
            resource.source_agent = "xfyun_knowledge_pipeline"
            resource.citations = self._citation_payload(item, chunks)
            resource.workflow_id = source_key
            resource.source_document_id = document_id
            self.session.flush()
            published.append(resource.id)
        self.session.commit()
        return published

    def publish_questions(self, document_id: int, user_id: int) -> list[int]:
        document = self._document(document_id, user_id)
        pack = dict(document.analysis or {}).get("learning_pack") or {}
        chunks = self._chunks(document_id)
        published: list[int] = []
        for index, item in enumerate(pack.get("questions") or []):
            self._citation_payload(item, chunks)
            source_key = f"knowledge:{document_id}:question:{index}"
            question = (
                self.session.query(Question)
                .filter_by(owner_user_id=user_id, source_key=source_key)
                .first()
            )
            if not question:
                question = Question(owner_user_id=user_id, source_key=source_key)
                self.session.add(question)
            question.title = str(item.get("title") or f"资料练习题 {index + 1}")
            question.content = str(item.get("content") or question.title)
            question.question_type = str(item.get("question_type") or "single_choice")
            question.difficulty = str(item.get("difficulty") or "medium")
            question.subject = document.subject
            question.category = document.subject
            question.ai_generated = True
            question.source_topic = str(
                item.get("topic") or (document.analysis or {}).get("title") or document.file_name
            )[:255]
            question.options = json.dumps(item.get("options") or [], ensure_ascii=False)
            question.correct_answer = str(item.get("answer") or "")
            question.explanation = str(item.get("explanation") or "")
            question.source_document_id = document_id
            self.session.flush()
            published.append(question.id)
        self.session.commit()
        return published

    def publish_graph(self, document_id: int, user_id: int) -> tuple[list[int], list[int]]:
        self._document(document_id, user_id)
        nodes = (
            self.session.query(KnowledgeNode)
            .filter_by(document_id=document_id, user_id=user_id)
            .all()
        )
        edges = (
            self.session.query(KnowledgeEdge)
            .filter_by(document_id=document_id, user_id=user_id)
            .all()
        )
        keys = {node.key for node in nodes}
        for edge in edges:
            if edge.source_key not in keys or edge.target_key not in keys:
                raise KnowledgeError(
                    f"graph edge references missing node: {edge.source_key}->{edge.target_key}"
                )
        return [node.id for node in nodes], [edge.id for edge in edges]

    def publish(self, document_id: int, user_id: int) -> PublishResult:
        resource_ids = self.publish_resources(document_id, user_id)
        question_ids = self.publish_questions(document_id, user_id)
        node_ids, edge_ids = self.publish_graph(document_id, user_id)
        return PublishResult(resource_ids, question_ids, node_ids, edge_ids)

    def count_resources(self, document_id: int) -> int:
        return (
            self.session.query(GeneratedResource)
            .filter_by(source_document_id=document_id)
            .count()
        )

    def count_questions(self, document_id: int) -> int:
        return self.session.query(Question).filter_by(source_document_id=document_id).count()

    def questions_for_user(self, user_id: int) -> list[Question]:
        return (
            self.session.query(Question)
            .filter(Question.owner_user_id == user_id)
            .order_by(Question.id.asc())
            .all()
        )
