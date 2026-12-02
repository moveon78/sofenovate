import re
from .base import ai_client
from .contracts import SAFETY_SCHEMA
from .model_policy import is_advanced_model, x2_client_or_none

class SafetyAgent:
    """安全Agent — 防幻觉检测 + 内容安全过滤"""

    SENSITIVE_PATTERNS = [
        r"(?i)(暴力|恐怖|自杀|自残|毒品|赌博)",
        r"(?i)(政治敏感|反动|颠覆|造谣)",
        r"(?i)(色情|淫秽|成人内容)",
        r"(?i)(黑客攻击|破解|盗版|非法)",
        r"(?i)(人身攻击|辱骂|歧视)"
    ]

    HALLUCINATION_CHECK_PROMPT = """你是一个学术事实核查助手。请判断以下AI生成的内容是否存在明显的幻觉（即与事实不符、编造不存在的信息、错误的公式/代码等）。
只需返回JSON：{"is_safe": true/false, "issues": ["问题列表"], "confidence": 0.0-1.0}
如果内容是教学性质的且基本正确，应判定为safe。"""

    async def check_content_safety(self, content: str, *, deep_check: bool = False) -> dict:
        """检查内容安全性"""
        issues = []
        for pattern in self.SENSITIVE_PATTERNS:
            matches = re.findall(pattern, content)
            if matches:
                issues.append(f"检测到敏感内容: {matches[0]}")

        if issues:
            return {"is_safe": False, "issues": issues, "confidence": 0.95, "action": "blocked"}
        if deep_check:
            return await self._check_hallucination(content)
        return {"is_safe": True, "issues": [], "confidence": 0.9, "action": "passed"}

    async def _check_hallucination(self, content: str) -> dict:
        """调用LLM做幻觉检测"""
        try:
            truncated = content[:2000] if len(content) > 2000 else content
            reviewer = x2_client_or_none() or ai_client
            result = await reviewer.structured(
                messages=[
                    {"role": "system", "content": self.HALLUCINATION_CHECK_PROMPT},
                    {"role": "user", "content": f"请核查以下内容的真实性：\n{truncated}"},
                ],
                tool_name="submit_content_review",
                schema=SAFETY_SCHEMA,
                temperature=0,
                max_tokens=500,
            )
            check_result = result.data
            if not check_result.get("is_safe", True):
                return {
                    "is_safe": False,
                    "issues": check_result.get("issues", ["可能存在不准确信息"]),
                    "confidence": check_result.get("confidence", 0.5),
                    "action": "warning"
                }
            if is_advanced_model(reviewer):
                return {
                    "is_safe": True,
                    "issues": [],
                    "confidence": check_result.get("confidence", 0.8),
                    "action": "passed_x2",
                }
            return {
                "is_safe": False,
                "issues": ["Lite 未发现明显错误，但该模型的事实核查结果不足以自动放行"],
                "confidence": check_result.get("confidence", 0.5),
                "action": "review_required",
            }
        except Exception:
            return {
                "is_safe": False,
                "issues": ["事实核查服务暂不可用，内容尚未完成核验"],
                "confidence": 0,
                "action": "review_required",
            }
        return {
            "is_safe": False,
            "issues": ["内容尚未完成可靠事实核验"],
            "confidence": 0,
            "action": "review_required",
        }

    def sanitize_output(self, content: str) -> str:
        """基础文本清洗"""
        content = re.sub(r"<script[^>]*>.*?</script>", "", content, flags=re.I | re.S)
        content = re.sub(r"javascript:", "", content, flags=re.I)
        return content.strip()
