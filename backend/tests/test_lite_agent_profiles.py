import asyncio
import json
from types import SimpleNamespace

import pytest

from agents.evaluator_agent import EvaluatorAgent
from agents.path_agent import PathAgent
from agents.profile_agent import ProfileAgent
from agents.resource_agent import ResourceAgent
from agents.safety_agent import SafetyAgent


@pytest.fixture(autouse=True)
def isolate_x2_from_lite_contract_tests(monkeypatch):
    """These tests exercise Lite behavior without spending live X2 quota."""
    import agents.resource_agent as resource_module
    import agents.safety_agent as safety_module

    monkeypatch.setattr(resource_module, "x2_client_or_none", lambda: None)
    monkeypatch.setattr(safety_module, "x2_client_or_none", lambda: None)


def run(awaitable):
    return asyncio.run(awaitable)


class FakeAI:
    def __init__(self, response):
        self.response = response
        self.calls = []

    async def chat(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return self.response

    async def structured(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        data = self.response
        if isinstance(data, str):
            data = json.loads(data)
        return SimpleNamespace(data=data)


def test_json_generating_agents_use_validated_structured_contracts(monkeypatch):
    import agents.evaluator_agent as evaluator_module
    import agents.path_agent as path_module
    import agents.profile_agent as profile_module
    import agents.resource_agent as resource_module

    cases = [
        (
            resource_module,
            ResourceAgent().generate("practice_questions", "递归", {}, "", "medium"),
            {"questions": []},
        ),
        (
            profile_module,
            ProfileAgent().chat("我喜欢图解", {}),
            json.dumps({"updated_profile": {}, "response": "收到", "next_questions": []}),
        ),
        (
            evaluator_module,
            EvaluatorAgent().evaluate([], {}),
            {
                "strengths": [], "weaknesses_to_address": [],
                "specific_feedback": "暂无数据", "next_focus_recommendations": [],
                "motivational_message": "继续学习",
            },
        ),
        (
            path_module,
            PathAgent().plan({}, {}, "Python"),
            {
                "title": "Python学习路径",
                "description": "循序学习",
                "stages": [
                    {"name": f"阶段{i}", "goals": ["目标"], "topics": [f"主题{i}"], "estimated_hours": 2}
                    for i in range(1, 4)
                ],
            },
        ),
    ]

    async def scenario():
        for module, awaitable, response in cases:
            fake = FakeAI(response)
            monkeypatch.setattr(module, "ai_client", fake)
            await awaitable
            assert "schema" in fake.calls[0][1]
            assert 1 <= fake.calls[0][1]["max_tokens"] <= 3000

    run(scenario())


def test_lecture_generation_uses_plain_markdown_contract_instead_of_json(monkeypatch):
    import agents.resource_agent as resource_module

    markdown = """# 递归：核心概念与方法

## 学习目标
- 解释递归终止条件

## 核心概念
递归把大问题拆成同结构的小问题。

## 方法步骤
1. 写出终止条件。
2. 缩小问题规模。

## 例题精讲
以阶乘为例，先检查 0!，再递归计算 n!。

## 常见误区
- 忘记终止条件。

## 本讲小结
递归必须同时具备终止条件与规模收敛。
"""
    fake = FakeAI(markdown)
    monkeypatch.setattr(resource_module, "ai_client", fake)

    result = run(ResourceAgent().generate(
        "lecture_doc", "递归", {}, "用户导入资料：递归必须有终止条件。", "medium"
    ))

    call = fake.calls[0][1]
    assert call["json_mode"] is False
    assert "只输出 Markdown 正文" in call["system_prompt"]
    assert "# 递归" in result["content"]
    assert result["safety_status"] == "passed"
    assert "```json" not in result["content"]


def test_lecture_content_arrays_are_normalized_to_markdown_not_json():
    from agents.resource_agent import normalize_resource_content

    content = normalize_resource_content("lecture_doc", ["极限描述函数的趋近趋势。", "导数描述瞬时变化率。"])

    assert content.startswith("## 核心内容")
    assert "- 极限描述函数的趋近趋势。" in content
    assert not content.startswith("[")


def test_fast_safety_check_does_not_start_a_second_lite_request(monkeypatch):
    import agents.safety_agent as safety_module

    fake = FakeAI('{"is_safe":true}')
    monkeypatch.setattr(safety_module, "ai_client", fake)

    result = run(SafetyAgent().check_content_safety("这是一段正常的课程讲义", deep_check=False))

    assert result["is_safe"] is True
    assert result["action"] == "passed"
    assert fake.calls == []


def test_deep_safety_check_never_treats_lite_as_final_fact_authority(monkeypatch):
    import agents.safety_agent as safety_module

    fake = FakeAI({"is_safe": True, "issues": [], "confidence": 0.9})
    monkeypatch.setattr(safety_module, "ai_client", fake)

    result = run(SafetyAgent().check_content_safety(
        "定积分的结果一定为正数。", deep_check=True
    ))

    assert result["is_safe"] is False
    assert result["action"] == "review_required"


def test_deep_safety_check_uses_x2_as_the_single_fact_reviewer(monkeypatch):
    import agents.safety_agent as safety_module

    reviewer = FakeAI({
        "is_safe": False,
        "issues": ["定积分可为负数或零"],
        "confidence": 0.98,
    })
    reviewer.model_id = "spark-x"
    monkeypatch.setattr(safety_module, "x2_client_or_none", lambda: reviewer)

    result = run(SafetyAgent().check_content_safety(
        "定积分的结果一定为正数。", deep_check=True
    ))

    assert result["is_safe"] is False
    assert result["action"] == "warning"
    assert len(reviewer.calls) == 1


def test_lecture_uses_one_compact_x2_fact_call_and_deterministic_markdown(monkeypatch):
    import agents.resource_agent as resource_module

    reviewer = FakeAI({
        "focus": "函数极限的 ε-δ 定义",
        "intuition": "输入足够接近目标点时，输出能被限制在任意小范围内。",
        "definition": "对任意 ε>0，存在 δ>0，使 0<|x-a|<δ 时有 |f(x)-L|<ε。",
        "conditions": ["ε 任意给定且为正", "δ 可以依赖 ε"],
        "method_steps": ["从目标不等式反推 δ", "验证 δ 的选择"],
        "example_problem": "用定义验证 lim(x→2) 3x=6。",
        "example_steps": ["|3x-6|=3|x-2|", "取 δ=ε/3"],
        "example_answer": "当 0<|x-2|<ε/3 时，|3x-6|<ε。",
        "example_check": "δ>0，且验证过程对任意 ε>0 成立。",
        "pitfalls": ["把 δ 当成与 ε 无关的固定值"],
    })
    reviewer.model_id = "spark-x"
    monkeypatch.setattr(resource_module, "x2_client_or_none", lambda: reviewer)

    result = run(ResourceAgent().generate(
        "lecture_doc", "函数极限", {}, "科目:高等数学", "medium"
    ))

    assert len(reviewer.calls) == 1
    assert result["generation_source"] == "spark-x-facts"
    assert result["source_agent"] == "ResourceAgent-X2"
    assert "## 例题精讲" in result["content"]
    assert "δ=ε/3" in result["content"]


def test_mind_map_falls_back_to_renderable_mermaid_when_lite_ignores_format(monkeypatch):
    import agents.resource_agent as resource_module

    fake = FakeAI("这是一份函数极限思维导图说明")
    monkeypatch.setattr(resource_module, "ai_client", fake)

    result = run(ResourceAgent().generate("mind_map", "函数极限", {}, "", "medium"))

    assert result["content"].startswith("graph TD")
    assert "-->" in result["content"]
    assert result["safety_status"] == "review_required"


def test_evaluator_keeps_scores_and_low_accuracy_claims_deterministic(monkeypatch):
    import agents.evaluator_agent as evaluator_module

    fake = FakeAI({
        "strengths": ["极限表现出色"],
        "weaknesses_to_address": [],
        "specific_feedback": "继续保持",
        "next_focus_recommendations": [],
        "motivational_message": "加油",
    })
    monkeypatch.setattr(evaluator_module, "ai_client", fake)
    history = [
        {"subject": "高等数学", "is_correct": index < 6}
        for index in range(10)
    ]

    result = run(EvaluatorAgent().evaluate(history, {}, "高等数学"))

    assert result["dimensions"]["accuracy_score"] == 60
    assert all("表现出色" not in item for item in result["strengths"])
    assert "60.0%" in result["weaknesses_to_address"][0]
