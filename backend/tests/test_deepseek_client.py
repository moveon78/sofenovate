import asyncio
import json

import httpx

from knowledge.clients.deepseek import DeepSeekClient
from knowledge.config import XfyunSettings


def settings(**overrides):
    values = dict(
        chatdoc_app_id="",
        chatdoc_secret="",
        chatdoc_base_url="https://chatdoc.test",
        spark_api_password="",
        spark_base_url="https://spark.test/x2",
        spark_model="lite",
        deepseek_api_key="test-deepseek-key",
        deepseek_base_url="https://api.deepseek.com",
        deepseek_model="deepseek-flash",
    )
    values.update(overrides)
    return XfyunSettings(**values)


def test_deepseek_completion_uses_official_endpoint_model_and_bearer_key():
    captured = {}

    def handler(request):
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers.get("Authorization")
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "choices": [{"message": {"role": "assistant", "content": "DeepSeek 已连接"}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 5, "total_tokens": 17},
            },
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = DeepSeekClient(settings(), http, retry_delays=())
            return await client.complete(
                [{"role": "user", "content": "返回连接成功"}], max_tokens=128
            )

    result = asyncio.run(run())
    assert captured["url"] == "https://api.deepseek.com/chat/completions"
    assert captured["authorization"] == "Bearer test-deepseek-key"
    assert captured["body"]["model"] == "deepseek-flash"
    assert captured["body"]["thinking"] == {"type": "disabled"}
    assert result.content == "DeepSeek 已连接"
    assert result.usage.total_tokens == 17


def test_deepseek_streaming_returns_incremental_content():
    captured = {}

    def handler(request):
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            text=(
                'data: {"choices":[{"delta":{"content":"DeepSeek"}}]}\n\n'
                'data: {"choices":[{"delta":{"content":" 流式回答"}}]}\n\n'
                'data: [DONE]\n\n'
            ),
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = DeepSeekClient(settings(), http, retry_delays=())
            return [
                chunk
                async for chunk in client.chat_stream("你是助教", "解释一下", max_tokens=128)
            ]

    chunks = asyncio.run(run())
    assert captured["url"] == "https://api.deepseek.com/chat/completions"
    assert captured["body"]["stream"] is True
    assert chunks == ["DeepSeek", " 流式回答"]


def test_deepseek_structured_output_uses_json_mode_and_validates_schema():
    captured = {}

    def handler(request):
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-json",
                "choices": [{"message": {"role": "assistant", "content": '{"answer":"ok"}'}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
            },
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = DeepSeekClient(settings(), http, retry_delays=())
            return await client.structured(
                messages=[{"role": "user", "content": "给出 answer 字段"}],
                tool_name="submit_answer",
                schema={
                    "type": "object",
                    "properties": {"answer": {"type": "string"}},
                    "required": ["answer"],
                },
            )

    result = asyncio.run(run())
    assert captured["body"]["response_format"] == {"type": "json_object"}
    assert result.data == {"answer": "ok"}
    assert result.usage.total_tokens == 14
