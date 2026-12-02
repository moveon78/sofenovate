"""Cost-aware model routing for the Lite + Spark X2-Flash hybrid setup."""

from __future__ import annotations

import re

from knowledge.errors import KnowledgeConfigurationError

from .base import ai_settings, get_ai_client


X2_FACT_TIMEOUT_SECONDS = 35
X2_LECTURE_TIMEOUT_SECONDS = 35

FACT_HEAVY_RESOURCE_TYPES = {
    "lecture_doc",
    "practice_questions",
    "code_example",
    "reading_material",
}

FACT_HEAVY_SUBJECT_MARKERS = (
    "数学", "物理", "化学", "生物", "统计", "编程", "计算机", "算法",
    "医学", "法律", "金融", "工程",
)

FACT_HEAVY_QUESTION_MARKERS = (
    "计算", "证明", "推导", "定义", "定理", "公式", "是否正确", "为什么",
    "代码", "报错", "运行", "语法", "复杂度", "极限", "导数", "积分",
    "方程", "概率", "反应", "机制",
)


def x2_client_or_none():
    """Compatibility name: prefer the configured default advanced model."""
    if ai_settings.default_spark_model == "deepseek":
        try:
            return get_ai_client("deepseek")
        except KnowledgeConfigurationError:
            return None
    try:
        return get_ai_client("spark-x-flash")
    except KnowledgeConfigurationError:
        pass
    try:
        return get_ai_client("spark-x")
    except KnowledgeConfigurationError:
        return None


def advanced_model_id_or_none() -> str | None:
    client = x2_client_or_none()
    return getattr(client, "model_id", None) if client is not None else None


def is_advanced_model(client) -> bool:
    return getattr(client, "model_id", None) in {"deepseek", "spark-x-flash", "spark-x"}


def should_use_x2_for_resource(resource_type: str) -> bool:
    return resource_type in FACT_HEAVY_RESOURCE_TYPES and x2_client_or_none() is not None


def should_use_x2_for_tutor(
    question: str, *, subject: str = "", has_grounding: bool = False
) -> bool:
    if x2_client_or_none() is None:
        return False
    text = f"{subject} {question}"
    factual_domain = any(marker in text for marker in FACT_HEAVY_SUBJECT_MARKERS)
    factual_task = any(marker in text for marker in FACT_HEAVY_QUESTION_MARKERS)
    # A retrieved source lowers hallucination risk for explanatory questions,
    # but calculations, proofs and code still benefit from X2.
    if has_grounding:
        return factual_task
    return factual_domain or factual_task or bool(re.search(r"[=<>∫∑√]|\b(?:lim|def|class)\b", text, re.I))
