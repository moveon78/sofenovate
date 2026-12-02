from .base import ai_client
from .contracts import PROFILE_NARRATIVE_SCHEMA
import json
import re

class EvaluatorAgent:
    """学习效果评估Agent — 多维度精准评估"""

    SYSTEM_PROMPT = """你是一位专业的教育评估专家和数据分析师。你的任务是对学生的学习效果进行多维度、精准的评估分析。
你需要从以下维度进行评估：
1. accuracy_score（准确率得分）：基于答题正确率的综合评分(0-100)
2. efficiency_score（效率得分）：基于答题速度和用时合理性的评分(0-100)
3. stability_score（稳定性得分）：成绩波动程度的评分，波动越小越高(0-100)
4. progress_score（进步幅度）：与历史数据对比的进步程度(0-100)
5. coverage_score（知识覆盖度）：知识点掌握的全面性(0-100)

输出格式必须是严格JSON：
{"overall_score":总分(0-100),"dimensions":{"accuracy_score":分数,"efficiency_score":分数,"stability_score":分数,"progress_score":分数,"coverage_score":分数},
"strengths":["优势1","优势2"],"weaknesses_to_address":["需改进1","需改进2"],
"specific_feedback":"具体的个性化反馈建议",
"next_focus_recommendations":["建议下一步重点1","建议下一步重点2"],
"motivational_message":"鼓励性的总结语"}"""

    def _clean_json_text(self, text: str) -> str:
        cleaned = (text or "").strip()
        cleaned = re.sub(r"```(?:json)?", "", cleaned, flags=re.IGNORECASE)
        cleaned = cleaned.replace("```", "")
        cleaned = cleaned.replace("“", '"').replace("”", '"')
        cleaned = cleaned.replace("‘", '"').replace("’", '"')
        cleaned = cleaned.replace("：", ":")
        cleaned = cleaned.replace("\u00a0", " ")
        cleaned = re.sub(r",(\s*[}\]])", r"\1", cleaned)
        return cleaned.strip()

    def _extract_json_payload(self, text: str) -> dict | None:
        cleaned = self._clean_json_text(text)
        candidates = [cleaned]
        match = re.search(r"\{[\s\S]*\}", cleaned)
        if match:
            candidates.insert(0, match.group(0))

        for candidate in candidates:
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                continue
        return None

    def _normalize_result(self, data: dict | None, fallback_text: str = "") -> dict:
        payload = data or {}
        dimensions = payload.get("dimensions")
        if not isinstance(dimensions, dict):
            dimensions = {}

        def number(value, default=0.0):
            try:
                return float(value)
            except Exception:
                return float(default)

        def text(value, default=""):
            if value is None:
                return default
            if isinstance(value, (dict, list)):
                return json.dumps(value, ensure_ascii=False, indent=2)
            return str(value).strip() or default

        def text_list(value):
            if isinstance(value, list):
                return [str(item).strip() for item in value if str(item).strip()]
            if isinstance(value, str) and value.strip():
                return [item.strip("- ").strip() for item in re.split(r"[\n,;；]", value) if item.strip()]
            return []

        normalized = {
            "overall_score": number(payload.get("overall_score"), 0),
            "dimensions": {
                "accuracy_score": number(dimensions.get("accuracy_score"), 0),
                "efficiency_score": number(dimensions.get("efficiency_score"), 0),
                "stability_score": number(dimensions.get("stability_score"), 0),
                "progress_score": number(dimensions.get("progress_score"), 0),
                "coverage_score": number(dimensions.get("coverage_score"), 0),
            },
            "strengths": text_list(payload.get("strengths")),
            "weaknesses_to_address": text_list(payload.get("weaknesses_to_address")),
            "specific_feedback": text(payload.get("specific_feedback"), text(fallback_text)),
            "next_focus_recommendations": text_list(payload.get("next_focus_recommendations")),
            "motivational_message": text(payload.get("motivational_message"), "继续努力！")
        }

        if normalized["overall_score"] <= 0:
            dim_values = list(normalized["dimensions"].values())
            if any(score > 0 for score in dim_values):
                normalized["overall_score"] = round(sum(dim_values) / len(dim_values), 1)

        return normalized

    async def evaluate(self, practice_history: list, profile: dict,
                       subject: str = None) -> dict:
        records = [item for item in (practice_history or []) if isinstance(item, dict)]
        if subject:
            records = [
                item for item in records
                if not item.get("subject") or str(item.get("subject")) == subject
            ]
        total = len(records)
        correct = sum(1 for item in records if bool(item.get("is_correct")))
        grouped: dict[str, dict] = {}
        for item in records:
            key = str(item.get("subject") or subject or "综合")
            bucket = grouped.setdefault(key, {"total": 0, "correct": 0, "accuracy": 0})
            bucket["total"] += 1
            bucket["correct"] += int(bool(item.get("is_correct")))
        for bucket in grouped.values():
            bucket["accuracy"] = round(100 * bucket["correct"] / bucket["total"], 1)
        quick = self.quick_evaluate(
            {
                "total_questions": total,
                "correct_count": correct,
                "subject_stats": grouped,
            }
        )
        ground_truth = {
            "total_questions": total,
            "correct_count": correct,
            "accuracy_percent": round(100 * correct / total, 1) if total else 0,
            "subject_stats": grouped,
        }
        profile_str = json.dumps(profile, ensure_ascii=False) if profile else "{}"
        user_input = f"""请对以下学生学习数据进行综合评估：
- 系统已计算的事实统计（不得改写数字）：{json.dumps(ground_truth, ensure_ascii=False)}
- 学生画像：{profile_str}
- {'评估科目：' + subject if subject else '全科评估'}

只基于这些数字写反馈，不得声称未提供的具体知识点“表现出色”或“已经掌握”。"""
        narrative = {}
        try:
            result = await ai_client.structured(
                messages=[
                    {
                        "role": "system",
                        "content": "你只负责把系统统计转成克制、可执行的学习反馈，不计算或猜测分数。",
                    },
                    {"role": "user", "content": user_input},
                ],
                tool_name="submit_evaluation_narrative",
                schema=PROFILE_NARRATIVE_SCHEMA,
                temperature=0.15,
                max_tokens=1100,
            )
            narrative = result.data
        except Exception:
            narrative = {}

        merged = {**quick, **narrative}
        merged["overall_score"] = quick["overall_score"]
        merged["dimensions"] = quick["dimensions"]
        accuracy = ground_truth["accuracy_percent"]
        if total == 0:
            merged["strengths"] = ["尚无足够练习证据"]
            merged["weaknesses_to_address"] = ["先完成一组练习以建立评估依据"]
        elif accuracy < 70:
            merged["strengths"] = [f"已完成 {total} 道练习并留下可分析记录"]
            merged["weaknesses_to_address"] = [f"当前正确率为 {accuracy:.1f}%，需要继续巩固"]
        merged.setdefault("specific_feedback", quick["specific_feedback"])
        merged.setdefault("next_focus_recommendations", [])
        merged.setdefault("motivational_message", "继续努力！")
        return self._normalize_result(merged)

    def quick_evaluate(self, stats: dict) -> dict:
        """快速统计评估（不调用AI，用于实时反馈）"""
        total = stats.get("total_questions", 0)
        correct = stats.get("correct_count", 0)
        accuracy = (correct / total * 100) if total > 0 else 0
        subject_stats = stats.get("subject_stats", {})

        subjects_count = len(subject_stats)
        avg_subject_accuracy = 0
        if subjects_count > 0:
            avg_subject_accuracy = sum(s.get("accuracy", 0) for s in subject_stats.values()) / subjects_count

        overall = accuracy * 0.5 + min(avg_subject_accuracy, 100) * 0.3 + (min(total, 50) / 50 * 100) * 0.2

        return {
            "overall_score": round(overall, 1),
            "dimensions": {
                "accuracy_score": round(accuracy, 1),
                "efficiency_score": round(min(total * 2, 100), 1),
                "stability_score": round(max(60, 100 - abs(accuracy - avg_subject_accuracy)), 1),
                "progress_score": 50.0,
                "coverage_score": round(subjects_count * 20, 1)
            },
            "strengths": ["持续练习中"] if total > 5 else ["刚开始学习之旅"],
            "weaknesses_to_address": [] if accuracy > 70 else ["需要加强练习"],
            "specific_feedback": f"已完成{total}道题，正确率{accuracy:.1f}%",
            "next_focus_recommendations": [],
            "motivational_message": "每一步进步都值得肯定！"
        }
