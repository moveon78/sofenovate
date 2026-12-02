from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any


SUBJECT_CLASSIFICATION_SCHEMA = {
    "type": "object",
    "properties": {
        "subject": {"type": "string", "description": "最匹配的规范科目名称"},
        "category": {"type": "string", "description": "更细的领域或课程方向"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "alternatives": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "subject": {"type": "string"},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
                "required": ["subject", "confidence"],
            },
        },
        "evidence": {"type": "string", "description": "来自正文的简短判定依据"},
        "language": {"type": "string"},
    },
    "required": [
        "subject",
        "category",
        "confidence",
        "alternatives",
        "evidence",
        "language",
    ],
}


@dataclass(frozen=True)
class SubjectClassification:
    subject: str
    category: str
    confidence: float
    alternatives: list[dict[str, Any]] = field(default_factory=list)
    evidence: str = ""
    language: str = ""
    auto_confirm: bool = False
    usage: object | None = None


def _confidence(value: Any) -> float:
    try:
        return min(1.0, max(0.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


class SubjectClassifier:
    AUTO_CONFIRM_THRESHOLD = 0.82
    AUTO_CONFIRM_MARGIN = 0.15

    def __init__(self, spark):
        self.spark = spark

    async def classify(
        self,
        filename: str,
        summary: str,
        chunks: list[str],
        *,
        spark=None,
    ) -> SubjectClassification:
        sample = "\n\n".join(str(item).strip() for item in chunks if str(item).strip())
        result = await (spark or self.spark).structured(
            tool_name="submit_subject_classification",
            schema=SUBJECT_CLASSIFICATION_SCHEMA,
            thinking="enabled",
            max_tokens=1600,
            temperature=0.1,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "你是学习资料科目分类器。正文内容是判定科目的权威依据，"
                        "文件名只能作为弱证据。请给出适合学习平台归档的规范科目名，"
                        "不要为了匹配既有列表而牺牲准确性；新科目可以直接给出。"
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"文件名：{filename}\n"
                        f"文档概要：{summary or '无'}\n"
                        f"正文抽样：\n{sample[:6500] or '无可用正文'}"
                    ),
                },
            ],
        )
        data = result.data or {}
        raw_subject = str(data.get("subject") or "").strip()
        subject = raw_subject
        category = str(data.get("category") or "").strip()
        if subject in {"数学", "英语", "计算机", "物理", "化学", "语言", "科学"} and category:
            subject = category
        confidence = _confidence(data.get("confidence"))
        alternatives: list[dict[str, Any]] = []
        seen = {
            item.casefold() for item in (raw_subject, subject) if item
        }
        for item in data.get("alternatives") or []:
            if not isinstance(item, dict):
                continue
            candidate = str(item.get("subject") or "").strip()
            key = candidate.casefold()
            if not candidate or key in seen:
                continue
            seen.add(key)
            alternatives.append(
                {"subject": candidate, "confidence": _confidence(item.get("confidence"))}
            )
        alternatives.sort(key=lambda item: item["confidence"], reverse=True)
        second = alternatives[0]["confidence"] if alternatives else 0.0
        auto_confirm = bool(
            subject
            and confidence >= self.AUTO_CONFIRM_THRESHOLD
            and confidence - second >= self.AUTO_CONFIRM_MARGIN
        )
        return SubjectClassification(
            subject=subject,
            category=category,
            confidence=confidence,
            alternatives=alternatives,
            evidence=str(data.get("evidence") or "").strip(),
            language=(
                "zh"
                if len(re.findall(r"[\u3400-\u9fff]", sample)) >= 4
                else str(data.get("language") or "").strip()
            ),
            auto_confirm=auto_confirm,
            usage=result.usage,
        )
