import importlib
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, LearningDiagnosis, PracticeRecord, Question, User


main = importlib.import_module("main")


class QuestionGenerationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        self.db = sessionmaker(bind=engine)()

    def tearDown(self):
        self.db.close()

    async def test_generation_uses_public_search_when_no_course_material_exists(self):
        generated = {
            "questions": [{
                "title": "二叉树遍历顺序",
                "content": "对一棵二叉树进行先序遍历时，根节点应在何时访问？",
                "question_type": "single_choice",
                "difficulty": "medium",
                "subject": "数据结构",
                "category": "二叉树遍历",
                "options": ["访问左子树后", "访问根节点后", "访问右子树后", "访问根节点前"],
                "correct_answer": "D",
                "explanation": "先序遍历的顺序是根、左、右，因此先访问根节点。",
            }]
        }
        public_sources = [{
            "title": "二叉树遍历 - 课程参考",
            "url": "https://example.edu/binary-tree-traversal",
            "content": "先序遍历按根、左、右的顺序访问二叉树节点。",
        }]

        with (
            patch.object(main, "x2_client_or_none", return_value=None),
            patch.object(
                main,
                "search_public_question_sources",
                new=AsyncMock(return_value=public_sources),
                create=True,
            ) as search,
            patch.object(
                main.ai_client,
                "structured",
                new=AsyncMock(return_value=SimpleNamespace(data=generated)),
            ),
        ):
            payload = await main.generate_ai_questions(
                {
                    "subject": "数据结构",
                    "topic": "二叉树遍历",
                    "difficulty": "medium",
                    "question_type": "single_choice",
                    "count": 1,
                },
                self.db,
            )

        search.assert_awaited_once_with("数据结构", "二叉树遍历")
        self.assertEqual(payload["source_strategy"], "public_search")
        self.assertEqual(len(payload["questions"]), 1)
        self.assertEqual(self.db.query(Question).count(), 1)

    async def test_generation_uses_scorable_fallback_items_when_model_returns_no_valid_questions(self):
        with (
            patch.object(main, "x2_client_or_none", return_value=None),
            patch.object(
                main,
                "search_public_question_sources",
                new=AsyncMock(return_value=[]),
            ),
            patch.object(
                main.ai_client,
                "structured",
                new=AsyncMock(return_value=SimpleNamespace(data={"questions": []})),
            ),
        ):
            payload = await main.generate_ai_questions(
                {
                    "subject": "人工智能",
                    "topic": "PPO",
                    "difficulty": "medium",
                    "question_type": "single_choice",
                    "count": 2,
                },
                self.db,
            )

        self.assertEqual(len(payload["questions"]), 2)
        self.assertIn("模板补齐", payload["message"])
        self.assertEqual(self.db.query(Question).count(), 2)


class LearningDiagnosisFallbackTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        self.db = sessionmaker(bind=engine)()
        self.user = User(username="analysis-user", email="analysis@example.com", hashed_password="x")
        self.db.add(self.user)
        self.db.flush()
        question = Question(
            title="二叉树遍历",
            content="判断遍历顺序",
            question_type="single_choice",
            difficulty="medium",
            subject="数据结构",
            category="树与图",
            options='["A", "B"]',
            correct_answer="A",
            explanation="",
        )
        self.db.add(question)
        self.db.flush()
        self.db.add(PracticeRecord(
            user_id=self.user.id,
            question_id=question.id,
            user_answer="B",
            is_correct=False,
            time_spent=12,
        ))
        self.db.commit()

    def tearDown(self):
        self.db.close()

    async def test_diagnosis_persists_snapshot_fallback_when_model_returns_invalid_json(self):
        with patch.object(main.ai_client, "chat", new=AsyncMock(return_value="这不是 JSON")):
            result = await main.generate_learning_diagnosis(
                self.user.id,
                {"dimension": "subject", "range_key": "all"},
                self.db,
            )

        self.assertEqual(result["generation_mode"], "snapshot_fallback")
        self.assertIn("数据结构", result["diagnosis"]["overview"])
        self.assertEqual(result["diagnosis"]["weak_points"][0]["topic"], "树与图")
        self.assertEqual(self.db.query(LearningDiagnosis).count(), 1)
