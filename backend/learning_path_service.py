"""User-scoped question-bank data used by directory learning paths."""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable
from uuid import uuid4

from fastapi import HTTPException

from database import PracticeRecord, Question, QuestionBank


def get_owned_directory(db, user_id: int, directory_id: int) -> QuestionBank:
    """Return one active question-bank node owned by the requesting user."""
    node = db.query(QuestionBank).filter(
        QuestionBank.id == directory_id,
        QuestionBank.user_id == user_id,
        QuestionBank.deleted_at.is_(None),
    ).first()
    if not node:
        raise HTTPException(status_code=404, detail="题库目录不存在或无权访问")
    return node


def _active_owned_nodes(db, user_id: int) -> list[QuestionBank]:
    return db.query(QuestionBank).filter(
        QuestionBank.user_id == user_id,
        QuestionBank.deleted_at.is_(None),
    ).all()


def _descendant_ids(nodes: Iterable[QuestionBank], root_id: int) -> list[int]:
    children_by_parent: dict[int, list[int]] = defaultdict(list)
    for node in nodes:
        if node.parent_id is not None:
            children_by_parent[node.parent_id].append(node.id)

    descendants, pending, visited = [], [root_id], set()
    while pending:
        node_id = pending.pop()
        if node_id in visited:
            continue
        visited.add(node_id)
        descendants.append(node_id)
        pending.extend(children_by_parent.get(node_id, []))
    return descendants


def _progress_for_question_ids(db, user_id: int, question_ids: list[int]) -> dict:
    if not question_ids:
        return {
            "question_count": 0,
            "practiced_count": 0,
            "attempt_count": 0,
            "correct_count": 0,
            "accuracy": 0.0,
        }
    records = db.query(PracticeRecord).filter(
        PracticeRecord.user_id == user_id,
        PracticeRecord.question_id.in_(question_ids),
    ).all()
    attempted_question_ids = {record.question_id for record in records}
    attempt_count = len(records)
    return {
        "question_count": len(question_ids),
        "practiced_count": len(attempted_question_ids),
        "attempt_count": attempt_count,
        "correct_count": sum(record.is_correct is True for record in records),
        "accuracy": round(sum(record.is_correct is True for record in records) / attempt_count * 100, 1)
        if attempt_count else 0.0,
    }


def _questions_for_nodes(db, node_ids: list[int]) -> list[Question]:
    if not node_ids:
        return []
    return db.query(Question).filter(
        Question.question_bank_id.in_(node_ids),
        Question.deleted_at.is_(None),
    ).all()


def build_direct_directory_scope(db, user_id: int, directory_id: int) -> dict:
    """Return a leaf directory's executable scope: its direct questions only."""
    node = get_owned_directory(db, user_id, directory_id)
    questions = _questions_for_nodes(db, [node.id])
    question_ids = [question.id for question in questions]
    return {
        "directory_id": node.id,
        "directory_name": node.name,
        "subject": node.subject,
        "is_parent_outline": False,
        "question_ids": question_ids,
        "summary": _progress_for_question_ids(db, user_id, question_ids),
    }


def _child_outline(db, user_id: int, child: QuestionBank, all_nodes: list[QuestionBank]) -> dict:
    child_ids = _descendant_ids(all_nodes, child.id)
    questions = _questions_for_nodes(db, child_ids)
    return {
        "id": child.id,
        "name": child.name,
        "node_type": child.node_type,
        "summary": _progress_for_question_ids(db, user_id, [question.id for question in questions]),
    }


def build_directory_outline(db, user_id: int, directory_id: int) -> dict:
    """Return a parent directory's recursive progress and direct child outlines."""
    node = get_owned_directory(db, user_id, directory_id)
    all_nodes = _active_owned_nodes(db, user_id)
    node_ids = _descendant_ids(all_nodes, node.id)
    questions = _questions_for_nodes(db, node_ids)
    children = sorted(
        (item for item in all_nodes if item.parent_id == node.id),
        key=lambda item: (item.created_at, item.id),
    )
    return {
        "directory_id": node.id,
        "directory_name": node.name,
        "subject": node.subject,
        "is_parent_outline": bool(children),
        "summary": _progress_for_question_ids(db, user_id, [question.id for question in questions]),
        "children": [_child_outline(db, user_id, child, all_nodes) for child in children],
    }


def _as_non_negative_int(value, default: int = 0) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


def _as_bool(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "on"}
    if isinstance(value, (int, float)):
        return value != 0
    return value is True


def normalize_stage(stage: dict | None, sort_order: int) -> dict:
    """Normalize model-generated or legacy stages into the persisted JSON contract."""
    source = stage if isinstance(stage, dict) else {}
    raw_goals = source.get("goals")
    if not isinstance(raw_goals, list):
        raw_goals = [raw_goals] if raw_goals else []
    goals = [str(goal) for goal in raw_goals if str(goal).strip()]
    recommended_question_count = _as_non_negative_int(source.get("recommended_question_count"))
    criteria = source.get("completion_criteria") if isinstance(source.get("completion_criteria"), dict) else {}
    try:
        min_accuracy = min(1.0, max(0.0, float(criteria.get("min_accuracy", 0.7))))
    except (TypeError, ValueError):
        min_accuracy = 0.7
    tasks = []
    for task in source.get("tasks") or []:
        if not isinstance(task, dict):
            continue
        tasks.append({
            **task,
            "id": str(task.get("id") or f"task_{uuid4().hex[:12]}"),
            "title": str(task.get("title") or task.get("name") or "学习任务"),
            "target_count": _as_non_negative_int(task.get("target_count")),
            "question_ids": list(task.get("question_ids") or []),
            "completed": _as_bool(task.get("completed", False)),
        })
    status = source.get("status") if source.get("status") in {"active", "pending", "completed"} else "pending"
    return {
        **source,
        "id": str(source.get("id") or f"stage_{uuid4().hex[:12]}"),
        "name": str(source.get("name") or source.get("stage") or "学习阶段"),
        "status": status,
        "sort_order": _as_non_negative_int(source.get("sort_order"), sort_order) or sort_order,
        "goal": str(source.get("goal") or (goals[0] if goals else "")),
        "goals": goals,
        "recommended_question_count": recommended_question_count,
        "completion_criteria": {
            "min_questions": _as_non_negative_int(criteria.get("min_questions"), recommended_question_count),
            "min_accuracy": min_accuracy,
        },
        "tasks": tasks,
    }


def _tasks_match(existing_task: dict, generated_task: dict) -> bool:
    existing_id = str(existing_task.get("id") or "").strip()
    generated_id = str(generated_task.get("id") or "").strip()
    if existing_id and generated_id and existing_id == generated_id:
        return True
    existing_title = str(existing_task.get("title") or "").strip()
    generated_title = str(generated_task.get("title") or "").strip()
    return bool(existing_title and existing_title == generated_title and (
        str(existing_task.get("topic") or "").strip() == str(generated_task.get("topic") or "").strip()
    ))


def _preserve_completed_tasks(existing_stage: dict, generated_stage: dict) -> None:
    previous_tasks = normalize_stage(existing_stage, 0)["tasks"]
    generated_tasks = generated_stage["tasks"]
    used_indexes = set()
    for previous_task in previous_tasks:
        if not previous_task["completed"]:
            continue
        matched_index = next((
            index for index, generated_task in enumerate(generated_tasks)
            if index not in used_indexes and _tasks_match(previous_task, generated_task)
        ), None)
        if matched_index is None:
            generated_tasks.append(previous_task)
        else:
            generated_tasks[matched_index] = previous_task
            used_indexes.add(matched_index)


def merge_unfinished_stages(existing_stages: list | None, generated_stages: list | None) -> list:
    """Keep completed stages and completed tasks when a directory path is reevaluated."""
    generated = [stage for stage in (generated_stages or []) if isinstance(stage, dict)]
    result, generated_index, unfinished_index = [], 0, 0
    for existing in existing_stages or []:
        if isinstance(existing, dict) and existing.get("status") == "completed":
            result.append(existing)
            continue
        if generated_index >= len(generated):
            continue
        stage = normalize_stage(generated[generated_index], len(result) + 1)
        if isinstance(existing, dict):
            _preserve_completed_tasks(existing, stage)
        stage["status"] = "active" if unfinished_index == 0 else "pending"
        result.append(stage)
        generated_index += 1
        unfinished_index += 1
    while generated_index < len(generated):
        stage = normalize_stage(generated[generated_index], len(result) + 1)
        stage["status"] = "active" if unfinished_index == 0 else "pending"
        result.append(stage)
        generated_index += 1
        unfinished_index += 1
    return result
