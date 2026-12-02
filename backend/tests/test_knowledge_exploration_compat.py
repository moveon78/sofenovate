import importlib

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, Question, User
from schemas import ReviewTaskCreate


main = importlib.import_module("main")


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_knowledge_cards_create_a_user_scoped_tree_and_prune_a_branch():
    db = make_session()
    owner = User(username="tree-owner", email="tree-owner@example.com", hashed_password="x")
    stranger = User(username="tree-stranger", email="tree-stranger@example.com", hashed_password="x")
    question = Question(
        title="函数参数题",
        content="解释函数的参数和返回值。",
        question_type="short_answer",
        difficulty="easy",
        subject="Python",
        category="函数",
        correct_answer="参数接收输入，返回值输出结果",
        explanation="",
        options="[]",
    )
    db.add_all([owner, stranger, question])
    db.commit()

    created = main.create_knowledge_card(
        {
            "user_id": owner.id,
            "question_id": question.id,
            "root_content": "函数通过参数接收输入，并用 return 返回结果。",
            "root_messages": [
                {"role": "assistant", "content": "函数通过参数接收输入，并用 return 返回结果。"}
            ],
            "source_content": "为什么参数和返回值都不能省略？",
        },
        db,
    )

    tree = main.get_knowledge_tree(question.id, owner.id, db)
    assert tree["exists"] is True
    assert tree["tree"]["root_node_id"] != created["card"]["id"]
    assert len(tree["tree"]["cards"]) == 2
    assert created["card"]["parent_id"] == tree["tree"]["root_node_id"]

    child_id = created["card"]["id"]
    with pytest.raises(HTTPException) as blocked:
        main.get_knowledge_card(child_id, stranger.id, db)
    assert blocked.value.status_code == 404

    deleted = main.delete_knowledge_card(child_id, owner.id, db)
    assert deleted["deleted_count"] == 1
    assert deleted["return_card_id"] == tree["tree"]["root_node_id"]
    refreshed = main.get_knowledge_tree(question.id, owner.id, db)
    assert [card["id"] for card in refreshed["tree"]["cards"]] == [tree["tree"]["root_node_id"]]
    db.close()


def test_knowledge_card_can_be_added_to_the_existing_review_queue():
    db = make_session()
    user = User(username="tree-reviewer", email="tree-reviewer@example.com", hashed_password="x")
    question = Question(
        title="递归", content="解释递归终止条件", question_type="short_answer", difficulty="easy",
        subject="Python", category="递归", correct_answer="终止条件", explanation="", options="[]",
    )
    db.add_all([user, question])
    db.commit()
    card = main.create_knowledge_card({
        "user_id": user.id,
        "question_id": question.id,
        "root_content": "递归需要终止条件以避免无限调用。",
        "source_content": "终止条件如何设计？",
    }, db)["card"]

    result = main.create_review_task(ReviewTaskCreate(
        user_id=user.id,
        source_type="knowledge_card",
        source_id=str(card["id"]),
    ), db)
    assert result["task"]["source_type"] == "knowledge_card"
    assert result["task"]["question_type"] == "short_answer"
    db.close()
