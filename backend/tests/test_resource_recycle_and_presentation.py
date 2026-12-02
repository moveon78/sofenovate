import importlib
import asyncio
import os
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, GeneratedResource, User


main = importlib.import_module("main")


class ResourceRecycleAndPresentationTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        self.db = sessionmaker(bind=engine)()
        self.user = User(username="resource-user", email="resource@example.com", hashed_password="x")
        self.db.add(self.user)
        self.db.flush()
        self.resource = GeneratedResource(
            user_id=self.user.id,
            resource_type="presentation_deck",
            title="函数课件",
            topic="函数",
            content="{}",
        )
        self.db.add(self.resource)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_delete_moves_resource_to_recycle_bin_then_restore_and_purge(self):
        deleted = main.delete_resource(self.resource.id, self.user.id, self.db)
        self.assertEqual(deleted["message"], "资源已移入回收站")
        self.assertEqual(main.get_user_resources(self.user.id, db=self.db)["resources"], [])

        trash = main.get_resource_trash(self.user.id, self.db)
        self.assertEqual([item["id"] for item in trash["resources"]], [self.resource.id])

        restored = main.restore_resource(self.resource.id, {"user_id": self.user.id}, self.db)
        self.assertEqual(restored["message"], "资源已恢复")
        self.assertEqual(main.get_user_resources(self.user.id, db=self.db)["resources"][0]["id"], self.resource.id)

        main.delete_resource(self.resource.id, self.user.id, self.db)
        main.purge_resource(self.resource.id, self.user.id, self.db)
        self.assertIsNone(self.db.get(GeneratedResource, self.resource.id))

    def test_presentation_payload_returns_safe_slide_structure(self):
        payload = main._presentation_payload(
            '{"slides":[{"title":"函数定义","bullets":["输入", "输出"]}]}',
            "函数课件",
            "函数",
            "dark",
        )
        self.assertEqual(payload["template"], "dark")
        self.assertGreaterEqual(len(payload["slides"]), 3)
        self.assertEqual(payload["slides"][0]["title"], "函数定义")
        self.assertTrue(all(isinstance(slide["bullets"], list) for slide in payload["slides"]))

    def test_presentation_exporter_writes_a_downloadable_pptx(self):
        payload = main._presentation_payload(
            {"slides": [{"title": "函数定义", "bullets": ["输入", "输出"]}]},
            "函数课件",
            "函数",
            "mint",
        )
        relative = main._export_resource_presentation(payload, self.user.id, self.resource.id)
        target = Path(main.__file__).with_name("uploads") / relative
        try:
            self.assertTrue(target.exists())
            self.assertGreater(target.stat().st_size, 1024)
        finally:
            target.unlink(missing_ok=True)

    def test_xfyun_presentation_api_polls_then_saves_its_pptx_response(self):
        received = {}

        class JsonResponse:
            headers = {"content-type": "application/json"}

            def __init__(self, data):
                self.data = data

            def json(self):
                return self.data

            def raise_for_status(self):
                return None

        class BinaryResponse:
            headers = {"content-type": "application/vnd.openxmlformats-officedocument.presentationml.presentation"}
            content = b"PK" + b"provider-pptx" * 120

            def raise_for_status(self):
                return None

        class Client:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def post(self, url, *, json, headers):
                received.update(url=url, json=json, headers=headers)
                return JsonResponse({"flag": True, "code": 0, "data": {"sid": "ppt-task-1"}})

            async def get(self, url, *, params=None, headers=None):
                if url.endswith("/api/ppt/v2/progress"):
                    received["progress"] = {"params": params, "headers": headers}
                    return JsonResponse({
                        "flag": True,
                        "code": 0,
                        "data": {"pptStatus": "done", "pptUrl": "https://files.example.test/ppt-task-1.pptx"},
                    })
                received["download"] = {"url": url, "headers": headers}
                return BinaryResponse()

        async def export():
            with (
                patch.dict(os.environ, {
                    "XFYUN_PPT_APP_ID": "test-app-id",
                    "XFYUN_PPT_SECRET": "test-secret",
                    "XFYUN_PPT_TEMPLATE_ID": "template-1",
                }),
                patch.object(main.httpx, "AsyncClient", return_value=Client()),
            ):
                return await main._export_resource_presentation_with_provider(
                    {"title": "函数课件", "topic": "函数", "template": "mint", "slides": []},
                    self.user.id,
                    self.resource.id,
                )

        relative = asyncio.run(export())
        target = Path(main.__file__).with_name("uploads") / relative
        try:
            self.assertTrue(target.exists())
            self.assertEqual(received["url"], "https://zwapi.xfyun.cn/api/ppt/v2/createPptByOutline")
            self.assertEqual(received["headers"]["appId"], "test-app-id")
            self.assertTrue(received["headers"]["signature"])
            self.assertEqual(received["json"]["templateId"], "template-1")
            self.assertEqual(received["json"]["outline"]["title"], "函数课件")
            self.assertEqual(received["progress"]["params"]["sid"], "ppt-task-1")
            self.assertEqual(received["download"]["url"], "https://files.example.test/ppt-task-1.pptx")
        finally:
            target.unlink(missing_ok=True)

    def test_presentation_api_configuration_is_listed_in_env_example(self):
        example = Path(main.__file__).with_name(".env.example").read_text(encoding="utf-8")
        for key in ["XFYUN_PPT_APP_ID", "XFYUN_PPT_SECRET", "XFYUN_PPT_BASE_URL", "XFYUN_PPT_TEMPLATE_ID"]:
            self.assertIn(key, example)

    def test_presentation_generation_uses_requested_learning_duration(self):
        generation_context = {
            "subject": "Python",
            "topic_options": ["Python核心概念"],
            "question_bank": {"scope": "official", "id": None, "label": "官方题库"},
            "current_stage": {"topics": ["Python核心概念"]},
            "source_path": "Python学习路径 / Python基础认知",
        }
        generated_resource = {
            "title": "Python核心概念学习课件",
            "content": '{"slides":[{"title":"Python核心概念","bullets":["变量"]}]}',
            "tags": ["Python"],
            "estimated_minutes": 5,
            "safety_status": "passed",
            "source_agent": "ResourceAgent-presentation_deck",
        }

        async def generate():
            with (
                patch.object(main, "build_resource_generation_context", return_value=generation_context),
                patch.object(main, "retrieve_learning_context", new=AsyncMock(return_value=([], ""))),
                patch.object(main.orchestrator, "generate_resources", new=AsyncMock(return_value=generated_resource)),
                patch.object(main, "_export_resource_presentation_with_provider", new=AsyncMock(return_value="resources/1/resource_1.pptx")),
            ):
                return await main.generate_resource({
                    "resource_type": "presentation_deck",
                    "topic": "Python核心概念",
                    "user_id": self.user.id,
                    "difficulty": "medium",
                    "expected_minutes": 15,
                    "subject": "Python",
                    "presentation_template": "thin_green",
                    "question_bank_scope": "official",
                }, self.db)

        response = asyncio.run(generate())
        saved = self.db.get(GeneratedResource, response["id"])
        self.assertEqual(saved.estimated_minutes, 15)
        self.assertEqual(saved.generation_params["expected_minutes"], 15)
