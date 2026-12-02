import asyncio

from knowledge.classifier import SubjectClassifier
from knowledge.schemas import StructuredResult, TokenUsage


class FakeSpark:
    def __init__(self, data):
        self.data = data
        self.calls = []

    async def structured(self, **kwargs):
        self.calls.append(kwargs)
        return StructuredResult(self.data, TokenUsage(10, 4, 14), "sid")


def test_high_confidence_requires_threshold_and_margin():
    spark = FakeSpark(
        {
            "subject": "高等数学",
            "category": "微积分",
            "confidence": 0.91,
            "alternatives": [{"subject": "数学分析", "confidence": 0.60}],
            "evidence": "讨论极限、导数与积分",
            "language": "zh",
        }
    )
    result = asyncio.run(
        SubjectClassifier(spark).classify("微积分.pdf", "概要", ["导数定义"])
    )
    assert result.auto_confirm is True
    assert result.subject == "高等数学"
    assert result.usage.total_tokens == 14
    assert "文件名只能作为弱证据" in spark.calls[0]["messages"][0]["content"]


def test_small_margin_requires_confirmation():
    result = asyncio.run(
        SubjectClassifier(
            FakeSpark(
                {
                    "subject": "人工智能",
                    "category": "机器学习",
                    "confidence": 0.86,
                    "alternatives": [{"subject": "数据结构", "confidence": 0.78}],
                    "evidence": "同时包含模型与算法实现",
                    "language": "zh",
                }
            )
        ).classify("notes.pdf", "概要", ["模型和树算法"])
    )
    assert result.auto_confirm is False


def test_classifier_clamps_confidence_and_removes_duplicate_candidates():
    result = asyncio.run(
        SubjectClassifier(
            FakeSpark(
                {
                    "subject": "物理",
                    "category": "力学",
                    "confidence": 2,
                    "alternatives": [
                        {"subject": "物理", "confidence": 0.9},
                        {"subject": "", "confidence": 0.8},
                        {"subject": "工程力学", "confidence": -1},
                    ],
                    "evidence": "牛顿定律",
                    "language": "zh",
                }
            )
        ).classify("x.pdf", "概要", ["力和加速度"])
    )
    assert result.confidence == 1
    assert result.alternatives == [{"subject": "工程力学", "confidence": 0}]
    assert result.auto_confirm is True
