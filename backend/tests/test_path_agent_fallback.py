import asyncio
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from agents.path_agent import PathAgent
import agents.path_agent as path_agent_module


class PathAgentFallbackTests(unittest.IsolatedAsyncioTestCase):
    def assert_valid_fallback(self, result: dict, subject: str) -> None:
        self.assertEqual(result["subject"], subject)
        self.assertIn(subject, result["title"])
        self.assertEqual(result["generation_source"], "fallback")
        self.assertGreater(result["total_estimated_hours"], 0)
        self.assertGreaterEqual(len(result["stages"]), 3)
        self.assertLessEqual(len(result["stages"]), 5)

        objective_ids = []
        for stage in result["stages"]:
            objectives = stage["knowledge_objectives"]
            completion = stage["completion"]
            blueprint = stage["assessment_blueprint"]

            self.assertGreaterEqual(len(objectives), 2)
            self.assertLessEqual(len(objectives), 4)
            self.assertTrue(any(item["is_prerequisite"] for item in objectives))
            objective_ids.extend(item["id"] for item in objectives)
            self.assertEqual(stage["topics"], [item["title"] for item in objectives])
            self.assertGreaterEqual(completion["required_lectures"], 3)
            self.assertLessEqual(completion["required_lectures"], 6)
            self.assertEqual(len(completion["lecture_topics"]), completion["required_lectures"])
            self.assertGreaterEqual(completion["required_practice"], 8)
            self.assertLessEqual(completion["required_practice"], 12)
            self.assertGreaterEqual(completion["min_accuracy"], 0.8)
            self.assertEqual(blueprint["exit_ticket_questions"], 3)
            self.assertGreaterEqual(blueprint["stage_gate_questions"], 8)
            self.assertLessEqual(blueprint["stage_gate_questions"], 12)
            self.assertEqual(blueprint["delayed_review_questions"], 4)

        self.assertEqual(len(objective_ids), len(set(objective_ids)))

    async def test_chat_exception_returns_deterministic_complete_fallback(self):
        agent = PathAgent()
        with patch.object(
            path_agent_module.ai_client,
            "structured",
            new=AsyncMock(side_effect=RuntimeError("provider secret")),
        ):
            first = await agent.plan({}, {}, "计算机网络")
            second = await agent.plan({}, {}, "计算机网络")

        self.assertEqual(first, second)
        self.assert_valid_fallback(first, "计算机网络")
        self.assertNotIn("provider secret", str(first))

    async def test_invalid_json_returns_complete_fallback(self):
        agent = PathAgent()
        with patch.object(
            path_agent_module.ai_client,
            "structured",
            new=AsyncMock(return_value=SimpleNamespace(data={})),
        ):
            result = await agent.plan({}, {}, "英语")

        self.assert_valid_fallback(result, "英语")

    async def test_json_without_effective_stages_returns_complete_fallback(self):
        agent = PathAgent()
        with patch.object(
            path_agent_module.ai_client,
            "structured",
            new=AsyncMock(return_value=SimpleNamespace(data={"title":"空路径","stages":[]})),
        ):
            result = await agent.plan({}, {}, "数学")

        self.assert_valid_fallback(result, "数学")

    async def test_valid_json_is_preserved(self):
        agent = PathAgent()
        expected = {
            "title": "AI 生成路径",
            "description": "测试路径",
            "stages": [
                {"name": f"阶段{i}", "goals": ["目标"], "topics": [f"主题{i}"], "estimated_hours": 2}
                for i in range(1, 4)
            ],
        }
        structured = AsyncMock(return_value=SimpleNamespace(data=expected))
        with patch.object(path_agent_module.ai_client, "structured", new=structured):
            result = await agent.plan({}, {}, "Python")

        self.assertEqual(result["title"], expected["title"])
        self.assertEqual(result["subject"], "Python")
        self.assertEqual(result["total_estimated_hours"], 6)
        self.assertGreaterEqual(structured.await_args.kwargs["max_tokens"], 2200)
        self.assertLessEqual(structured.await_args.kwargs["max_tokens"], 2600)

    async def test_slow_chat_times_out_before_frontend_and_returns_fallback(self):
        async def slow_chat(**_kwargs):
            await asyncio.sleep(0.2)
            return SimpleNamespace(data={"stages":[{"stage":1,"name":"too late"}]})

        agent = PathAgent()
        started_at = time.perf_counter()
        with (
            patch.object(path_agent_module.ai_client, "structured", new=slow_chat),
            patch.object(
                path_agent_module,
                "PATH_AI_TIMEOUT_SECONDS",
                0.01,
                create=True,
            ),
        ):
            result = await agent.plan({}, {}, "物理")
        elapsed = time.perf_counter() - started_at

        self.assertLess(elapsed, 0.1)
        self.assert_valid_fallback(result, "物理")


if __name__ == "__main__":
    unittest.main()
