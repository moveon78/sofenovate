from .base import ai_client
from .contracts import PATH_SCHEMA
import asyncio
import json
import re


PATH_AI_TIMEOUT_SECONDS = 45


class PathAgent:
    """个性化学习路径规划和资源推送Agent"""

    SYSTEM_PROMPT = """你是一位专业的学习路径规划师和教育数据分析师。你的任务是基于学生的画像、学习进度和知识掌握情况，科学规划个性化学习路径。
你需要考虑：
1. 知识点之间的依赖关系和先后顺序
2. 学生当前的知识基础和薄弱环节
3. 学生的认知风格和学习节奏偏好
4. 学习目标（考试/兴趣/职业）
5. 已有练习数据的正确率和时间分布

输出格式必须是严格JSON：
{"path_id":"路径标识","title":"路径名称","description":"路径描述","stages":[
  {"stage":1,"name":"阶段名","goals":["目标1","目标2"],"topics":["知识点1","知识点2"],
   "knowledge_objectives":[
     {"id":"稳定英文或拼音标识","title":"可测知识目标","is_prerequisite":true,"weight":1.0},
     {"id":"稳定英文或拼音标识2","title":"拓展知识目标","is_prerequisite":false,"weight":1.0}
   ],
   "resources":["推荐资源1","推荐资源2"],"estimated_hours":数字,"prerequisites":["前置要求"],
   "completion":{
     "required_lectures":4,
     "required_practice":8,
     "min_accuracy":0.8,
     "lecture_topics":["讲义要覆盖的知识点1","知识点2"],
     "pass_score":80,
     "summary":"完成诊断与讲义小测，并通过8题阶段测验且正确率≥80%"
   },
   "assessment_blueprint":{"diagnostic_per_objective":2,"exit_ticket_questions":3,"stage_gate_questions":8,"delayed_review_questions":4}
  }
],"total_estimated_hours":总时长,"adaptation_rules":{"accelerate":["加速条件"],"decelerate":["减速条件"],"review":["复习触发条件"]}}
要求：
1. 每个阶段给出 2-4 个 knowledge_objectives，ID 在同一路径中稳定唯一；至少一个目标标记为关键前置。
2. 系统应按知识目标数量、关键前置与预计时长智能规划 3-6 份核心讲义，并在阶段开始时自动预生成；诊断通过可跳过学习但不要求用户手动生成。
3. 每份讲义固定 3 道出门题；阶段测验必须为 8-12 题且最低正确率为 0.8。
4. 非关键目标不足可进入回补队列，关键前置目标未达到 2/3 时不得通过阶段测验。
5. lecture_topics 必须覆盖 knowledge_objectives，数量与 required_lectures 一致。"""

    @staticmethod
    def build_fallback_path(subject: str = None) -> dict:
        """Build a complete local path when the AI provider is unavailable."""
        subject_name = str(subject or "综合").strip() or "综合"
        stage_templates = [
            ("基础认知", "核心概念", "基础方法"),
            ("方法训练", "典型方法", "规范应用"),
            ("综合应用", "问题分析", "综合实践"),
            ("巩固提升", "知识整合", "迁移提升"),
        ]
        stages = []
        for stage_number, (stage_name, core_topic, applied_topic) in enumerate(
            stage_templates, start=1
        ):
            objectives = [
                {
                    "id": f"s{stage_number}-core",
                    "title": f"{subject_name}{core_topic}",
                    "is_prerequisite": True,
                    "weight": 1.0,
                },
                {
                    "id": f"s{stage_number}-application",
                    "title": f"{subject_name}{applied_topic}",
                    "is_prerequisite": False,
                    "weight": 1.0,
                },
            ]
            objective_topics = [
                item["title"] for item in objectives
            ]
            lecture_topics = objective_topics + [
                f"{subject_name}{stage_name}综合应用",
                f"{subject_name}{stage_name}典型案例",
            ]
            stages.append({
                "stage": stage_number,
                "name": f"{subject_name}·{stage_name}",
                "goals": [
                    f"理解{objective_topics[0]}",
                    f"能够运用{objective_topics[1]}解决问题",
                ],
                "topics": objective_topics,
                "knowledge_objectives": objectives,
                "resources": [
                    f"{topic}讲义" for topic in lecture_topics
                ],
                "estimated_hours": 6,
                "prerequisites": (
                    ["具备基本学习能力"]
                    if stage_number == 1
                    else [f"完成第{stage_number - 1}阶段"]
                ),
                "completion": {
                    "required_lectures": 4,
                    "required_practice": 8,
                    "min_accuracy": 0.8,
                    "lecture_topics": lecture_topics,
                    "pass_score": 80,
                    "summary": "完成讲义出门题，并通过8题阶段测验且正确率不低于80%",
                },
                "assessment_blueprint": {
                    "diagnostic_per_objective": 2,
                    "exit_ticket_questions": 3,
                    "stage_gate_questions": 8,
                    "delayed_review_questions": 4,
                },
            })

        return {
            "path_id": f"path_{subject_name}",
            "subject": subject_name,
            "title": f"{subject_name}学习路径",
            "description": "已使用本地课程模板生成可立即开始的学习路径。",
            "stages": stages,
            "total_estimated_hours": sum(
                stage["estimated_hours"] for stage in stages
            ),
            "adaptation_rules": {
                "accelerate": ["阶段测验达到90%可提前进入下一阶段"],
                "decelerate": ["关键前置知识未掌握时安排补救学习"],
                "review": ["延迟复测未通过时进入复习队列"],
            },
            "generation_source": "fallback",
            "warning": "AI 路径规划暂不可用，当前为系统生成的可靠学习路径。",
        }

    async def plan(self, profile: dict, progress_data: dict,
                   subject: str = None) -> dict:
        profile_str = json.dumps(profile, ensure_ascii=False) if profile else "{}"
        progress_str = json.dumps(progress_data, ensure_ascii=False) if progress_data else "{}"
        user_input = f"""请为以下学生规划个性化学习路径：
- 学生画像：{profile_str}
- 学习进度数据：{progress_str}
- {'聚焦科目：' + subject if subject else '全科规划'}
请生成包含3-5个阶段的详细学习路径。每个阶段必须包含：
1) 目标 goals 2) 知识点 topics 3) 推荐资源 resources 4) 预计时长
5) knowledge_objectives 与 completion 完成指标 6) assessment_blueprint 测验蓝图
路径 title 必须包含具体科目名称，禁止输出“路径名称”“路径标题”“学习路径”等占位词。
        让学生清楚「哪些目标可诊断跳过、哪些是关键前置、需要完成哪些掌握证据才算过关」。"""
        try:
            result = await asyncio.wait_for(
                ai_client.structured(
                    messages=[
                        {"role": "system", "content": self.SYSTEM_PROMPT},
                        {"role": "user", "content": user_input},
                    ],
                    tool_name="submit_learning_path",
                    schema=PATH_SCHEMA,
                    temperature=0.2,
                    max_tokens=2400,
                ),
                timeout=PATH_AI_TIMEOUT_SECONDS,
            )
            parsed = result.data
            stages = parsed.get("stages") if isinstance(parsed, dict) else None
            if isinstance(stages, list) and 3 <= len(stages) <= 6 and all(
                isinstance(stage, dict)
                and stage.get("name")
                and isinstance(stage.get("topics"), list)
                and stage.get("topics")
                for stage in stages
            ):
                parsed["subject"] = subject or parsed.get("subject")
                parsed["total_estimated_hours"] = sum(
                    float(stage.get("estimated_hours") or 0) for stage in stages
                )
                return parsed
        except Exception:
            pass
        return self.build_fallback_path(subject)

    async def adapt_path(self, current_path: dict, performance_event: dict) -> dict:
        """根据学习表现事件动态调整路径"""
        path_str = json.dumps(current_path, ensure_ascii=False)
        event_str = json.dumps(performance_event, ensure_ascii=False)
        user_input = f"""当前学习路径：{path_str}
最新学习表现事件：{event_str}
请根据这个表现事件判断是否需要调整路径（加速/减速/回溯/保持），返回调整后的路径。"""
        try:
            result = await ai_client.structured(
                messages=[
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": user_input},
                ],
                tool_name="submit_adjusted_learning_path",
                schema=PATH_SCHEMA,
                temperature=0.15,
                max_tokens=2400,
            )
            if isinstance(result.data.get("stages"), list) and result.data["stages"]:
                return result.data
        except Exception:
            pass
        return current_path
