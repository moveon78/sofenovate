"""Pure learning-mastery rules shared by stage progress and assessment APIs."""

from __future__ import annotations

import math
import re
from collections import defaultdict
from datetime import datetime, timedelta


ASSESSMENT_TYPES = {"diagnostic", "exit_ticket", "stage_gate", "delayed_review"}
MASTERY_STATES = {"not_started", "learning", "understood", "provisional", "stable", "needs_review"}


def _objective_id(stage_index: int, title: str, position: int) -> str:
    slug = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", str(title).strip()).strip("-").lower()
    return f"s{stage_index}-{slug or position + 1}"


def normalize_stage_objectives(stage: dict, stage_index: int) -> list[dict]:
    """Return 2-4 stable, measurable objectives for old and new stage payloads."""
    explicit = stage.get("knowledge_objectives") or stage.get("objectives") or []
    raw_items = explicit if isinstance(explicit, list) else []
    if not raw_items:
        topics = stage.get("topics") or (stage.get("completion") or {}).get("lecture_topics") or []
        raw_items = [{"title": item} for item in topics if str(item).strip()]
    if not raw_items:
        raw_items = [{"title": stage.get("name") or f"阶段 {stage_index} 核心概念"}]
    if len(raw_items) == 1:
        title = str(raw_items[0].get("title") if isinstance(raw_items[0], dict) else raw_items[0]).strip()
        raw_items.append({"title": f"{title}应用"})
    raw_items = raw_items[:4]
    prerequisite_count = max(1, math.ceil(len(raw_items) / 2))

    objectives = []
    for position, raw in enumerate(raw_items):
        payload = raw if isinstance(raw, dict) else {"title": raw}
        title = str(payload.get("title") or payload.get("name") or f"知识点 {position + 1}").strip()
        objectives.append({
            "id": str(payload.get("id") or _objective_id(stage_index, title, position)),
            "title": title,
            "is_prerequisite": bool(payload.get("is_prerequisite", position < prerequisite_count)),
            "weight": float(payload.get("weight") or 1.0),
        })
    return objectives


def _group_results(
    objectives: list[dict], answers: list[dict], state_for_pass: str, pass_ratio: float = 2 / 3
) -> dict:
    grouped = defaultdict(list)
    for answer in answers:
        grouped[str(answer.get("objective_id") or "")].append(answer)

    results = {}
    for objective in objectives:
        objective_id = str(objective["id"])
        items = grouped.get(objective_id, [])
        correct = sum(1 for item in items if bool(item.get("is_correct")))
        points = sum(_answer_points(item) for item in items)
        ratio = points / len(items) if items else 0.0
        results[objective_id] = {
            "title": objective["title"],
            "is_prerequisite": bool(objective.get("is_prerequisite")),
            "correct": correct,
            "total": len(items),
            "points": round(points, 2),
            "accuracy": round(ratio * 100, 1),
            "state": state_for_pass if ratio >= pass_ratio else "needs_review",
        }
    return results


def _answer_points(answer: dict) -> float:
    if answer.get("earned_points") is None:
        return 1.0 if bool(answer.get("is_correct")) else 0.0
    return max(0.0, min(1.0, float(answer.get("earned_points") or 0)))


def evaluate_assessment(kind: str, objectives: list[dict], answers: list[dict]) -> dict:
    """Evaluate a diagnostic, lecture exit ticket, stage gate, or delayed review."""
    if kind not in ASSESSMENT_TYPES:
        raise ValueError(f"Unsupported assessment type: {kind}")
    correct = sum(1 for item in answers if bool(item.get("is_correct")))
    earned_points = sum(_answer_points(item) for item in answers)
    score = round((earned_points / len(answers) * 100) if answers else 0.0, 1)

    if kind == "diagnostic":
        objective_results = _group_results(objectives, answers, "provisional", pass_ratio=0.8)
        valid = bool(objectives) and len(answers) >= len(objectives) * 2
        passed = valid and all(
            item["total"] >= 2 and item["correct"] == item["total"] and item["accuracy"] >= 80
            for item in objective_results.values()
        )
        if not passed:
            for item in objective_results.values():
                if item["correct"] != item["total"] or item["total"] < 2 or item["accuracy"] < 80:
                    item["state"] = "learning"
    elif kind == "exit_ticket":
        objective_results = _group_results(objectives, answers, "understood")
        valid = len(answers) >= 3
        passed = valid and correct >= 2 and score >= 60
    elif kind == "stage_gate":
        objective_results = _group_results(objectives, answers, "provisional", pass_ratio=0.8)
        valid = 8 <= len(answers) <= 12
        prerequisite_ok = all(
            (not item["is_prerequisite"]) or (item["total"] >= 3 and item["accuracy"] >= 66.6)
            for item in objective_results.values()
        )
        for item in objective_results.values():
            if item["is_prerequisite"] and item["total"] >= 3 and item["accuracy"] >= 66.6:
                item["state"] = "provisional"
        passed = valid and score >= 80 and prerequisite_ok
    else:
        objective_results = _group_results(objectives, answers, "stable", pass_ratio=0.8)
        valid = 3 <= len(answers) <= 5
        prerequisite_ok = all(
            (not item["is_prerequisite"]) or (item["total"] >= 1 and item["accuracy"] >= 80)
            for item in objective_results.values()
        )
        passed = valid and score >= 80 and prerequisite_ok

    return {
        "type": kind,
        "valid": valid,
        "passed": passed,
        "score_percent": score,
        "earned_points": round(earned_points, 2),
        "correct": correct,
        "total": len(answers),
        "objective_results": objective_results,
    }


def next_review_at(score_percent: float, completed_at: datetime | None = None) -> datetime:
    completed_at = completed_at or datetime.utcnow()
    return completed_at + timedelta(days=7 if float(score_percent) >= 90 else 3)
