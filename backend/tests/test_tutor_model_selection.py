import asyncio

import pytest
from fastapi.testclient import TestClient

from agents.base import resolve_ai_model
from agents.tutoring_agent import TutoringAgent
from knowledge.config import XfyunSettings
from knowledge.errors import KnowledgeConfigurationError
from knowledge.errors import XfyunTransientError


def settings(*, lite_password="lite-password", x2_password="x2-password"):
    return XfyunSettings(
        chatdoc_app_id="app",
        chatdoc_secret="secret",
        chatdoc_base_url="https://chatdoc.test",
        spark_api_password=x2_password,
        spark_base_url="https://spark.test/x2",
        spark_model="lite",
        spark_lite_api_password=lite_password,
        spark_lite_base_url="https://spark.test/v1",
        spark_flash_api_password=x2_password,
        spark_flash_base_url="https://spark.test/agent/v1",
        spark_default_model="lite",
    )


def test_tutor_model_resolution_defaults_to_lite_and_preserves_explicit_x2():
    configured = settings()

    assert resolve_ai_model(configured) == "lite"
    assert resolve_ai_model(configured, "lite") == "lite"
    assert resolve_ai_model(configured, "spark-x") == "spark-x"
    assert resolve_ai_model(configured, "spark-x-flash") == "spark-x-flash"


def test_tutor_model_resolution_rejects_unknown_or_unconfigured_models():
    with pytest.raises(KnowledgeConfigurationError):
        resolve_ai_model(settings(), "unknown")

    with pytest.raises(KnowledgeConfigurationError):
        resolve_ai_model(settings(lite_password=""), "lite")


def test_tutor_stream_uses_request_scoped_client():
    calls = []

    class FakeLiteClient:
        async def chat_stream(self, system_prompt, user_message, **kwargs):
            calls.append((system_prompt, user_message, kwargs))
            yield "Lite回答"

    async def scenario():
        agent = TutoringAgent()
        return [
            chunk
            async for chunk in agent.tutor_stream(
                "什么是子网掩码？",
                "计算机网络",
                {"level": "beginner"},
                history=[
                    {"role": "user", "content": "我还是没懂 CIDR"},
                    {"role": "assistant", "content": "我们换个二进制例子。"},
                ],
                client=FakeLiteClient(),
            )
        ]

    assert asyncio.run(scenario()) == ["Lite回答"]
    assert len(calls) == 1
    assert "什么是子网掩码" in calls[0][1]
    assert "我还是没懂 CIDR" in calls[0][1]
    assert calls[0][2]["max_tokens"] == 2200


def test_stream_heartbeat_keeps_slow_first_token_connection_alive():
    from main import iter_with_heartbeat

    async def slow_stream():
        await asyncio.sleep(0.01)
        yield "回答"

    async def scenario():
        return [item async for item in iter_with_heartbeat(slow_stream(), interval=0.001)]

    items = asyncio.run(scenario())
    assert None in items
    assert items[-1] == "回答"


def test_tutor_endpoint_serializes_provider_failure_as_retryable_sse(monkeypatch, authenticated_client):
    import main

    class BrokenClient:
        async def chat_stream(self, *args, **kwargs):
            raise XfyunTransientError("provider busy", code=10007)
            yield "unreachable"

    async def no_context(*args, **kwargs):
        return [], ""

    monkeypatch.setattr(main, "get_ai_client", lambda model=None: BrokenClient())
    monkeypatch.setattr(main, "retrieve_learning_context", no_context)
    monkeypatch.setattr(main, "add_workflow_log", lambda *args, **kwargs: None)

    response = authenticated_client.post(
        "/api/tutor/stream",
        json={"question": "测试", "processing_model": "lite"},
    )

    assert response.status_code == 200
    assert '"retryable": true' in response.text
    assert '"code": 10007' in response.text
    assert "data: [DONE]" in response.text


def test_tutor_hybrid_reports_the_actual_routed_model(monkeypatch, authenticated_client):
    import main

    calls = []

    class FakeClient:
        def __init__(self, model_id):
            self.model_id = model_id

        async def chat_stream(self, *args, **kwargs):
            yield "回答"

    async def no_context(*args, **kwargs):
        return [], ""

    monkeypatch.setattr(main, "retrieve_learning_context", no_context)
    monkeypatch.setattr(main, "add_workflow_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        main,
        "should_use_x2_for_tutor",
        lambda question, **kwargs: "证明" in question,
    )
    monkeypatch.setattr(main, "advanced_model_id_or_none", lambda: "spark-x-flash")

    def client_for(model=None):
        calls.append(model)
        return FakeClient(model or "lite")

    monkeypatch.setattr(main, "get_ai_client", client_for)

    response = authenticated_client.post(
        "/api/tutor/stream",
        json={"question": "请证明这个结论", "processing_model": "hybrid"},
    )

    assert response.status_code == 200
    assert calls == ["spark-x-flash"]
    assert '"processing_model": "spark-x-flash"' in response.text
    assert '"routing_mode": "hybrid"' in response.text
