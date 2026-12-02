import importlib

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, ChatConversation, User


main = importlib.import_module("main")


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_graph_annotations_are_saved_per_user_and_course():
    db = make_session()
    owner = User(username="graph-owner", email="graph-owner@example.com", hashed_password="x")
    other = User(username="graph-other", email="graph-other@example.com", hashed_password="x")
    db.add_all([owner, other])
    db.commit()

    saved = main.upsert_knowledge_graph_annotation(owner.id, {
        "course_key": "python-basics",
        "entry_key": "function-parameters",
        "entry_type": "node",
        "payload": {"name": "函数参数"},
        "source": "AI 提取",
        "confidence": 0.88,
        "review_status": "pending_review",
    }, db)
    assert saved["payload"]["name"] == "函数参数"

    owner_items = main.get_knowledge_graph_annotations(owner.id, "python-basics", db)
    other_items = main.get_knowledge_graph_annotations(other.id, "python-basics", db)
    assert [item["entry_key"] for item in owner_items["items"]] == ["function-parameters"]
    assert other_items["items"] == []
    db.close()


def test_conversation_list_returns_only_requested_users_scenario():
    db = make_session()
    owner = User(username="conversation-owner", email="conversation-owner@example.com", hashed_password="x")
    other = User(username="conversation-other", email="conversation-other@example.com", hashed_password="x")
    db.add_all([owner, other])
    db.flush()
    db.add_all([
        ChatConversation(user_id=owner.id, scenario="tutor", conversation_key="topic-a", title="函数追问", subject="Python", messages=[{"role": "user", "content": "函数参数怎么传？"}]),
        ChatConversation(user_id=owner.id, scenario="practice_followup", title="题后追问", messages=[{"role": "user", "content": "为什么错？"}]),
        ChatConversation(user_id=other.id, scenario="tutor", title="他人会话", messages=[{"role": "user", "content": "不应出现"}]),
    ])
    db.commit()

    payload = main.list_conversations(owner.id, "tutor", db)
    assert len(payload["conversations"]) == 1
    assert payload["conversations"][0]["title"] == "函数追问"
    assert payload["conversations"][0]["preview"] == "函数参数怎么传？"
    db.close()
