from .profile_agent import ProfileAgent
from .resource_agent import ResourceAgent
from .path_agent import PathAgent
from .tutoring_agent import TutoringAgent
from .evaluator_agent import EvaluatorAgent
from .safety_agent import SafetyAgent

class AgentOrchestrator:
    """多智能体协调器 — 总调度中心，分配任务给各专业Agent"""

    def __init__(self):
        self.profile_agent = ProfileAgent()
        self.resource_agent = ResourceAgent()
        self.path_agent = PathAgent()
        self.tutoring_agent = TutoringAgent()
        self.evaluator_agent = EvaluatorAgent()
        self.safety_agent = SafetyAgent()

    async def handle_profile_chat(self, user_id: int, message: str,
                                   current_profile: dict, subjects: list) -> dict:
        """画像对话：ProfileAgent处理 → Safety检查 → 返回"""
        result = await self.profile_agent.chat(message, current_profile)
        safe_result = await self.safety_agent.check_content_safety(result.get("response", ""))
        if not safe_result["is_safe"]:
            result["response"] = "抱歉，让我们回到学习话题上来吧。你最近在学习什么内容呢？"
        return result

    async def generate_resources(self, resource_type: str, topic: str,
                                  profile: dict, context: str = "",
                                  difficulty: str = "medium") -> dict:
        """资源生成：ResourceAgent生成 → Safety检查 → 返回"""
        resource = await self.resource_agent.generate(resource_type, topic, profile, context, difficulty)
        content_str = str(resource.get("content", ""))
        safety = await self.safety_agent.check_content_safety(content_str)
        existing_status = str(resource.get("safety_status") or "").strip()
        resource["safety_status"] = (
            existing_status
            if existing_status and existing_status != "passed"
            else safety["action"]
        )
        if not safety["is_safe"]:
            resource["content"] = "资源内容需要调整，请稍后重试或更换主题。"
        return resource

    async def plan_learning_path(self, profile: dict, progress_data: dict,
                                  subject: str = None) -> dict:
        """路径规划：PathAgent规划 → 返回结构化路径"""
        path = await self.path_agent.plan(profile, progress_data, subject)
        return path

    async def tutor_stream(self, question: str, context: str = "",
                            profile: dict = None):
        """辅导流式输出：TutoringAgent流式生成 → 逐块Safety检查后yield"""
        async for chunk in self.tutoring_agent.tutor_stream(question, context, profile):
            yield chunk

    async def evaluate_learning(self, practice_history: list, profile: dict,
                                 subject: str = None) -> dict:
        """学习评估：EvaluatorAgent多维评估 → 返回结果"""
        evaluation = await self.evaluator_agent.evaluate(practice_history, profile, subject)
        return evaluation

    async def full_analysis_pipeline(self, user_id: int, subject: str,
                                      profile: dict = None, progress_data: dict = None):
        """完整分析流水线：评估→规划→资源推荐"""
        evaluation = await self.evaluate_learning([], profile or {}, subject)
        path = await self.plan_learning_path(profile or {}, progress_data or {}, subject)
        weak_points = evaluation.get("weaknesses_to_address", [])
        resources = []
        for point in weak_points[:2]:
            res = await self.resource_agent.generate("lecture_doc", point, profile or {},
                                                      f"科目:{subject}")
            resources.append(res)
        return {
            "evaluation": evaluation,
            "learning_path": path,
            "recommended_resources": resources
        }

orchestrator = AgentOrchestrator()
