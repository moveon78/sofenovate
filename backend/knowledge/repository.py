from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from database import (
    GeneratedResource,
    KnowledgeDocument,
    KnowledgeDocumentChunk,
    KnowledgeEdge,
    KnowledgeJob,
    KnowledgeNode,
    KnowledgeRepository,
    Question,
)
from .subject_categories import SubjectCategoryRegistry


PENDING_SUBJECT = "__pending__"


@dataclass(frozen=True)
class CreateDocumentResult:
    document: KnowledgeDocument
    job: KnowledgeJob
    created: bool


@dataclass(frozen=True)
class KnowledgeGraphResult:
    nodes: list[KnowledgeNode]
    edges: list[KnowledgeEdge]


class KnowledgeRepositoryStore:
    """Owns knowledge persistence, ownership checks, and idempotent replacements."""

    def __init__(self, session: Session):
        self.session = session
        self.categories = SubjectCategoryRegistry(session)

    def get_or_create_repository(
        self, user_id: int, subject: str, *, source: str = "user"
    ) -> tuple[KnowledgeRepository, bool]:
        normalized_subject = (subject or "").strip() or PENDING_SUBJECT
        category = None
        if normalized_subject != PENDING_SUBJECT:
            category = self.categories.resolve(
                normalized_subject,
                source=source,
                created_by_user_id=user_id if source != "system" else None,
            )
            normalized_subject = category.name
        repository_name = (
            f"u{user_id}-{normalized_subject}-学习资料"
            if normalized_subject != PENDING_SUBJECT
            else f"u{user_id}-待确认学习资料"
        )
        existing = (
            self.session.query(KnowledgeRepository)
            .filter(
                KnowledgeRepository.user_id == user_id,
                KnowledgeRepository.subject == normalized_subject,
            )
            .first()
        )
        if existing:
            if not existing.remote_repo_id and existing.name != repository_name:
                # ChatDoc requires repoName to be unique across the whole app,
                # not merely inside one local user account.
                existing.name = repository_name
            if category and existing.subject_category_id != category.id:
                existing.subject_category_id = category.id
            self.session.commit()
            return existing, False
        repository = KnowledgeRepository(
            user_id=user_id,
            subject=normalized_subject,
            subject_category_id=category.id if category else None,
            name=repository_name,
            status="local",
        )
        self.session.add(repository)
        self.session.commit()
        self.session.refresh(repository)
        return repository, True

    def set_remote_repository(self, repository_id: int, remote_repo_id: str) -> None:
        repository = self.session.query(KnowledgeRepository).filter_by(id=repository_id).first()
        if not repository:
            return
        repository.remote_repo_id = remote_repo_id
        repository.status = "ready"
        repository.error_message = None
        self.session.commit()

    def rename_repository(
        self, repository_id: int, name: str
    ) -> KnowledgeRepository | None:
        repository = self.get_repository(repository_id)
        if not repository:
            return None
        repository.name = name
        self.session.commit()
        self.session.refresh(repository)
        return repository

    def get_repository(self, repository_id: int) -> KnowledgeRepository | None:
        return self.session.query(KnowledgeRepository).filter_by(id=repository_id).first()

    def create_document(
        self,
        user_id: int,
        subject: str | None,
        filename: str,
        content: bytes,
        *,
        mime_type: str = "application/octet-stream",
        processing_model: str = "lite",
    ) -> CreateDocumentResult:
        digest = hashlib.sha256(content).hexdigest()
        existing = (
            self.session.query(KnowledgeDocument)
            .filter(
                KnowledgeDocument.user_id == user_id,
                KnowledgeDocument.file_sha256 == digest,
                KnowledgeDocument.deleted_at.is_(None),
            )
            .first()
        )
        if existing:
            job = (
                self.session.query(KnowledgeJob)
                .filter(KnowledgeJob.document_id == existing.id)
                .order_by(KnowledgeJob.id.desc())
                .first()
            )
            if not job:
                job = KnowledgeJob(document_id=existing.id, user_id=user_id)
                self.session.add(job)
                self.session.commit()
                self.session.refresh(job)
            return CreateDocumentResult(existing, job, False)

        repository, _ = self.get_or_create_repository(user_id, subject or PENDING_SUBJECT)

        document = KnowledgeDocument(
            user_id=user_id,
            repository_id=repository.id,
            file_sha256=digest,
            file_name=filename,
            mime_type=mime_type,
            file_size=len(content),
            file_content=content,
            processing_model=processing_model,
            subject=repository.subject,
            subject_category_id=repository.subject_category_id,
            subject_source="user" if subject and subject.strip() else None,
            subject_confirmed_at=datetime.utcnow() if subject and subject.strip() else None,
            status="queued",
        )
        self.session.add(document)
        self.session.flush()
        job = KnowledgeJob(
            document_id=document.id,
            user_id=user_id,
            stage="queued",
            last_successful_stage="queued",
            status="pending",
            checkpoint={},
        )
        self.session.add(job)
        self.session.commit()
        self.session.refresh(document)
        self.session.refresh(job)
        return CreateDocumentResult(document, job, True)

    def set_processing_model(self, document_id: int, user_id: int, model: str) -> bool:
        document = self.get_document(document_id, user_id)
        if not document:
            return False
        document.processing_model = model
        self.session.commit()
        return True

    def save_classification(
        self,
        document_id: int,
        *,
        subject: str | None,
        category: str | None,
        confidence: float | None,
        candidates: list[dict[str, Any]] | None,
        evidence: str | None,
        language: str | None,
    ) -> None:
        document = self.get_document_internal(document_id)
        if not document:
            return
        resolved = None
        if subject:
            resolved = self.categories.resolve(
                subject, source="ai", created_by_user_id=document.user_id
            )
        document.detected_subject = subject
        document.detected_category = category
        document.classification_confidence = confidence
        document.classification_candidates = list(candidates or [])
        document.classification_evidence = evidence
        document.classification_language = language
        if resolved:
            document.detected_subject_category_id = resolved.id
        flag_modified(document, "classification_candidates")
        self.session.commit()

    def pause_for_subject(self, job_id: int) -> KnowledgeJob | None:
        job = self.get_job(job_id)
        if not job:
            return None
        job.stage = "awaiting_subject_confirmation"
        job.last_successful_stage = "classifying"
        job.status = "awaiting_input"
        job.retryable = False
        document = self.get_document_internal(job.document_id)
        if document:
            document.status = "awaiting_subject_confirmation"
        self.session.commit()
        self.session.refresh(job)
        return job

    def requires_subject_confirmation(self, document_id: int, user_id: int) -> bool:
        document = self.get_document(document_id, user_id)
        if not document:
            return False
        job = (
            self.session.query(KnowledgeJob)
            .filter(KnowledgeJob.document_id == document_id, KnowledgeJob.user_id == user_id)
            .order_by(KnowledgeJob.id.desc())
            .first()
        )
        return bool(job and job.stage == "awaiting_subject_confirmation")

    def confirm_subject_locally(
        self,
        document_id: int,
        user_id: int,
        subject: str,
        *,
        source: str,
    ) -> KnowledgeDocument:
        document = self.get_document(document_id, user_id)
        if not document:
            raise ValueError("document not found")
        repository, _ = self.get_or_create_repository(user_id, subject, source=source)
        document.repository_id = repository.id
        document.subject = repository.subject
        document.subject_category_id = repository.subject_category_id
        document.subject_source = source
        document.subject_confirmed_at = datetime.utcnow()
        self.session.commit()
        self.session.refresh(document)
        return document

    def resume_after_subject(self, document_id: int, user_id: int) -> KnowledgeJob:
        document = self.get_document(document_id, user_id)
        if not document:
            raise ValueError("document not found")
        job = (
            self.session.query(KnowledgeJob)
            .filter(KnowledgeJob.document_id == document.id, KnowledgeJob.user_id == user_id)
            .order_by(KnowledgeJob.id.desc())
            .first()
        )
        if not job:
            raise ValueError("job not found")
        job.stage = "classifying"
        job.last_successful_stage = "classifying"
        job.status = "pending"
        job.retryable = True
        job.error_code = None
        job.error_message = None
        document.status = "classifying"
        self.session.commit()
        self.session.refresh(job)
        return job

    def sync_output_subjects(
        self, document_id: int, user_id: int, subject: str, category_id: int
    ) -> None:
        self.session.query(GeneratedResource).filter_by(
            source_document_id=document_id, user_id=user_id
        ).update(
            {
                GeneratedResource.subject: subject,
                GeneratedResource.subject_category_id: category_id,
            },
            synchronize_session=False,
        )
        self.session.query(Question).filter_by(
            source_document_id=document_id, owner_user_id=user_id
        ).update(
            {
                Question.subject: subject,
                Question.subject_category_id: category_id,
            },
            synchronize_session=False,
        )
        self.session.commit()

    def get_document(self, document_id: int, user_id: int) -> KnowledgeDocument | None:
        return (
            self.session.query(KnowledgeDocument)
            .filter(
                KnowledgeDocument.id == document_id,
                KnowledgeDocument.user_id == user_id,
                KnowledgeDocument.deleted_at.is_(None),
            )
            .first()
        )

    def get_document_internal(self, document_id: int) -> KnowledgeDocument | None:
        return self.session.query(KnowledgeDocument).filter_by(id=document_id).first()

    def list_documents(
        self, user_id: int, *, subject: str | None = None
    ) -> list[KnowledgeDocument]:
        query = self.session.query(KnowledgeDocument).filter(
            KnowledgeDocument.user_id == user_id,
            KnowledgeDocument.deleted_at.is_(None),
        )
        if subject:
            query = query.filter(KnowledgeDocument.subject == subject)
        return query.order_by(KnowledgeDocument.created_at.desc()).all()

    def mark_document_deleted(self, document_id: int, user_id: int) -> bool:
        document = self.get_document(document_id, user_id)
        if not document:
            return False
        document.deleted_at = datetime.utcnow()
        document.status = "deleted"
        self.session.commit()
        return True

    def get_job(self, job_id: int, user_id: int | None = None) -> KnowledgeJob | None:
        query = self.session.query(KnowledgeJob).filter(KnowledgeJob.id == job_id)
        if user_id is not None:
            query = query.filter(KnowledgeJob.user_id == user_id)
        return query.first()

    def get_latest_job(self, document_id: int, user_id: int) -> KnowledgeJob | None:
        return (
            self.session.query(KnowledgeJob)
            .filter(
                KnowledgeJob.document_id == document_id,
                KnowledgeJob.user_id == user_id,
            )
            .order_by(KnowledgeJob.id.desc())
            .first()
        )

    def claim_job(self, job_id: int) -> KnowledgeJob | None:
        job = self.get_job(job_id)
        if not job or job.status == "completed":
            return None
        if job.status == "failed" and not job.retryable:
            return None
        if job.status == "failed":
            return None
        job.status = "running"
        job.started_at = job.started_at or datetime.utcnow()
        self.session.commit()
        self.session.refresh(job)
        return job

    def requeue_retryable_job(self, job_id: int) -> bool:
        job = self.get_job(job_id)
        manually_retryable = bool(
            job
            and job.error_code in {"provider_error", "provider_transient"}
        )
        if not job or job.status != "failed" or not (job.retryable or manually_retryable):
            return False
        job.status = "pending"
        job.stage = job.last_successful_stage or "queued"
        job.error_code = None
        job.error_message = None
        job.retryable = False
        self.session.commit()
        return True

    def rewind_job(self, job_id: int, stage: str) -> bool:
        job = self.get_job(job_id)
        if not job or job.status != "failed":
            return False
        job.stage = stage
        job.last_successful_stage = stage
        self.session.commit()
        return True

    def recoverable_job_ids(self) -> list[int]:
        return [
            row.id
            for row in (
                self.session.query(KnowledgeJob)
                .filter(KnowledgeJob.status.in_(["pending", "running"]))
                .order_by(KnowledgeJob.id.asc())
                .all()
            )
        ]

    def requeue_recoverable_provider_failures(self) -> list[int]:
        """Resume old split or structured-output failures fixed by newer adapters."""
        rows = (
            self.session.query(KnowledgeJob)
            .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeJob.document_id)
            .filter(
                KnowledgeJob.status == "failed",
                KnowledgeJob.retryable.is_(False),
                KnowledgeJob.error_code == "provider_error",
                KnowledgeJob.last_successful_stage.in_([
                    "summarizing",
                    "chunking",
                    "analyzing",
                    "generating_resources",
                ]),
                KnowledgeDocument.remote_file_id.is_not(None),
                KnowledgeDocument.deleted_at.is_(None),
            )
            .all()
        )
        for job in rows:
            job.status = "pending"
            job.stage = job.last_successful_stage or "queued"
            job.retryable = True
            job.error_code = None
            job.error_message = None
            job.completed_at = None
            document = self.session.query(KnowledgeDocument).filter_by(
                id=job.document_id
            ).first()
            if document:
                document.status = "summarizing"
                document.error_code = None
                document.error_message = None
        if rows:
            self.session.commit()
        return [job.id for job in rows]

    def set_remote_document(
        self, document_id: int, remote_file_id: str, parse_type: str | None = None
    ) -> None:
        document = self.session.query(KnowledgeDocument).filter_by(id=document_id).first()
        if not document:
            return
        document.remote_file_id = remote_file_id
        document.remote_parse_type = parse_type
        self.session.commit()

    def update_job_stage(
        self, job_id: int, stage: str, *, checkpoint: dict[str, Any] | None = None
    ) -> KnowledgeJob | None:
        job = self.get_job(job_id)
        if not job:
            return None
        now = datetime.utcnow()
        job.stage = stage
        job.last_successful_stage = stage
        job.status = "completed" if stage == "ready" else "running"
        job.started_at = job.started_at or now
        job.completed_at = now if stage == "ready" else None
        job.error_code = None
        job.error_message = None
        if checkpoint is not None:
            job.checkpoint = dict(checkpoint)
        document = self.session.query(KnowledgeDocument).filter_by(id=job.document_id).first()
        if document:
            document.status = stage
            document.error_code = None
            document.error_message = None
        self.session.commit()
        self.session.refresh(job)
        return job

    def mark_job_stage(self, job_id: int, stage: str) -> KnowledgeJob | None:
        job = self.get_job(job_id)
        if not job:
            return None
        job.stage = stage
        job.status = "running"
        document = self.session.query(KnowledgeDocument).filter_by(id=job.document_id).first()
        if document:
            document.status = stage
        self.session.commit()
        self.session.refresh(job)
        return job

    def record_failure(
        self,
        job_id: int,
        *,
        error_code: str,
        message: str,
        retryable: bool,
        diagnostic: dict[str, Any] | None = None,
    ) -> None:
        job = self.get_job(job_id)
        if not job:
            return
        job.status = "failed"
        job.attempts = int(job.attempts or 0) + 1
        job.retryable = retryable
        job.error_code = error_code
        job.error_message = message
        if diagnostic:
            checkpoint = dict(job.checkpoint or {})
            checkpoint["last_failure"] = dict(diagnostic)
            job.checkpoint = checkpoint
            flag_modified(job, "checkpoint")
        document = self.session.query(KnowledgeDocument).filter_by(id=job.document_id).first()
        if document:
            document.status = "failed"
            document.error_code = error_code
            document.error_message = message
        self.session.commit()

    def update_document_analysis(
        self,
        document_id: int,
        *,
        summary: str | None = None,
        analysis: dict[str, Any] | None = None,
    ) -> None:
        document = self.session.query(KnowledgeDocument).filter_by(id=document_id).first()
        if not document:
            return
        if summary is not None:
            document.summary = summary
        if analysis is not None:
            document.analysis = dict(analysis)
            flag_modified(document, "analysis")
        self.session.commit()

    def add_token_usage(
        self,
        document_id: int,
        *,
        provider: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
    ) -> None:
        document = self.session.query(KnowledgeDocument).filter_by(id=document_id).first()
        if not document:
            return
        usage = dict(document.token_usage or {})
        current = dict(usage.get(provider) or {})
        current["prompt_tokens"] = int(current.get("prompt_tokens", 0)) + prompt_tokens
        current["completion_tokens"] = int(current.get("completion_tokens", 0)) + completion_tokens
        current["total_tokens"] = int(current.get("total_tokens", 0)) + total_tokens
        usage[provider] = current
        document.token_usage = usage
        flag_modified(document, "token_usage")
        self.session.commit()

    def replace_chunks(
        self,
        document_id: int,
        user_id: int,
        chunks: list[dict[str, Any]],
    ) -> None:
        if not self.get_document(document_id, user_id):
            return
        deduplicated: dict[str, dict[str, Any]] = {}
        for chunk in chunks:
            source_key = str(
                chunk.get("source_key")
                or chunk.get("remote_chunk_id")
                or f"{document_id}:{int(chunk.get('index', 0))}"
            )
            deduplicated[source_key] = {**chunk, "source_key": source_key}
        self.session.query(KnowledgeDocumentChunk).filter_by(document_id=document_id).delete()
        for chunk in sorted(deduplicated.values(), key=lambda item: int(item.get("index", 0))):
            self.session.add(
                KnowledgeDocumentChunk(
                    document_id=document_id,
                    user_id=user_id,
                    source_key=chunk["source_key"],
                    remote_chunk_id=chunk.get("remote_chunk_id"),
                    chunk_index=int(chunk.get("index", 0)),
                    content=str(chunk.get("content", "")),
                    chunk_metadata=dict(chunk.get("metadata") or {}),
                )
            )
        self.session.commit()

    def list_chunks(self, document_id: int, user_id: int) -> list[KnowledgeDocumentChunk]:
        if not self.get_document(document_id, user_id):
            return []
        return (
            self.session.query(KnowledgeDocumentChunk)
            .filter_by(document_id=document_id, user_id=user_id)
            .order_by(KnowledgeDocumentChunk.chunk_index.asc())
            .all()
        )

    def replace_graph(
        self,
        document_id: int,
        user_id: int,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
    ) -> None:
        if not self.get_document(document_id, user_id):
            return
        unique_nodes = {str(node["key"]): node for node in nodes if node.get("key")}
        unique_edges = {
            (
                str(edge.get("source_key", "")),
                str(edge.get("target_key", "")),
                str(edge.get("relation", "related_to")),
            ): edge
            for edge in edges
            if edge.get("source_key") and edge.get("target_key")
        }
        self.session.query(KnowledgeEdge).filter_by(document_id=document_id).delete()
        self.session.query(KnowledgeNode).filter_by(document_id=document_id).delete()
        for key, node in unique_nodes.items():
            self.session.add(
                KnowledgeNode(
                    document_id=document_id,
                    user_id=user_id,
                    key=key,
                    label=str(node.get("label") or key),
                    node_type=str(node.get("type") or "concept"),
                    description=node.get("description"),
                    importance=float(node.get("importance", 0.5) or 0.5),
                    node_metadata=dict(node.get("metadata") or {}),
                )
            )
        for (source_key, target_key, relation), edge in unique_edges.items():
            self.session.add(
                KnowledgeEdge(
                    document_id=document_id,
                    user_id=user_id,
                    source_key=source_key,
                    target_key=target_key,
                    relation=relation,
                    label=edge.get("label"),
                    evidence=edge.get("evidence"),
                    edge_metadata=dict(edge.get("metadata") or {}),
                )
            )
        self.session.commit()

    def get_graph(self, document_id: int, user_id: int) -> KnowledgeGraphResult:
        if not self.get_document(document_id, user_id):
            return KnowledgeGraphResult([], [])
        nodes = (
            self.session.query(KnowledgeNode)
            .filter_by(document_id=document_id, user_id=user_id)
            .order_by(KnowledgeNode.id.asc())
            .all()
        )
        edges = (
            self.session.query(KnowledgeEdge)
            .filter_by(document_id=document_id, user_id=user_id)
            .order_by(KnowledgeEdge.id.asc())
            .all()
        )
        return KnowledgeGraphResult(nodes, edges)
