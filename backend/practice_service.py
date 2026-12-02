"""Practice grading, wrong-question archive, and spaced-review helpers.

The functions in this module are deliberately provider-free: an unavailable AI
configuration must never stop deterministic grading or data persistence.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from database import LearningProgress, PracticeRecord, Question, QuestionBank, ReviewHistory, ReviewTask, WrongQuestion
from question_grading import answer_display, grade_question, normalize_question_type
from review_scheduler import ReviewScheduler


MASTERY_CORRECT_STREAK = 2
review_scheduler = ReviewScheduler()


def serialize_question_bank(bank: QuestionBank, question_count: int = 0) -> dict:
    return {
        "id": bank.id,
        "name": bank.name,
        "subject": bank.subject,
        "topic": bank.topic or "",
        "difficulty": bank.difficulty,
        "question_type": bank.question_type,
        "parent_id": bank.parent_id,
        "node_type": bank.node_type or "bank",
        "question_count": question_count,
        "created_at": bank.created_at.isoformat() if bank.created_at else None,
    }


def build_question_bank_tree(nodes: list[QuestionBank], counts: dict[int, int] | None = None) -> list[dict]:
    counts = counts or {}
    node_map = {
        node.id: {**serialize_question_bank(node, counts.get(node.id, 0)), "children": []}
        for node in nodes
    }
    roots: list[dict] = []
    for node in nodes:
        item = node_map[node.id]
        if node.parent_id and node.parent_id in node_map:
            node_map[node.parent_id]["children"].append(item)
        else:
            roots.append(item)

    def sort_items(items: list[dict]) -> None:
        items.sort(key=lambda item: (item["node_type"] != "directory", item["name"].casefold(), item["id"]))
        for item in items:
            sort_items(item["children"])

    sort_items(roots)

    def aggregate_question_counts(items: list[dict]) -> int:
        total = 0
        for item in items:
            direct_count = int(item.get("question_count") or 0)
            child_count = aggregate_question_counts(item["children"])
            item["direct_question_count"] = direct_count
            item["question_count"] = direct_count + child_count
            total += item["question_count"]
        return total

    aggregate_question_counts(roots)
    return roots


def descendant_bank_ids(db: Session, node_id: int, user_id: int) -> list[int]:
    nodes = db.query(QuestionBank.id, QuestionBank.parent_id).filter(QuestionBank.user_id == user_id).all()
    children: dict[int | None, list[int]] = {}
    for child_id, parent_id in nodes:
        children.setdefault(parent_id, []).append(child_id)
    result, stack = [], [node_id]
    while stack:
        current = stack.pop()
        result.append(current)
        stack.extend(children.get(current, []))
    return result


def question_bank_path(db: Session, user_id: int, question: Question) -> str:
    if not question.question_bank_id:
        return f"官方题库 / {question.subject or '未分类'}"
    node = db.query(QuestionBank).filter(
        QuestionBank.id == question.question_bank_id,
        QuestionBank.user_id == user_id,
        QuestionBank.deleted_at.is_(None),
    ).first()
    if not node:
        return f"我的题库 / {question.subject or '未分类'}"
    names, current = [node.name], node
    while current.parent_id:
        current = db.query(QuestionBank).filter(QuestionBank.id == current.parent_id).first()
        if not current:
            break
        names.append(current.name)
    return "我的题库 / " + " / ".join(reversed(names))


def is_passing_answer(question: Question, grading: dict) -> bool:
    if normalize_question_type(question.question_type) != "short_answer":
        return grading.get("is_correct") is True
    detail = grading.get("grading_detail") or {}
    total = float(detail.get("total_score") or 0)
    return total > 0 and float(grading.get("score") or 0) >= total * 0.6


def _wrong_reason(grading: dict) -> str:
    detail = grading.get("grading_detail") or {}
    if detail.get("subjective"):
        missing = [item.get("point") for item in detail.get("rubric_results") or [] if not item.get("matched")]
        missing_text = "、".join(filter(None, missing[:3])) or "请对照参考答案补全关键步骤"
        return f"简答题未达到及格标准，遗漏评分点：{missing_text}"
    return f"本次未通过{detail.get('rule') or '基础'}判分，请对照标准答案与解析检查知识点。"


def sync_wrong_question_archive(
    db: Session,
    user_id: int,
    question: Question,
    grading: dict,
    user_answer: str,
) -> WrongQuestion | None:
    entry = db.query(WrongQuestion).filter(
        WrongQuestion.user_id == user_id,
        WrongQuestion.question_id == question.id,
    ).first()
    now = datetime.utcnow()
    if not is_passing_answer(question, grading):
        if entry is None:
            entry = WrongQuestion(user_id=user_id, question_id=question.id, error_count=0)
            db.add(entry)
        entry.user_answer = user_answer
        entry.correct_answer = question.correct_answer or ""
        entry.error_time = now
        entry.question_type = normalize_question_type(question.question_type)
        entry.subject = question.subject or ""
        entry.question_bank_path = question_bank_path(db, user_id, question)
        entry.knowledge_point = question.category or question.source_topic or question.title or ""
        entry.error_count = int(entry.error_count or 0) + 1
        entry.latest_error_reason = _wrong_reason(grading)
        entry.mastery_status = "needs_reinforcement"
        entry.correct_streak = 0
        return entry
    if entry is not None:
        entry.correct_streak = int(entry.correct_streak or 0) + 1
        entry.last_correct_at = now
        entry.mastery_status = "mastered" if entry.correct_streak >= MASTERY_CORRECT_STREAK else "pending_consolidation"
    return entry


def _update_learning_progress(db: Session, user_id: int, question: Question, is_correct: bool) -> None:
    progress = db.query(LearningProgress).filter(
        LearningProgress.user_id == user_id,
        LearningProgress.subject == question.subject,
    ).first()
    if progress is None:
        progress = LearningProgress(user_id=user_id, subject=question.subject, total_questions=0, correct_count=0)
        db.add(progress)
    progress.total_questions = int(progress.total_questions or 0) + 1
    if is_correct:
        progress.correct_count = int(progress.correct_count or 0) + 1
    progress.accuracy_rate = progress.correct_count / progress.total_questions if progress.total_questions else 0.0
    progress.updated_at = datetime.utcnow()


def submit_practice_attempt(
    db: Session,
    user_id: int,
    question: Question,
    answer_data: dict | None = None,
    *,
    legacy_answer: str = "",
    time_spent: int = 0,
) -> dict:
    grading = grade_question(question, answer_data, legacy_answer)
    passed = is_passing_answer(question, grading)
    stored_answer = answer_display(grading["answer_data"], question.question_type)
    entry = sync_wrong_question_archive(db, user_id, question, grading, stored_answer)
    initial_feedback = "简答题已按评分点完成基础评分，可继续查看 AI 参考评价。" if normalize_question_type(question.question_type) == "short_answer" else None
    record = PracticeRecord(
        user_id=user_id,
        question_id=question.id,
        user_answer=stored_answer,
        answer_data=json.dumps(grading["answer_data"], ensure_ascii=False),
        is_correct=passed,
        score=float(grading["score"]),
        grading_detail=json.dumps(grading["grading_detail"], ensure_ascii=False),
        ai_feedback=initial_feedback,
        time_spent=max(0, int(time_spent or 0)),
    )
    db.add(record)
    _update_learning_progress(db, user_id, question, passed)
    db.flush()
    if not passed:
        ensure_question_review_task(db, user_id, question, force_due=True)
    db.commit()
    db.refresh(record)
    if entry is not None:
        db.refresh(entry)
    return {
        "record": record,
        "is_correct": passed,
        "score": float(grading["score"]),
        "answer_data": grading["answer_data"],
        "grading_detail": grading["grading_detail"],
        "wrong_question": entry,
    }


def ensure_question_review_task(db: Session, user_id: int, question: Question, *, force_due: bool = False) -> ReviewTask:
    source_id = str(question.id)
    task = db.query(ReviewTask).filter(
        ReviewTask.user_id == user_id,
        ReviewTask.source_type == "question",
        ReviewTask.source_id == source_id,
    ).first()
    now = datetime.utcnow()
    values = {
        "question_id": question.id,
        "title": question.title,
        "subject": question.subject,
        "source_content": question.content,
        "correct_answer": question.correct_answer,
        "explanation": question.explanation or "",
        "options": question.options,
        "question_type": normalize_question_type(question.question_type),
        "type_config": question.type_config,
        "answer_config": question.answer_config,
    }
    if task is None:
        task = ReviewTask(
            user_id=user_id,
            source_type="question",
            source_id=source_id,
            review_stage=0,
            current_interval=ReviewScheduler.INTERVALS_MINUTES[0],
            next_review_at=now + timedelta(minutes=ReviewScheduler.INTERVALS_MINUTES[0]),
            status="active",
            **values,
        )
        db.add(task)
    else:
        for key, value in values.items():
            setattr(task, key, value)
        if task.status == "completed" or force_due:
            task.status = "active"
            task.review_stage = 0
            task.current_interval = ReviewScheduler.INTERVALS_MINUTES[0]
            task.next_review_at = now
    db.flush()
    return task


def serialize_review_task(task: ReviewTask, *, include_solution: bool = False) -> dict:
    payload = {
        "id": task.id,
        "question_id": task.question_id,
        "source_type": task.source_type,
        "source_id": task.source_id,
        "title": task.title,
        "subject": task.subject,
        "source_content": task.source_content,
        "options": task.options,
        "question_type": normalize_question_type(task.question_type),
        "type_config": task.type_config,
        "answer_config": task.answer_config,
        "review_stage": task.review_stage,
        "current_interval": task.current_interval,
        "last_review_at": task.last_review_at.isoformat() if task.last_review_at else None,
        "next_review_at": task.next_review_at.isoformat() if task.next_review_at else None,
        "lapse_count": task.lapse_count,
        "status": task.status,
        "history_count": len(task.histories),
    }
    if include_solution:
        payload.update({"correct_answer": task.correct_answer, "explanation": task.explanation})
    return payload


def submit_review_attempt(
    db: Session,
    task: ReviewTask,
    answer_data: dict | None,
    *,
    legacy_answer: str = "",
    rating: str = "mastered",
    time_spent: int = 0,
) -> dict:
    grading = grade_question(task, answer_data, legacy_answer)
    passed = is_passing_answer(task, grading)
    schedule = review_scheduler.schedule(task.review_stage, rating, passed, datetime.utcnow())
    now = datetime.utcnow()
    task.review_stage = schedule.stage
    task.current_interval = schedule.interval_minutes
    task.last_review_at = now
    task.next_review_at = schedule.next_review_at
    task.lapse_count = int(task.lapse_count or 0) + schedule.lapse_increment
    task.status = "completed" if schedule.completed else "active"
    history = ReviewHistory(
        task_id=task.id,
        user_id=task.user_id,
        user_answer=answer_display(grading["answer_data"], task.question_type),
        answer_data=json.dumps(grading["answer_data"], ensure_ascii=False),
        is_correct=passed,
        score=float(grading["score"]),
        grading_detail=json.dumps(grading["grading_detail"], ensure_ascii=False),
        rating="forgot" if not passed else rating,
        time_spent=max(0, int(time_spent or 0)),
    )
    db.add(history)
    if task.question_id and passed:
        archived = db.query(WrongQuestion).filter(
            WrongQuestion.user_id == task.user_id,
            WrongQuestion.question_id == task.question_id,
        ).first()
        if archived:
            archived.correct_streak = max(int(archived.correct_streak or 0), 1)
            archived.last_correct_at = now
            archived.mastery_status = "mastered" if schedule.completed else "pending_consolidation"
    db.commit()
    db.refresh(task)
    db.refresh(history)
    return {"task": task, "history": history, "grading": grading, "is_correct": passed}


def serialize_wrong_question(entry: WrongQuestion) -> dict:
    question = entry.question
    return {
        "id": entry.id,
        "question_id": entry.question_id,
        "title": question.title if question else "已删除题目",
        "content": question.content if question else "",
        "explanation": question.explanation if question else "",
        "user_answer": entry.user_answer,
        "correct_answer": entry.correct_answer,
        "error_time": entry.error_time.isoformat() if entry.error_time else None,
        "question_type": entry.question_type,
        "subject": entry.subject or "",
        "question_bank_path": entry.question_bank_path or "",
        "knowledge_point": entry.knowledge_point or "",
        "error_count": entry.error_count or 0,
        "latest_error_reason": entry.latest_error_reason or "",
        "mastery_status": entry.mastery_status or "needs_reinforcement",
        "correct_streak": entry.correct_streak or 0,
    }
