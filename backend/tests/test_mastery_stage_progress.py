import importlib
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, GeneratedResource, LearningPath, Question, PracticeRecord, QuestionBank, User
from mastery_service import bind_resource, ensure_stage_objectives, start_assessment, submit_assessment


main = importlib.import_module("main")


def valid_supplied_questions(objectives, count=8, offset=0):
    supplied = {}
    for objective in objectives:
        supplied[objective.objective_key] = [
            {
                "title": f"{objective.title}知识题 {offset + index + 1}",
                "content": f"关于{objective.title}的客观知识，以下哪项表述正确？（版本 {offset + index + 1}）",
                "question_type": "single_choice",
                "options": ["错误表述一", "正确表述", "错误表述二", "错误表述三"],
                "correct_answer": "B",
                "explanation": f"本题直接检验{objective.title}的知识与应用。",
            }
            for index in range(count)
        ]
    return supplied


class MasteryStageProgressTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        self.db = sessionmaker(bind=engine)()
        self.user = User(username="progress", email="progress@example.com", hashed_password="x")
        self.db.add(self.user)
        self.db.flush()
        self.path = LearningPath(
            user_id=self.user.id,
            subject="Python",
            title="路径",
            stages=[
                {"name": "函数基础", "topics": ["函数定义", "参数"]},
                {"name": "函数进阶", "topics": ["作用域", "闭包"]},
            ],
            current_stage=1,
        )
        self.db.add(self.path)
        self.db.flush()
        self.objectives = ensure_stage_objectives(self.db, self.path, 1)

    def tearDown(self):
        self.db.close()

    def test_binary_progress_normalizes_partial_percent(self):
        self.assertEqual(main.normalize_binary_progress({"progress_percent": 50}), 100)
        self.assertEqual(main.normalize_binary_progress({"progress_percent": 0}), 0)
        self.assertEqual(main.normalize_binary_progress({"action": "mark_read"}), 100)
        self.assertEqual(main.normalize_binary_progress({"action": "reset", "progress_percent": 100}), 0)

    def test_manual_resource_completion_is_reading_not_mastery(self):
        resource = GeneratedResource(
            user_id=self.user.id,
            resource_type="lecture_doc",
            title="函数定义讲义",
            content="内容",
            topic="函数定义",
            subject="Python",
            learning_status="completed",
            progress_percent=100,
        )
        self.db.add(resource)
        self.db.flush()
        bind_resource(self.db, self.path, 1, resource, [self.objectives[0].id])
        self.db.commit()

        progress = main.compute_stage_progress(self.db, self.user.id, self.path, 1)

        self.assertEqual(progress["resources"][0]["reading_status"], "read")
        self.assertEqual(progress["resources"][0]["understanding_status"], "not_verified")
        lecture_task = next(item for item in progress["checklist"] if item["key"] == "lectures")
        self.assertEqual(lecture_task["current"], 1)
        self.assertGreater(progress["percent"], 0)
        self.assertFalse(progress["can_complete"])
        self.assertEqual(progress["objectives"][0]["state"], "not_started")

    def test_unrelated_subject_practice_never_counts_as_stage_evidence(self):
        question = Question(
            title="Python 其他题",
            content="其他阶段内容",
            question_type="single_choice",
            difficulty="easy",
            subject="Python",
            options='["A", "B"]',
            correct_answer="A",
            explanation="",
        )
        self.db.add(question)
        self.db.flush()
        self.db.add(PracticeRecord(
            user_id=self.user.id,
            question_id=question.id,
            user_answer="A",
            is_correct=True,
            time_spent=3,
        ))
        self.db.commit()

        progress = main.compute_stage_progress(self.db, self.user.id, self.path, 1)

        self.assertEqual(progress["assessment_summary"]["stage_gate"]["attempts"], 0)
        self.assertFalse(progress["can_complete"])

    def test_stage_progress_groups_matching_questions_by_bank_breadcrumb_and_completion(self):
        directory = QuestionBank(
            user_id=self.user.id,
            name="Python 专题",
            subject="Python",
            node_type="directory",
        )
        self.db.add(directory)
        self.db.flush()
        custom_bank = QuestionBank(
            user_id=self.user.id,
            name="函数训练",
            subject="Python",
            parent_id=directory.id,
            node_type="bank",
            topic="函数定义",
        )
        self.db.add(custom_bank)
        self.db.flush()
        custom_question = Question(
            title="函数定义自建题",
            content="判断函数定义是否正确",
            question_type="single_choice",
            difficulty="easy",
            subject="Python",
            category="函数定义",
            question_bank_id=custom_bank.id,
            options='["A", "B"]',
            correct_answer="A",
            explanation="",
        )
        official_question = Question(
            title="参数传递题",
            content="函数参数的传递规则",
            question_type="single_choice",
            difficulty="easy",
            subject="Python",
            category="参数",
            options='["A", "B"]',
            correct_answer="A",
            explanation="",
        )
        self.db.add_all([custom_question, official_question])
        self.db.flush()
        self.db.add(PracticeRecord(
            user_id=self.user.id,
            question_id=custom_question.id,
            user_answer="A",
            is_correct=True,
            time_spent=3,
        ))
        self.db.commit()

        progress = main.compute_stage_progress(self.db, self.user.id, self.path, 1)

        catalog = progress["practice_catalog"]
        self.assertEqual(catalog["match_mode"], "stage_topics")
        custom_group = next(item for item in catalog["groups"] if item["bank_id"] == custom_bank.id)
        self.assertEqual(custom_group["breadcrumb"], ["我的题库", "Python 专题", "函数训练"])
        self.assertEqual(custom_group["completed"], 1)
        self.assertEqual(custom_group["pending"], 0)
        official_group = next(item for item in catalog["groups"] if item["bank_scope"] == "system")
        self.assertEqual(official_group["breadcrumb"], ["官方题库", "Python"])
        self.assertEqual(official_group["category"], "参数")

    def test_passed_stage_gate_is_authoritative_even_with_noncritical_review(self):
        started = start_assessment(
            self.db,
            self.user.id,
            self.path,
            1,
            "stage_gate",
            "progress-gate",
            supplied_questions=valid_supplied_questions(self.objectives),
        )
        answers = []
        for index, item in enumerate(started["questions"]):
            answer = "A" if item["objective_key"] == self.objectives[1].objective_key and index >= 6 else "B"
            answers.append({"question_id": item["id"], "answer": answer, "confidence": "medium"})
        submit_assessment(self.db, started["attempt_id"], self.user.id, answers)

        progress = main.compute_stage_progress(self.db, self.user.id, self.path, 1)

        self.assertTrue(progress["can_complete"])
        self.assertEqual(progress["next_action"]["type"], "complete")
        self.assertEqual(
            {item["objective_key"]: item["state"] for item in progress["objectives"]}[self.objectives[1].objective_key],
            "needs_review",
        )

    def test_completed_legacy_stage_remains_completed_without_new_evidence(self):
        self.path.current_stage = 2
        self.db.commit()

        progress = main.compute_stage_progress(self.db, self.user.id, self.path, 1)

        self.assertTrue(progress["legacy_completed"])
        self.assertEqual(progress["completion_status"], "legacy_completed")

    def test_completed_legacy_path_keeps_its_final_stage_completed(self):
        self.path.current_stage = 2
        self.path.status = "completed"
        self.db.commit()

        progress = main.compute_stage_progress(self.db, self.user.id, self.path, 2)

        self.assertTrue(progress["legacy_completed"])
        self.assertTrue(progress["can_complete"])


class MasteryStageMutationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        self.db = sessionmaker(bind=engine)()
        self.user = User(username="mutation", email="mutation@example.com", hashed_password="x")
        self.db.add(self.user)
        self.db.flush()
        self.path = LearningPath(
            user_id=self.user.id,
            subject="Python",
            title="路径",
            stages=[
                {"name": "函数基础", "topics": ["函数定义", "参数"]},
                {"name": "函数进阶", "topics": ["作用域", "闭包"]},
            ],
            current_stage=1,
        )
        self.db.add(self.path)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    async def test_prepare_builds_full_pack_and_marks_mastered_core_as_skippable(self):
        objectives = ensure_stage_objectives(self.db, self.path, 1)
        diagnostic = start_assessment(
            self.db,
            self.user.id,
            self.path,
            1,
            "diagnostic",
            "partial-diagnostic",
            supplied_questions=valid_supplied_questions(objectives),
        )
        first_key = diagnostic["questions"][0]["objective_key"]
        answers = [
            {
                "question_id": item["id"],
                "answer": "B" if item["objective_key"] == first_key else "A",
                "confidence": "high",
            }
            for item in diagnostic["questions"]
        ]
        submit_assessment(self.db, diagnostic["attempt_id"], self.user.id, answers)
        generated = {
            "title": "参数讲义",
            "content": "参数内容",
            "tags": ["参数"],
            "difficulty": "medium",
            "estimated_minutes": 12,
        }
        with patch.object(main.orchestrator, "generate_resources", new=AsyncMock(return_value=generated)) as generate:
            result = await main.prepare_stage_pack(
                self.path.id, 1, {"user_id": self.user.id}, self.db
            )

        self.assertGreaterEqual(len(result["generated"]), 3)
        self.assertEqual(generate.await_count, len(result["generated"]))
        self.assertTrue(all(item["binding_status"] == "explicit" for item in result["resources"]))
        self.assertTrue(any(
            item["understanding_status"] == "skipped_by_diagnostic"
            for item in result["resources"]
        ))
        self.assertTrue(any(
            item["understanding_status"] == "not_verified"
            for item in result["resources"]
        ))

    async def test_complete_rejects_manual_reading_but_advances_after_stage_gate(self):
        resource = GeneratedResource(
            user_id=self.user.id,
            resource_type="lecture_doc",
            title="函数定义讲义",
            content="内容",
            topic="函数定义",
            subject="Python",
            learning_status="completed",
            progress_percent=100,
        )
        self.db.add(resource)
        self.db.commit()

        rejected = await main.complete_stage(
            self.path.id, 1, {"user_id": self.user.id}, self.db
        )
        self.assertFalse(rejected["ok"])

        objectives = ensure_stage_objectives(self.db, self.path, 1)
        gate = start_assessment(
            self.db,
            self.user.id,
            self.path,
            1,
            "stage_gate",
            "advance-gate",
            supplied_questions=valid_supplied_questions(objectives),
        )
        submit_assessment(self.db, gate["attempt_id"], self.user.id, [
            {"question_id": item["id"], "answer": "B", "confidence": "high"}
            for item in gate["questions"]
        ])
        advanced = await main.complete_stage(
            self.path.id, 1, {"user_id": self.user.id}, self.db
        )

        self.assertTrue(advanced["ok"])
        self.assertEqual(advanced["current_stage"], 2)


if __name__ == "__main__":
    unittest.main()
