import asyncio

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base, GeneratedResource, Question, User
from knowledge.repository import KnowledgeRepositoryStore
from knowledge.subject_assignment import SubjectAssignmentService


class FakeChatDoc:
    def __init__(self):
        self.calls = []

    async def create_repository(self, name, **kwargs):
        self.calls.append(("create", name))
        return "repo-new"

    async def add_files_to_repository(self, repo_id, file_ids):
        self.calls.append(("add", repo_id, file_ids))
        return []

    async def remove_files_from_repository(self, repo_id, file_ids):
        self.calls.append(("remove", repo_id, file_ids))
        return []


def test_ready_document_migration_updates_remote_membership_and_outputs():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        user = User(username="u", email="u@example.com", hashed_password="x")
        session.add(user)
        session.commit()
        store = KnowledgeRepositoryStore(session)
        created = store.create_document(user.id, "物理", "lesson.pdf", b"pdf")
        store.set_remote_repository(created.document.repository_id, "repo-old")
        store.set_remote_document(created.document.id, "file-1", "TEXT")
        resource = GeneratedResource(
            user_id=user.id,
            resource_type="lecture_doc",
            title="讲义",
            content="内容",
            subject="物理",
            source_document_id=created.document.id,
        )
        question = Question(
            title="题目",
            subject="物理",
            source_document_id=created.document.id,
            owner_user_id=user.id,
        )
        session.add_all([resource, question])
        session.commit()
        chatdoc = FakeChatDoc()

        updated = asyncio.run(
            SubjectAssignmentService(store, chatdoc).migrate_ready(
                created.document.id, user.id, "量子信息"
            )
        )

        assert updated.subject == "量子信息"
        assert updated.subject_category_id is not None
        assert chatdoc.calls == [
            ("create", f"u{user.id}-量子信息-学习资料"),
            ("add", "repo-new", ["file-1"]),
            ("remove", "repo-old", ["file-1"]),
        ]
        session.refresh(resource)
        session.refresh(question)
        assert resource.subject == question.subject == "量子信息"
        assert resource.subject_category_id == question.subject_category_id
        assert resource.subject_category_id == updated.subject_category_id
    finally:
        session.close()
