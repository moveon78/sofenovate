import importlib

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, PracticeRecord, Question, QuestionBank, User
from learning_analytics import build_learning_analytics


main = importlib.import_module("main")


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_learning_analytics_uses_only_the_current_users_practice_and_bank_path():
    db = make_session()
    learner = User(username="analytics-user", email="analytics@example.com", hashed_password="x")
    other = User(username="analytics-other", email="analytics-other@example.com", hashed_password="x")
    db.add_all([learner, other])
    db.flush()
    directory = QuestionBank(user_id=learner.id, name="Python 基础", subject="Python", node_type="directory")
    db.add(directory)
    db.flush()
    bank = QuestionBank(user_id=learner.id, name="函数", subject="Python", node_type="bank", parent_id=directory.id)
    db.add(bank)
    db.flush()
    weak_question = Question(
        title="函数参数", content="说明参数", question_type="short_answer", difficulty="easy",
        subject="Python", category="函数参数", question_bank_id=bank.id,
        correct_answer="参数", explanation="", options="[]",
    )
    other_question = Question(
        title="其他用户题目", content="说明", question_type="single_choice", difficulty="easy",
        subject="Java", category="基础", correct_answer="A", explanation="", options="[]",
    )
    db.add_all([weak_question, other_question])
    db.flush()
    db.add_all([
        PracticeRecord(user_id=learner.id, question_id=weak_question.id, user_answer="", is_correct=False, time_spent=18, ai_analysis=""),
        PracticeRecord(user_id=learner.id, question_id=weak_question.id, user_answer="参数", is_correct=True, time_spent=12, ai_analysis=""),
        PracticeRecord(user_id=other.id, question_id=other_question.id, user_answer="A", is_correct=True, time_spent=4, ai_analysis=""),
    ])
    db.commit()

    snapshot = build_learning_analytics(db, learner.id, "bank_path", "all")

    assert snapshot["summary"] == {
        "total_practiced": 2,
        "correct_count": 1,
        "accuracy": 50.0,
        "average_duration_seconds": 15,
    }
    assert snapshot["rows"][0]["path"] == "我的题库 / Python 基础 / 函数"
    assert snapshot["weak_points"][0]["topic"] == "函数参数"
    assert snapshot["weak_points"][0]["question_ids"] == [weak_question.id]
    db.close()


def test_learning_analytics_api_rejects_invalid_scope_and_keeps_user_isolation():
    db = make_session()
    owner = User(username="analytics-api", email="analytics-api@example.com", hashed_password="x")
    stranger = User(username="analytics-api-other", email="analytics-api-other@example.com", hashed_password="x")
    question = Question(
        title="列表", content="列表", question_type="single_choice", difficulty="easy",
        subject="Python", category="列表", correct_answer="A", explanation="", options="[]",
    )
    db.add_all([owner, stranger, question])
    db.flush()
    db.add(PracticeRecord(user_id=owner.id, question_id=question.id, user_answer="A", is_correct=True, time_spent=6, ai_analysis=""))
    db.commit()

    response = main.get_learning_analytics(owner.id, "subject", "all", db)
    assert response["summary"]["total_practiced"] == 1

    with __import__("pytest").raises(HTTPException) as invalid_scope:
        main.get_learning_analytics(owner.id, "unknown", "all", db)
    assert invalid_scope.value.status_code == 400
    db.close()


def test_practice_record_restore_endpoint_keeps_attempts_private():
    db = make_session()
    owner = User(username="record-owner", email="record-owner@example.com", hashed_password="x")
    stranger = User(username="record-stranger", email="record-stranger@example.com", hashed_password="x")
    question = Question(
        title="判断", content="判断", question_type="true_false", difficulty="easy",
        subject="Python", category="基础", correct_answer="正确", explanation="", options="[]",
    )
    db.add_all([owner, stranger, question])
    db.flush()
    record = PracticeRecord(
        user_id=owner.id, question_id=question.id, user_answer="正确", answer_data='{"value": true}',
        is_correct=True, score=1, grading_detail='{"method": "exact"}', ai_analysis="", time_spent=9,
    )
    db.add(record)
    db.commit()

    restored = main.get_practice_record(record.id, owner.id, db)
    assert restored["answer_data"] == {"value": True}
    assert restored["grading_detail"] == {"method": "exact"}
    with __import__("pytest").raises(HTTPException) as blocked:
        main.get_practice_record(record.id, stranger.id, db)
    assert blocked.value.status_code == 404
    db.close()
