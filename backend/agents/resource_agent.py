from .base import ai_client
from .contracts import question_set_schema
from .model_policy import (
    X2_LECTURE_TIMEOUT_SECONDS,
    is_advanced_model,
    x2_client_or_none,
)
import asyncio
import json
import re


LECTURE_FACT_SCHEMA = {
    "type": "object",
    "properties": {
        "focus": {"type": "string"},
        "intuition": {"type": "string"},
        "definition": {"type": "string"},
        "conditions": {"type": "array", "items": {"type": "string"}},
        "method_steps": {"type": "array", "items": {"type": "string"}},
        "example_problem": {"type": "string"},
        "example_steps": {"type": "array", "items": {"type": "string"}},
        "example_answer": {"type": "string"},
        "example_check": {"type": "string"},
        "pitfalls": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "focus", "intuition", "definition", "conditions", "method_steps",
        "example_problem", "example_steps", "example_answer", "example_check",
        "pitfalls",
    ],
}


def extract_json_object(text: str):
    if not text:
        return None
    fenced = re.search(r"```json\s*([\s\S]*?)```", text, re.IGNORECASE)
    candidates = [fenced.group(1).strip()] if fenced else []
    candidates.append(text.strip())

    decoder = json.JSONDecoder()
    for candidate in candidates:
        for index, char in enumerate(candidate):
            if char != "{":
                continue
            try:
                parsed, _ = decoder.raw_decode(candidate[index:])
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                continue
    return None


def normalize_resource_content(resource_type: str, content):
    if resource_type == "presentation_deck":
        return normalize_presentation_content(content)
    if resource_type == "lecture_doc":
        if isinstance(content, dict):
            return normalize_resource_content(resource_type, content.get("content", ""))
        if isinstance(content, list):
            items = [str(item).strip() for item in content if str(item).strip()]
            return "## 核心内容\n\n" + "\n".join(f"- {item}" for item in items)
        text = str(content or "").strip()
        text = re.sub(r"^```(?:markdown|md|json)?\s*", "", text, flags=re.I)
        text = re.sub(r"\s*```$", "", text).strip()
        try:
            parsed = json.loads(text)
        except Exception:
            parsed = None
        if isinstance(parsed, (dict, list)):
            return normalize_resource_content(resource_type, parsed)
        return text
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, (dict, list)):
        return json.dumps(content, ensure_ascii=False, indent=2)
    return str(content or "")


def normalize_presentation_content(content, topic: str = "当前知识点") -> str:
    """Keep PPT resources as a compact, exportable slide payload."""
    value = content
    if isinstance(value, str):
        value = extract_json_object(value) or value
    slides = value.get("slides") if isinstance(value, dict) else None
    normalized = []
    if isinstance(slides, list):
        for index, item in enumerate(slides[:8]):
            item = item if isinstance(item, dict) else {"title": str(item)}
            bullets = item.get("bullets") or []
            if not isinstance(bullets, list):
                bullets = [bullets]
            normalized.append({
                "layout": "cover" if index == 0 else "content",
                "title": str(item.get("title") or f"{topic} · 要点 {index + 1}")[:60],
                "subtitle": str(item.get("subtitle") or "")[:100],
                "bullets": [str(point).strip()[:160] for point in bullets if str(point).strip()][:6],
                "note": str(item.get("note") or item.get("speaker_note") or "先理解条件与关系，再通过例子检查结论。")[:260],
                "example": str(item.get("example") or "")[:260],
            })
    if not normalized:
        normalized = [
            {"layout": "cover", "title": f"{topic} 学习课件", "subtitle": "根据当前学习状态生成", "bullets": ["明确本课学习目标"], "note": "先建立整体问题，再进入关键知识点。", "example": ""},
            {"title": "核心概念", "bullets": [f"说明 {topic} 要解决的问题", "识别适用条件与边界", "把概念和实际题目对应起来"], "note": "用自己的话复述概念。", "example": "从一道基础题开始验证。"},
            {"title": "方法与练习", "bullets": ["按条件—推导—检查完成问题", "记录常见误区", "用专项练习检验理解"], "note": "完成后回到练习中心巩固。", "example": "先做一题，再核对解析。"},
            {"title": "总结与延伸", "bullets": ["回顾关键条件", "整理易错点", "查看关联资料来源"], "note": "把不确定的问题加入复盘。", "example": ""},
        ]
    elif len(normalized) < 3:
        supplements = [
            {"title": "核心概念", "bullets": [f"说明 {topic} 要解决的问题", "识别适用条件与边界", "把概念和实际题目对应起来"], "note": "用自己的话复述概念。", "example": "从一道基础题开始验证。"},
            {"title": "方法与练习", "bullets": ["按条件—推导—检查完成问题", "记录常见误区", "用专项练习检验理解"], "note": "完成后回到练习中心巩固。", "example": "先做一题，再核对解析。"},
            {"title": "总结与延伸", "bullets": ["回顾关键条件", "整理易错点", "查看关联资料来源"], "note": "把不确定的问题加入复盘。", "example": ""},
        ]
        normalized.extend(supplements[: 3 - len(normalized)])
    normalized[0]["layout"] = "cover"
    return json.dumps({"slides": normalized}, ensure_ascii=False)


def lecture_content_is_usable(content: str) -> bool:
    text = str(content or "").strip()
    if not text or text.startswith(("{", "[", "```json")):
        return False
    headings = re.findall(r"^#{1,3}\s+(.+)$", text, flags=re.M)
    required = ("学习目标", "核心概念", "方法步骤", "例题", "常见误区", "小结")
    return all(any(keyword in heading for heading in headings) for keyword in required)


def build_lecture_fallback(
    topic: str, raw_content: str = "", *, grounded: bool = False
) -> str:
    normalized = normalize_resource_content("lecture_doc", raw_content)
    useful = (
        normalized[:1800]
        if grounded and normalized and not normalized.startswith(("{", "["))
        else ""
    )
    core = useful or (
        f"“{topic}”真正要解决的不是记住一个名词，而是判断：题目给了什么条件、"
        "这些条件允许使用哪种关系、结果又该怎样检查。"
    )
    return f"""# {topic}

> **导学问题**：如果只记住结论，却说不清它为什么成立、什么时候不能用，遇到变式题会发生什么？带着这个问题阅读本讲。

## 先建立直觉

把“{topic}”看成一套从条件走向结论的工具：条件是入口，定义与性质是工具，推导是过程，检查是出口。学习时先抓住这条主线，再补充术语和细节。

## 学习目标

- 能用自己的话解释“{topic}”解决的核心问题，而不是照抄定义。
- 能在题目中圈出适用条件，并指出至少一个不能直接套用的情形。
- 能按“判断—推导—检查”的顺序完成一道基础题。

## 核心概念

{core}

> **阅读提示**：每看到一个结论，都追问三件事——依据是什么？条件是什么？怎样用反例或代入检查？

## 方法步骤

| 步骤 | 你要做什么 | 自检问题 |
| --- | --- | --- |
| 1. 读题 | 标出已知条件、变化对象与目标 | 有没有遗漏范围、方向或特殊取值？ |
| 2. 判断 | 选择与“{topic}”对应的定义或方法 | 适用条件是否全部满足？ |
| 3. 推导 | 一步只做一个变换，并写明依据 | 这一步能否被同学复述和验证？ |
| 4. 检查 | 代入、估算、看边界或构造反例 | 结果是否符合直觉与题目范围？ |

## 例题精讲

### 题目怎么读

先选择一道只考查“{topic}”核心关系的基础题。不要急着计算，先把“已知、所求、可用条件”分别写成三行。

### 思路怎么形成

用一句话说明为什么选择当前方法；随后逐步推导，每一步都注明依据。得到结果后，至少做一次代入、数量级、边界或反例检查。

### 再做一个小变式

只改变原题的一个条件，判断原方法还能否使用。若不能，明确指出失效的是哪一个适用条件。

## 随堂自检

1. 不看讲义，用两句话解释“{topic}”解决什么问题。
2. 写出一个可以使用当前方法的情形，以及一个不能直接使用的情形。
3. 回看例题：哪一步最容易跳步？你准备怎样检查它？

## 常见误区

| 常见误区 | 为什么会错 | 修正动作 |
| --- | --- | --- |
| 只背结论 | 题目一变就无法判断是否适用 | 在结论旁同时写出条件 |
| 关键步骤跳写 | 符号、方向或边界错误难以发现 | 一步一依据，保留中间量 |
| 得到结果就停 | 错误答案可能看起来很“顺” | 强制做一次独立检查 |

## 本讲小结

真正掌握“{topic}”需要完成四件事：解释核心问题、识别适用条件、完成分步推导、独立检查结果。阅读完成不等于掌握；请用随堂自检和讲义小测留下理解证据。
"""


def strip_outer_fence(content: str) -> str:
    text = str(content or "").strip()
    fenced = re.fullmatch(r"```(?:markdown|md|mermaid|python|json)?\s*([\s\S]*?)\s*```", text, re.I)
    return fenced.group(1).strip() if fenced else text


def ensure_lecture_markdown(topic: str, content: str, *, grounded: bool) -> str:
    text = normalize_resource_content("lecture_doc", content)
    if not grounded:
        lecture = build_lecture_fallback(topic, "", grounded=False)
    elif lecture_content_is_usable(text):
        lecture = text
        title_match = re.search(r"^#\s+.+$", lecture, flags=re.M)
        if title_match and "导学问题" not in lecture:
            insert_at = title_match.end()
            lecture = (
                lecture[:insert_at]
                + f"\n\n> **导学问题**：学习“{topic}”时，哪些条件决定方法能不能用？"
                + lecture[insert_at:]
            )
        if "## 先建立直觉" not in lecture:
            lecture = lecture.replace(
                "## 学习目标",
                f"## 先建立直觉\n\n先把“{topic}”看成从条件走向结论的工具："
                "先判断能不能用，再分步推导，最后检查结果。\n\n## 学习目标",
                1,
            )
        if "## 随堂自检" not in lecture:
            lecture = lecture.replace(
                "## 常见误区",
                f"## 随堂自检\n\n1. 用自己的话解释“{topic}”解决什么问题。\n"
                "2. 写出一个适用情形和一个不适用情形。\n"
                "3. 找出例题中最需要检查的一步，并说明检查方法。\n\n## 常见误区",
                1,
            )
    else:
        lecture = build_lecture_fallback(topic, text, grounded=grounded)
    if grounded:
        return lecture
    notice = (
        "> 本讲义由 Lite 根据学习路径主题生成，当前没有检索到可引用的课程原文。"
        "请结合教材核对公式、定理条件和例题结论。\n\n"
    )
    return notice + lecture


def render_lecture_facts(topic: str, facts: dict, *, grounded: bool) -> str:
    title = str(facts.get("focus") or topic).strip()
    conditions = [str(item).strip() for item in facts.get("conditions") or [] if str(item).strip()][:4]
    methods = [str(item).strip() for item in facts.get("method_steps") or [] if str(item).strip()][:5]
    example_steps = [str(item).strip() for item in facts.get("example_steps") or [] if str(item).strip()][:6]
    pitfalls = [str(item).strip() for item in facts.get("pitfalls") or [] if str(item).strip()][:4]
    condition_text = "\n".join(f"- {item}" for item in conditions) or "- 先从课程资料中确认适用条件。"
    method_rows = "\n".join(
        f"| {index} | {item} | 写出本步依据并检查条件 |"
        for index, item in enumerate(methods, start=1)
    ) or "| 1 | 识别条件并选择方法 | 方法与条件是否匹配？ |"
    step_text = "\n".join(
        f"{index}. {item}" for index, item in enumerate(example_steps, start=1)
    ) or "1. 按定义列出已知、所求与适用条件。"
    pitfall_rows = "\n".join(
        f"| {item} | 回到定义，重新核对条件与推导依据 |"
        for item in pitfalls
    ) or "| 只记结论、不看条件 | 把适用条件与结论写在一起 |"
    source_notice = (
        ""
        if grounded
        else "> **生成说明**：本讲的事实骨架由 Spark X2 生成；当前没有课程原文引用，关键定义与公式仍建议结合教材核对。\n\n"
    )
    return f"""{source_notice}# {title}

> **导学问题**：{title}究竟解决什么问题？哪些条件决定结论能不能使用？

## 先建立直觉

{str(facts.get('intuition') or '').strip()}

## 学习目标

- 能用自己的话复述核心定义，并解释它解决的问题。
- 能从题目中识别适用条件，不机械套用结论。
- 能按步骤完成例题，并用另一种方式检查结果。

## 核心概念

### 核心定义

{str(facts.get('definition') or '').strip()}

### 使用前先检查

{condition_text}

## 方法步骤

| 步骤 | 操作 | 自检 |
| --- | --- | --- |
{method_rows}

## 例题精讲

### 题目

{str(facts.get('example_problem') or '').strip()}

### 分步推导

{step_text}

### 答案

{str(facts.get('example_answer') or '').strip()}

### 独立检查

{str(facts.get('example_check') or '').strip()}

### 小变式

改变例题中的一个条件，先判断原方法是否仍适用，再进行计算。重点说明是哪一条条件发生了变化。

## 随堂自检

1. 不看讲义，复述核心定义和全部适用条件。
2. 盖住答案，独立重做例题并完成结果检查。
3. 给例题改一个条件，判断原方法是否仍然成立。

## 常见误区

| 误区 | 修正动作 |
| --- | --- |
{pitfall_rows}

## 本讲小结

掌握本讲不等于记住答案，而是能完成“识别条件—选择方法—分步推导—独立检查”的完整闭环。完成随堂自检后，再用讲义小测验证理解。
"""


def normalize_question_answer(item: dict) -> dict:
    normalized = dict(item or {})
    options = normalized.get("options")
    if not isinstance(options, list):
        options = []
    options = [str(option).strip() for option in options if str(option).strip()][:4]
    answer = str(normalized.get("correct_answer") or "").strip()
    match = re.match(r"^\s*([A-D])(?:\s|[.、:：)]|$)", answer, re.I)
    if match:
        answer = match.group(1).upper()
    elif len(options) == 4:
        clean_answer = re.sub(r"\s+", "", answer).upper()
        matches = [
            index for index, option in enumerate(options)
            if clean_answer == re.sub(
                r"\s+", "", re.sub(r"^\s*[A-D][.、:：)\s]+", "", option, flags=re.I)
            ).upper()
        ]
        answer = "ABCD"[matches[0]] if len(matches) == 1 else ""
    normalized["options"] = options
    normalized["correct_answer"] = answer
    return normalized

class ResourceAgent:
    """多智能体协同的资源生成Agent — 5种以上多模态学习资源"""

    SYSTEM_PROMPT = """你是一位资深的教育资源设计师和课程开发专家。你的任务是根据学生的画像和学习需求，生成高质量、个性化的多模态学习资源。
你需要能够生成以下类型的资源（根据请求类型决定）：
1. lecture_doc - 课程讲解文档：结构化的Markdown文档，包含知识点详解、示例、总结
2. mind_map - 知识点思维导图：输出Mermaid语法格式的思维导图代码
3. practice_questions - 个性化练习题：生成3-5道针对特定知识点的练习题（JSON格式）
4. reading_material - 拓展阅读材料：推荐相关的学习资料、文章摘要和链接建议
5. code_example - 代码实操案例：生成可运行的代码示例，带详细注释（适用于编程相关科目）
6. animation_script - 教学动画分镜：描述可视化教学步骤的脚本
7. presentation_deck - 可编辑 PPT 学习课件：输出包含 slides 的 JSON 对象

输出格式必须是严格JSON：
{"type":"资源类型","title":"标题","content":"内容（Markdown/Mermaid/JSON等）","tags":["标签1","标签2"],"difficulty":"easy|medium|hard","estimated_minutes":数字}
对于practice_questions类型，content字段应该是JSON数组格式的题目。
对于mind_map类型，content字段应该是Mermaid graph TD语法。"""

    LECTURE_SYSTEM_PROMPT = """你是一位严谨的课程讲义作者。根据输入的主题、科目、阶段目标、学生画像与难度，编写一份可直接学习的中文讲义。

只输出 Markdown 正文，禁止输出 JSON、代码围栏、元数据说明或开场寒暄。
必须使用以下结构且每节都要有实质内容：
# 具体讲义标题
> 导学问题
## 先建立直觉
## 学习目标
## 核心概念
## 方法步骤
## 例题精讲
## 随堂自检
## 常见误区
## 本讲小结

质量规范：
1. 聚焦当前主题，不要罗列整门课程目录。
2. 概念必须说明“是什么、为什么、何时使用、边界是什么”。
3. 至少给出一道完整例题，包含题目、分析、分步过程和结果检查。
4. 数学公式使用标准 Markdown/LaTeX 行内写法，变量含义清楚。
5. 不编造定理、性质、引用或应用结论；不确定时使用保守准确的表述。
6. 内容应适合 8-15 分钟学习，段落简洁，列表只用于真正并列的信息。"""

    async def generate(self, resource_type: str, topic: str, profile: dict,
                       context: str = "", difficulty: str = "medium") -> dict:
        profile_str = json.dumps(profile, ensure_ascii=False) if profile else "{}"
        if resource_type == "lecture_doc":
            grounded = bool(re.search(
                r"(?:用户导入资料|资料片段|知识库文档|知识库片段|\[分段\s*\d+\])",
                context or "",
            ))
            x2_client = x2_client_or_none()
            if x2_client is not None:
                source_constraint = (
                    f"\n课程依据：\n{context[:7000]}\n只使用依据中出现的事实；引用不足时保持保守。"
                    if grounded
                    else "\n当前没有课程原文。使用公认基础知识，不确定的细节不要写。"
                )
                try:
                    result = await asyncio.wait_for(
                        x2_client.structured(
                            messages=[
                                {
                                    "role": "system",
                                    "content": (
                                        "你是严谨的学科内容专家。只提交准确、可验算的短事实骨架，"
                                        "不要教学寒暄；一个字符串不超过120字，数组不超过5项。"
                                        "例题检查必须是有效的复算、代入或定义验证，禁止无关操作，"
                                        "禁止只声称‘正确’或‘无漏洞’。"
                                    ),
                                },
                                {
                                    "role": "user",
                                    "content": (
                                        f"主题：{topic}\n难度：{difficulty}\n"
                                        "聚焦一个10分钟可学完的核心问题，只给1个基础例题。"
                                        + source_constraint
                                    ),
                                },
                            ],
                            tool_name="submit_lecture_facts",
                            schema=LECTURE_FACT_SCHEMA,
                            temperature=0.1,
                            max_tokens=1400,
                        ),
                        timeout=X2_LECTURE_TIMEOUT_SECONDS,
                    )
                    return {
                        "type": resource_type,
                        "title": str(result.data.get("focus") or topic),
                        "content": render_lecture_facts(
                            topic, result.data, grounded=grounded
                        ),
                        "tags": [topic, "Spark X2事实骨架"],
                        "difficulty": difficulty,
                        "estimated_minutes": 12,
                        "safety_status": "passed" if grounded else "x2_generated",
                        "generation_source": "spark-x-facts",
                        "source_agent": "ResourceAgent-X2",
                    }
                except Exception:
                    return {
                        "type": resource_type,
                        "title": topic,
                        "content": ensure_lecture_markdown(
                            topic, "", grounded=grounded
                        ),
                        "tags": [topic, "X2暂不可用"],
                        "difficulty": difficulty,
                        "estimated_minutes": 8,
                        "safety_status": "review_required",
                        "generation_source": "safe_scaffold",
                        "source_agent": "ResourceAgent-SafeFallback",
                    }
            if not grounded:
                return {
                    "type": resource_type,
                    "title": topic,
                    "content": ensure_lecture_markdown(topic, "", grounded=False),
                    "tags": [topic, "待补充课程依据"],
                    "difficulty": difficulty,
                    "estimated_minutes": 8,
                    "safety_status": "review_required",
                    "generation_source": "safe_scaffold",
                    "source_agent": "ResourceAgent-SafeFallback",
                }
            user_input = f"""请按约定生成讲义：
- 主题：{topic}
- 学生画像：{profile_str}
- 难度：{difficulty}
- 科目与阶段上下文：{context or '无'}

输出必须是可直接渲染的 Markdown 正文，并严格包含全部规定章节。
全文控制在 900-1500 个汉字，写完“本讲小结”后立即结束，禁止输出课程目录。
上下文没有提供事实依据时，不得自行发明公式、定理条件或具体数据。"""
            try:
                result = await asyncio.wait_for(
                    ai_client.chat(
                        system_prompt=self.LECTURE_SYSTEM_PROMPT,
                        user_message=user_input,
                        temperature=0.2,
                        json_mode=False,
                        max_tokens=2200,
                    ),
                    timeout=38,
                )
            except Exception:
                result = ""
            content = ensure_lecture_markdown(topic, result, grounded=grounded)
            return {
                "type": resource_type,
                "title": topic,
                "content": content,
                "tags": [topic],
                "difficulty": difficulty,
                "estimated_minutes": 10,
                "safety_status": "passed" if grounded else "review_required",
                "generation_source": "lite",
                "source_agent": "ResourceAgent-Lite",
            }

        if resource_type == "practice_questions":
            prompt = f"""为“{topic}”生成 3 道互不重复的单选题。
科目与上下文：{context or '未提供'}
每题必须有明确题干、恰好4个选项、答案和解释。答案可写字母或完整选项文本；不得生成学习态度调查题。"""
            try:
                question_client = x2_client_or_none() or ai_client
                result = await asyncio.wait_for(
                    question_client.structured(
                        messages=[
                            {"role": "system", "content": "你是谨慎的出题老师，只依据给定主题和上下文。"},
                            {"role": "user", "content": prompt},
                        ],
                        tool_name="submit_resource_questions",
                        schema=question_set_schema(max_items=3),
                        temperature=0.15,
                        max_tokens=1800,
                    ),
                    timeout=35 if is_advanced_model(question_client) else 38,
                )
                questions = [
                    normalize_question_answer(item)
                    for item in result.data.get("questions") or []
                    if isinstance(item, dict)
                ]
                questions = [
                    item for item in questions
                    if item.get("content")
                    and len(item.get("options") or []) == 4
                    and item.get("correct_answer") in {"A", "B", "C", "D"}
                    and item.get("explanation")
                ][:3]
            except Exception:
                questions = []
            return {
                "type": resource_type,
                "title": f"{topic}练习题",
                "content": questions,
                "tags": [topic],
                "difficulty": difficulty,
                "estimated_minutes": max(5, len(questions) * 3),
                "safety_status": (
                    "passed"
                    if questions and re.search(
                        r"(?:用户导入资料|资料片段|知识库文档|知识库片段|\[分段\s*\d+\])",
                        context or "",
                    )
                    else (
                        "x2_generated"
                        if questions and is_advanced_model(question_client)
                        else "review_required" if questions else "generation_failed"
                    )
                ),
                "generation_source": (
                    getattr(question_client, "model_id", "lite")
                    if is_advanced_model(question_client)
                    else "lite"
                ),
                "source_agent": (
                    "ResourceAgent-X2"
                    if is_advanced_model(question_client)
                    else "ResourceAgent-Lite"
                ),
            }

        prompts = {
            "mind_map": (
                "只输出 Mermaid graph TD 源码，不要代码围栏。至少包含6个节点和5条连线；节点文字简短。",
                900,
            ),
            "reading_material": (
                "只输出可直接渲染的 Markdown 阅读材料，包含## 阅读目标、## 核心内容、## 思考问题；禁止虚构链接或出处。",
                1500,
            ),
            "code_example": (
                "只输出可直接渲染的 Markdown，包含说明、一个完整可运行的代码块、运行结果与常见错误。",
                1800,
            ),
            "animation_script": (
                "只输出可直接渲染的 Markdown 分镜，必须包含3-6个以“### 镜头”开头的镜头，每镜写画面、旁白和教学目的。",
                1500,
            ),
            "presentation_deck": (
                "只输出 JSON 对象：{\"slides\":[{\"title\":\"页标题\",\"subtitle\":\"副标题\",\"bullets\":[\"要点\"],\"note\":\"学习提示\",\"example\":\"示例\"}]}。生成 5-8 页，首页封面、末页总结与资料来源。不要输出 Markdown 或代码围栏。",
                2200,
            ),
        }
        instruction, token_limit = prompts.get(
            resource_type,
            ("只输出可直接渲染的 Markdown 正文，不要 JSON 或元数据。", 1400),
        )
        user_input = f"""主题：{topic}
学生画像：{profile_str}
难度：{difficulty}
上下文：{context or '无'}
{instruction}"""
        content_client = (
            x2_client_or_none()
            if resource_type in {"reading_material", "code_example"}
            else None
        ) or ai_client
        try:
            result = await asyncio.wait_for(
                content_client.chat(
                    system_prompt="你是教育资源作者。严格遵守输出格式，缺少事实依据时保持保守表述。",
                    user_message=user_input,
                    temperature=0.25,
                    max_tokens=token_limit,
                ),
                timeout=35 if is_advanced_model(content_client) else 38,
            )
            content = strip_outer_fence(result)
        except Exception:
            content = ""
        if resource_type == "mind_map" and not re.search(r"^(?:graph|flowchart)\s+(?:TD|LR|TB|RL|BT)\b", content, re.I):
            safe_topic = re.sub(r"[\[\]{}()\"']", "", topic) or "当前主题"
            content = (
                "graph TD\n"
                f"  A[{safe_topic}] --> B[核心定义]\n"
                "  A --> C[成立条件]\n  A --> D[基本方法]\n"
                "  D --> E[典型应用]\n  D --> F[结果检查]\n  C --> G[常见误区]"
            )
        elif resource_type == "reading_material" and "## " not in content:
            content = f"## 阅读目标\n\n理解“{topic}”的核心问题与适用边界。\n\n## 核心内容\n\n{content or '当前未生成可靠正文，请结合课程教材学习。'}\n\n## 思考问题\n\n- 它解决什么问题？\n- 使用时需要满足哪些条件？"
        elif resource_type == "code_example" and "```" not in content:
            content = f"## {topic}\n\n当前未生成通过格式校验的可运行代码，请重新生成或补充具体语言与运行环境。"
        elif resource_type == "animation_script" and len(re.findall(r"^###\s*镜头", content, re.M)) < 3:
            content = f"# {topic}教学分镜\n\n" + "\n\n".join(
                f"### 镜头 {index}\n\n- 画面：展示{topic}的{'问题情境' if index == 1 else '关键步骤' if index == 2 else '结果检查'}。\n- 旁白：引导学生观察并说明依据。\n- 教学目的：{'建立问题意识' if index == 1 else '理解方法' if index == 2 else '检查迁移'}。"
                for index in range(1, 4)
            )
        elif resource_type == "presentation_deck":
            content = normalize_presentation_content(content, topic)
        return {
            "type": resource_type,
            "title": topic,
            "content": content,
            "tags": [topic],
            "difficulty": difficulty,
            "estimated_minutes": 8,
            "safety_status": (
                "passed"
                if content and re.search(
                    r"(?:用户导入资料|资料片段|知识库文档|知识库片段|\[分段\s*\d+\])",
                    context or "",
                )
                else "review_required" if content else "generation_failed"
            ),
            "generation_source": (
                getattr(content_client, "model_id", "lite")
                if is_advanced_model(content_client)
                else "lite"
            ),
            "source_agent": (
                "ResourceAgent-X2"
                if is_advanced_model(content_client)
                else "ResourceAgent-Lite"
            ),
        }

    async def generate_resource_pack(self, subject: str, weak_points: list,
                                     profile: dict) -> list:
        """为薄弱点生成完整资源包（文档+题目+思维导图+代码）"""
        resources = []
        types_to_generate = ["lecture_doc", "mind_map", "practice_questions"]
        for point in weak_points[:3]:
            for rtype in types_to_generate:
                resource = await self.generate(
                    resource_type=rtype,
                    topic=point,
                    profile=profile,
                    context=f"科目:{subject}",
                    difficulty="medium"
                )
                resources.append(resource)
        return resources
