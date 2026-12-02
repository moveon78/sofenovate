import asyncio

from agents import model_policy
from ai_service import SparkLearningAI


class FakeClient:
    def __init__(self, model_id):
        self.model_id = model_id
        self.calls = []

    async def chat(self, system_prompt, prompt, **kwargs):
        self.calls.append((system_prompt, prompt, kwargs))
        return f"{self.model_id}-answer"


def test_tutor_hybrid_routes_fact_sensitive_questions_only_when_x2_exists(monkeypatch):
    monkeypatch.setattr(model_policy, "x2_client_or_none", lambda: object())

    assert model_policy.should_use_x2_for_tutor("请证明这个极限", subject="高等数学")
    assert model_policy.should_use_x2_for_tutor("这段 Python 为什么报错？", has_grounding=True)
    assert not model_policy.should_use_x2_for_tutor("帮我制定今日复习计划", subject="英语")

    monkeypatch.setattr(model_policy, "x2_client_or_none", lambda: None)
    assert not model_policy.should_use_x2_for_tutor("请计算积分", subject="高等数学")


def test_learning_explanations_use_x2_but_statistics_recommendations_stay_on_lite(monkeypatch):
    import ai_service

    lite = FakeClient("lite")
    x2 = FakeClient("spark-x")
    monkeypatch.setattr(ai_service, "ai_client", lite)
    monkeypatch.setattr(ai_service, "x2_client_or_none", lambda: x2)
    service = SparkLearningAI()

    explanation = asyncio.run(service.explain_question("1+1=?", "2"))
    recommendation = asyncio.run(service.generate_recommendations({"accuracy": 0.6}))

    assert explanation == "spark-x-answer"
    assert recommendation == "lite-answer"
    assert len(x2.calls) == 1
    assert len(lite.calls) == 1
