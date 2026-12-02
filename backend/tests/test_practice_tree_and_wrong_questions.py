import json
import importlib
from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, PracticeRecord, Question, QuestionBank, ReviewTask, User, WrongQuestion
from practice_service import build_question_bank_tree, submit_practice_attempt


main = importlib.import_module("main")


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_practice_submission_grades_all_supported_types_and_archives_once():
    db = make_session()
    user = User(username="practice-user", email="practice@example.com", hashed_password="x")
    db.add(user)
    db.flush()
    questions = [
        Question(title="单选", content="单选", question_type="single_choice", difficulty="easy", subject="Python", category="基础", correct_answer="B", explanation="", options="[]"),
        Question(title="多选", content="多选", question_type="multiple_choice", difficulty="easy", subject="Python", category="基础", correct_answer="AC", explanation="", options="[]"),
        Question(title="判断", content="判断", question_type="true_false", difficulty="easy", subject="Python", category="基础", correct_answer="正确", explanation="", options="[]"),
        Question(title="填空", content="填空", question_type="fill_blank", difficulty="easy", subject="Python", category="基础", correct_answer="", explanation="", options="[]", answer_config=json.dumps({"blanks": [{"answers": ["42"]}, {"answers": ["Python"], "ignore_spaces": True}]})),
        Question(title="简答", content="简答", question_type="short_answer", difficulty="easy", subject="Python", category="基础", correct_answer="解释函数参数和返回值", explanation="", options="[]", answer_config=json.dumps({"total_score": 2, "rubric": [{"point": "函数参数", "score": 1}, {"point": "返回值", "score": 1}]})),
    ]
    db.add_all(questions)
    db.commit()

    assert submit_practice_attempt(db, user.id, questions[0], {"selected": "B"})["is_correct"] is True
    assert submit_practice_attempt(db, user.id, questions[1], {"selected": ["C", "A"]})["is_correct"] is True
    assert submit_practice_attempt(db, user.id, questions[2], {"value": True})["is_correct"] is True
    assert submit_practice_attempt(db, user.id, questions[3], {"blanks": ["42", "Py thon"]})["is_correct"] is True

    failed = submit_practice_attempt(db, user.id, questions[4], {"text": "只写了函数参数"})
    assert failed["is_correct"] is False
    archived = db.query(WrongQuestion).filter_by(user_id=user.id, question_id=questions[4].id).one()
    assert archived.error_count == 1
    assert archived.mastery_status == "needs_reinforcement"

    submit_practice_attempt(db, user.id, questions[4], {"text": "函数参数和返回值"})
    db.refresh(archived)
    assert archived.error_count == 1
    assert archived.mastery_status == "pending_consolidation"

    submit_practice_attempt(db, user.id, questions[4], {"text": "函数参数和返回值"})
    db.refresh(archived)
    assert archived.mastery_status == "mastered"
    db.close()


def test_question_bank_tree_groups_directories_before_banks():
    db = make_session()
    user = User(username="tree-user", email="tree@example.com", hashed_password="x")
    db.add(user)
    db.flush()
    root_bank = QuestionBank(user_id=user.id, name="B 题库", subject="Python", node_type="bank")
    root_dir = QuestionBank(user_id=user.id, name="A 目录", subject="Python", node_type="directory")
    db.add_all([root_bank, root_dir])
    db.flush()
    child = QuestionBank(user_id=user.id, name="子题库", subject="Python", node_type="bank", parent_id=root_dir.id)
    db.add(child)
    db.commit()

    tree = build_question_bank_tree([root_bank, root_dir, child], {child.id: 2})
    assert [node["name"] for node in tree] == ["A 目录", "B 题库"]
    assert tree[0]["children"][0]["question_count"] == 2
    db.close()


def test_directory_selection_returns_questions_from_all_descendant_banks_and_aggregates_its_count():
    db = make_session()
    user = User(username="directory-filter-user", email="directory-filter@example.com", hashed_password="x")
    db.add(user)
    db.flush()
    directory = QuestionBank(user_id=user.id, name="树结构", subject="Python", node_type="directory")
    db.add(directory)
    db.flush()
    nested_directory = QuestionBank(
        user_id=user.id, name="二叉树", subject="Python", node_type="directory", parent_id=directory.id
    )
    db.add(nested_directory)
    db.flush()
    bank = QuestionBank(user_id=user.id, name="遍历练习", subject="Python", node_type="bank", parent_id=nested_directory.id)
    other_bank = QuestionBank(user_id=user.id, name="其他练习", subject="Python", node_type="bank")
    db.add_all([bank, other_bank])
    db.flush()
    db.add_all([
        Question(title="前序遍历", content="前序", question_type="single_choice", difficulty="easy", subject="Python", category="树", question_bank_id=bank.id, options="[]", correct_answer="A", explanation=""),
        Question(title="中序遍历", content="中序", question_type="single_choice", difficulty="easy", subject="Python", category="树", question_bank_id=bank.id, options="[]", correct_answer="A", explanation=""),
        Question(title="不应显示", content="其他", question_type="single_choice", difficulty="easy", subject="Python", category="其他", question_bank_id=other_bank.id, options="[]", correct_answer="A", explanation=""),
    ])
    db.commit()

    selected = main.get_questions(
        question_bank_id=directory.id, bank_scope="custom", user_id=user.id, limit=100, db=db
    )
    tree = build_question_bank_tree([directory, nested_directory, bank, other_bank], {bank.id: 2, other_bank.id: 1})

    assert {item.title for item in selected} == {"前序遍历", "中序遍历"}
    selected_tree = next(item for item in tree if item["id"] == directory.id)
    assert selected_tree["question_count"] == 2
    assert selected_tree["children"][0]["question_count"] == 2
    db.close()


def test_recommended_question_query_hides_submitted_questions_and_keeps_them_last_in_all_questions():
    db = make_session()
    user = User(username="completion-filter-user", email="completion-filter@example.com", hashed_password="x")
    db.add(user)
    db.flush()
    questions = [
        Question(title="已完成", content="已完成", question_type="single_choice", difficulty="easy", subject="Python", category="基础", options="[]", correct_answer="A", explanation=""),
        Question(title="待练习一", content="待练习一", question_type="single_choice", difficulty="easy", subject="Python", category="基础", options="[]", correct_answer="A", explanation=""),
        Question(title="待练习二", content="待练习二", question_type="single_choice", difficulty="easy", subject="Python", category="基础", options="[]", correct_answer="A", explanation=""),
    ]
    db.add_all(questions)
    db.flush()
    db.add(PracticeRecord(user_id=user.id, question_id=questions[0].id, user_answer="A", is_correct=True))
    db.commit()

    recommended = main.get_questions(user_id=user.id, exclude_completed=True, limit=20, db=db)
    all_questions = main.get_questions(user_id=user.id, exclude_completed=False, limit=20, db=db)

    assert {item.title for item in recommended} == {"待练习一", "待练习二"}
    assert all_questions[-1].title == "已完成"
    db.close()


def test_review_task_scopes_are_mutually_exclusive_by_day_and_status():
    db = make_session()
    user = User(username="review-scope-user", email="review-scope@example.com", hashed_password="x")
    db.add(user)
    db.flush()
    now = datetime.utcnow()
    start_today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    db.add_all([
        ReviewTask(user_id=user.id, source_type="question", source_id="overdue", title="逾期题", status="active", next_review_at=start_today - timedelta(seconds=1)),
        ReviewTask(user_id=user.id, source_type="question", source_id="today", title="今日题", status="active", next_review_at=start_today + timedelta(hours=12)),
        ReviewTask(user_id=user.id, source_type="question", source_id="upcoming", title="未来题", status="active", next_review_at=start_today + timedelta(days=1, hours=1)),
        ReviewTask(user_id=user.id, source_type="question", source_id="completed", title="已完成题", status="completed", next_review_at=start_today - timedelta(days=1)),
    ])
    db.commit()

    today = main.get_review_tasks(user.id, "today", db)["tasks"]
    overdue = main.get_review_tasks(user.id, "overdue", db)["tasks"]
    upcoming = main.get_review_tasks(user.id, "upcoming", db)["tasks"]
    completed = main.get_review_tasks(user.id, "completed", db)["tasks"]

    assert [item["title"] for item in today] == ["今日题"]
    assert [item["title"] for item in overdue] == ["逾期题"]
    assert [item["title"] for item in upcoming] == ["未来题"]
    assert [item["title"] for item in completed] == ["已完成题"]
    db.close()
