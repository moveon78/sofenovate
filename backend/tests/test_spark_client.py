import asyncio
import json

import httpx
import pytest

from knowledge.clients.spark import XfyunSparkClient
from knowledge.config import XfyunSettings
from knowledge.errors import XfyunAPIError, XfyunAuthorizationError, XfyunTransientError


DOCUMENT_ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "concepts": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "concepts"],
}


def settings() -> XfyunSettings:
    return XfyunSettings(
        chatdoc_app_id="app",
        chatdoc_secret="secret",
        chatdoc_base_url="https://chatdoc.test",
        spark_api_password="spark-password-value",
        spark_base_url="https://spark.test/x2",
        spark_model="spark-x",
        spark_lite_api_password="lite-password-value",
        spark_lite_base_url="https://spark.test/v1",
        spark_flash_api_password="flash-password-value",
        spark_flash_base_url="https://spark.test/agent/v1",
    )


def run(awaitable):
    return asyncio.run(awaitable)


def spark_tool_response(arguments, total_tokens=42):
    return {
        "code": 0,
        "message": "Success",
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "reasoning_content": "private chain",
                    "content": "",
                    "tool_calls": [
                        {
                            "type": "function",
                            "function": {
                                "name": "submit_document_analysis",
                                "arguments": arguments,
                            },
                        }
                    ],
                }
            }
        ],
        "usage": {
            "prompt_tokens": 12,
            "completion_tokens": total_tokens - 12,
            "total_tokens": total_tokens,
        },
    }


def test_structured_call_forces_function_schema_and_tracks_usage():
    requests = []

    def handler(request: httpx.Request):
        requests.append(request)
        return httpx.Response(
            200,
            json=spark_tool_response(json.dumps({"title": "树", "concepts": []})),
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, retry_delays=())
            return await client.structured(
                messages=[{"role": "user", "content": "分析"}],
                tool_name="submit_document_analysis",
                schema=DOCUMENT_ANALYSIS_SCHEMA,
                thinking="disabled",
                max_tokens=1800,
            )

    result = run(scenario())
    payload = json.loads(requests[0].content)

    assert result.data == {"title": "树", "concepts": []}
    assert result.usage.total_tokens == 42
    assert requests[0].headers["authorization"] == "Bearer spark-password-value"
    assert payload["model"] == "spark-x"
    assert payload["thinking"] == {"type": "disabled"}
    assert payload["tool_choice"] == {
        "type": "function",
        "name": "submit_document_analysis",
    }
    assert payload["tools"][0]["function"]["parameters"] == DOCUMENT_ANALYSIS_SCHEMA


def test_flash_uses_agent_endpoint_but_sends_provider_model_name():
    requests = []

    def handler(request: httpx.Request):
        requests.append(request)
        return httpx.Response(
            200,
            json=spark_tool_response(json.dumps({"title": "网络", "concepts": []})),
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(
                settings(), http, model_id="spark-x-flash", retry_delays=()
            )
            result = await client.structured(
                messages=[{"role": "user", "content": "分析"}],
                tool_name="submit_document_analysis",
                schema=DOCUMENT_ANALYSIS_SCHEMA,
                thinking="disabled",
                max_tokens=1800,
            )
            return client, result

    client, result = run(scenario())
    payload = json.loads(requests[0].content)

    assert result.data["title"] == "网络"
    assert client.model_id == "spark-x-flash"
    assert client.endpoint == "https://spark.test/agent/v1/chat/completions"
    assert requests[0].headers["authorization"] == "Bearer flash-password-value"
    assert payload["model"] == "spark-x"


def test_complete_supports_auto_thinking_but_returns_content_only():
    requests = []

    def handler(request: httpx.Request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "code": 0,
                "choices": [
                    {
                        "message": {
                            "reasoning_content": "hidden reasoning",
                            "content": "最终回答",
                        }
                    }
                ],
                "usage": {"prompt_tokens": 8, "completion_tokens": 4, "total_tokens": 12},
            },
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, retry_delays=())
            return await client.complete(
                [{"role": "user", "content": "解释"}], thinking="auto", max_tokens=200
            )

    result = run(scenario())
    payload = json.loads(requests[0].content)

    assert result.content == "最终回答"
    assert "hidden reasoning" not in result.content
    assert result.usage.prompt_tokens == 8
    assert payload["thinking"] == {"type": "auto"}


def test_malformed_function_arguments_raise_stable_error():
    def handler(request: httpx.Request):
        return httpx.Response(200, json=spark_tool_response("{bad-json"))

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, retry_delays=())
            await client.structured(
                messages=[{"role": "user", "content": "分析"}],
                tool_name="submit_document_analysis",
                schema=DOCUMENT_ANALYSIS_SCHEMA,
                thinking="disabled",
                max_tokens=200,
            )

    with pytest.raises(XfyunTransientError, match="invalid structured output"):
        run(scenario())


def test_malformed_provider_json_is_retried_then_succeeds():
    calls = 0

    def handler(request: httpx.Request):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(200, content=b"upstream timeout")
        return httpx.Response(
            200,
            json={
                "code": 0,
                "choices": [{"message": {"content": "恢复成功"}}],
                "usage": {},
            },
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, retry_delays=(0,))
            return await client.complete([{"role": "user", "content": "hi"}])

    assert run(scenario()).content == "恢复成功"
    assert calls == 2


def test_structured_call_accepts_json_content_when_provider_omits_tool_call():
    def handler(request: httpx.Request):
        return httpx.Response(
            200,
            json={
                "code": 0,
                "choices": [{
                    "message": {
                        "role": "assistant",
                        "content": "```json\n{\"title\": \"树\", \"concepts\": [\"节点\"]}\n```",
                        "tool_calls": [],
                    }
                }],
                "usage": {"total_tokens": 9},
            },
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, retry_delays=())
            return await client.structured(
                messages=[{"role": "user", "content": "分析"}],
                tool_name="submit_document_analysis",
                schema=DOCUMENT_ANALYSIS_SCHEMA,
            )

    result = run(scenario())
    assert result.data == {"title": "树", "concepts": ["节点"]}


def test_lite_structured_call_uses_json_mode_without_function_tools():
    requests = []

    def handler(request: httpx.Request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "code": 0,
                "choices": [{
                    "message": {
                        "role": "assistant",
                        "content": '{"title":"树","concepts":["节点"]}',
                    }
                }],
                "usage": {"total_tokens": 20},
            },
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(
                settings(), http, model_id="lite", retry_delays=()
            )
            return await client.structured(
                messages=[{"role": "user", "content": "分析"}],
                tool_name="submit_document_analysis",
                schema=DOCUMENT_ANALYSIS_SCHEMA,
                thinking="enabled",
                max_tokens=7000,
            )

    result = run(scenario())
    payload = json.loads(requests[0].content)

    assert str(requests[0].url) == "https://spark.test/v1/chat/completions"
    assert requests[0].headers["authorization"] == "Bearer lite-password-value"
    assert payload["model"] == "lite"
    assert payload["max_tokens"] == 4096
    assert payload["response_format"] == {"type": "json_object"}
    assert "tools" not in payload
    assert "tool_choice" not in payload
    assert "thinking" not in payload
    prompt = payload["messages"][-1]["content"]
    assert "JSON 数据骨架" in prompt
    assert '"title": ""' in prompt
    assert '"properties"' not in prompt
    assert result.data == {"title": "树", "concepts": ["节点"]}


def test_stream_yields_content_only_and_stops_on_done():
    body = "\n".join(
        [
            'data: {"code":0,"choices":[{"delta":{"reasoning_content":"hidden"}}]}',
            'data: {"code":0,"choices":[{"delta":{"content":"你"}}]}',
            'data: {"code":0,"choices":[{"delta":{"content":"好"}}],"usage":{"total_tokens":9}}',
            "data: [DONE]",
            "",
        ]
    ).encode("utf-8")

    def handler(request: httpx.Request):
        payload = json.loads(request.content)
        assert payload["stream"] is True
        return httpx.Response(200, content=body)

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, retry_delays=())
            return [
                content
                async for content in client.chat_stream("你是老师", "打招呼", thinking="auto")
            ]

    assert run(scenario()) == ["你", "好"]


def test_lite_stream_uses_selected_client_model_without_x2_thinking_payload():
    requests = []
    body = "\n".join(
        [
            'data: {"code":0,"choices":[{"delta":{"content":"Lite"}}]}',
            "data: [DONE]",
            "",
        ]
    ).encode("utf-8")

    def handler(request: httpx.Request):
        requests.append(request)
        return httpx.Response(200, content=body)

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(
                settings(), http, model_id="lite", retry_delays=()
            )
            return [
                content
                async for content in client.chat_stream(
                    "你是老师", "解释子网划分", thinking="auto"
                )
            ]

    assert run(scenario()) == ["Lite"]
    payload = json.loads(requests[0].content)
    assert payload["model"] == "lite"
    assert "thinking" not in payload


def test_auth_failure_is_typed_and_never_exposes_password():
    def handler(request: httpx.Request):
        return httpx.Response(
            401,
            json={"error": {"message": "invalid password spark-password-value"}},
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, retry_delays=())
            await client.complete([{"role": "user", "content": "hi"}])

    with pytest.raises(XfyunAuthorizationError) as caught:
        run(scenario())
    assert "spark-password-value" not in str(caught.value)


def test_legacy_chat_interface_keeps_system_and_user_messages():
    requests = []

    def handler(request: httpx.Request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "code": 0,
                "choices": [{"message": {"content": "兼容结果"}}],
                "usage": {},
            },
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, retry_delays=())
            return await client.chat("系统提示", "用户输入", temperature=0.3)

    assert run(scenario()) == "兼容结果"
    payload = json.loads(requests[0].content)
    assert payload["messages"] == [
        {"role": "system", "content": "系统提示"},
        {"role": "user", "content": "用户输入"},
    ]
    assert payload["thinking"] == {"type": "disabled"}


def test_lite_folds_unsupported_system_role_and_compacts_oversized_input():
    requests = []

    def handler(request: httpx.Request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "code": 0,
                "choices": [{"message": {"content": "已处理"}}],
                "usage": {},
            },
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, model_id="lite", retry_delays=())
            result = await client.complete(
                [
                    {"role": "system", "content": "你是严谨的课程老师。"},
                    {"role": "user", "content": "课程资料：" + "知识点" * 12000},
                ]
            )
            return client, result

    client, result = run(scenario())
    payload = json.loads(requests[0].content)

    assert result.content == "已处理"
    assert all(message["role"] != "system" for message in payload["messages"])
    assert "你是严谨的课程老师" in payload["messages"][0]["content"]
    assert "已压缩" in payload["messages"][0]["content"]
    assert client.estimate_messages_tokens(payload["messages"]) <= client.max_input_tokens


def test_lite_json_mode_is_available_through_legacy_chat_interface():
    requests = []

    def handler(request: httpx.Request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "code": 0,
                "choices": [{"message": {"content": '{"ok":true}'}}],
                "usage": {},
            },
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, model_id="lite", retry_delays=())
            return await client.chat("输出 JSON", "开始", json_mode=True, max_tokens=0)

    assert run(scenario()) == '{"ok":true}'
    payload = json.loads(requests[0].content)
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["max_tokens"] == 1


def test_provider_busy_code_is_retried_even_with_http_200():
    calls = 0

    def handler(request: httpx.Request):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(200, json={"code": 10007, "message": "用户流量受限"})
        return httpx.Response(
            200,
            json={"code": 0, "choices": [{"message": {"content": "恢复"}}]},
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, model_id="lite", retry_delays=(0,))
            return await client.complete([{"role": "user", "content": "hi"}])

    assert run(scenario()).content == "恢复"
    assert calls == 2


def test_content_moderation_error_is_stable_and_not_retried():
    calls = 0

    def handler(request: httpx.Request):
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"code": 10013, "message": "输入审核不通过"})

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, retry_delays=(0, 0))
            await client.complete([{"role": "user", "content": "hi"}])

    with pytest.raises(XfyunAPIError, match="内容安全") as caught:
        run(scenario())
    assert caught.value.code == 10013
    assert calls == 1


def test_empty_completion_is_retried_instead_of_returning_blank_content():
    calls = 0

    def handler(request: httpx.Request):
        nonlocal calls
        calls += 1
        content = "" if calls == 1 else "第二次成功"
        return httpx.Response(
            200,
            json={"code": 0, "choices": [{"message": {"content": content}}]},
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, retry_delays=(0,))
            return await client.complete([{"role": "user", "content": "hi"}])

    assert run(scenario()).content == "第二次成功"
    assert calls == 2


def test_structured_output_missing_required_fields_is_retried():
    calls = 0
    requests = []

    def handler(request: httpx.Request):
        nonlocal calls
        calls += 1
        requests.append(json.loads(request.content))
        content = '{"title":"树"}' if calls == 1 else '{"title":"树","concepts":[]}'
        return httpx.Response(
            200,
            json={"code": 0, "choices": [{"message": {"content": content}}]},
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(
                settings(), http, model_id="lite", retry_delays=(0,)
            )
            return await client.structured(
                messages=[{"role": "user", "content": "分析"}],
                tool_name="submit_document_analysis",
                schema=DOCUMENT_ANALYSIS_SCHEMA,
            )

    assert run(scenario()).data == {"title": "树", "concepts": []}
    assert calls == 2
    assert "JSON 数据骨架" in requests[0]["messages"][-1]["content"]
    assert "上一次输出" in requests[1]["messages"][-1]["content"]
    assert not any(item["role"] == "assistant" for item in requests[1]["messages"])
    assert "缺少必填字段 concepts" in requests[1]["messages"][-1]["content"]


def test_lite_structured_schema_repair_is_bounded_independently_from_network_retries():
    calls = 0

    def handler(request: httpx.Request):
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json={
                "code": 0,
                "choices": [{"message": {"content": '{"title":"始终缺字段"}'}}],
            },
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(
                settings(), http, model_id="lite", retry_delays=(0, 0, 0)
            )
            await client.structured(
                messages=[{"role": "user", "content": "分析"}],
                tool_name="submit_document_analysis",
                schema=DOCUMENT_ANALYSIS_SCHEMA,
            )

    with pytest.raises(XfyunTransientError, match="invalid structured output"):
        run(scenario())
    assert calls == 2


def test_lite_structured_repairs_one_schema_echo_without_repeating_the_raw_schema():
    calls = 0
    requests = []

    def handler(request: httpx.Request):
        nonlocal calls
        calls += 1
        requests.append(json.loads(request.content))
        if calls < 2:
            content = json.dumps(DOCUMENT_ANALYSIS_SCHEMA, ensure_ascii=False)
        else:
            content = json.dumps(
                {"title": "计算机网络", "concepts": ["TCP"], "prerequisites": [], "learning_objectives": ["理解 TCP"]},
                ensure_ascii=False,
            )
        return httpx.Response(
            200,
            json={"code": 0, "choices": [{"message": {"content": content}}]},
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(
                settings(), http, model_id="lite", retry_delays=()
            )
            return await client.structured(
                messages=[{"role": "user", "content": "分析这份计算机网络试卷"}],
                tool_name="submit_document_analysis",
                schema=DOCUMENT_ANALYSIS_SCHEMA,
            )

    result = run(scenario())
    assert result.data["title"] == "计算机网络"
    assert calls == 2
    assert "JSON 数据骨架" in requests[0]["messages"][-1]["content"]
    assert '"properties"' not in requests[0]["messages"][-1]["content"]
    assert not any(item["role"] == "assistant" for item in requests[1]["messages"])
    assert "上一次输出" in requests[1]["messages"][-1]["content"]


def test_lite_serializes_concurrent_requests_to_avoid_provider_code_10007():
    active = 0
    max_active = 0

    async def handler(request: httpx.Request):
        nonlocal active, max_active
        active += 1
        max_active = max(max_active, active)
        await asyncio.sleep(0.01)
        active -= 1
        return httpx.Response(
            200,
            json={"code": 0, "choices": [{"message": {"content": "ok"}}]},
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, model_id="lite", retry_delays=())
            await asyncio.gather(
                client.complete([{"role": "user", "content": "one"}]),
                client.complete([{"role": "user", "content": "two"}]),
            )

    run(scenario())
    assert max_active == 1


def test_stream_ignores_sse_metadata_and_retries_busy_before_first_content():
    calls = 0

    def handler(request: httpx.Request):
        nonlocal calls
        calls += 1
        if calls == 1:
            body = 'data: {"code":10007,"message":"用户流量受限"}\n\n'
        else:
            body = "\n".join(
                [
                    ": keep-alive",
                    "event: message",
                    'data: {"code":0,"choices":[{"delta":{"content":"恢复"}}]}',
                    "data: [DONE]",
                    "",
                ]
            )
        return httpx.Response(200, content=body.encode("utf-8"))

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, model_id="lite", retry_delays=(0,))
            return [item async for item in client.chat_stream("老师", "问题")]

    assert run(scenario()) == ["恢复"]
    assert calls == 2


def test_stream_without_done_is_reported_as_interrupted():
    def handler(request: httpx.Request):
        return httpx.Response(
            200,
            content=b'data: {"code":0,"choices":[{"delta":{"content":"partial"}}]}\n\n',
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunSparkClient(settings(), http, retry_delays=())
            return [item async for item in client.chat_stream("老师", "问题")]

    with pytest.raises(XfyunTransientError, match="interrupted"):
        run(scenario())
