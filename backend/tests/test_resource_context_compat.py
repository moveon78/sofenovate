import importlib

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import (
    Base,
    ChatConversation,
    CourseMaterial,
    Question,
    QuestionBank,
    ReviewTask,
    User,
    WrongQuestion,
)


main = importlib.import_module("main")


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_resource_context_is_scoped_to_one_users_selected_question_bank():
    db = make_session()
    owner = User(username="resource-owner", email="resource-owner@example.com", hashed_password="x")
    other = User(username="resource-other", email="resource-other@example.com", hashed_password="x")
    db.add_all([owner, other])
    db.flush()
    owner_bank = QuestionBank(user_id=owner.id, name="函数专题", subject="Python", node_type="bank", topic="函数")
    other_bank = QuestionBank(user_id=other.id, name="他人的题库", subject="Python", node_type="bank")
    db.add_all([owner_bank, other_bank])
    db.flush()
    custom_question = Question(
        title="函数参数", content="函数参数", question_type="single_choice", difficulty="easy",
        subject="Python", category="函数参数", question_bank_id=owner_bank.id,
        options="[]", correct_answer="A", explanation="",
    )
    official_question = Question(
        title="官方循环", content="官方循环", question_type="single_choice", difficulty="easy",
        subject="Python", category="循环", options="[]", correct_answer="A", explanation="",
    )
    foreign_question = Question(
        title="越权知识", content="越权知识", question_type="single_choice", difficulty="easy",
        subject="Python", category="不应出现", question_bank_id=other_bank.id,
        options="[]", correct_answer="A", explanation="",
    )
    db.add_all([custom_question, official_question, foreign_question])
    db.flush()
    db.add(WrongQuestion(
        user_id=owner.id, question_id=custom_question.id, user_answer="B", correct_answer="A",
        question_type="single_choice", subject="Python", question_bank_path="我的题库 / 函数专题",
        knowledge_point="函数参数", error_count=1, latest_error_reason="参数位置混淆",
    ))
    db.commit()

    payload = main.get_resource_context_api(
        owner.id, "Python", "custom", owner_bank.id, db
    )
    assert payload["question_bank"]["scope"] == "custom"
    assert payload["question_bank"]["id"] == owner_bank.id
    assert "函数参数" in payload["topic_options"]
    assert "循环" not in payload["topic_options"]
    assert payload["wrong_questions"][0]["topic"] == "函数参数"
    assert {item["id"] for item in payload["question_bank_options"]} == {"official", owner_bank.id}

    with pytest.raises(HTTPException) as blocked:
        main.get_resource_context_api(owner.id, "Python", "custom", other_bank.id, db)
    assert blocked.value.status_code == 404
    db.close()


def test_resource_context_keeps_compact_review_ai_and_course_material_evidence():
    db = make_session()
    owner = User(username="context-owner", email="context-owner@example.com", hashed_password="x")
    other = User(username="context-other", email="context-other@example.com", hashed_password="x")
    db.add_all([owner, other])
    db.flush()
    db.add_all([
        ReviewTask(
            user_id=owner.id, source_type="resource", source_id="study-1", title="函数参数复盘",
            subject="Python", status="active",
        ),
        ReviewTask(
            user_id=other.id, source_type="resource", source_id="study-2", title="他人的复盘",
            subject="Python", status="active",
        ),
        ChatConversation(
            user_id=owner.id, scenario="tutor", subject="Python", title="参数辅导",
            messages=[
                {"role": "user", "content": "函数参数如何传递？"},
                {"role": "assistant", "content": "先区分位置参数与关键字参数。"},
            ],
        ),
        ChatConversation(
            user_id=other.id, scenario="tutor", subject="Python", title="他人的聊天",
            messages=[{"role": "assistant", "content": "不应泄露"}],
        ),
        CourseMaterial(
            user_id=owner.id, title="Python 参数讲义", subject="Python",
            source_type="pdf", source_name="params.pdf", content="参数说明",
            chatdoc_file_id="chatdoc-1", chatdoc_status="vectored",
        ),
        CourseMaterial(
            user_id=other.id, title="他人的资料", subject="Python",
            source_type="pdf", source_name="other.pdf", content="不应读取",
            chatdoc_file_id="chatdoc-2", chatdoc_status="vectored",
        ),
    ])
    db.commit()

    payload = main.get_resource_context_api(owner.id, "Python", "all", None, db)

    assert payload["reviews"] == [{
        "id": payload["reviews"][0]["id"],
        "title": "函数参数复盘",
        "subject": "Python",
        "source_type": "resource",
    }]
    assert "学生：函数参数如何传递？" in payload["recent_tutor_summary"]
    assert "AI 导师：先区分位置参数与关键字参数。" in payload["recent_tutor_summary"]
    assert payload["available_sources"] == [{
        "title": "Python 参数讲义",
        "subject": "Python",
        "source": "ChatDoc",
        "chatdoc_ready": True,
    }]
    db.close()
