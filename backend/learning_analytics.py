"""Deterministic, user-isolated data snapshots for learning analytics and AI diagnosis."""

from collections import defaultdict
from datetime import datetime, timedelta

from database import PracticeRecord, Question, QuestionBank, ReviewHistory, ReviewTask


VALID_DIMENSIONS = {"subject", "bank_path"}
VALID_RANGE_KEYS = {"7d", "30d", "all"}


def _range_start(range_key: str):
    if range_key == "7d":
        return datetime.utcnow() - timedelta(days=7)
    if range_key == "30d":
        return datetime.utcnow() - timedelta(days=30)
    return None


def _bank_paths(db, user_id: int) -> dict[int, str]:
    nodes = db.query(QuestionBank).filter(
        QuestionBank.user_id == user_id,
        QuestionBank.deleted_at.is_(None),
    ).all()
    by_id = {node.id: node for node in nodes}
    paths = {}
    for node in nodes:
        parts, visited, current = [], set(), node
        while current and current.id not in visited:
            visited.add(current.id)
            parts.append(current.name)
            current = by_id.get(current.parent_id)
        paths[node.id] = "我的题库 / " + " / ".join(reversed(parts))
    return paths


def _safe_datetime(value):
    return value.isoformat() if value else None


def _round_accuracy(correct_count: int, total_count: int) -> float:
    return round(correct_count / total_count * 100, 1) if total_count else 0.0


def build_learning_analytics(db, user_id: int, dimension: str = "subject", range_key: str = "7d") -> dict:
    """Build a stable snapshot from persisted learning data only."""
    if dimension not in VALID_DIMENSIONS:
        raise ValueError("不支持的统计维度")
    if range_key not in VALID_RANGE_KEYS:
        raise ValueError("不支持的时间范围")

    start_at = _range_start(range_key)
    records_query = db.query(PracticeRecord, Question).join(
        Question, PracticeRecord.question_id == Question.id,
    ).filter(
        PracticeRecord.user_id == user_id,
        Question.deleted_at.is_(None),
    )
    if start_at:
        records_query = records_query.filter(PracticeRecord.created_at >= start_at)
    records = records_query.order_by(PracticeRecord.created_at.asc()).all()
    bank_paths = _bank_paths(db, user_id)

    grouped = {}
    trend_map = defaultdict(lambda: {"total_practiced": 0, "correct_count": 0})
    type_map = defaultdict(lambda: {"total": 0, "correct": 0, "duration": 0})
    weak_map = defaultdict(lambda: {
        "wrong_count": 0, "total": 0, "subject": "", "topic": "",
        "question_bank_id": None, "question_ids": [],
    })

    for record, question in records:
        is_correct = record.is_correct is True
        duration = int(record.time_spent or 0)
        if dimension == "subject":
            key = f"subject:{question.subject or '未分类'}"
            name = question.subject or "未分类"
            path = (
                f"系统题库 / {name}" if not question.question_bank_id
                else bank_paths.get(question.question_bank_id, f"我的题库 / {name}")
            )
        elif question.question_bank_id and question.question_bank_id in bank_paths:
            path = bank_paths[question.question_bank_id]
            name = path.rsplit(" / ", 1)[-1]
            key = f"bank:{question.question_bank_id}"
        else:
            name = question.subject or "未分类"
            path = f"系统题库 / {name}"
            key = f"system:{name}"

        entry = grouped.setdefault(key, {
            "name": name, "path": path, "subject": question.subject or "未分类",
            "question_bank_id": question.question_bank_id if question.question_bank_id in bank_paths else None,
            "total_practiced": 0, "correct_count": 0, "wrong_count": 0,
            "duration_total": 0, "last_practiced_at": None,
        })
        entry["total_practiced"] += 1
        entry["correct_count"] += int(is_correct)
        entry["wrong_count"] += int(not is_correct)
        entry["duration_total"] += duration
        if not entry["last_practiced_at"] or record.created_at > entry["last_practiced_at"]:
            entry["last_practiced_at"] = record.created_at

        day_key = record.created_at.date().isoformat()
        trend_map[day_key]["total_practiced"] += 1
        trend_map[day_key]["correct_count"] += int(is_correct)
        type_key = question.question_type or "single_choice"
        type_map[type_key]["total"] += 1
        type_map[type_key]["correct"] += int(is_correct)
        type_map[type_key]["duration"] += duration

        topic = question.category or question.source_topic or question.title
        bank_id = question.question_bank_id if question.question_bank_id in bank_paths else None
        weak = weak_map[(question.subject or "未分类", topic, bank_id)]
        weak["subject"] = question.subject or "未分类"
        weak["topic"] = topic
        weak["question_bank_id"] = bank_id
        weak["total"] += 1
        if not is_correct:
            weak["wrong_count"] += 1
            if question.id not in weak["question_ids"]:
                weak["question_ids"].append(question.id)

    rows = []
    for entry in grouped.values():
        total = entry.pop("total_practiced")
        correct = entry.pop("correct_count")
        duration_total = entry.pop("duration_total")
        rows.append({
            **entry,
            "total_practiced": total,
            "correct_count": correct,
            "accuracy": _round_accuracy(correct, total),
            "average_duration_seconds": round(duration_total / total) if total else 0,
            "last_practiced_at": _safe_datetime(entry["last_practiced_at"]),
            "progress": None,
        })
    rows.sort(key=lambda item: (item["last_practiced_at"] or "", item["total_practiced"]), reverse=True)

    trend = []
    if range_key in {"7d", "30d"}:
        days = 7 if range_key == "7d" else 30
        today = datetime.utcnow().date()
        for offset in range(days - 1, -1, -1):
            date_key = (today - timedelta(days=offset)).isoformat()
            item = trend_map[date_key]
            trend.append({"date": date_key, **item, "accuracy": _round_accuracy(item["correct_count"], item["total_practiced"])})
    else:
        for date_key in sorted(trend_map):
            item = trend_map[date_key]
            trend.append({"date": date_key, **item, "accuracy": _round_accuracy(item["correct_count"], item["total_practiced"])})

    total_practiced = len(records)
    correct_count = sum(1 for record, _ in records if record.is_correct is True)
    weak_points = []
    for item in weak_map.values():
        if not item["wrong_count"]:
            continue
        weak_points.append({
            "subject": item["subject"], "topic": item["topic"], "question_bank_id": item["question_bank_id"],
            "wrong_count": item["wrong_count"], "total": item["total"],
            "accuracy": _round_accuracy(item["total"] - item["wrong_count"], item["total"]),
            "question_ids": item["question_ids"][:5],
        })
    weak_points.sort(key=lambda item: (item["wrong_count"], -item["accuracy"]), reverse=True)

    review_query = db.query(ReviewTask).filter(ReviewTask.user_id == user_id)
    if start_at:
        review_query = review_query.filter(ReviewTask.created_at >= start_at)
    reviewed_query = db.query(ReviewHistory).filter(ReviewHistory.user_id == user_id)
    if start_at:
        reviewed_query = reviewed_query.filter(ReviewHistory.reviewed_at >= start_at)
    type_performance = [{
        "question_type": key, "total": value["total"], "correct_count": value["correct"],
        "accuracy": _round_accuracy(value["correct"], value["total"]),
        "average_duration_seconds": round(value["duration"] / value["total"]) if value["total"] else 0,
    } for key, value in type_map.items()]

    review_tasks = review_query.all()
    return {
        "filters": {"dimension": dimension, "range_key": range_key},
        "summary": {
            "total_practiced": total_practiced, "correct_count": correct_count,
            "accuracy": _round_accuracy(correct_count, total_practiced),
            "average_duration_seconds": round(sum(int(record.time_spent or 0) for record, _ in records) / total_practiced) if total_practiced else 0,
        },
        "trend": trend,
        "rows": rows,
        "weak_points": weak_points[:8],
        "type_performance": sorted(type_performance, key=lambda item: item["total"], reverse=True),
        "review": {
            "task_count": len(review_tasks),
            "completed_count": reviewed_query.count(),
            "overdue_count": sum(1 for task in review_tasks if task.status == "active" and task.next_review_at < datetime.utcnow()),
        },
        "data_limited": total_practiced < 5,
    }
