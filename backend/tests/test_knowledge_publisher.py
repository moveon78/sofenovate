from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import pytest

from database import Base, Question, User
from knowledge.errors import KnowledgeError
from knowledge.publisher import IntegrationPublisher
from knowledge.repository import KnowledgeRepositoryStore


def make_publisher():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    user = User(username="publisher", email="publisher@example.com", hashed_password="x")
    other = User(username="other", email="other-publisher@example.com", hashed_password="x")
    session.add_all([user, other])
    session.commit()
    store = KnowledgeRepositoryStore(session)
    document = store.create_document(user.id, "数据结构", "tree.pdf", b"pdf").document
    store.replace_chunks(
        document.id,
        user.id,
        [
            {"index": 0, "content": "树由节点组成", "source_key": "f:0"},
            {"index": 1, "content": "DFS使用栈", "source_key": "f:1"},
        ],
    )
    store.update_document_analysis(
        document.id,
        summary="树结构概要",
        analysis={
            "concepts": ["树", "DFS"],
            "learning_pack": {
                "resources": [
                    {
                        "type": "lecture_doc",
                        "title": "树结构讲义",
                        "content": "树与遍历",
                        "citations": [0, 1],
                    },
                    {"type": "mind_map", "title": "树结构导图", "content": "树 -> DFS", "citations": [1]},
                    {"type": "review_card", "title": "树结构卡片", "content": "DFS 使用栈", "citations": [1]},
                ],
                "questions": [
                    {
                        "title": f"问题 {index}",
                        "content": f"树结构问题 {index}",
                        "answer": "答案",
                        "explanation": "依据资料",
                        "citations": [index % 2],
                    }
                    for index in range(5)
                ],
            },
        },
    )
    store.replace_graph(
        document.id,
        user.id,
        [{"key": "tree", "label": "树"}, {"key": "dfs", "label": "DFS"}],
        [{"source_key": "tree", "target_key": "dfs", "relation": "includes"}],
    )
    return IntegrationPublisher(session), store, session, user, other, document


def test_publish_is_idempotent():
    publisher, _, session, _, _, document = make_publisher()
    try:
        first = publisher.publish(document.id, document.user_id)
        second = publisher.publish(document.id, document.user_id)

        assert second.resource_ids == first.resource_ids
        assert second.question_ids == first.question_ids
        assert publisher.count_resources(document.id) == 3
        assert publisher.count_questions(document.id) == 5
    finally:
        session.close()


def test_generated_questions_are_private():
    publisher, _, session, user, other, document = make_publisher()
    try:
        publisher.publish(document.id, user.id)
        assert publisher.questions_for_user(user.id)
        assert publisher.questions_for_user(other.id) == []
        assert all(
            question.owner_user_id == user.id
            for question in session.query(Question).filter_by(source_document_id=document.id).all()
        )
    finally:
        session.close()


def test_resource_citation_must_reference_an_existing_chunk():
    publisher, store, session, user, _, document = make_publisher()
    try:
        analysis = dict(store.get_document(document.id, user.id).analysis)
        analysis["learning_pack"]["resources"][0]["citations"] = [999]
        store.update_document_analysis(document.id, analysis=analysis)

        with pytest.raises(KnowledgeError, match="citation"):
            publisher.publish_resources(document.id, user.id)
    finally:
        session.close()


def test_graph_edges_must_reference_existing_nodes():
    publisher, store, session, user, _, document = make_publisher()
    try:
        store.replace_graph(
            document.id,
            user.id,
            [{"key": "tree", "label": "树"}],
            [{"source_key": "tree", "target_key": "missing", "relation": "includes"}],
        )
        with pytest.raises(KnowledgeError, match="missing node"):
            publisher.publish_graph(document.id, user.id)
    finally:
        session.close()


def test_deleted_document_cannot_publish_new_outputs():
    publisher, store, session, user, _, document = make_publisher()
    try:
        store.mark_document_deleted(document.id, user.id)

        with pytest.raises(KnowledgeError, match="not found"):
            publisher.publish(document.id, user.id)
    finally:
        session.close()
