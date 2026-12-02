import asyncio
import importlib
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, CourseMaterial, GeneratedResource, LearningPath, Question, StageResourceBinding, User
from mastery_service import bind_resource, ensure_stage_objectives, start_assessment, submit_assessment


main = importlib.import_module("main")


def valid_supplied_questions(objectives, count=8, offset=0):
    supplied = {}
    for objective in objectives:
        supplied[objective.objective_key] = [
            {
                "title": f"{objective.title}知识题 {offset + index + 1}",
                "content": f"关于{objective.title}的客观知识，以下哪项表述正确？（版本 {offset + index + 1}）",
                "question_type": "single_choice",
                "options": ["错误表述一", "正确表述", "错误表述二", "错误表述三"],
                "correct_answer": "B",
                "explanation": f"本题直接检验{objective.title}的知识与应用。",
            }
            for index in range(count)
        ]
    return supplied


def valid_ai_question_items(objectives, count=2, offset=0, question_types=None):
    question_types = question_types or ["single_choice", "true_false", "multiple_choice", "fill_blank"]
    items = []
    for objective in objectives:
        for index in range(count):
            question_type = question_types[index % len(question_types)]
            item = {
                "objective_key": objective.objective_key,
                "objective_title": objective.title,
                "title": f"{objective.title}知识题 {offset + index + 1}",
                "content": f"关于{objective.title}的客观知识题（版本 {offset + index + 1}）",
                "question_type": question_type,
                "difficulty": "medium",
                "options": ["错误一", "正确项", "错误二", "正确项二"],
                "correct_answer": "B",
                "explanation": f"本题直接检验{objective.title}的知识与应用。",
            }
            if question_type == "fill_blank":
                item.update(options=[], correct_answer="核心术语")
            elif question_type == "true_false":
                item.update(options=["正确", "错误"], correct_answer="A")
            elif question_type == "multiple_choice":
                item.update(correct_answer="BD")
            items.append(item)
    return items


class MasteryApiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.x2_patcher = patch.object(main, "x2_client_or_none", return_value=None)
        self.x2_patcher.start()
        self.addCleanup(self.x2_patcher.stop)
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        self.db = sessionmaker(bind=engine)()
        self.user = User(username="api-user", email="api@example.com", hashed_password="x")
        self.db.add(self.user)
        self.db.flush()
        self.path = LearningPath(
            user_id=self.user.id,
            subject="Python",
            title="路径",
            stages=[
                {"name": "阶段一", "topics": ["函数", "参数"]},
                {"name": "阶段二", "topics": ["作用域", "闭包"]},
            ],
            current_stage=1,
        )
        self.db.add(self.path)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    async def test_start_endpoint_denies_future_stage_before_question_generation(self):
        with patch.object(main, "generate_mastery_question_items", new=AsyncMock()) as generate:
            with self.assertRaises(HTTPException) as caught:
                await main.start_stage_assessment(
                    self.path.id,
                    2,
                    {"user_id": self.user.id, "assessment_type": "diagnostic", "idempotency_key": "future"},
                    self.db,
                )

        self.assertEqual(caught.exception.status_code, 403)
        generate.assert_not_awaited()

    async def test_start_endpoint_returns_public_questions_and_due_review_endpoint(self):
        objectives = ensure_stage_objectives(self.db, self.path, 1)
        with patch.object(
            main,
            "generate_mastery_question_items",
            new=AsyncMock(return_value=valid_supplied_questions(objectives)),
        ):
            payload = await main.start_stage_assessment(
                self.path.id,
                1,
                {"user_id": self.user.id, "assessment_type": "diagnostic", "idempotency_key": "public"},
                self.db,
            )

        self.assertEqual(payload["assessment_type"], "diagnostic")
        self.assertNotIn("correct_answer", payload["questions"][0])
        self.assertEqual(await main.get_due_mastery_reviews(self.user.id, self.db), {"reviews": []})

    async def test_diagnostic_uses_subject_question_bank_when_live_generation_is_unavailable(self):
        """A temporary model outage must not make an otherwise usable diagnostic unavailable."""
        for index in range(4):
            self.db.add(Question(
                title=f"Python 题库题 {index + 1}",
                content=f"Python 基础题目 {index + 1}：下列哪项说法正确？",
                question_type="single_choice",
                difficulty="easy",
                subject="Python",
                category="Python基础",
                options=json.dumps(["A. 错误", "B. 正确", "C. 错误", "D. 错误"]),
                correct_answer="B",
                explanation="这是 Python 基础知识的客观题。",
            ))
        self.db.commit()

        unavailable = main.MasteryQuestionGenerationResult(
            {},
            objective_failures={"s1-函数": ["generator_unavailable"], "s1-参数": ["generator_unavailable"]},
        )
        with patch.object(
            main,
            "generate_mastery_question_items",
            new=AsyncMock(return_value=unavailable),
        ):
            payload = await main.start_stage_assessment(
                self.path.id,
                1,
                {"user_id": self.user.id, "assessment_type": "diagnostic", "idempotency_key": "bank-fallback"},
                self.db,
            )

        self.assertEqual(len(payload["questions"]), 4)
        self.assertEqual(
            {item["objective_title"] for item in payload["questions"]},
            {"函数", "参数"},
        )

    async def test_question_generation_timeout_does_not_invent_a_fake_fallback(self):
        objectives = ensure_stage_objectives(self.db, self.path, 1)

        async def never_finishes(*args, **kwargs):
            await asyncio.sleep(1)

        structured = AsyncMock(side_effect=never_finishes)
        with (
            patch.object(main.ai_client, "structured", new=structured),
            patch.object(main, "x2_client_or_none", return_value=None),
            patch.object(main, "MASTERY_AI_TIMEOUT_SECONDS", 0.01),
        ):
            generated = await main.generate_mastery_question_items(
                self.path, objectives, "diagnostic"
            )

        self.assertTrue(all(not items for items in generated.values()))
        self.assertEqual(structured.await_count, len(objectives))
        self.assertEqual(
            {tuple(reasons) for reasons in generated.objective_failures.values()},
            {("generator_timeout",)},
        )

    async def test_delayed_review_generator_supplies_enough_questions_for_two_objectives(self):
        self.path.subject = "英语"
        self.path.stages = [{
            "name": "英语·基础认知",
            "topics": ["英语核心概念", "英语基础方法"],
            "knowledge_objectives": [
                {"id": "english-core", "title": "英语核心概念", "is_prerequisite": True},
                {"id": "english-method", "title": "英语基础方法", "is_prerequisite": False},
            ],
        }]
        self.db.commit()
        objectives = ensure_stage_objectives(self.db, self.path, 1)

        with patch.object(
            main.ai_client,
            "structured",
            new=AsyncMock(return_value=SimpleNamespace(data={
                "questions": valid_ai_question_items(
                    objectives, count=2, question_types=["single_choice", "fill_blank"]
                )
            })),
        ):
            generated = await main.generate_mastery_question_items(
                self.path, objectives, "delayed_review"
            )

        self.assertGreaterEqual(len(generated["english-core"]), 2)
        self.assertGreaterEqual(len(generated["english-method"]), 1)

    async def test_exit_ticket_repairs_a_missing_fill_blank_with_a_valid_objective_question(self):
        objective = ensure_stage_objectives(self.db, self.path, 1)[0]
        first_round = valid_ai_question_items(
            [objective], count=2, question_types=["single_choice", "true_false"]
        )
        repair_round = valid_ai_question_items(
            [objective], count=1, offset=2, question_types=["single_choice"]
        )

        with patch.object(
            main.ai_client,
            "structured",
            new=AsyncMock(side_effect=[
                SimpleNamespace(data={"questions": first_round}),
                SimpleNamespace(data={"questions": repair_round}),
            ]),
        ):
            generated = await main.generate_mastery_question_items(
                self.path, [objective], "exit_ticket"
            )

        self.assertEqual(len(generated[objective.objective_key]), 3)
        self.assertEqual(
            [item["question_type"] for item in generated[objective.objective_key]],
            ["single_choice", "true_false", "single_choice"],
        )

    async def test_stage_gate_generator_keeps_four_objectively_scorable_question_types(self):
        objective = ensure_stage_objectives(self.db, self.path, 1)[0]
        question_types = ["single_choice", "multiple_choice", "fill_blank", "true_false"]
        generated_items = valid_ai_question_items(
            [objective], count=4, question_types=question_types
        )

        with patch.object(
            main.ai_client,
            "structured",
            new=AsyncMock(return_value=SimpleNamespace(data={"questions": generated_items})),
        ):
            generated = await main.generate_mastery_question_items(
                self.path, [objective], "stage_gate"
            )

        self.assertEqual(
            {item["question_type"] for item in generated[objective.objective_key]},
            set(question_types),
        )

    async def test_start_endpoint_repairs_only_missing_objectives_with_dynamic_generation(self):
        path = LearningPath(
            user_id=self.user.id,
            subject="Python",
            title="真实题路径",
            stages=[{
                "name": "函数与模块",
                "topics": ["函数定义", "模块导入和使用"],
                "knowledge_objectives": [
                    {"id": "function-definition", "title": "函数定义", "is_prerequisite": True},
                    {"id": "module-import", "title": "模块导入和使用", "is_prerequisite": True},
                ],
            }],
            current_stage=1,
        )
        self.db.add(path)
        self.db.commit()

        objectives = ensure_stage_objectives(self.db, path, 1)
        first_items = valid_ai_question_items([objectives[0]], count=2)
        repaired_items = valid_ai_question_items([objectives[1]], count=2, offset=2)
        chat = AsyncMock(side_effect=[
            SimpleNamespace(data={"questions": first_items}),
            SimpleNamespace(data={"questions": repaired_items}),
        ])
        with patch.object(main.ai_client, "structured", new=chat):
            payload = await main.start_stage_assessment(
                path.id,
                1,
                {"user_id": self.user.id, "assessment_type": "diagnostic", "idempotency_key": "real-content"},
                self.db,
            )

        self.assertEqual(len(payload["questions"]), 4)
        self.assertEqual(chat.await_count, 2)
        second_prompt = chat.await_args_list[1].kwargs["messages"][-1]["content"]
        self.assertIn("模块导入和使用", second_prompt)
        self.assertNotIn("objective_key=function-definition", second_prompt)

    def test_question_context_uses_current_stage_sources_and_excludes_other_subjects(self):
        objectives = ensure_stage_objectives(self.db, self.path, 1)
        lecture = GeneratedResource(
            user_id=self.user.id,
            resource_type="lecture_doc",
            title="函数定义讲义",
            content="阶段讲义证据：函数通过 def 声明，并可使用 return 返回结果。",
            topic="函数定义",
            subject="Python",
        )
        self.db.add(lecture)
        self.db.flush()
        bind_resource(self.db, self.path, 1, lecture, [objectives[0].id])
        self.db.add_all([
            CourseMaterial(
                user_id=self.user.id,
                subject="Python",
                title="用户导入 Python 资料",
                content="同科资料证据：参数可以按位置或名称绑定。",
            ),
            CourseMaterial(
                user_id=self.user.id,
                subject="化学",
                title="其他学科资料",
                content="绝不能进入当前测验的化学内容。",
            ),
        ])
        self.db.commit()

        context = main.build_mastery_question_context(
            self.db, self.path, 1, objectives
        )

        self.assertIn("阶段讲义证据", context)
        self.assertIn("同科资料证据", context)
        self.assertNotIn("绝不能进入当前测验", context)

    async def test_user_imported_subject_uses_dynamic_context_without_a_subject_template(self):
        path = LearningPath(
            user_id=self.user.id,
            subject="自建·火星土壤学",
            title="用户自建课程",
            stages=[{"name": "颗粒分析", "topics": ["风化颗粒判读"]}],
            current_stage=1,
        )
        self.db.add(path)
        self.db.flush()
        self.db.add(CourseMaterial(
            user_id=self.user.id,
            subject=path.subject,
            title="用户上传的火星样本笔记",
            content="样本证据：粒径分布与磨圆度共同反映搬运过程。",
        ))
        self.db.commit()
        objective = ensure_stage_objectives(self.db, path, 1)[0]
        ai_items = []
        for index, question_type in enumerate(["single_choice", "true_false"]):
            item = {
                "objective_key": objective.objective_key,
                "objective_title": objective.title,
                "title": f"样本判读 {index + 1}",
                "content": f"根据样本证据，案例 {index + 1} 应如何判断？",
                "question_type": question_type,
                "difficulty": "medium",
                "options": ["搬运作用", "温度计读数", "语言语法", "账户设置"],
                "correct_answer": "搬运作用",
                "explanation": "粒径分布和磨圆度是判断搬运过程的直接证据。",
            }
            if question_type == "true_false":
                item.update(options=["正确", "错误"], correct_answer="A")
            ai_items.append(item)
        chat = AsyncMock(return_value=SimpleNamespace(data={"questions": ai_items}))

        with patch.object(main.ai_client, "structured", new=chat):
            context = main.build_mastery_question_context(self.db, path, 1, [objective])
            generated = await main.generate_mastery_question_items(
                path, [objective], "diagnostic", source_context=context
            )

        self.assertEqual(len(generated[objective.objective_key]), 2)
        user_message = chat.await_args.kwargs["messages"][-1]["content"]
        self.assertIn("用户上传的火星样本笔记", user_message)
        self.assertIn("schema", chat.await_args.kwargs)
        self.assertLessEqual(len(user_message), 8000)
        self.assertEqual(
            {item["question_type"] for item in generated[objective.objective_key]},
            {"single_choice", "true_false"},
        )
        self.assertTrue(all(
            item["correct_answer"] == "A" and objective.title in item["title"]
            for item in generated[objective.objective_key]
        ))

    async def test_start_endpoint_returns_retryable_error_when_real_questions_are_insufficient(self):
        path = LearningPath(
            user_id=self.user.id,
            subject="Python",
            title="未知目标路径",
            stages=[{"name": "未知阶段", "topics": ["量子魔法", "时空折叠"]}],
            current_stage=1,
        )
        self.db.add(path)
        self.db.commit()

        with patch.object(main.ai_client, "structured", new=AsyncMock(side_effect=TimeoutError())):
            with self.assertRaises(HTTPException) as caught:
                await main.start_stage_assessment(
                    path.id,
                    1,
                    {"user_id": self.user.id, "assessment_type": "diagnostic", "idempotency_key": "insufficient-real"},
                    self.db,
                )

        self.assertEqual(caught.exception.status_code, 503)
        self.assertEqual(caught.exception.detail["code"], "assessment_questions_unavailable")
        self.assertTrue(caught.exception.detail["retryable"])
        self.assertEqual(caught.exception.detail["reason"], "generator_timeout")
        objective_failures = caught.exception.detail["objective_failures"]
        self.assertEqual(len(objective_failures), 2)
        self.assertEqual(
            {tuple(reasons) for reasons in objective_failures.values()},
            {("generator_timeout",)},
        )

    async def test_start_endpoint_marks_non_list_structured_questions_as_invalid_output(self):
        with patch.object(
            main.ai_client,
            "structured",
            new=AsyncMock(return_value=SimpleNamespace(data={"questions": "not a question list"})),
        ):
            with self.assertRaises(HTTPException) as caught:
                await main.start_stage_assessment(
                    self.path.id,
                    1,
                    {"user_id": self.user.id, "assessment_type": "diagnostic", "idempotency_key": "non-list-output"},
                    self.db,
                )

        self.assertEqual(caught.exception.status_code, 503)
        self.assertEqual(caught.exception.detail["reason"], "generator_invalid_output")
        self.assertTrue(caught.exception.detail["objective_failures"])

    async def test_start_endpoint_marks_wholly_rejected_candidates_as_invalid_output(self):
        with patch.object(
            main.ai_client,
            "structured",
            new=AsyncMock(return_value=SimpleNamespace(data={"questions": [{"content": ""}]})),
        ):
            with self.assertRaises(HTTPException) as caught:
                await main.start_stage_assessment(
                    self.path.id,
                    1,
                    {"user_id": self.user.id, "assessment_type": "diagnostic", "idempotency_key": "invalid-candidates"},
                    self.db,
                )

        self.assertEqual(caught.exception.status_code, 503)
        self.assertEqual(caught.exception.detail["reason"], "generator_invalid_output")
        self.assertTrue(caught.exception.detail["objective_failures"])

    async def test_exit_ticket_confirms_exact_legacy_binding_before_question_generation(self):
        objective = ensure_stage_objectives(self.db, self.path, 1)[0]
        lecture = GeneratedResource(
            user_id=self.user.id,
            resource_type="lecture_doc",
            title=objective.title,
            content="函数知识讲义",
            topic=objective.title,
            subject="Python",
        )
        self.db.add(lecture)
        self.db.flush()
        binding = StageResourceBinding(
            path_id=self.path.id,
            stage_index=1,
            resource_id=lecture.id,
            objective_id=objective.id,
            verification_status="legacy_unverified",
        )
        self.db.add(binding)
        self.db.commit()

        async def generate_from_bound_lecture(
            path, objectives, assessment_type, attempt_number=1, source_context=""
        ):
            self.db.refresh(binding)
            self.assertEqual(binding.verification_status, "explicit")
            self.assertIn("函数知识讲义", source_context)
            return valid_supplied_questions(objectives, count=3)

        with patch.object(
            main,
            "generate_mastery_question_items",
            new=generate_from_bound_lecture,
        ):
            payload = await main.start_stage_assessment(
                self.path.id,
                1,
                {
                    "user_id": self.user.id,
                    "assessment_type": "exit_ticket",
                    "resource_id": lecture.id,
                    "idempotency_key": "legacy-exit-api",
                },
                self.db,
            )

        self.db.refresh(binding)
        self.assertEqual(len(payload["questions"]), 3)
        self.assertEqual(binding.verification_status, "explicit")

    async def test_stage_gate_requires_diagnostic_and_understanding_evidence(self):
        with patch.object(main, "generate_mastery_question_items", new=AsyncMock(return_value={})) as generate:
            with self.assertRaises(HTTPException) as caught:
                await main.start_stage_assessment(
                    self.path.id,
                    1,
                    {"user_id": self.user.id, "assessment_type": "stage_gate", "idempotency_key": "early-gate"},
                    self.db,
                )

        self.assertEqual(caught.exception.status_code, 409)
        generate.assert_not_awaited()

    async def test_delayed_review_requires_due_evidence(self):
        with patch.object(main, "generate_mastery_question_items", new=AsyncMock(return_value={})) as generate:
            with self.assertRaises(HTTPException) as caught:
                await main.start_stage_assessment(
                    self.path.id,
                    1,
                    {"user_id": self.user.id, "assessment_type": "delayed_review", "idempotency_key": "early-review"},
                    self.db,
                )

        self.assertEqual(caught.exception.status_code, 409)
        generate.assert_not_awaited()

    async def test_prepare_timeout_creates_fixed_template_lectures(self):
        objectives = ensure_stage_objectives(self.db, self.path, 1)
        diagnostic = start_assessment(
            self.db,
            self.user.id,
            self.path,
            1,
            "diagnostic",
            "diagnostic-before-prepare",
            supplied_questions=valid_supplied_questions(objectives),
        )
        submit_assessment(
            self.db,
            diagnostic["attempt_id"],
            self.user.id,
            [
                {"question_id": item["id"], "answer": "A", "confidence": "high"}
                for item in diagnostic["questions"]
            ],
        )

        async def never_finishes(*args, **kwargs):
            await asyncio.sleep(1)

        with (
            patch.object(main.orchestrator, "generate_resources", new=never_finishes),
            patch.object(main, "MASTERY_AI_TIMEOUT_SECONDS", 0.01),
        ):
            prepared = await main.prepare_stage_pack(
                self.path.id, 1, {"user_id": self.user.id}, self.db
            )

        self.assertGreaterEqual(len(prepared["generated"]), 3)
        generated_rows = self.db.query(GeneratedResource).filter(
            GeneratedResource.user_id == self.user.id
        ).all()
        self.assertTrue(all("核心概念" in row.content for row in generated_rows))

    async def test_prepare_auto_generates_before_diagnostic_and_is_idempotent(self):
        generated = {
            "title": "自动讲义",
            "content": "与当前阶段知识目标直接相关的讲义内容",
            "tags": ["自动预生成"],
            "difficulty": "medium",
            "estimated_minutes": 15,
        }
        with patch.object(
            main.orchestrator,
            "generate_resources",
            new=AsyncMock(return_value=generated),
        ) as generate:
            first = await main.prepare_stage_pack(
                self.path.id, 1, {"user_id": self.user.id}, self.db
            )
            second = await main.prepare_stage_pack(
                self.path.id, 1, {"user_id": self.user.id}, self.db
            )

        self.assertGreaterEqual(len(first["generated"]), 3)
        self.assertEqual(second["generated"], [])
        self.assertEqual(
            self.db.query(GeneratedResource).filter(
                GeneratedResource.user_id == self.user.id
            ).count(),
            len(first["generated"]),
        )
        self.assertEqual(generate.await_count, len(first["generated"]))

    async def test_concurrent_auto_prepare_creates_only_one_stage_pack(self):
        async def generate_once(*args, **kwargs):
            await asyncio.sleep(0.01)
            return {
                "title": "并发安全讲义",
                "content": "当前阶段知识内容",
                "tags": ["自动预生成"],
                "difficulty": "medium",
                "estimated_minutes": 15,
            }

        with patch.object(
            main.orchestrator,
            "generate_resources",
            new=AsyncMock(side_effect=generate_once),
        ) as generate:
            first, second = await asyncio.gather(
                main.prepare_stage_pack(
                    self.path.id, 1, {"user_id": self.user.id}, self.db
                ),
                main.prepare_stage_pack(
                    self.path.id, 1, {"user_id": self.user.id}, self.db
                ),
            )

        planned = first["lecture_plan"]["planned_count"]
        self.assertEqual(
            self.db.query(GeneratedResource).filter(
                GeneratedResource.user_id == self.user.id
            ).count(),
            planned,
        )
        self.assertEqual(generate.await_count, planned)
        self.assertTrue(first["generated"] or second["generated"])

    async def test_second_failed_exit_creates_at_most_two_remediation_resources(self):
        objective = ensure_stage_objectives(self.db, self.path, 1)[0]
        lecture = GeneratedResource(
            user_id=self.user.id,
            resource_type="lecture_doc",
            title="函数讲义",
            content="内容",
            topic="函数",
            subject="Python",
        )
        self.db.add(lecture)
        self.db.flush()
        bind_resource(self.db, self.path, 1, lecture, [objective.id])
        self.db.commit()

        async def fail_attempt(number):
            started = start_assessment(
                self.db,
                self.user.id,
                self.path,
                1,
                "exit_ticket",
                f"exit-{number}",
                lecture.id,
                supplied_questions=valid_supplied_questions(
                    [objective], count=3, offset=(number - 1) * 3
                ),
            )
            return await main.submit_stage_assessment(
                started["attempt_id"],
                {
                    "user_id": self.user.id,
                    "answers": [{"question_id": q["id"], "answer": "A", "confidence": "low"} for q in started["questions"]],
                },
                self.db,
            )

        generated = {
            "title": "函数补救讲义",
            "content": "补救内容",
            "tags": ["函数"],
            "difficulty": "easy",
            "estimated_minutes": 8,
        }
        with patch.object(main.orchestrator, "generate_resources", new=AsyncMock(return_value=generated)) as generate:
            await fail_attempt(1)
            second = await fail_attempt(2)
            await fail_attempt(3)
            fourth = await fail_attempt(4)

        remedial_count = self.db.query(StageResourceBinding).filter(
            StageResourceBinding.path_id == self.path.id,
            StageResourceBinding.stage_index == 1,
            StageResourceBinding.verification_status == "remedial",
        ).count()
        self.assertIn("remediation_resource", second)
        self.assertNotIn("remediation_resource", fourth)
        self.assertEqual(remedial_count, 2)
        self.assertEqual(generate.await_count, 2)


if __name__ == "__main__":
    unittest.main()
