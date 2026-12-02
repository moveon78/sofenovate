"""Learning-oriented compatibility helpers backed by the shared Spark X2 client."""

import asyncio

from agents.base import ai_client
from agents.model_policy import x2_client_or_none


class SparkLearningAI:
    async def _safe_chat(
        self,
        system_prompt: str,
        prompt: str,
        *,
        fallback: str,
        max_tokens: int,
        fact_sensitive: bool = False,
    ) -> str:
        client = (x2_client_or_none() if fact_sensitive else None) or ai_client
        try:
            return await asyncio.wait_for(
                client.chat(
                    system_prompt,
                    prompt,
                    temperature=0.25,
                    thinking="auto",
                    max_tokens=max_tokens,
                ),
                timeout=38,
            )
        except Exception:
            return fallback

    async def analyze_answer(
        self,
        question: str,
        correct_answer: str,
        user_answer: str,
        is_correct: bool,
    ) -> str:
        prompt = f"""
题目：{question}
正确答案：{correct_answer}
学生答案：{user_answer}
答题结果：{'正确' if is_correct else '错误'}

请依次给出答案分析、知识点讲解、解题思路和类似题注意事项。语言简洁、可执行。
"""
        return await self._safe_chat(
            "你是一位严谨的教育专家。正确答案与答题结果由系统给定，不得篡改；只解释错误原因和可执行改进。",
            prompt,
            fallback=(
                f"答题结果：{'正确' if is_correct else '错误'}。"
                f"正确答案为：{correct_answer}。请对照题干重新检查关键条件与解题步骤。"
            ),
            max_tokens=1400,
            fact_sensitive=True,
        )

    async def generate_recommendations(self, user_stats: dict) -> str:
        return await self._safe_chat(
            "你是一位专业学习规划师。只依据给定统计，不得声称未提供的知识点已经掌握。",
            f"学习统计：{user_stats}",
            fallback="先根据当前正确率选择一个最薄弱主题，完成一组短练习并复盘错因；有更多练习记录后再调整计划。",
            max_tokens=1200,
        )

    async def explain_question(self, question: str, answer: str) -> str:
        return await self._safe_chat(
            "你是一位耐心且严谨的老师。答案由系统给定，不得改写；解释必须区分已知条件、步骤和结果检查。",
            f"题目：{question}\n答案：{answer}",
            fallback=f"参考答案：{answer}\n\n请先标出题目中的已知条件，再逐步说明每一步如何得到该答案。",
            max_tokens=1400,
            fact_sensitive=True,
        )


learning_ai = SparkLearningAI()
