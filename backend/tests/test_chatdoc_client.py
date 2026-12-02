import asyncio
import base64
import hashlib
import hmac
import json

import httpx
import pytest

from knowledge.clients.chatdoc import XfyunChatDocClient, build_chatdoc_signature
from knowledge.config import XfyunSettings
from knowledge.errors import (
    XfyunAPIError,
    XfyunAuthorizationError,
    XfyunQuotaError,
    XfyunTransientError,
)


def settings() -> XfyunSettings:
    return XfyunSettings(
        chatdoc_app_id="app123",
        chatdoc_secret="secret456",
        chatdoc_base_url="https://chatdoc.test",
        spark_api_password="spark-password",
        spark_base_url="https://spark.test",
        spark_model="spark-x",
    )


def run(awaitable):
    return asyncio.run(awaitable)


def test_signature_matches_documented_algorithm():
    signature = build_chatdoc_signature("app123", "secret456", 1700000000)
    auth = hashlib.md5(b"app1231700000000").hexdigest()
    expected = base64.b64encode(
        hmac.new(b"secret456", auth.encode(), hashlib.sha1).digest()
    ).decode()
    assert signature == expected


def test_upload_uses_auto_ocr_summary_step_by_step_and_auth_headers():
    requests = []

    def handler(request: httpx.Request):
        requests.append(request)
        return httpx.Response(
            200,
            json={"code": 0, "data": {"fileId": "file-1", "parseType": "OCR"}},
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunChatDocClient(settings(), http, retry_delays=())
            return await client.upload_document("lesson.pdf", b"pdf", ["repo-1"])

    result = run(scenario())
    request = requests[0]
    body = request.content

    assert result.file_id == "file-1"
    assert result.parse_type == "OCR"
    assert request.headers["appid"] == "app123"
    assert request.headers["timestamp"].isdigit()
    assert request.headers["signature"]
    assert b"parseType" in body and b"AUTO" in body
    assert b"needSummary" in body and b"true" in body
    assert b"stepByStep" in body and b"true" in body
    assert b"repo-1" in body


def test_document_repository_and_processing_protocols_are_normalized():
    requests = []
    responses = iter(
        [
            {"code": 0, "data": [{"fileId": "f1", "fileStatus": "splited"}]},
            {"code": 0, "data": None},
            {"code": 0, "data": {"summaryStatus": "done", "summary": "概要"}},
            {"code": 0, "data": None},
            {"code": 0, "data": None},
            {"code": 0, "data": [{"index": 2, "content": "片段"}]},
            {"code": 0, "data": "repo-1"},
            {"code": 0, "data": {"failedList": []}},
            {"code": 0, "data": {"failedList": []}},
            {"code": 0, "data": None},
        ]
    )

    def handler(request: httpx.Request):
        requests.append(request)
        return httpx.Response(200, json=next(responses))

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunChatDocClient(settings(), http, retry_delays=())
            statuses = await client.get_file_status(["f1"])
            await client.start_summary("f1")
            summary = await client.query_summary("f1")
            await client.split_document("f1", chunk_size=1200, min_chunk_size=160)
            await client.vectorize(["f1"])
            chunks = await client.list_chunks("f1")
            repo_id = await client.create_repository("Python", description="课程资料")
            failed = await client.add_files_to_repository("repo-1", ["f1"])
            removed = await client.remove_files_from_repository("repo-1", ["f1"])
            await client.delete_documents(["f1"])
            return statuses, summary, chunks, repo_id, failed, removed

    statuses, summary, chunks, repo_id, failed, removed = run(scenario())

    assert statuses[0].status == "splited"
    assert summary.status == "done" and summary.content == "概要"
    assert chunks[0].index == 2 and chunks[0].content == "片段"
    assert repo_id == "repo-1"
    assert failed == []
    assert removed == []
    assert [request.url.path for request in requests] == [
        "/openapi/v1/file/status",
        "/openapi/v1/file/summary/start",
        "/openapi/v1/file/summary/query",
        "/openapi/v1/file/split",
        "/openapi/v1/file/embedding",
        "/openapi/v1/file/chunks",
        "/openapi/v1/repo/create",
        "/openapi/v1/repo/file/add",
        "/openapi/v1/repo/file/remove",
        "/openapi/v1/file/del",
    ]
    split_payload = json.loads(requests[3].content)
    assert split_payload["fileIds"] == ["f1"]
    assert split_payload["stepByStep"] is True
    assert split_payload["wikiSplitExtends"]["chunkSize"] == 1200


def test_hybrid_search_enables_es_embedding_and_rerank():
    requests = []

    def handler(request: httpx.Request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "code": 0,
                "data": [
                    {"fileId": "f1", "content": "二叉树", "score": 91.2, "index": 3}
                ],
            },
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunChatDocClient(settings(), http, retry_delays=())
            return await client.hybrid_search(
                "树的遍历", repo_ids=["repo-1"], file_ids=["f1"], top_n=6
            )

    hits = run(scenario())
    payload = json.loads(requests[0].content)

    assert hits[0].content == "二叉树"
    assert hits[0].file_id == "f1"
    assert hits[0].chunk_index == 3
    assert payload["es"] is True
    assert payload["embedding"] is True
    assert payload["reRank"] is True
    assert payload["chatExtends"]["retrievalFilterPolicy"] == "REGULAR"


def test_timeout_is_retried_then_normalized():
    attempts = 0

    def handler(request: httpx.Request):
        nonlocal attempts
        attempts += 1
        raise httpx.ReadTimeout("slow", request=request)

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunChatDocClient(settings(), http, retry_delays=(0, 0))
            await client.get_file_status(["f1"])

    with pytest.raises(XfyunTransientError, match="temporarily unavailable"):
        run(scenario())
    assert attempts == 3


def test_chatdoc_60020_is_retried_then_recovers():
    attempts = 0

    def handler(request: httpx.Request):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(200, json={"code": 60020, "desc": "service error"})
        return httpx.Response(
            200,
            json={"code": 0, "data": [{"index": 0, "content": "恢复分段"}]},
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunChatDocClient(settings(), http, retry_delays=(0,))
            return await client.list_chunks("f1")

    chunks = run(scenario())
    assert attempts == 2
    assert chunks[0].content == "恢复分段"


@pytest.mark.parametrize(
    ("response", "error_type"),
    [
        (httpx.Response(405, json={"code": 405, "desc": "Invalid Signature"}), XfyunAuthorizationError),
        (httpx.Response(200, json={"code": 10110, "desc": "配额不足"}), XfyunQuotaError),
        (httpx.Response(200, content=b"not-json"), XfyunAPIError),
    ],
)
def test_provider_failures_are_safe_and_typed(response, error_type):
    def handler(request: httpx.Request):
        return response

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunChatDocClient(settings(), http, retry_delays=())
            await client.get_file_status(["f1"])

    with pytest.raises(error_type) as caught:
        run(scenario())
    message = str(caught.value)
    assert "secret456" not in message
    assert "app123" not in message


def test_chat_stream_yields_content_and_reference_frames():
    body = b'\n'.join(
        [
            b'data: {"code":0,"status":1,"content":"hello"}',
            b'data: {"code":0,"status":99,"fileRefer":"{\\"f1\\":[2]}"}',
            b'data: {"code":0,"status":2,"content":""}',
            b'',
        ]
    )

    def handler(request: httpx.Request):
        assert request.url.path == "/openapi/v2/chat"
        assert request.headers["accept"] == "text/event-stream"
        return httpx.Response(200, content=body)

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = XfyunChatDocClient(settings(), http, retry_delays=())
            return [
                frame
                async for frame in client.stream_chat(
                    messages=[{"role": "user", "content": "问题"}], file_ids=["f1"]
                )
            ]

    frames = run(scenario())
    assert [frame.status for frame in frames] == [1, 99, 2]
    assert frames[0].content == "hello"
    assert frames[1].file_references == {"f1": [2]}
