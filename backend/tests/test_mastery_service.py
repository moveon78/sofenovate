import unittest
from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, GeneratedResource, LearningPath, User


def valid_supplied_questions(objectives, count=8, offset=0):
    return {
        objective.objective_key: [
            {
                "title": f"{objective.title}知识题{offset + index + 1}",
                "content": (
                    f"下面哪段 Python 代码正确运用了{objective.title}？"
                    f"（知识题版本 {offset + index + 1}）"
                ),
                "question_type": "single_choice",
                "difficulty": "medium",
                "options": [
                    "A. def add(a, b) return a + b",
                    "B. def add(a, b): return a + b",
                    "C. function add(a, b) = a + b",
                    "D. add := (a, b) => a + b",
                ],
                "correct_answer": "B",
                "explanation": f"Python 使用 def 定义函数；本题直接考查{objective.title}。",
            }
            for index in range(count)
        ]
        for objective in objectives
    }


class MasteryServiceTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        self.db = sessionmaker(bind=engine)()
        self.user = User(username="learner", email="learner@example.com", hashed_password="x")
        self.db.add(self.user)
        self.db.flush()
        self.path = LearningPath(
            user_id=self.user.id,
            subject="Python",
            title="Python 路径",
            stages=[{
                "stage": 1,
                "name": "函数基础",
                "topics": ["函数定义", "参数"],
                "knowledge_objectives": [
                    {"id": "function-definition", "title": "函数定义", "is_prerequisite": True},
                    {"id": "parameters", "title": "参数", "is_prerequisite": False},
                ],
            }],
            current_stage=1,
        )
        self.db.add(self.path)
        self.db.flush()

    def tearDown(self):
        self.db.close()

    def test_objective_sync_and_resource_binding_are_idempotent(self):
        from mastery_service import bind_resource, ensure_stage_objectives

        objectives = ensure_stage_objectives(self.db, self.path, 1)
        again = ensure_stage_objectives(self.db, self.path, 1)
        resource = GeneratedResource(
            user_id=self.user.id,
            resource_type="lecture_doc",
            title="函数定义讲义",
            content="内容",
            topic="函数定义",
        )
        self.db.add(resource)
        self.db.flush()
        binding = bind_resource(self.db, self.path, 1, resource, [objectives[0].id])

        self.assertEqual([item.id for item in objectives], [item.id for item in again])
        self.assertEqual(binding[0].verification_status, "explicit")

    def test_exit_ticket_confirms_exact_legacy_objective_binding(self):
        from database import StageResourceBinding
        from mastery_service import ensure_stage_objectives, start_assessment

        objectives = ensure_stage_objectives(self.db, self.path, 1)
        objective = objectives[0]
        resource = GeneratedResource(
            user_id=self.user.id,
            resource_type="lecture_doc",
            title="函数定义",
            content="函数定义讲义内容",
            topic="函数定义",
            subject="Python",
        )
        self.db.add(resource)
        self.db.flush()
        binding = StageResourceBinding(
            path_id=self.path.id,
            stage_index=1,
            resource_id=resource.id,
            objective_id=objective.id,
            verification_status="legacy_unverified",
        )
        self.db.add(binding)
        self.db.commit()

        started = start_assessment(
            self.db,
            self.user.id,
            self.path,
            1,
            "exit_ticket",
            "exact-legacy-exit",
            resource.id,
            supplied_questions=valid_supplied_questions([objective], count=3),
        )

        self.db.refresh(binding)
        self.assertEqual(len(started["questions"]), 3)
        self.assertEqual(binding.verification_status, "explicit")

    def test_exit_ticket_keeps_fuzzy_legacy_binding_unverified(self):
        from database import StageResourceBinding
        from mastery_service import ensure_stage_objectives, start_assessment

        objective = ensure_stage_objectives(self.db, self.path, 1)[0]
        resource = GeneratedResource(
            user_id=self.user.id,
            resource_type="lecture_doc",
            title="Python 官方文档中的函数",
            content="泛化的函数文档",
            topic="Python 官方文档-函数",
            subject="Python",
        )
        self.db.add(resource)
        self.db.flush()
        binding = StageResourceBinding(
            path_id=self.path.id,
            stage_index=1,
            resource_id=resource.id,
            objective_id=objective.id,
            verification_status="legacy_unverified",
        )
        self.db.add(binding)
        self.db.commit()

        with self.assertRaisesRegex(ValueError, "讲义尚未显式绑定知识目标"):
            start_assessment(
                self.db,
                self.user.id,
                self.path,
                1,
                "exit_ticket",
                "fuzzy-legacy-exit",
                resource.id,
                supplied_questions=valid_supplied_questions([objective], count=3),
            )

        self.db.refresh(binding)
        self.assertEqual(binding.verification_status, "legacy_unverified")

    def test_assessment_start_is_idempotent_and_hides_answers(self):
        from mastery_service import ensure_stage_objectives, start_assessment

        objectives = ensure_stage_objectives(self.db, self.path, 1)
        supplied = valid_supplied_questions(objectives)
        first = start_assessment(
            self.db, self.user.id, self.path, 1, "diagnostic", "diag-key",
            supplied_questions=supplied,
        )
        second = start_assessment(
            self.db, self.user.id, self.path, 1, "diagnostic", "diag-key",
            supplied_questions=supplied,
        )

        self.assertEqual(first["attempt_id"], second["attempt_id"])
        self.assertEqual(len(first["questions"]), 4)
        self.assertNotIn("correct_answer", first["questions"][0])
        self.assertIn("objective_id", first["questions"][0])

    def test_assessment_refuses_to_create_survey_fallback_questions(self):
        from mastery_service import ensure_stage_objectives, start_assessment

        ensure_stage_objectives(self.db, self.path, 1)

        with self.assertRaisesRegex(ValueError, "有效题量不足"):
            start_assessment(
                self.db, self.user.id, self.path, 1, "diagnostic", "no-fake-fallback",
                supplied_questions={},
            )

        self.assertEqual(self.db.query(__import__("database").StageAssessmentAttempt).count(), 0)

    def test_assessment_rejects_learning_behavior_question_as_evidence(self):
        from mastery_service import ensure_stage_objectives, start_assessment

        objectives = ensure_stage_objectives(self.db, self.path, 1)
        surveys = {
            objective.objective_key: [
                {
                    "title": f"{objective.title}调查题",
                    "content": f"关于「{objective.title}」，以下哪项最能证明你已经形成可迁移的理解？",
                    "question_type": "single_choice",
                    "difficulty": "medium",
                    "options": [
                        "A. 只记住术语但无法解释",
                        "B. 能解释核心原理并在新情境中应用",
                        "C. 只浏览过相关讲义",
                        "D. 依赖查看答案才能完成",
                    ],
                    "correct_answer": "B",
                    "explanation": "这只是学习行为调查。",
                }
                for _ in range(2)
            ]
            for objective in objectives
        }

        with self.assertRaisesRegex(ValueError, "有效题量不足"):
            start_assessment(
                self.db, self.user.id, self.path, 1, "diagnostic", "reject-survey",
                supplied_questions=surveys,
            )

    def test_legacy_survey_attempt_is_invalidated_and_mastery_is_revoked(self):
        from database import (
            ObjectiveMastery,
            Question,
            StageAssessmentAttempt,
            StageQuestionBinding,
        )
        from mastery_service import (
            ensure_stage_objectives,
            invalidate_survey_assessments,
            start_assessment,
            submit_assessment,
        )

        objective = ensure_stage_objectives(self.db, self.path, 1)[0]
        question = Question(
            title="函数定义调查题",
            content="关于「函数定义」，以下哪项最能证明你已经形成可迁移的理解？",
            question_type="single_choice",
            difficulty="medium",
            subject="Python",
            options='["只记住术语但无法解释", "能解释核心原理", "只浏览过相关讲义", "依赖答案"]',
            correct_answer="B",
            explanation="调查",
            owner_user_id=self.user.id,
            source_key="mastery:legacy:1",
        )
        self.db.add(question)
        self.db.flush()
        self.db.add(StageQuestionBinding(
            path_id=self.path.id,
            stage_index=1,
            question_id=question.id,
            objective_id=objective.id,
            assessment_type="diagnostic",
            variant_key="legacy-survey",
        ))
        attempt = StageAssessmentAttempt(
            user_id=self.user.id,
            path_id=self.path.id,
            stage_index=1,
            assessment_type="diagnostic",
            idempotency_key="legacy-survey-key",
            attempt_number=1,
            status="completed",
            question_ids=[question.id],
            score_percent=100,
            passed=True,
        )
        self.db.add(attempt)
        self.db.flush()
        mastery = ObjectiveMastery(
            user_id=self.user.id,
            path_id=self.path.id,
            stage_index=1,
            objective_id=objective.id,
            state="provisional",
            score_percent=100,
            evidence=[{"attempt_id": attempt.id, "type": "diagnostic", "passed": True}],
            next_review_at=datetime.utcnow() + timedelta(days=7),
        )
        self.db.add(mastery)
        self.db.commit()

        invalidated = invalidate_survey_assessments(self.db)

        self.db.refresh(attempt)
        self.db.refresh(mastery)
        self.assertEqual(invalidated, 1)
        self.assertEqual(attempt.status, "invalid")
        self.assertFalse(attempt.passed)
        self.assertNotEqual(attempt.idempotency_key, "legacy-survey-key")
        self.assertEqual(mastery.state, "not_started")
        self.assertEqual(mastery.evidence, [])
        self.assertIsNone(mastery.next_review_at)
        with self.assertRaisesRegex(ValueError, "测验已作废"):
            submit_assessment(
                self.db,
                attempt.id,
                self.user.id,
                [{"question_id": question.id, "answer": "B", "confidence": "high"}],
            )
        objectives = ensure_stage_objectives(self.db, self.path, 1)
        restarted = start_assessment(
            self.db,
            self.user.id,
            self.path,
            1,
            "diagnostic",
            "legacy-survey-key",
            supplied_questions=valid_supplied_questions(objectives),
        )
        self.assertEqual(restarted["attempt_number"], 1)

    def test_submit_is_idempotent_and_diagnostic_can_skip_objectives(self):
        from mastery_service import ensure_stage_objectives, get_stage_mastery, start_assessment, submit_assessment

        objectives = ensure_stage_objectives(self.db, self.path, 1)
        started = start_assessment(
            self.db, self.user.id, self.path, 1, "diagnostic", "diag-submit",
            supplied_questions=valid_supplied_questions(objectives),
        )
        answers = [
            {"question_id": item["id"], "answer": "B"}
            for item in started["questions"]
        ]
        first = submit_assessment(self.db, started["attempt_id"], self.user.id, answers)
        second = submit_assessment(self.db, started["attempt_id"], self.user.id, answers)
        mastery = get_stage_mastery(self.db, self.user.id, self.path.id, 1)

        self.assertTrue(first["passed"])
        self.assertEqual(len(first["answer_feedback"]), len(started["questions"]))
        self.assertIn("correct_answer", first["answer_feedback"][0])
        self.assertEqual(first, second)
        self.assertEqual({item["state"] for item in mastery}, {"provisional"})

    def test_each_question_allows_two_server_recorded_attempts_with_partial_credit(self):
        from mastery_service import (
            ensure_stage_objectives,
            record_answer_attempt,
            start_assessment,
            submit_assessment,
        )

        objectives = ensure_stage_objectives(self.db, self.path, 1)
        started = start_assessment(
            self.db, self.user.id, self.path, 1, "diagnostic", "two-attempt-flow",
            supplied_questions=valid_supplied_questions(objectives),
        )
        first_question = started["questions"][0]
        first_try = record_answer_attempt(
            self.db, started["attempt_id"], self.user.id, first_question["id"], "A"
        )
        second_try = record_answer_attempt(
            self.db, started["attempt_id"], self.user.id, first_question["id"], "B"
        )

        self.assertEqual(first_try["status"], "retry")
        self.assertTrue(first_try["can_retry"])
        self.assertNotIn("correct_answer", first_try)
        self.assertEqual(second_try["status"], "correct")
        self.assertEqual(second_try["attempt_count"], 2)
        self.assertEqual(second_try["earned_points"], 0.6)

        for question in started["questions"][1:]:
            progress = record_answer_attempt(
                self.db, started["attempt_id"], self.user.id, question["id"], "B"
            )
            self.assertEqual(progress["earned_points"], 1.0)

        result = submit_assessment(self.db, started["attempt_id"], self.user.id, [])
        self.assertTrue(result["passed"])
        self.assertEqual(result["score_percent"], 90.0)
        self.assertEqual(result["answer_feedback"][0]["attempt_count"], 2)

    def test_stage_gate_unlocks_with_noncritical_review_need_and_schedules_review(self):
        from mastery_service import ensure_stage_objectives, get_stage_mastery, start_assessment, submit_assessment

        objectives = ensure_stage_objectives(self.db, self.path, 1)
        started = start_assessment(
            self.db, self.user.id, self.path, 1, "stage_gate", "gate-key",
            supplied_questions=valid_supplied_questions(objectives),
        )
        answers = []
        for index, item in enumerate(started["questions"]):
            answer = "A" if item["objective_key"] == "parameters" and index >= 6 else "B"
            answers.append({"question_id": item["id"], "answer": answer, "confidence": "medium"})
        result = submit_assessment(self.db, started["attempt_id"], self.user.id, answers)
        mastery = {item["objective_key"]: item for item in get_stage_mastery(
            self.db, self.user.id, self.path.id, 1
        )}

        self.assertTrue(result["passed"])
        self.assertEqual(mastery["function-definition"]["state"], "provisional")
        self.assertEqual(mastery["parameters"]["state"], "needs_review")
        self.assertIsNotNone(mastery["function-definition"]["next_review_at"])

    def test_failed_second_exit_ticket_requests_remediation_and_uses_new_questions(self):
        from mastery_service import start_assessment, submit_assessment

        objective = __import__("mastery_service").ensure_stage_objectives(self.db, self.path, 1)[0]
        resource = GeneratedResource(
            user_id=self.user.id,
            resource_type="lecture_doc",
            title="函数定义讲义",
            content="内容",
            topic="函数定义",
        )
        self.db.add(resource)
        self.db.flush()
        __import__("mastery_service").bind_resource(
            self.db, self.path, 1, resource, [objective.id]
        )
        first = start_assessment(
            self.db, self.user.id, self.path, 1, "exit_ticket", "exit-1", resource.id,
            supplied_questions=valid_supplied_questions([objective]),
        )
        submit_assessment(self.db, first["attempt_id"], self.user.id, [
            {"question_id": item["id"], "answer": "A", "confidence": "low"}
            for item in first["questions"]
        ])
        second = start_assessment(
            self.db, self.user.id, self.path, 1, "exit_ticket", "exit-2", resource.id,
            supplied_questions=valid_supplied_questions([objective], offset=8),
        )
        result = submit_assessment(self.db, second["attempt_id"], self.user.id, [
            {"question_id": item["id"], "answer": "A", "confidence": "low"}
            for item in second["questions"]
        ])

        self.assertNotEqual(
            {item["id"] for item in first["questions"]},
            {item["id"] for item in second["questions"]},
        )
        self.assertTrue(result["remediation_required"])

    def test_due_reviews_only_returns_provisional_items_past_due(self):
        from mastery_service import due_reviews, ensure_stage_objectives, start_assessment, submit_assessment

        objectives = ensure_stage_objectives(self.db, self.path, 1)
        started = start_assessment(
            self.db, self.user.id, self.path, 1, "stage_gate", "due-gate",
            supplied_questions=valid_supplied_questions(objectives),
        )
        submit_assessment(self.db, started["attempt_id"], self.user.id, [
            {"question_id": item["id"], "answer": "B", "confidence": "high"}
            for item in started["questions"]
        ])
        from database import ObjectiveMastery
        for row in self.db.query(ObjectiveMastery).all():
            row.next_review_at = datetime.utcnow() - timedelta(minutes=1)
        self.db.commit()

        reviews = due_reviews(self.db, self.user.id)

        self.assertEqual(len(reviews), 2)
        self.assertEqual({item["path_id"] for item in reviews}, {self.path.id})


if __name__ == "__main__":
    unittest.main()
