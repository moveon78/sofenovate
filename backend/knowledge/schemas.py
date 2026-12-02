from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class UploadedDocument:
    file_id: str
    parse_type: str = "AUTO"
    quantity: int | None = None


@dataclass(frozen=True)
class RemoteFileStatus:
    file_id: str
    status: str


@dataclass(frozen=True)
class DocumentSummary:
    status: str
    content: str = ""


@dataclass(frozen=True)
class DocumentChunk:
    index: int
    content: str
    chunk_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_xfyun(cls, value: dict[str, Any]) -> "DocumentChunk":
        index = value.get("index", value.get("chunkIndex", value.get("idx", 0)))
        return cls(
            index=int(index or 0),
            content=str(value.get("content", "")),
            chunk_id=value.get("id") or value.get("chunkId"),
            metadata={
                key: item
                for key, item in value.items()
                if key not in {"index", "chunkIndex", "idx", "content", "id", "chunkId"}
            },
        )


@dataclass(frozen=True)
class SearchHit:
    file_id: str
    content: str
    score: float
    chunk_index: int | None = None
    chunk_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_xfyun(cls, value: dict[str, Any]) -> "SearchHit":
        raw_index = value.get("index", value.get("chunkIndex"))
        return cls(
            file_id=str(value.get("fileId", "")),
            content=str(value.get("content", "")),
            score=float(value.get("score", 0) or 0),
            chunk_index=int(raw_index) if raw_index is not None else None,
            chunk_id=value.get("id") or value.get("chunkId"),
            metadata={
                key: item
                for key, item in value.items()
                if key not in {"fileId", "content", "score", "index", "chunkIndex", "id", "chunkId"}
            },
        )


@dataclass(frozen=True)
class ChatFrame:
    status: int
    content: str = ""
    reasoning_content: str = ""
    sid: str | None = None
    file_references: dict[str, list[int]] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_xfyun(cls, value: dict[str, Any]) -> "ChatFrame":
        references = value.get("fileRefer") or {}
        if isinstance(references, str):
            try:
                references = json.loads(references)
            except (TypeError, json.JSONDecodeError):
                references = {}
        return cls(
            status=int(value.get("status", 0)),
            content=str(value.get("content", "") or ""),
            reasoning_content=str(value.get("reasoning_content", "") or ""),
            sid=value.get("sid"),
            file_references={
                str(file_id): [int(index) for index in indexes]
                for file_id, indexes in references.items()
            }
            if isinstance(references, dict)
            else {},
            raw=value,
        )


@dataclass(frozen=True)
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    @classmethod
    def from_xfyun(cls, value: dict[str, Any] | None) -> "TokenUsage":
        value = value or {}
        return cls(
            prompt_tokens=int(value.get("prompt_tokens", 0) or 0),
            completion_tokens=int(value.get("completion_tokens", 0) or 0),
            total_tokens=int(value.get("total_tokens", 0) or 0),
        )


@dataclass(frozen=True)
class CompletionResult:
    content: str
    usage: TokenUsage
    sid: str | None = None


@dataclass(frozen=True)
class StructuredResult:
    data: dict[str, Any]
    usage: TokenUsage
    sid: str | None = None
