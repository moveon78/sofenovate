from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base, User
from knowledge.repository import KnowledgeRepositoryStore


def make_store():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    first = User(username="first", email="first@example.com", hashed_password="x")
    second = User(username="second", email="second@example.com", hashed_password="x")
    session.add_all([first, second])
    session.commit()
    return KnowledgeRepositoryStore(session), session, first, second


def test_duplicate_upload_reuses_document_and_job():
    store, session, user, _ = make_store()
    try:
        first = store.create_document(user.id, "算法", "lesson.pdf", b"pdf-bytes")
        second = store.create_document(user.id, "算法", "renamed.pdf", b"pdf-bytes")

        assert second.document.id == first.document.id
        assert second.job.id == first.job.id
        assert second.created is False
    finally:
        session.close()


def test_document_creation_defaults_to_lite_when_model_is_omitted():
    store, session, user, _ = make_store()
    try:
        created = store.create_document(user.id, "计算机网络", "network.pdf", b"pdf")

        assert created.document.processing_model == "lite"
    finally:
        session.close()


def test_provisional_upload_and_cross_subject_duplicate_reuse_one_document():
    store, session, user, _ = make_store()
    try:
        first = store.create_document(user.id, None, "lesson.pdf", b"same-pdf")
        second = store.create_document(user.id, "高等数学", "renamed.pdf", b"same-pdf")

        assert first.document.subject == "__pending__"
        assert second.created is False
        assert second.document.id == first.document.id
    finally:
        session.close()


def test_classification_can_pause_confirm_and_resume_with_category_identity():
    store, session, user, _ = make_store()
    try:
        created = store.create_document(user.id, None, "limits.pdf", b"pdf")
        store.save_classification(
            created.document.id,
            subject="高数",
            category="微积分",
            confidence=0.71,
            candidates=[{"subject": "高等数学", "confidence": 0.71}],
            evidence="内容主要讨论极限与导数",
            language="zh",
        )
        store.pause_for_subject(created.job.id)

        paused = store.get_job(created.job.id, user.id)
        document = store.get_document(created.document.id, user.id)
        assert paused.stage == "awaiting_subject_confirmation"
        assert paused.status == "awaiting_input"
        assert document.detected_subject == "高数"

        confirmed = store.confirm_subject_locally(
            document.id, user.id, "高数", source="user"
        )
        resumed = store.resume_after_subject(document.id, user.id)

        assert confirmed.subject == "高等数学"
        assert confirmed.subject_category_id is not None
        assert resumed.stage == "classifying"
        assert resumed.status == "pending"
    finally:
        session.close()


def test_user_cannot_read_another_users_document():
    store, session, user, other = make_store()
    try:
        created = store.create_document(user.id, "算法", "lesson.pdf", b"pdf")
        assert store.get_document(created.document.id, user.id) is not None
        assert store.get_document(created.document.id, other.id) is None
    finally:
        session.close()


def test_repository_is_unique_per_user_and_subject():
    store, session, user, other = make_store()
    try:
        first, created_first = store.get_or_create_repository(user.id, "Python")
        second, created_second = store.get_or_create_repository(user.id, "Python")
        other_repo, _ = store.get_or_create_repository(other.id, "Python")

        assert created_first is True
        assert created_second is False
        assert first.id == second.id
        assert other_repo.id != first.id
        assert first.name != other_repo.name
        assert f"u{user.id}-" in first.name
        assert f"u{other.id}-" in other_repo.name
    finally:
        session.close()


def test_job_checkpoints_and_token_usage_accumulate():
    store, session, user, _ = make_store()
    try:
        created = store.create_document(user.id, "算法", "lesson.pdf", b"pdf")
        store.update_job_stage(created.job.id, "vectorizing", checkpoint={"remote": "f1"})
        store.add_token_usage(
            created.document.id,
            provider="spark",
            prompt_tokens=10,
            completion_tokens=4,
            total_tokens=14,
        )
        store.add_token_usage(
            created.document.id,
            provider="spark",
            prompt_tokens=3,
            completion_tokens=2,
            total_tokens=5,
        )

        job = store.get_job(created.job.id, user.id)
        document = store.get_document(created.document.id, user.id)
        assert job.stage == "vectorizing"
        assert job.last_successful_stage == "vectorizing"
        assert job.checkpoint == {"remote": "f1"}
        assert document.token_usage["spark"] == {
            "prompt_tokens": 13,
            "completion_tokens": 6,
            "total_tokens": 19,
        }
    finally:
        session.close()


def test_chunks_are_replaced_idempotently_by_source_key():
    store, session, user, _ = make_store()
    try:
        document = store.create_document(user.id, "算法", "lesson.pdf", b"pdf").document
        store.replace_chunks(
            document.id,
            user.id,
            [
                {"index": 0, "content": "旧片段", "source_key": "f1:0"},
                {"index": 1, "content": "会被删除", "source_key": "f1:1"},
            ],
        )
        store.replace_chunks(
            document.id,
            user.id,
            [
                {"index": 0, "content": "新片段", "source_key": "f1:0"},
                {"index": 0, "content": "新片段", "source_key": "f1:0"},
            ],
        )

        chunks = store.list_chunks(document.id, user.id)
        assert [(chunk.source_key, chunk.content) for chunk in chunks] == [("f1:0", "新片段")]
    finally:
        session.close()


def test_graph_replacement_deduplicates_nodes_and_edges():
    store, session, user, _ = make_store()
    try:
        document = store.create_document(user.id, "算法", "lesson.pdf", b"pdf").document
        nodes = [
            {"key": "tree", "label": "树", "type": "concept"},
            {"key": "tree", "label": "树（重复）", "type": "concept"},
            {"key": "dfs", "label": "深度优先", "type": "method"},
        ]
        edges = [
            {"source_key": "tree", "target_key": "dfs", "relation": "uses"},
            {"source_key": "tree", "target_key": "dfs", "relation": "uses"},
        ]
        store.replace_graph(document.id, user.id, nodes, edges)
        graph = store.get_graph(document.id, user.id)

        assert {node.key for node in graph.nodes} == {"tree", "dfs"}
        assert len(graph.edges) == 1
        assert graph.edges[0].relation == "uses"
    finally:
        session.close()
