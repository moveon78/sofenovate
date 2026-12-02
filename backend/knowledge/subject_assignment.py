from __future__ import annotations

from .errors import KnowledgeError, XfyunAPIError
from .repository import PENDING_SUBJECT


class SubjectAssignmentService:
    """Keeps remote repository membership and local subject snapshots consistent."""

    def __init__(self, repository, chatdoc):
        self.repository = repository
        self.chatdoc = chatdoc

    def _document_and_subject(self, document_id: int, user_id: int, subject: str):
        document = self.repository.get_document(document_id, user_id)
        if not document:
            raise KnowledgeError("document not found")
        normalized = str(subject or "").strip()
        if not normalized or normalized == PENDING_SUBJECT:
            raise KnowledgeError("invalid subject")
        return document, normalized

    def confirm_pending(
        self, document_id: int, user_id: int, subject: str, *, source: str = "user"
    ):
        document, normalized = self._document_and_subject(document_id, user_id, subject)
        return self.repository.confirm_subject_locally(
            document.id, user_id, normalized, source=source
        )

    async def _ensure_remote_repository(self, repository):
        if repository.remote_repo_id:
            return repository
        remote_id = await self.chatdoc.create_repository(
            repository.name,
            description=f"{repository.subject} 学习资料",
            tags=[repository.subject, "智能学习平台"],
        )
        self.repository.set_remote_repository(repository.id, remote_id)
        return self.repository.get_repository(repository.id)

    async def migrate_ready(self, document_id: int, user_id: int, subject: str):
        document, normalized = self._document_and_subject(document_id, user_id, subject)
        category = self.repository.categories.resolve(
            normalized, source="user", created_by_user_id=user_id
        )
        if document.subject_category_id == category.id:
            return document

        old_repository = self.repository.get_repository(document.repository_id)
        target_repository, _ = self.repository.get_or_create_repository(
            user_id, category.name, source="user"
        )
        target_repository = await self._ensure_remote_repository(target_repository)
        file_ids = [document.remote_file_id]
        failed = await self.chatdoc.add_files_to_repository(
            target_repository.remote_repo_id, file_ids
        )
        if failed:
            raise XfyunAPIError("target repository rejected the document")

        old_remote_id = getattr(old_repository, "remote_repo_id", None)
        removed_from_old = False
        try:
            if old_remote_id and old_remote_id != target_repository.remote_repo_id:
                failed = await self.chatdoc.remove_files_from_repository(
                    old_remote_id, file_ids
                )
                if failed:
                    raise XfyunAPIError("source repository rejected removal")
                removed_from_old = True
            updated = self.repository.confirm_subject_locally(
                document.id, user_id, category.name, source="user"
            )
            self.repository.sync_output_subjects(
                document.id, user_id, updated.subject, updated.subject_category_id
            )
            return updated
        except Exception:
            await self.chatdoc.remove_files_from_repository(
                target_repository.remote_repo_id, file_ids
            )
            if removed_from_old:
                await self.chatdoc.add_files_to_repository(old_remote_id, file_ids)
            raise
