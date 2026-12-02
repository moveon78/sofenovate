"""Shared question type normalization and deterministic grading rules."""

from __future__ import annotations

import json
import re
import unicodedata
from typing import Any


QUESTION_TYPES = {
    "single_choice",
    "multiple_choice",
    "true_false",
    "fill_blank",
    "short_answer",
}


def normalize_question_type(value: str | None, fallback: str = "single_choice") -> str:
    raw = str(value or fallback or "single_choice").strip().lower()
    aliases = {
        "单选题": "single_choice", "单选": "single_choice", "single": "single_choice", "choice": "single_choice",
        "多选题": "multiple_choice", "多选": "multiple_choice", "multiple": "multiple_choice",
        "判断题": "true_false", "判断": "true_false", "truefalse": "true_false", "boolean": "true_false",
        "填空题": "fill_blank", "填空": "fill_blank", "fill": "fill_blank",
        "简答题": "short_answer", "简答": "short_answer", "问答题": "short_answer", "问答": "short_answer", "essay": "short_answer",
    }
    normalized = aliases.get(raw, raw)
    return normalized if normalized in QUESTION_TYPES else fallback


def _field(question: Any, name: str, default: Any = None) -> Any:
    return question.get(name, default) if isinstance(question, dict) else getattr(question, name, default)


def _json_object(value: Any) -> dict:
    if isinstance(value, dict):
        return value
    if not value:
        return {}
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _text(value: Any) -> str:
    return str(value or "").strip()


def _choice_letters(value: Any) -> list[str]:
    if isinstance(value, (list, tuple, set)):
        raw = "".join(_text(item) for item in value)
    else:
        raw = _text(value)
    return sorted({letter for letter in raw.upper() if letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"})


def _boolean(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    normalized = _text(value).casefold()
    if normalized in {"true", "1", "正确", "对", "是", "t", "yes"}:
        return True
    if normalized in {"false", "0", "错误", "错", "否", "f", "no"}:
        return False
    return None


def _normalize_text(value: Any, ignore_spaces: bool = False) -> str:
    normalized = unicodedata.normalize("NFKC", _text(value)).casefold()
    return re.sub(r"\s+", "", normalized) if ignore_spaces else normalized.strip()


def _as_number(value: Any) -> float | None:
    text = _normalize_text(value, ignore_spaces=True)
    if not re.fullmatch(r"[-+]?\d+(?:\.\d+)?", text):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _blank_config(question: Any) -> tuple[list[dict], dict]:
    type_config = _json_object(_field(question, "type_config"))
    answer_config = _json_object(_field(question, "answer_config"))
    blanks = answer_config.get("blanks")
    if isinstance(blanks, list) and blanks:
        normalized = []
        for item in blanks:
            item = item if isinstance(item, dict) else {"answers": [item]}
            answers = item.get("answers", item.get("acceptable_answers", []))
            if not isinstance(answers, list):
                answers = [answers]
            normalized.append({**item, "answers": [_text(answer) for answer in answers if _text(answer)]})
        return normalized, type_config
    legacy = _text(_field(question, "correct_answer"))
    return ([{"answers": [legacy]}] if legacy else []), type_config


def canonical_answer_data(question: Any, answer_data: Any = None, legacy_answer: str = "") -> dict:
    question_type = normalize_question_type(_field(question, "question_type"))
    data = answer_data if isinstance(answer_data, dict) else _json_object(answer_data)
    if question_type == "single_choice":
        selected = _choice_letters(data.get("selected", legacy_answer))
        return {"selected": selected[0] if selected else ""}
    if question_type == "multiple_choice":
        return {"selected": _choice_letters(data.get("selected", legacy_answer))}
    if question_type == "true_false":
        return {"value": _boolean(data.get("value", legacy_answer))}
    if question_type == "fill_blank":
        blanks = data.get("blanks", legacy_answer)
        if not isinstance(blanks, list):
            blanks = _text(blanks).split("||") if _text(blanks) else []
        return {"blanks": [_text(item) for item in blanks]}
    return {"text": _text(data.get("text", legacy_answer))}


def answer_display(answer_data: dict, question_type: str) -> str:
    normalized_type = normalize_question_type(question_type)
    if normalized_type == "multiple_choice":
        return ", ".join(answer_data.get("selected") or [])
    if normalized_type == "true_false":
        return "正确" if answer_data.get("value") is True else "错误" if answer_data.get("value") is False else ""
    if normalized_type == "fill_blank":
        return "；".join(answer_data.get("blanks") or [])
    if normalized_type == "short_answer":
        return _text(answer_data.get("text"))
    return _text(answer_data.get("selected"))


def _match_blank(answer: str, config: dict, type_config: dict) -> bool:
    ignore_spaces = bool(config.get("ignore_spaces", type_config.get("ignore_spaces", False)))
    tolerance = config.get("numeric_tolerance", type_config.get("numeric_tolerance"))
    student_number = _as_number(answer)
    if tolerance is not None and student_number is not None:
        try:
            numeric_tolerance = float(tolerance)
        except (TypeError, ValueError):
            numeric_tolerance = None
        if numeric_tolerance is not None:
            for accepted in config.get("answers", []):
                target_number = _as_number(accepted)
                if target_number is not None and abs(student_number - target_number) <= numeric_tolerance:
                    return True
    normalized_answer = _normalize_text(answer, ignore_spaces)
    return any(normalized_answer == _normalize_text(accepted, ignore_spaces) for accepted in config.get("answers", []))


def _short_answer_rubric(question: Any) -> tuple[list[dict], float, str]:
    config = _json_object(_field(question, "answer_config"))
    reference_answer = _text(config.get("reference_answer") or _field(question, "correct_answer"))
    raw_rubric = config.get("rubric", config.get("scoring_points", []))
    rubric = []
    if isinstance(raw_rubric, list):
        for raw in raw_rubric:
            item = raw if isinstance(raw, dict) else {"point": raw}
            point = _text(item.get("point", item.get("content")))
            if not point:
                continue
            try:
                score = max(0.0, float(item.get("score", 1)))
            except (TypeError, ValueError):
                score = 1.0
            rubric.append({"point": point, "score": score})
    if not rubric and reference_answer:
        rubric = [{"point": reference_answer, "score": 1.0}]
    try:
        total_score = max(0.0, float(config.get("total_score", sum(item["score"] for item in rubric))))
    except (TypeError, ValueError):
        total_score = sum(item["score"] for item in rubric)
    return rubric, total_score, reference_answer


def grade_question(question: Any, answer_data: Any = None, legacy_answer: str = "") -> dict:
    question_type = normalize_question_type(_field(question, "question_type"))
    data = canonical_answer_data(question, answer_data, legacy_answer)
    correct_answer = _text(_field(question, "correct_answer"))
    if question_type == "single_choice":
        is_correct = data["selected"] == (_choice_letters(correct_answer) or [""])[0]
        return {"answer_data": data, "is_correct": is_correct, "score": 1.0 if is_correct else 0.0, "grading_detail": {"rule": "exact_choice"}}
    if question_type == "multiple_choice":
        expected = _choice_letters(correct_answer)
        is_correct = data["selected"] == expected
        return {"answer_data": data, "is_correct": is_correct, "score": 1.0 if is_correct else 0.0, "grading_detail": {"rule": "exact_set", "expected": expected}}
    if question_type == "true_false":
        expected = _boolean(correct_answer)
        is_correct = data["value"] is not None and data["value"] is expected
        return {"answer_data": data, "is_correct": is_correct, "score": 1.0 if is_correct else 0.0, "grading_detail": {"rule": "boolean_exact", "expected": expected}}
    if question_type == "fill_blank":
        blanks, type_config = _blank_config(question)
        results = [_match_blank(data["blanks"][index] if index < len(data["blanks"]) else "", config, type_config) for index, config in enumerate(blanks)]
        is_correct = bool(results) and all(results)
        score = round(sum(results) / len(results), 4) if results else 0.0
        return {"answer_data": data, "is_correct": is_correct, "score": score, "grading_detail": {"rule": "per_blank", "blank_results": results, "blank_count": len(blanks)}}
    rubric, total_score, reference_answer = _short_answer_rubric(question)
    normalized_text = _normalize_text(data["text"], ignore_spaces=True)
    rubric_results, earned_score = [], 0.0
    for item in rubric:
        matched = _normalize_text(item["point"], ignore_spaces=True) in normalized_text
        earned = item["score"] if matched else 0.0
        earned_score += earned
        rubric_results.append({"point": item["point"], "score": item["score"], "earned_score": earned, "matched": matched})
    return {"answer_data": data, "is_correct": None, "score": round(earned_score, 4), "grading_detail": {"rule": "rubric_keyword_match", "subjective": True, "total_score": total_score, "rubric_results": rubric_results, "reference_answer": reference_answer}}
