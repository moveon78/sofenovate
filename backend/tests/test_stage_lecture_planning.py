import importlib
import unittest
from types import SimpleNamespace


main = importlib.import_module("main")


class StageLecturePlanningTests(unittest.TestCase):
    def planner(self):
        planner = getattr(main, "plan_stage_lecture_blueprints", None)
        self.assertIsNotNone(planner, "阶段必须能够智能规划 3-6 份讲义")
        return planner

    def objectives(self, count):
        return [
            SimpleNamespace(
                id=index + 1,
                objective_key=f"objective-{index + 1}",
                title=f"知识目标{index + 1}",
                is_prerequisite=index == 0,
                weight=1.0,
            )
            for index in range(count)
        ]

    def test_two_objective_six_hour_stage_plans_four_unique_lectures(self):
        blueprints = self.planner()(
            {
                "name": "基础认知",
                "estimated_hours": 6,
                "goals": ["理解核心概念", "能够完成基础应用"],
            },
            self.objectives(2),
        )

        self.assertEqual(len(blueprints), 4)
        self.assertEqual(len({item["key"] for item in blueprints}), 4)
        self.assertTrue(all(item["objective_ids"] for item in blueprints))
        self.assertTrue(any(len(item["objective_ids"]) > 1 for item in blueprints))

    def test_short_stage_still_has_three_and_complex_stage_caps_at_six(self):
        short = self.planner()(
            {"name": "快速入门", "estimated_hours": 2},
            self.objectives(2),
        )
        complex_pack = self.planner()(
            {"name": "综合实践", "estimated_hours": 12},
            self.objectives(4),
        )

        self.assertEqual(len(short), 3)
        self.assertEqual(len(complex_pack), 6)


if __name__ == "__main__":
    unittest.main()
