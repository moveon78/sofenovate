from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import time
from collections.abc import AsyncIterator, Sequence
from typing import Any

import httpx

from ..config import XfyunSettings
from ..errors import (
    KnowledgeConfigurationError,
    XfyunAPIError,
    XfyunAuthorizationError,
    XfyunQuotaError,
    XfyunTransientError,
)
from ..schemas import (
    ChatFrame,
    DocumentChunk,
    DocumentSummary,
    RemoteFileStatus,
    SearchHit,
    UploadedDocument,
)


def build_chatdoc_signature(app_id: str, secret: str, timestamp: int) -> str:
    auth = hashlib.md5(f"{app_id}{timestamp}".encode("utf-8")).hexdigest()
    digest = hmac.new(secret.encode("utf-8"), auth.encode("utf-8"), hashlib.sha1).digest()
    return base64.b64encode(digest).decode("ascii")


def build_chatdoc_headers(settings: XfyunSettings, timestamp: int) -> dict[str, str]:
    return {
        "appId": settings.chatdoc_app_id,
        "timeStamp": str(timestamp),
        "signature": build_chatdoc_signature(
            settings.chatdoc_app_id, settings.chatdoc_secret, timestamp
        ),
    }


def map_chatdoc_error(status_code: int, payload: dict[str, Any] | None) -> XfyunAPIError:
    payload = payload or {}
    code = payload.get("code", status_code)
    description = str(payload.get("desc") or payload.get("message") or "").lower()
    try:
        numeric_code = int(code)
    except (TypeError, ValueError):
        numeric_code = None

    if status_code in {401, 403, 405}:
        return XfyunAuthorizationError(
            "Xfyun ChatDoc authorization failed; check capability and credentials.", code=code
        )
    if any(marker in description for marker in ("quota", "balance", "余额", "配额", "次数不足")):
        return XfyunQuotaError(
            "Xfyun ChatDoc quota is unavailable for this operation.", code=code
        )
    if numeric_code == 60020 or status_code == 429 or status_code >= 500:
        return XfyunTransientError(
            "Xfyun ChatDoc is temporarily unavailable; retry later.", code=code
        )
    return XfyunAPIError(f"Xfyun ChatDoc request failed (code={code}).", code=code)


class XfyunChatDocClient:
    """Typed adapter for Xfyun ChatDoc document, repository, retrieval, and SSE APIs."""

    def __init__(
        self,
        settings: XfyunSettings,
        http: httpx.AsyncClient,
        *,
        retry_delays: Sequence[float] = (0.25, 1.0),
    ):
        self.settings = settings
        self.http = http
        self.retry_delays = tuple(retry_delays)

    def _require_configuration(self) -> None:
        if not self.settings.chatdoc_app_id or not self.settings.chatdoc_secret:
            raise KnowledgeConfigurationError("Xfyun ChatDoc is not configured.")

    @staticmethod
    def _decode_payload(response: httpx.Response) -> dict[str, Any]:
        try:
            payload = response.json()
        except (ValueError, json.JSONDecodeError) as exc:
            raise XfyunAPIError("Xfyun ChatDoc returned malformed JSON.") from exc
        if not isinstance(payload, dict):
            raise XfyunAPIError("Xfyun ChatDoc returned an invalid response shape.")
        return payload

    async def _request(
        self,
        method: str,
        path: str,
        *,
        data: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_configuration()
        url = f"{self.settings.chatdoc_base_url}{path}"

        for attempt in range(len(self.retry_delays) + 1):
            timestamp = int(time.time())
            try:
                response = await self.http.request(
                    method,
                    url,
                    headers=build_chatdoc_headers(self.settings, timestamp),
                    data=data,
                    json=json_body,
                    files=files,
                    params=params,
                )
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if attempt < len(self.retry_delays):
                    await asyncio.sleep(self.retry_delays[attempt])
                    continue
                raise XfyunTransientError(
                    "Xfyun ChatDoc is temporarily unavailable; retry later."
                ) from exc

            if response.status_code == 429 or response.status_code >= 500:
                if attempt < len(self.retry_delays):
                    await asyncio.sleep(self.retry_delays[attempt])
                    continue

            payload = self._decode_payload(response)
            if (
                response.status_code >= 400
                or payload.get("code") not in (None, 0)
                or payload.get("flag") is False
            ):
                failure = map_chatdoc_error(response.status_code, payload)
                if isinstance(failure, XfyunTransientError) and attempt < len(
                    self.retry_delays
                ):
                    await asyncio.sleep(self.retry_delays[attempt])
                    continue
                raise failure
            return payload

        raise XfyunTransientError("Xfyun ChatDoc is temporarily unavailable; retry later.")

    async def upload_document(
        self, filename: str, content: bytes, repo_ids: list[str] | None = None
    ) -> UploadedDocument:
        payload = await self._request(
            "POST",
            "/openapi/v1/file/upload",
            data={
                "repoIds": json.dumps(repo_ids or [], ensure_ascii=False),
                "parseType": "AUTO",
                "needSummary": "true",
                "stepByStep": "true",
            },
            files={"file": (filename, content, "application/octet-stream")},
        )
        data = payload.get("data") or {}
        quantity = data.get("quantity")
        return UploadedDocument(
            file_id=str(data["fileId"]),
            parse_type=str(data.get("parseType") or "AUTO"),
            quantity=int(quantity) if quantity not in (None, "") else None,
        )

    async def get_file_status(self, file_ids: list[str]) -> list[RemoteFileStatus]:
        payload = await self._request(
            "POST", "/openapi/v1/file/status", data={"fileIds": ",".join(file_ids)}
        )
        return [
            RemoteFileStatus(file_id=str(item["fileId"]), status=str(item["fileStatus"]))
            for item in payload.get("data") or []
        ]

    async def start_summary(self, file_id: str) -> None:
        await self._request(
            "POST", "/openapi/v1/file/summary/start", data={"fileId": file_id}
        )

    async def query_summary(self, file_id: str) -> DocumentSummary:
        payload = await self._request(
            "POST", "/openapi/v1/file/summary/query", data={"fileId": file_id}
        )
        data = payload.get("data") or {}
        return DocumentSummary(
            status=str(data.get("summaryStatus") or "unsummary"),
            content=str(data.get("summary") or ""),
        )

    async def split_document(
        self,
        file_id: str,
        *,
        chunk_size: int = 1600,
        min_chunk_size: int = 200,
        separators: list[str] | None = None,
    ) -> None:
        separators = separators or ["DQo=", "Cg=="]
        await self._request(
            "POST",
            "/openapi/v1/file/split",
            json_body={
                "splitType": "wiki",
                "fileIds": [file_id],
                "isSplitDefault": False,
                "parseType": "AUTO",
                "summaryMode": "SMART",
                "stepByStep": True,
                "wikiSplitExtends": {
                    "chunkSeparators": separators,
                    "chunkSize": chunk_size,
                    "minChunkSize": min_chunk_size,
                },
            },
        )

    async def vectorize(self, file_ids: list[str]) -> None:
        await self._request(
            "POST", "/openapi/v1/file/embedding", data={"fileIds": ",".join(file_ids)}
        )

    async def list_chunks(self, file_id: str, *, need_content: bool = True) -> list[DocumentChunk]:
        payload = await self._request(
            "POST",
            "/openapi/v1/file/chunks",
            data={"fileId": file_id, "needContent": str(need_content).lower()},
        )
        return [DocumentChunk.from_xfyun(item) for item in payload.get("data") or []]

    async def create_repository(
        self, name: str, *, description: str = "", tags: list[str] | None = None
    ) -> str:
        payload = await self._request(
            "POST",
            "/openapi/v1/repo/create",
            json_body={
                "repoName": name,
                "repoDesc": description,
                "repoTags": ",".join(tags or []),
            },
        )
        return str(payload.get("data") or "")

    async def add_files_to_repository(self, repo_id: str, file_ids: list[str]) -> list[str]:
        payload = await self._request(
            "POST",
            "/openapi/v1/repo/file/add",
            json_body={"repoId": repo_id, "fileIds": file_ids},
        )
        return [str(item) for item in (payload.get("data") or {}).get("failedList", [])]

    async def remove_files_from_repository(
        self, repo_id: str, file_ids: list[str]
    ) -> list[str]:
        payload = await self._request(
            "POST",
            "/openapi/v1/repo/file/remove",
            json_body={"repoId": repo_id, "fileIds": file_ids},
        )
        return [str(item) for item in (payload.get("data") or {}).get("failedList", [])]

    async def delete_documents(self, file_ids: list[str]) -> None:
        await self._request(
            "POST", "/openapi/v1/file/del", data={"fileIds": ",".join(file_ids)}
        )

    async def hybrid_search(
        self,
        query: str,
        *,
        repo_ids: list[str] | None = None,
        file_ids: list[str] | None = None,
        top_n: int = 6,
    ) -> list[SearchHit]:
        payload = await self._request(
            "POST",
            "/openapi/v1/vector/search",
            json_body={
                "repoIds": repo_ids or [],
                "fileIds": file_ids or [],
                "content": query,
                "topN": top_n,
                "esTopN": top_n,
                "es": True,
                "embedding": True,
                "reRank": True,
                "chatExtends": {"retrievalFilterPolicy": "REGULAR"},
            },
        )
        return [SearchHit.from_xfyun(item) for item in payload.get("data") or []]

    async def submit_qa_extraction(
        self,
        file_id: str,
        *,
        chunk_size: int = 1800,
        questions_per_chunk: int = 2,
        answer_size: int = 300,
        topic_preferences: list[str] | None = None,
    ) -> str:
        payload = await self._request(
            "POST",
            "/openapi/v1/qa/extract",
            json_body={
                "fileId": file_id,
                "chunkSize": chunk_size,
                "numPerChunk": questions_per_chunk,
                "answerSize": answer_size,
                "topicPreference": topic_preferences or [],
                "includeAnswer": True,
            },
        )
        return str(payload.get("data") or "")

    async def query_qa_extraction(
        self, *, task_id: str | None = None, file_id: str | None = None
    ) -> list[dict[str, Any]]:
        payload = await self._request(
            "GET",
            "/openapi/v1/qa/extract/result",
            params={key: value for key, value in {"taskId": task_id, "fileId": file_id}.items() if value},
        )
        return list(payload.get("data") or [])

    async def stream_chat(
        self,
        *,
        messages: list[dict[str, str]],
        repo_ids: list[str] | None = None,
        file_ids: list[str] | None = None,
        top_n: int = 6,
        thinking_output: bool = False,
    ) -> AsyncIterator[ChatFrame]:
        self._require_configuration()
        timestamp = int(time.time())
        headers = build_chatdoc_headers(self.settings, timestamp)
        headers["Accept"] = "text/event-stream"
        body = {
            "repoIds": repo_ids or [],
            "fileIds": file_ids or [],
            "topN": top_n,
            "thinkingOutput": thinking_output,
            "messages": messages,
            "chatExtends": {
                "retrievalFilterPolicy": "REGULAR",
                "wikiPromptTpl": "请严格依据已上传学习资料回答，并保留可追溯引用。",
                "temperature": 0.2,
                "outputType": "plain",
            },
        }
        async with self.http.stream(
            "POST",
            f"{self.settings.chatdoc_base_url}/openapi/v2/chat",
            headers=headers,
            json=body,
        ) as response:
            if response.status_code >= 400:
                await response.aread()
                payload = self._decode_payload(response)
                raise map_chatdoc_error(response.status_code, payload)
            async for line in response.aiter_lines():
                line = line.strip()
                if not line or line.startswith(":"):
                    continue
                if line.startswith("data:"):
                    line = line[5:].strip()
                if line == "[DONE]":
                    break
                try:
                    payload = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise XfyunAPIError("Xfyun ChatDoc returned malformed SSE data.") from exc
                if payload.get("code") not in (None, 0):
                    raise map_chatdoc_error(response.status_code, payload)
                yield ChatFrame.from_xfyun(payload)
