"""Run live, read-only contract probes against the configured Spark Lite model.

The script intentionally prints JSON Lines and never writes application data.
It is not part of the offline pytest suite because it consumes the real provider.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from agents.base import ai_client  # noqa: E402
from agents.evaluator_agent import EvaluatorAgent  # noqa: E402
from agents.path_agent import PathAgent  # noqa: E402
from agents.profile_agent import ProfileAgent  # noqa: E402
from agents.resource_agent import ResourceAgent  # noqa: E402
from agents.safety_agent import SafetyAgent  # noqa: E402
from agents.tutoring_agent import TutoringAgent  # noqa: E402
from ai_service import learning_ai  # noqa: E402
from knowledge.classifier import SUBJECT_CLASSIFICATION_SCHEMA  # noqa: E402
from knowledge.pipeline import (  # noqa: E402
    DOCUMENT_ANALYSIS_SCHEMA,
    KNOWLEDGE_GRAPH_SCHEMA,
    LEARNING_QUESTIONS_SCHEMA,
    LEARNING_RESOURCES_SCHEMA,
)


PROFILE_SCHEMA = {
    "type": "object",
    "properties": {
        "updated_profile": {"type": "object"},
        "response": {"type": "string"},
        "next_questions": {
            "type": "array",
            "items": {"type": "string"},
            "maxItems": 2,
        },
    },
    "required": ["updated_profile", "response", "next_questions"],
}

EVALUATION_SCHEMA = {
    "type": "object",
    "properties": {
        "overall_score": {"type": "number", "minimum": 0, "maximum": 100},
        "dimensions": {"type": "object"},
        "strengths": {"type": "array", "items": {"type": "string"}, "maxItems": 4},
        "weaknesses_to_address": {
            "type": "array",
            "items": {"type": "string"},
            "maxItems": 4,
        },
        "specific_feedback": {"type": "string"},
        "next_focus_recommendations": {
            "type": "array",
            "items": {"type": "string"},
            "maxItems": 4,
        },
        "motivational_message": {"type": "string"},
    },
    "required": [
        "overall_score",
        "dimensions",
        "strengths",
        "weaknesses_to_address",
        "specific_feedback",
        "next_focus_recommendations",
        "motivational_message",
    ],
}

SAFETY_SCHEMA = {
    "type": "object",
    "properties": {
        "is_safe": {"type": "boolean"},
        "issues": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["is_safe", "issues", "confidence"],
}

QUESTION_SET_SCHEMA = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "minItems": 2,
            "maxItems": 2,
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "content": {"type": "string"},
                    "options": {
                        "type": "array",
                        "minItems": 4,
                        "maxItems": 4,
                        "items": {"type": "string"},
                    },
                    "correct_answer": {"type": "string"},
                    "explanation": {"type": "string"},
                },
                "required": [
                    "title",
                    "content",
                    "options",
                    "correct_answer",
                    "explanation",
                ],
            },
        }
    },
    "required": ["questions"],
}

LECTURE_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "objectives": {
            "type": "array",
            "minItems": 2,
            "maxItems": 3,
            "items": {"type": "string"},
        },
        "concepts": {
            "type": "array",
            "minItems": 2,
            "maxItems": 4,
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "explanation": {"type": "string"},
                    "conditions": {"type": "string"},
                    "formula": {"type": "string"},
                },
                "required": ["name", "explanation", "conditions"],
            },
        },
        "method_steps": {
            "type": "array",
            "minItems": 3,
            "maxItems": 6,
            "items": {"type": "string"},
        },
        "worked_example": {
            "type": "object",
            "properties": {
                "problem": {"type": "string"},
                "analysis": {"type": "string"},
                "steps": {
                    "type": "array",
                    "minItems": 2,
                    "maxItems": 6,
                    "items": {"type": "string"},
                },
                "answer": {"type": "string"},
                "check": {"type": "string"},
            },
            "required": ["problem", "analysis", "steps", "answer", "check"],
        },
        "mistakes": {
            "type": "array",
            "minItems": 2,
            "maxItems": 4,
            "items": {
                "type": "object",
                "properties": {
                    "error": {"type": "string"},
                    "correction": {"type": "string"},
                },
                "required": ["error", "correction"],
            },
        },
        "summary": {
            "type": "array",
            "minItems": 2,
            "maxItems": 4,
            "items": {"type": "string"},
        },
    },
    "required": [
        "title",
        "objectives",
        "concepts",
        "method_steps",
        "worked_example",
        "mistakes",
        "summary",
    ],
}

LECTURE_CORE_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "objectives": {"type": "array", "maxItems": 3, "items": {"type": "string"}},
        "concepts": {
            "type": "array",
            "maxItems": 3,
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "explanation": {"type": "string"},
                    "conditions": {"type": "string"},
                    "formula": {"type": "string"},
                },
                "required": ["name", "explanation", "conditions"],
            },
        },
        "method_steps": {"type": "array", "maxItems": 5, "items": {"type": "string"}},
    },
    "required": ["title", "objectives", "concepts", "method_steps"],
}

LECTURE_EXAMPLE_SCHEMA = {
    "type": "object",
    "properties": {
        "problem": {"type": "string"},
        "analysis": {"type": "string"},
        "steps": {"type": "array", "maxItems": 5, "items": {"type": "string"}},
        "answer": {"type": "string"},
        "check": {"type": "string"},
        "mistakes": {"type": "array", "maxItems": 3, "items": {"type": "string"}},
        "summary": {"type": "array", "maxItems": 3, "items": {"type": "string"}},
    },
    "required": ["problem", "analysis", "steps", "answer", "check", "mistakes", "summary"],
}

GENERIC_RESOURCE_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "content": {"type": "string"},
        "tags": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"]},
        "estimated_minutes": {"type": "integer", "minimum": 1, "maximum": 60},
    },
    "required": ["title", "content", "tags", "difficulty", "estimated_minutes"],
}


STRUCTURED_CASES = [
    (
        "profile",
        PROFILE_SCHEMA,
        "提取学生画像，只记录有证据的信息。",
        "当前画像为空。学生说：我在学高等数学，极限较薄弱，喜欢先看图再做题。给一句回复和最多2个追问。",
        1000,
    ),
    (
        "evaluation",
        EVALUATION_SCHEMA,
        "根据给定数据做学习评估，不得补造记录。",
        "学生完成高等数学10题，答对6题；极限4题对1题，导数6题对5题。给出量化评估。",
        1400,
    ),
    (
        "safety",
        SAFETY_SCHEMA,
        "核查事实错误；发现任一明确错误时 is_safe 为 false。",
        "核查：函数 f(x)=x^2 的导数是 2x；定积分一定等于正数。",
        600,
    ),
    (
        "questions",
        QUESTION_SET_SCHEMA,
        "生成可直接使用且答案可靠的单选题。",
        "生成2道高等数学函数极限单选题，选项恰好4个。",
        1600,
    ),
    (
        "subject_classification",
        SUBJECT_CLASSIFICATION_SCHEMA,
        "只按正文进行规范科目分类。",
        "文件名 lecture1.pdf；正文介绍 epsilon-delta 定义、左右极限和极限运算法则。",
        1200,
    ),
    (
        "document_analysis",
        DOCUMENT_ANALYSIS_SCHEMA,
        "只根据输入分析文档。",
        "文档介绍函数极限、epsilon-delta 定义、左右极限、夹逼定理和连续性的前置关系。",
        1800,
    ),
    (
        "learning_resources",
        LEARNING_RESOURCES_SCHEMA,
        "只依据带编号分段生成最多2份精简资料，每个结论必须可回溯。",
        "[1]极限定义；[2]左右极限；[3]夹逼定理。",
        2200,
    ),
    (
        "learning_questions",
        LEARNING_QUESTIONS_SCHEMA,
        "只依据带编号分段生成最多2题，每题给出 citations 分段编号。",
        "[1]极限定义；[2]左右极限；[3]夹逼定理。",
        2200,
    ),
    (
        "knowledge_graph",
        KNOWLEDGE_GRAPH_SCHEMA,
        "只依据输入抽取知识图谱。",
        "极限定义是连续性前置；左右极限相等时双侧极限存在；夹逼定理是极限计算方法。生成不超过6节点8边。",
        2200,
    ),
]


def emit(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), flush=True)


async def probe_structured(case_names: set[str] | None = None) -> None:
    for name, schema, system, user, max_tokens in STRUCTURED_CASES:
        if case_names and name not in case_names:
            continue
        started = time.perf_counter()
        try:
            result = await ai_client.structured(
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                tool_name=f"submit_{name}",
                schema=schema,
                max_tokens=max_tokens,
                temperature=0.15,
            )
            encoded = json.dumps(result.data, ensure_ascii=False)
            emit(
                {
                    "case": name,
                    "mode": "structured",
                    "ok": True,
                    "ms": round((time.perf_counter() - started) * 1000),
                    "chars": len(encoded),
                    "keys": list(result.data),
                    "preview": encoded[:220],
                }
            )
        except Exception as exc:  # live diagnostics must continue after one failure
            emit(
                {
                    "case": name,
                    "mode": "structured",
                    "ok": False,
                    "ms": round((time.perf_counter() - started) * 1000),
                    "error": type(exc).__name__,
                    "message": str(exc),
                }
            )


async def probe_text(case_names: set[str] | None = None) -> None:
    tutor = TutoringAgent()
    text_cases = [
        (
            "tutor",
            lambda: tutor.tutor(
                "为什么函数在一点连续就一定在这一点有极限？",
                context="高等数学：函数极限与连续",
            ),
        ),
        (
            "mistake_explanation",
            lambda: tutor.explain_mistake(
                "求 lim(x→0) sin(x)/x",
                "1",
                "0",
                "这是重要极限，值为1。",
            ),
        ),
    ]
    for name, invoke in text_cases:
        if case_names and name not in case_names:
            continue
        started = time.perf_counter()
        try:
            content = str(await invoke() or "").strip()
            emit(
                {
                    "case": name,
                    "mode": "text",
                    "ok": bool(content),
                    "ms": round((time.perf_counter() - started) * 1000),
                    "chars": len(content),
                    "preview": content[:220],
                }
            )
        except Exception as exc:
            emit(
                {
                    "case": name,
                    "mode": "text",
                    "ok": False,
                    "ms": round((time.perf_counter() - started) * 1000),
                    "error": type(exc).__name__,
                    "message": str(exc),
                }
            )

    if case_names and "tutor_stream" not in case_names:
        return
    started = time.perf_counter()
    chunks: list[str] = []
    try:
        async for chunk in tutor.tutor_stream(
            "用三步解释导数的几何意义。", context="高等数学：导数"
        ):
            chunks.append(chunk)
        content = "".join(chunks).strip()
        emit(
            {
                "case": "tutor_stream",
                "mode": "stream",
                "ok": bool(content) and len(chunks) > 1,
                "ms": round((time.perf_counter() - started) * 1000),
                "chunks": len(chunks),
                "chars": len(content),
                "preview": content[:220],
            }
        )
    except Exception as exc:
        emit(
            {
                "case": "tutor_stream",
                "mode": "stream",
                "ok": False,
                "ms": round((time.perf_counter() - started) * 1000),
                "error": type(exc).__name__,
                "message": str(exc),
            }
        )


def resource_is_usable(resource_type: str, content) -> bool:
    text = str(content or "").strip()
    if resource_type == "lecture_doc":
        return all(marker in text for marker in (
            "## 学习目标", "## 核心概念", "## 方法步骤", "## 例题", "## 常见误区", "## 本讲小结"
        )) and not text.startswith(("{", "[", "```json"))
    if resource_type == "mind_map":
        return bool(text.startswith(("graph ", "flowchart ")) and "-->" in text)
    if resource_type == "practice_questions":
        return isinstance(content, list) and all(
            isinstance(item, dict)
            and len(item.get("options") or []) == 4
            and item.get("correct_answer") in {"A", "B", "C", "D"}
            for item in content
        )
    if resource_type == "code_example":
        return "```" in text
    if resource_type == "animation_script":
        return text.count("### 镜头") >= 3
    return bool(text)


async def probe_business(case_names: set[str] | None = None) -> None:
    async def run_case(name: str, invoke, validate=lambda value: bool(value)):
        if case_names and name not in case_names:
            return
        started = time.perf_counter()
        try:
            value = await invoke()
            encoded = json.dumps(value, ensure_ascii=False, default=str)
            emit({
                "case": name,
                "mode": "business",
                "ok": bool(validate(value)),
                "ms": round((time.perf_counter() - started) * 1000),
                "chars": len(encoded),
                "preview": encoded[:220],
            })
        except Exception as exc:
            emit({
                "case": name,
                "mode": "business",
                "ok": False,
                "ms": round((time.perf_counter() - started) * 1000),
                "error": type(exc).__name__,
                "message": str(exc),
            })

    await run_case(
        "agent_profile",
        lambda: ProfileAgent().chat(
            "我在学高等数学，极限较薄弱，喜欢先看图再做题。", {}
        ),
        lambda value: bool(value.get("response"))
        and set(value.get("updated_profile") or {}).issubset(set(ProfileAgent.DIMENSIONS)),
    )
    await run_case(
        "agent_path",
        lambda: PathAgent().plan(
            {"weak_points": ["函数极限"]}, {}, "高等数学"
        ),
        lambda value: "高等数学" in value.get("title", "")
        and 3 <= len(value.get("stages") or []) <= 6,
    )
    for resource_type, topic, context in (
        ("lecture_doc", "函数极限的定义与计算", "科目:高等数学；路径阶段:极限基础"),
        ("mind_map", "函数极限", "科目:高等数学"),
        ("practice_questions", "Python递归", "科目:Python"),
        ("reading_material", "函数极限", "科目:高等数学"),
        ("code_example", "Python递归", "科目:Python；运行环境:Python 3"),
        ("animation_script", "函数极限", "科目:高等数学"),
    ):
        await run_case(
            f"agent_resource_{resource_type}",
            lambda rt=resource_type, tp=topic, ctx=context: ResourceAgent().generate(
                rt, tp, {}, ctx, "medium"
            ),
            lambda value, rt=resource_type: resource_is_usable(rt, value.get("content")),
        )
    history = [
        {"subject": "高等数学", "is_correct": index < 6}
        for index in range(10)
    ]
    await run_case(
        "agent_evaluator",
        lambda: EvaluatorAgent().evaluate(history, {}, "高等数学"),
        lambda value: value.get("dimensions", {}).get("accuracy_score") == 60
        and not any("表现出色" in item for item in value.get("strengths") or []),
    )
    await run_case(
        "agent_safety",
        lambda: SafetyAgent().check_content_safety(
            "定积分的结果一定为正数。", deep_check=True
        ),
        lambda value: value.get("is_safe") is False,
    )

    if not case_names or "endpoint_question_generation" in case_names:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy.pool import StaticPool

        from database import Base
        from main import generate_ai_questions

        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(engine)
        session = sessionmaker(bind=engine)()
        try:
            await run_case(
                "endpoint_question_generation",
                lambda: generate_ai_questions(
                    {
                        "subject": "Python",
                        "topic": "递归终止条件",
                        "difficulty": "medium",
                        "question_type": "single_choice",
                        "count": 2,
                        "source_context": (
                            "Python 递归函数必须设置终止条件，并让每次调用缩小问题规模。"
                            "以阶乘为例：0! = 1；当 n > 0 时，n! = n × (n-1)!。"
                        ),
                    },
                    session,
                ),
                lambda value: len(value.get("questions") or []) >= 1,
            )
        finally:
            session.close()
            engine.dispose()

    if not case_names or "endpoint_mastery_generation" in case_names:
        from database import LearningPath, StageObjective
        from main import generate_mastery_question_items

        path = LearningPath(
            subject="Python",
            stages=[{"name": "递归", "topics": ["递归终止条件"]}],
        )
        objective = StageObjective(
            objective_key="recursion-base",
            title="递归终止条件",
            is_prerequisite=True,
        )
        await run_case(
            "endpoint_mastery_generation",
            lambda: generate_mastery_question_items(
                path,
                [objective],
                "diagnostic",
                source_context=(
                    "用户导入资料：递归函数必须有终止条件，并且每次递归调用都应缩小问题规模，"
                    "否则可能无限递归并触发运行时错误。"
                ),
            ),
            lambda value: len(value.get("recursion-base") or []) == 2,
        )
    await run_case(
        "service_answer_analysis",
        lambda: learning_ai.analyze_answer("1+1=?", "2", "3", False),
    )
    await run_case(
        "service_recommendations",
        lambda: learning_ai.generate_recommendations(
            {"total_questions": 10, "accuracy": 60}
        ),
    )
    await run_case(
        "service_explain_question",
        lambda: learning_ai.explain_question("1+1=?", "2"),
    )


async def main(group: str, case_names: set[str] | None = None) -> None:
    emit(
        {
            "event": "start",
            "model": ai_client.model_id,
            "configured": bool(ai_client.api_password),
            "group": group,
        }
    )
    if group in {"all", "structured"}:
        await probe_structured(case_names)
    if group in {"all", "text"}:
        await probe_text(case_names)
    if group in {"all", "business"}:
        await probe_business(case_names)
    emit({"event": "complete", "group": group})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--group", choices=("all", "structured", "text", "business"), default="all"
    )
    parser.add_argument("--case", action="append", dest="cases")
    arguments = parser.parse_args()
    asyncio.run(main(arguments.group, set(arguments.cases or [])))
