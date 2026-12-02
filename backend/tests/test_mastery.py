import unittest
from datetime import datetime


class MasteryRulesTests(unittest.TestCase):
    def test_stage_completion_defaults_match_mastery_blueprint(self):
        import main

        completion = main.normalize_stage_completion(None, ["函数定义", "参数"], "函数基础")

        self.assertEqual(completion["required_lectures"], 3)
        self.assertEqual(completion["required_practice"], 8)
        self.assertEqual(completion["min_accuracy"], 0.8)
        self.assertIn("阶段测验", completion["summary"])

    def test_path_agent_requests_objectives_and_mastery_assessments(self):
        from agents.path_agent import PathAgent

        prompt = PathAgent.SYSTEM_PROMPT
        self.assertIn("knowledge_objectives", prompt)
        self.assertIn("8-12", prompt)
        self.assertIn("0.8", prompt)
        self.assertNotIn('"required_practice":5', prompt)

    def test_path_normalization_preserves_mastery_blueprint(self):
        import main

        payload = main.normalize_learning_path_payload({
            "title": "路径",
            "stages": [{
                "name": "基础",
                "topics": ["定义", "应用"],
                "knowledge_objectives": [
                    {"id": "definition", "title": "定义", "is_prerequisite": True},
                    {"id": "application", "title": "应用", "is_prerequisite": False},
                ],
                "assessment_blueprint": {"stage_gate_questions": 10},
            }],
        })

        stage = payload["stages"][0]
        self.assertEqual(stage["knowledge_objectives"][0]["id"], "definition")
        self.assertEqual(stage["assessment_blueprint"]["stage_gate_questions"], 10)

    def test_path_normalization_replaces_schema_placeholder_title_with_subject(self):
        import main

        payload = main.normalize_learning_path_payload({
            "subject": "高等数学",
            "title": "路径名称",
            "stages": [{"name": "基础", "topics": ["函数"]}],
        })

        self.assertEqual(payload["title"], "高等数学学习路径")

    def test_legacy_topics_become_stable_objectives_with_prerequisites(self):
        from mastery import normalize_stage_objectives

        stage = {"name": "函数基础", "topics": ["函数定义", "参数", "返回值", "作用域"]}
        objectives = normalize_stage_objectives(stage, stage_index=2)

        self.assertEqual([item["id"] for item in objectives], [
            "s2-函数定义", "s2-参数", "s2-返回值", "s2-作用域"
        ])
        self.assertEqual([item["is_prerequisite"] for item in objectives], [True, True, False, False])

    def test_diagnostic_skip_requires_two_correct_answers_without_self_rating(self):
        from mastery import evaluate_assessment

        objective = {"id": "s1-loop", "title": "循环", "is_prerequisite": True}
        passed = evaluate_assessment("diagnostic", [objective], [
            {"objective_id": "s1-loop", "is_correct": True},
            {"objective_id": "s1-loop", "is_correct": True},
        ])
        legacy_low_confidence = evaluate_assessment("diagnostic", [objective], [
            {"objective_id": "s1-loop", "is_correct": True, "confidence": "low"},
            {"objective_id": "s1-loop", "is_correct": True, "confidence": "high"},
        ])

        self.assertTrue(passed["passed"])
        self.assertEqual(passed["objective_results"]["s1-loop"]["state"], "provisional")
        self.assertTrue(legacy_low_confidence["passed"])

    def test_diagnostic_uses_partial_credit_for_second_attempts(self):
        from mastery import evaluate_assessment

        objective = {"id": "s1-loop", "title": "循环", "is_prerequisite": True}
        recovered = evaluate_assessment("diagnostic", [objective], [
            {"objective_id": "s1-loop", "is_correct": True, "earned_points": 1.0},
            {"objective_id": "s1-loop", "is_correct": True, "earned_points": 0.6},
        ])
        both_retried = evaluate_assessment("diagnostic", [objective], [
            {"objective_id": "s1-loop", "is_correct": True, "earned_points": 0.6},
            {"objective_id": "s1-loop", "is_correct": True, "earned_points": 0.6},
        ])

        self.assertTrue(recovered["passed"])
        self.assertEqual(recovered["score_percent"], 80.0)
        self.assertFalse(both_retried["passed"])
        self.assertEqual(both_retried["score_percent"], 60.0)

    def test_exit_ticket_needs_two_of_three(self):
        from mastery import evaluate_assessment

        objective = {"id": "s1-list", "title": "列表", "is_prerequisite": True}
        result = evaluate_assessment("exit_ticket", [objective], [
            {"objective_id": "s1-list", "is_correct": True},
            {"objective_id": "s1-list", "is_correct": False},
            {"objective_id": "s1-list", "is_correct": True},
        ])

        self.assertTrue(result["passed"])
        self.assertEqual(result["score_percent"], 66.7)
        self.assertEqual(result["objective_results"]["s1-list"]["state"], "understood")

    def test_stage_gate_uses_overall_score_and_only_blocks_on_prerequisite(self):
        from mastery import evaluate_assessment

        objectives = [
            {"id": "core", "title": "核心", "is_prerequisite": True},
            {"id": "extra", "title": "拓展", "is_prerequisite": False},
        ]
        answers = [
            *[{"objective_id": "core", "is_correct": True} for _ in range(2)],
            {"objective_id": "core", "is_correct": False},
            *[{"objective_id": "extra", "is_correct": True} for _ in range(6)],
            {"objective_id": "extra", "is_correct": False},
        ]

        result = evaluate_assessment("stage_gate", objectives, answers)

        self.assertTrue(result["passed"])
        self.assertEqual(result["score_percent"], 80.0)
        self.assertEqual(result["objective_results"]["core"]["state"], "provisional")
        self.assertEqual(result["objective_results"]["extra"]["state"], "provisional")

    def test_stage_gate_rejects_insufficient_or_weak_prerequisite_evidence(self):
        from mastery import evaluate_assessment

        objective = {"id": "core", "title": "核心", "is_prerequisite": True}
        insufficient = evaluate_assessment("stage_gate", [objective], [
            {"objective_id": "core", "is_correct": True} for _ in range(7)
        ])
        weak_core = evaluate_assessment("stage_gate", [objective], [
            *[{"objective_id": "core", "is_correct": True} for _ in range(6)],
            *[{"objective_id": "core", "is_correct": False} for _ in range(4)],
        ])

        self.assertFalse(insufficient["valid"])
        self.assertFalse(insufficient["passed"])
        self.assertFalse(weak_core["passed"])

    def test_review_schedule_uses_three_or_seven_days(self):
        from mastery import next_review_at

        completed = datetime(2026, 7, 17, 12, 0, 0)

        self.assertEqual(next_review_at(80, completed).day, 20)
        self.assertEqual(next_review_at(89.9, completed).day, 20)
        self.assertEqual(next_review_at(90, completed).day, 24)


class MasteryPersistenceContractTests(unittest.TestCase):
    def test_mastery_models_expose_explicit_stage_and_evidence_links(self):
        from database import (
            ObjectiveMastery,
            StageAssessmentAnswer,
            StageAssessmentAttempt,
            StageObjective,
            StageQuestionBinding,
            StageResourceBinding,
        )

        self.assertTrue({"path_id", "stage_index", "objective_key"}.issubset(StageObjective.__table__.columns.keys()))
        self.assertTrue({"resource_id", "objective_id", "verification_status"}.issubset(StageResourceBinding.__table__.columns.keys()))
        self.assertTrue({"question_id", "objective_id", "assessment_type"}.issubset(StageQuestionBinding.__table__.columns.keys()))
        self.assertTrue({"idempotency_key", "question_ids", "score_percent", "passed"}.issubset(StageAssessmentAttempt.__table__.columns.keys()))
        self.assertTrue({
            "attempt_id", "question_id", "objective_id", "confidence",
            "attempted_answers", "attempt_count", "earned_points",
        }.issubset(StageAssessmentAnswer.__table__.columns.keys()))
        self.assertTrue({"user_id", "objective_id", "state", "next_review_at", "evidence"}.issubset(ObjectiveMastery.__table__.columns.keys()))


if __name__ == "__main__":
    unittest.main()
