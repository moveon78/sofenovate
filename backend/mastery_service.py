"""Persistence and assessment workflow for evidence-based stage mastery."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from database import (
    GeneratedResource,
    LearningPath,
    ObjectiveMastery,
    Question,
    StageAssessmentAnswer,
    StageAssessmentAttempt,
    StageObjective,
    StageQuestionBinding,
    StageResourceBinding,
)
from mastery import evaluate_assessment, next_review_at, normalize_stage_objectives


def ensure_stage_objectives(db: Session, path: LearningPath, stage_index: int) -> list[StageObjective]:
    stages = list(path.stages or [])
    if stage_index < 1 or stage_index > len(stages):
        raise ValueError("阶段不存在")
    normalized = normalize_stage_objectives(stages[stage_index - 1] or {}, stage_index)
    existing = {
        row.objective_key: row
        for row in db.query(StageObjective).filter(
            StageObjective.path_id == path.id,
            StageObjective.stage_index == stage_index,
        ).all()
    }
    result = []
    for item in normalized:
        row = existing.get(item["id"])
        if row is None:
            row = StageObjective(
                path_id=path.id,
                stage_index=stage_index,
                objective_key=item["id"],
                title=item["title"],
                is_prerequisite=item["is_prerequisite"],
                weight=item["weight"],
                legacy_derived=not bool((stages[stage_index - 1] or {}).get("knowledge_objectives")),
            )
            db.add(row)
        else:
            row.title = item["title"]
            row.is_prerequisite = item["is_prerequisite"]
            row.weight = item["weight"]
        db.flush()
        result.append(row)

    stage = dict(stages[stage_index - 1] or {})
    stage["knowledge_objectives"] = [
        {
            "id": row.objective_key,
            "title": row.title,
            "is_prerequisite": row.is_prerequisite,
            "weight": row.weight,
        }
        for row in result
    ]
    stages[stage_index - 1] = stage
    path.stages = stages
    db.flush()
    return result


def bind_resource(
    db: Session,
    path: LearningPath,
    stage_index: int,
    resource: GeneratedResource,
    objective_ids: list[int],
    verification_status: str = "explicit",
) -> list[StageResourceBinding]:
    bindings = []
    for objective_id in objective_ids:
        row = db.query(StageResourceBinding).filter(
            StageResourceBinding.resource_id == resource.id,
            StageResourceBinding.objective_id == objective_id,
        ).first()
        if row is None:
            row = StageResourceBinding(
                path_id=path.id,
                stage_index=stage_index,
                resource_id=resource.id,
                objective_id=objective_id,
                verification_status=verification_status,
            )
            db.add(row)
            db.flush()
        elif verification_status == "explicit":
            row.verification_status = "explicit"
        bindings.append(row)
    return bindings


def _normalized_binding_label(value: str | None) -> str:
    return re.sub(r"[\W_]+", "", str(value or "")).casefold()


def confirm_exact_legacy_binding(
    db: Session,
    user_id: int,
    path: LearningPath,
    stage_index: int,
    resource_id: int,
    objectives: list[StageObjective],
) -> None:
    """Promote only deterministic legacy links; fuzzy links remain unverified."""
    resource = db.query(GeneratedResource).filter(
        GeneratedResource.id == resource_id,
        GeneratedResource.user_id == user_id,
        GeneratedResource.resource_type == "lecture_doc",
    ).first()
    if not resource:
        return
    if (
        resource.subject
        and path.subject
        and _normalized_binding_label(resource.subject) != _normalized_binding_label(path.subject)
    ):
        return

    exact_labels = {
        _normalized_binding_label(resource.title),
        _normalized_binding_label(resource.topic),
    }
    objective_by_id = {objective.id: objective for objective in objectives}
    bindings = db.query(StageResourceBinding).filter(
        StageResourceBinding.path_id == path.id,
        StageResourceBinding.stage_index == stage_index,
        StageResourceBinding.resource_id == resource_id,
        StageResourceBinding.verification_status == "legacy_unverified",
    ).all()
    for binding in bindings:
        objective = objective_by_id.get(binding.objective_id)
        if objective and _normalized_binding_label(objective.title) in exact_labels:
            binding.verification_status = "explicit"
    db.flush()


def _question_plan(kind: str, objectives: list[StageObjective]) -> list[StageObjective]:
    if kind == "diagnostic":
        return [objective for objective in objectives for _ in range(2)]
    if kind == "exit_ticket":
        return [objectives[index % len(objectives)] for index in range(3)]
    if kind == "stage_gate":
        count = min(12, max(8, len(objectives) * 3))
        return [objectives[index % len(objectives)] for index in range(count)]
    if kind == "delayed_review":
        count = max(3, min(5, len(objectives)))
        return [objectives[index % len(objectives)] for index in range(count)]
    raise ValueError("不支持的测验类型")


SURVEY_QUESTION_MARKERS = (
    "最能证明你已经形成可迁移的理解",
    "只记住术语但无法解释",
    "只浏览过相关讲义",
    "依赖查看答案才能完成",
    "高效复习方式",
    "学习时可以完全跳过",
)


def is_valid_mastery_question(item: dict, objective: StageObjective) -> bool:
    """Only accept questions that test objective content rather than learning behavior."""
    if not isinstance(item, dict):
        return False
    title = str(item.get("title") or "").strip()
    content = str(item.get("content") or "").strip()
    explanation = str(item.get("explanation") or "").strip()
    blob = " ".join([title, content, explanation])
    if not content or not explanation or any(marker in blob for marker in SURVEY_QUESTION_MARKERS):
        return False
    objective_title = re.sub(r"\s+", "", objective.title or "")
    normalized_blob = re.sub(r"\s+", "", blob)
    if objective_title and objective_title not in normalized_blob:
        return False
    question_type = str(item.get("question_type") or "single_choice")
    if question_type in {"single_choice", "multiple_choice"}:
        options = item.get("options")
        if not isinstance(options, list) or len(options) != 4 or not all(str(option).strip() for option in options):
            return False
        answer = re.sub(r"[^A-D]", "", str(item.get("correct_answer") or "").upper())
        if not answer or (question_type == "single_choice" and len(answer) != 1):
            return False
        if question_type == "multiple_choice" and len(set(answer)) < 2:
            return False
    elif question_type == "true_false":
        options = item.get("options")
        if not isinstance(options, list) or len(options) != 2 or not all(str(option).strip() for option in options):
            return False
        answer = re.sub(r"[^AB]", "", str(item.get("correct_answer") or "").upper())
        if len(answer) != 1:
            return False
    elif question_type == "fill_blank":
        answer = str(item.get("correct_answer") or "").strip()
        if not answer or len(answer) > 80:
            return False
    else:
        return False
    return True


def invalidate_survey_assessments(db: Session) -> int:
    """Revoke mastery evidence produced by the retired learning-behavior survey."""
    mastery_questions = db.query(Question).filter(Question.source_key.like("mastery:%")).all()
    invalid_question_ids = {
        question.id for question in mastery_questions
        if any(
            marker in " ".join([
                str(question.title or ""),
                str(question.content or ""),
                str(question.options or ""),
                str(question.explanation or ""),
            ])
            for marker in SURVEY_QUESTION_MARKERS
        )
    }
    if not invalid_question_ids:
        return 0

    attempts = db.query(StageAssessmentAttempt).all()
    invalid_attempts = [
        attempt for attempt in attempts
        if invalid_question_ids.intersection(set(attempt.question_ids or []))
    ]
    invalid_attempt_ids = {attempt.id for attempt in invalid_attempts}
    for attempt in invalid_attempts:
        attempt.status = "invalid"
        attempt.passed = False
        attempt.score_percent = None
        attempt.idempotency_key = f"invalidated:{attempt.id}:{attempt.idempotency_key}"

    if invalid_attempt_ids:
        for mastery in db.query(ObjectiveMastery).all():
            evidence = [
                item for item in list(mastery.evidence or [])
                if item.get("attempt_id") not in invalid_attempt_ids
            ]
            mastery.evidence = evidence
            if not evidence:
                mastery.state = "not_started"
                mastery.score_percent = 0
                mastery.next_review_at = None
                continue
            latest = evidence[-1]
            latest_type = latest.get("type")
            passed = bool(latest.get("passed"))
            if passed and latest_type == "delayed_review":
                mastery.state = "stable"
                mastery.next_review_at = None
            elif passed and latest_type == "exit_ticket":
                mastery.state = "understood"
                mastery.next_review_at = None
            elif passed and latest_type in {"diagnostic", "stage_gate"}:
                mastery.state = "provisional"
            else:
                mastery.state = "needs_review"
                mastery.next_review_at = None
            mastery.score_percent = float(latest.get("score_percent") or 0)
    db.commit()
    return len(invalid_attempts)


def _public_question(question: Question, binding: StageQuestionBinding, objective: StageObjective) -> dict:
    try:
        options = json.loads(question.options) if question.options else None
    except Exception:
        options = None
    return {
        "id": question.id,
        "title": question.title,
        "content": question.content,
        "question_type": question.question_type,
        "difficulty": question.difficulty,
        "options": options,
        "objective_id": objective.id,
        "objective_key": objective.objective_key,
        "objective_title": objective.title,
        "variant_key": binding.variant_key,
    }


def _stored_earned_points(row: StageAssessmentAnswer) -> float:
    if int(row.attempt_count or 0) <= 0 and not row.attempted_answers:
        return 1.0 if bool(row.is_correct) else 0.0
    return max(0.0, min(1.0, float(row.earned_points or 0)))


def _answer_attempt_payload(row: StageAssessmentAnswer, question: Question) -> dict:
    attempted_answers = list(row.attempted_answers or [])
    if not attempted_answers and row.user_answer:
        attempted_answers = [row.user_answer]
    attempt_count = int(row.attempt_count or len(attempted_answers))
    resolved = bool(row.is_correct) or attempt_count >= 2
    if row.is_correct:
        status = "correct"
        message = "第一次答对，本题获得 100% 分值。" if attempt_count <= 1 else "第二次修正正确，本题获得 60% 分值。"
    elif resolved:
        status = "exhausted"
        message = "两次尝试均未答对，先查看解析，再继续后面的题目。"
    else:
        status = "retry"
        message = "这次没有答对。重新检查题干中的限定条件，你还有一次修正机会。"
    payload = {
        "question_id": row.question_id,
        "attempted_answers": attempted_answers,
        "attempt_count": attempt_count,
        "status": status,
        "resolved": resolved,
        "is_correct": bool(row.is_correct),
        "can_retry": not resolved,
        "earned_points": round(_stored_earned_points(row), 2),
        "message": message,
    }
    if resolved:
        payload["correct_answer"] = question.correct_answer
        payload["explanation"] = question.explanation
    return payload


def _attempt_payload(db: Session, attempt: StageAssessmentAttempt) -> dict:
    questions = db.query(Question).filter(Question.id.in_(attempt.question_ids or [])).all()
    question_map = {question.id: question for question in questions}
    bindings = db.query(StageQuestionBinding).filter(
        StageQuestionBinding.question_id.in_(attempt.question_ids or []),
        StageQuestionBinding.path_id == attempt.path_id,
        StageQuestionBinding.stage_index == attempt.stage_index,
        StageQuestionBinding.assessment_type == attempt.assessment_type,
    ).all()
    binding_map = {binding.question_id: binding for binding in bindings}
    objective_ids = {binding.objective_id for binding in bindings}
    objectives = db.query(StageObjective).filter(StageObjective.id.in_(objective_ids)).all() if objective_ids else []
    objective_map = {objective.id: objective for objective in objectives}
    answer_rows = db.query(StageAssessmentAnswer).filter(
        StageAssessmentAnswer.attempt_id == attempt.id
    ).all()
    answer_map = {row.question_id: row for row in answer_rows}
    public_questions = []
    for question_id in attempt.question_ids or []:
        binding = binding_map.get(question_id)
        if question_id in question_map and binding and binding.objective_id in objective_map:
            public_question = _public_question(
                question_map[question_id], binding, objective_map[binding.objective_id]
            )
            if question_id in answer_map:
                public_question["progress"] = _answer_attempt_payload(
                    answer_map[question_id], question_map[question_id]
                )
            public_questions.append(public_question)
    return {
        "attempt_id": attempt.id,
        "assessment_type": attempt.assessment_type,
        "status": attempt.status,
        "attempt_number": attempt.attempt_number,
        "questions": public_questions,
    }


def start_assessment(
    db: Session,
    user_id: int,
    path: LearningPath,
    stage_index: int,
    assessment_type: str,
    idempotency_key: str,
    resource_id: int | None = None,
    supplied_questions: dict[str, list[dict]] | None = None,
) -> dict:
    existing = db.query(StageAssessmentAttempt).filter(
        StageAssessmentAttempt.user_id == user_id,
        StageAssessmentAttempt.idempotency_key == idempotency_key,
    ).first()
    if existing:
        return _attempt_payload(db, existing)

    objectives = ensure_stage_objectives(db, path, stage_index)
    if assessment_type == "exit_ticket":
        if not resource_id:
            raise ValueError("讲义出门题缺少 resource_id")
        confirm_exact_legacy_binding(
            db, user_id, path, stage_index, resource_id, objectives
        )
        bound_ids = [row.objective_id for row in db.query(StageResourceBinding).filter(
            StageResourceBinding.path_id == path.id,
            StageResourceBinding.stage_index == stage_index,
            StageResourceBinding.resource_id == resource_id,
            StageResourceBinding.verification_status.in_(["explicit", "remedial"]),
        ).all()]
        objectives = [objective for objective in objectives if objective.id in bound_ids]
        if not objectives:
            raise ValueError("讲义尚未显式绑定知识目标")

    previous_count = db.query(StageAssessmentAttempt).filter(
        StageAssessmentAttempt.user_id == user_id,
        StageAssessmentAttempt.path_id == path.id,
        StageAssessmentAttempt.stage_index == stage_index,
        StageAssessmentAttempt.assessment_type == assessment_type,
        StageAssessmentAttempt.resource_id == resource_id,
        StageAssessmentAttempt.status != "invalid",
    ).count()
    attempt_number = previous_count + 1
    question_plan = _question_plan(assessment_type, objectives)
    supplied_questions = supplied_questions or {}
    valid_by_objective = {
        objective.objective_key: [
            item for item in (supplied_questions.get(objective.objective_key) or [])
            if is_valid_mastery_question(item, objective)
        ]
        for objective in objectives
    }
    required_by_objective = {
        objective.objective_key: sum(1 for planned in question_plan if planned.id == objective.id)
        for objective in objectives
    }
    shortages = [
        objective.title for objective in objectives
        if len(valid_by_objective.get(objective.objective_key, []))
        < required_by_objective.get(objective.objective_key, 0)
    ]
    if shortages:
        raise ValueError(f"有效题量不足：{'、'.join(shortages)}；请重试出题")

    attempt = StageAssessmentAttempt(
        user_id=user_id,
        path_id=path.id,
        stage_index=stage_index,
        assessment_type=assessment_type,
        resource_id=resource_id,
        idempotency_key=idempotency_key,
        attempt_number=attempt_number,
        status="in_progress",
        question_ids=[],
    )
    db.add(attempt)
    db.flush()

    question_ids = []
    usage = {}
    for position, objective in enumerate(question_plan, start=1):
        used = usage.get(objective.objective_key, 0)
        candidates = valid_by_objective[objective.objective_key]
        item = candidates[used]
        usage[objective.objective_key] = used + 1
        options = item.get("options")
        question = Question(
            title=str(item.get("title") or f"{objective.title} 测验")[:200],
            content=str(item.get("content") or "").strip(),
            question_type=str(item.get("question_type") or "single_choice"),
            difficulty=str(item.get("difficulty") or "medium"),
            subject=path.subject,
            category=objective.title[:120],
            ai_generated=bool(item.get("ai_generated", False)),
            source_topic=objective.title[:120],
            owner_user_id=user_id,
            source_key=f"mastery:{attempt.id}:{position}",
            options=json.dumps(options, ensure_ascii=False) if isinstance(options, list) else None,
            correct_answer=str(item.get("correct_answer") or "B").strip(),
            explanation=str(item.get("explanation") or "").strip(),
        )
        db.add(question)
        db.flush()
        binding = StageQuestionBinding(
            path_id=path.id,
            stage_index=stage_index,
            question_id=question.id,
            objective_id=objective.id,
            assessment_type=assessment_type,
            variant_key=f"{assessment_type}:{attempt_number}:{position}",
        )
        db.add(binding)
        question_ids.append(question.id)

    attempt.question_ids = question_ids
    db.commit()
    db.refresh(attempt)
    return _attempt_payload(db, attempt)


def _normalized_answer(value: str | None) -> str:
    text = re.sub(r"\s+", "", str(value or "")).strip().lower()
    if re.match(r"^[a-d][\.、:：)]", text):
        return text[0]
    return text


def record_answer_attempt(
    db: Session,
    attempt_id: int,
    user_id: int,
    question_id: int,
    answer: str,
) -> dict:
    attempt = db.query(StageAssessmentAttempt).filter(
        StageAssessmentAttempt.id == attempt_id,
        StageAssessmentAttempt.user_id == user_id,
    ).first()
    if not attempt:
        raise ValueError("测验不存在")
    if attempt.status != "in_progress":
        raise ValueError("本次测验已结束")
    if question_id not in list(attempt.question_ids or []):
        raise ValueError("题目不属于本次测验")

    submitted_answer = str(answer or "").strip()
    if not submitted_answer:
        raise ValueError("请先选择或填写答案")

    question = db.query(Question).filter(Question.id == question_id).first()
    binding = db.query(StageQuestionBinding).filter(
        StageQuestionBinding.question_id == question_id,
        StageQuestionBinding.path_id == attempt.path_id,
        StageQuestionBinding.stage_index == attempt.stage_index,
        StageQuestionBinding.assessment_type == attempt.assessment_type,
    ).first()
    if not question or not binding:
        raise ValueError("题目绑定信息不存在")

    row = db.query(StageAssessmentAnswer).filter(
        StageAssessmentAnswer.attempt_id == attempt.id,
        StageAssessmentAnswer.question_id == question_id,
    ).first()
    if row and (bool(row.is_correct) or int(row.attempt_count or 0) >= 2):
        return _answer_attempt_payload(row, question)

    if row is None:
        row = StageAssessmentAnswer(
            attempt_id=attempt.id,
            question_id=question_id,
            objective_id=binding.objective_id,
            user_answer=None,
            is_correct=False,
            attempted_answers=[],
            attempt_count=0,
            earned_points=0.0,
            time_spent=0,
        )
        db.add(row)

    attempted_answers = list(row.attempted_answers or [])
    attempted_answers.append(submitted_answer)
    attempt_count = len(attempted_answers)
    is_correct = _normalized_answer(submitted_answer) == _normalized_answer(question.correct_answer)
    row.user_answer = submitted_answer
    row.attempted_answers = attempted_answers
    row.attempt_count = attempt_count
    row.is_correct = is_correct
    row.earned_points = 1.0 if is_correct and attempt_count == 1 else (0.6 if is_correct else 0.0)
    db.commit()
    db.refresh(row)
    return _answer_attempt_payload(row, question)


def _serialize_result(db: Session, attempt: StageAssessmentAttempt) -> dict:
    answer_rows = db.query(StageAssessmentAnswer).filter(
        StageAssessmentAnswer.attempt_id == attempt.id
    ).all()
    questions = db.query(Question).filter(
        Question.id.in_([row.question_id for row in answer_rows])
    ).all() if answer_rows else []
    question_map = {row.id: row for row in questions}
    objective_ids = {row.objective_id for row in answer_rows}
    objectives = db.query(StageObjective).filter(StageObjective.id.in_(objective_ids)).all() if objective_ids else []
    objective_map = {row.id: row for row in objectives}
    evaluation = evaluate_assessment(
        attempt.assessment_type,
        [{
            "id": str(row.id),
            "title": row.title,
            "is_prerequisite": row.is_prerequisite,
        } for row in objectives],
        [{
            "objective_id": str(row.objective_id),
            "is_correct": row.is_correct,
            "earned_points": _stored_earned_points(row),
        } for row in answer_rows],
    )
    public_results = {}
    for objective_id, result in evaluation["objective_results"].items():
        objective = objective_map.get(int(objective_id))
        if objective:
            public_results[objective.objective_key] = {**result, "objective_id": objective.id}
    return {
        "attempt_id": attempt.id,
        "assessment_type": attempt.assessment_type,
        "status": attempt.status,
        "attempt_number": attempt.attempt_number,
        "valid": evaluation["valid"],
        "passed": evaluation["passed"],
        "score_percent": evaluation["score_percent"],
        "earned_points": evaluation["earned_points"],
        "correct": evaluation["correct"],
        "total": evaluation["total"],
        "objective_results": public_results,
        "answer_feedback": [{
            "question_id": row.question_id,
            "user_answer": row.user_answer,
            "is_correct": row.is_correct,
            "attempt_count": int(row.attempt_count or 1),
            "earned_points": round(_stored_earned_points(row), 2),
            "correct_answer": question_map[row.question_id].correct_answer,
            "explanation": question_map[row.question_id].explanation,
        } for row in answer_rows if row.question_id in question_map],
        "remediation_required": (
            attempt.assessment_type == "exit_ticket" and not evaluation["passed"] and attempt.attempt_number >= 2
        ),
        "remediation_count": min(2, max(0, attempt.attempt_number - 1)),
    }


def submit_assessment(
    db: Session,
    attempt_id: int,
    user_id: int,
    answers: list[dict],
) -> dict:
    attempt = db.query(StageAssessmentAttempt).filter(
        StageAssessmentAttempt.id == attempt_id,
        StageAssessmentAttempt.user_id == user_id,
    ).first()
    if not attempt:
        raise ValueError("测验不存在")
    if attempt.status == "invalid":
        raise ValueError("测验已作废，请重新开始知识点测验")
    if attempt.status == "completed":
        return _serialize_result(db, attempt)

    expected = list(attempt.question_ids or [])
    questions = db.query(Question).filter(Question.id.in_(expected)).all()
    question_map = {row.id: row for row in questions}
    bindings = db.query(StageQuestionBinding).filter(
        StageQuestionBinding.question_id.in_(expected),
        StageQuestionBinding.path_id == attempt.path_id,
        StageQuestionBinding.stage_index == attempt.stage_index,
        StageQuestionBinding.assessment_type == attempt.assessment_type,
    ).all()
    binding_map = {row.question_id: row for row in bindings}
    recorded_rows = db.query(StageAssessmentAnswer).filter(
        StageAssessmentAnswer.attempt_id == attempt.id
    ).all()
    if recorded_rows:
        recorded_map = {row.question_id: row for row in recorded_rows}
        complete = set(recorded_map) == set(expected) and all(
            bool(row.is_correct) or int(row.attempt_count or 0) >= 2
            for row in recorded_rows
        )
        if not complete:
            raise ValueError("请先完成每道题的作答机会")
    else:
        submitted = [
            int(item.get("question_id"))
            for item in answers
            if str(item.get("question_id", "")).isdigit()
        ]
        if len(submitted) != len(expected) or set(submitted) != set(expected):
            raise ValueError("请完成本次测验的全部题目")
        for item in answers:
            question_id = int(item["question_id"])
            question = question_map[question_id]
            binding = binding_map[question_id]
            user_answer = str(item.get("answer") or "")
            is_correct = _normalized_answer(user_answer) == _normalized_answer(question.correct_answer)
            db.add(StageAssessmentAnswer(
                attempt_id=attempt.id,
                question_id=question_id,
                objective_id=binding.objective_id,
                user_answer=user_answer,
                is_correct=is_correct,
                confidence=str(item.get("confidence") or "").lower() or None,
                attempted_answers=[user_answer],
                attempt_count=1,
                earned_points=1.0 if is_correct else 0.0,
                time_spent=max(0, int(item.get("time_spent") or 0)),
            ))
    attempt.status = "completed"
    attempt.completed_at = datetime.utcnow()
    db.flush()
    result = _serialize_result(db, attempt)
    attempt.score_percent = result["score_percent"]
    attempt.passed = result["passed"]

    objectives = db.query(StageObjective).filter(
        StageObjective.path_id == attempt.path_id,
        StageObjective.stage_index == attempt.stage_index,
    ).all()
    for objective in objectives:
        objective_result = result["objective_results"].get(objective.objective_key)
        if not objective_result:
            continue
        mastery = db.query(ObjectiveMastery).filter(
            ObjectiveMastery.user_id == user_id,
            ObjectiveMastery.objective_id == objective.id,
        ).first()
        if mastery is None:
            mastery = ObjectiveMastery(
                user_id=user_id,
                path_id=attempt.path_id,
                stage_index=attempt.stage_index,
                objective_id=objective.id,
                state="not_started",
                evidence=[],
            )
            db.add(mastery)
        new_state = objective_result["state"]
        if attempt.assessment_type == "exit_ticket" and not result["passed"] and attempt.attempt_number < 2:
            new_state = "learning"
        if mastery.state == "stable" and attempt.assessment_type != "delayed_review":
            new_state = "stable"
        mastery.state = new_state
        mastery.score_percent = objective_result["accuracy"]
        evidence = list(mastery.evidence or [])
        evidence.append({
            "attempt_id": attempt.id,
            "type": attempt.assessment_type,
            "score_percent": objective_result["accuracy"],
            "passed": new_state in {"understood", "provisional", "stable"},
            "completed_at": attempt.completed_at.isoformat(),
        })
        mastery.evidence = evidence[-20:]
        if attempt.assessment_type == "stage_gate" and result["passed"]:
            mastery.next_review_at = (
                next_review_at(result["score_percent"], attempt.completed_at)
                if new_state == "provisional"
                else attempt.completed_at + timedelta(days=3)
            )
        elif attempt.assessment_type == "delayed_review":
            mastery.next_review_at = None if new_state == "stable" else attempt.completed_at + timedelta(days=3)
    db.commit()
    db.refresh(attempt)
    return _serialize_result(db, attempt)


def get_stage_mastery(db: Session, user_id: int, path_id: int, stage_index: int) -> list[dict]:
    objectives = db.query(StageObjective).filter(
        StageObjective.path_id == path_id,
        StageObjective.stage_index == stage_index,
    ).order_by(StageObjective.id.asc()).all()
    rows = db.query(ObjectiveMastery).filter(
        ObjectiveMastery.user_id == user_id,
        ObjectiveMastery.path_id == path_id,
        ObjectiveMastery.stage_index == stage_index,
    ).all()
    mastery_map = {row.objective_id: row for row in rows}
    return [{
        "objective_id": objective.id,
        "objective_key": objective.objective_key,
        "title": objective.title,
        "is_prerequisite": objective.is_prerequisite,
        "state": mastery_map[objective.id].state if objective.id in mastery_map else "not_started",
        "score_percent": mastery_map[objective.id].score_percent if objective.id in mastery_map else 0.0,
        "evidence": mastery_map[objective.id].evidence if objective.id in mastery_map else [],
        "next_review_at": (
            mastery_map[objective.id].next_review_at.isoformat()
            if objective.id in mastery_map and mastery_map[objective.id].next_review_at
            else None
        ),
    } for objective in objectives]


def due_reviews(db: Session, user_id: int, now: datetime | None = None) -> list[dict]:
    now = now or datetime.utcnow()
    rows = db.query(ObjectiveMastery).filter(
        ObjectiveMastery.user_id == user_id,
        ObjectiveMastery.state.in_(["provisional", "needs_review"]),
        ObjectiveMastery.next_review_at.is_not(None),
        ObjectiveMastery.next_review_at <= now,
    ).order_by(ObjectiveMastery.next_review_at.asc()).all()
    objectives = db.query(StageObjective).filter(
        StageObjective.id.in_([row.objective_id for row in rows])
    ).all() if rows else []
    objective_map = {row.id: row for row in objectives}
    paths = db.query(LearningPath).filter(
        LearningPath.id.in_([row.path_id for row in rows])
    ).all() if rows else []
    path_map = {row.id: row for row in paths}
    return [{
        "mastery_id": row.id,
        "path_id": row.path_id,
        "path_title": path_map[row.path_id].title if row.path_id in path_map else "学习路径",
        "stage_index": row.stage_index,
        "objective_id": row.objective_id,
        "objective_key": objective_map[row.objective_id].objective_key,
        "objective_title": objective_map[row.objective_id].title,
        "state": row.state,
        "next_review_at": row.next_review_at.isoformat(),
    } for row in rows if row.objective_id in objective_map]
