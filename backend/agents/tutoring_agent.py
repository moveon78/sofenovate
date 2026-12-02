from .base import ai_client
import json

class TutoringAgent:
    """智能辅导Agent — 即时多模态答疑（流式输出）"""

    SYSTEM_PROMPT = """你是一位耐心、专业的AI学习导师。你的任务是为学生提供即时、个性化的答疑解惑服务。
你的回答特点：
1. 先理解学生的真实困惑点，不要急于给答案
2. 用适合学生认知水平的语言解释
3. 多角度举例说明，帮助建立直觉
4. 适时引导思考，而非直接告知答案
5. 支持多种答疑形式：
   - 文字详细解答
   - 图解说明（用Mermaid语法描述图示）
   - 代码示例（编程相关时）
   - 类比和生活中的例子
   - 分步骤引导式提问

如果学生的问题涉及代码，请提供可运行的代码示例并附带注释。
如果问题涉及概念，先用通俗类比再引入正式定义。
涉及数学、科学或代码时，必须写清适用条件与结果检查；无法确认时明确说明不确定，禁止编造定义、公式、API或引用。
如果学习上下文没有提供课程依据，要明确区分通用解释与课程原文，不得声称引用了教材。
始终保持鼓励、耐心的语气。"""

    @staticmethod
    def _history_context(history: list[dict] | None) -> str:
        lines = []
        for item in (history or [])[-6:]:
            if not isinstance(item, dict):
                continue
            role = "学生" if item.get("role") == "user" else "导师"
            content = str(item.get("content") or "").strip()
            if content:
                lines.append(f"{role}：{content[:800]}")
        return "\n".join(lines)

    async def tutor(self, question: str, context: str = "",
                    profile: dict = None, history: list[dict] = None,
                    client=None) -> str | None:
        profile_str = json.dumps(profile, ensure_ascii=False) if profile else "未知"
        history_str = self._history_context(history)
        user_input = f"""学生提问：{question}
{'学习上下文：' + context if context else ''}
{'最近对话：' + chr(10) + history_str if history_str else ''}
学生画像参考：{profile_str}

请提供详细的答疑解惑。"""
        selected_client = client or ai_client
        return await selected_client.chat(
            system_prompt=self.SYSTEM_PROMPT,
            user_message=user_input,
            temperature=0.65,
            max_tokens=2200,
        )

    async def tutor_stream(self, question: str, context: str = "",
                           profile: dict = None, history: list[dict] = None,
                           client=None):
        """流式输出辅导内容"""
        selected_client = client or ai_client
        profile_str = json.dumps(profile, ensure_ascii=False) if profile else "未知"
        history_str = self._history_context(history)
        user_input = f"""学生提问：{question}
{'学习上下文：' + context if context else ''}
{'最近对话：' + chr(10) + history_str if history_str else ''}
学生画像参考：{profile_str}

请提供详细的答疑解惑。"""
        async for chunk in selected_client.chat_stream(
            system_prompt=self.SYSTEM_PROMPT,
            user_message=user_input,
            temperature=0.65,
            max_tokens=2200,
        ):
            yield chunk

    async def explain_mistake(self, question: str, correct_answer: str,
                              user_answer: str, explanation: str) -> str:
        prompt = f"""题目：{question}
正确答案：{correct_answer}
学生答案：{user_answer}
标准解析：{explanation}

请以导师的身份，用更亲切、更易懂的方式为学生讲解这道题，重点分析为什么学生会选错，以及如何避免类似错误。"""
        return await ai_client.chat(
            system_prompt=self.SYSTEM_PROMPT,
            user_message=prompt,
            temperature=0.55,
            max_tokens=1600,
        )
