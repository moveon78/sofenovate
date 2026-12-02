from __future__ import annotations

import asyncio
import inspect
import io
import json
import re
import uuid
import zipfile
from xml.etree import ElementTree
from collections.abc import Awaitable, Callable
from typing import Any

from .errors import (
    KnowledgeConfigurationError,
    KnowledgeError,
    KnowledgeJobPaused,
    XfyunAPIError,
    XfyunAuthorizationError,
    XfyunQuotaError,
    XfyunTransientError,
)
from .classifier import SubjectClassifier
from .repository import PENDING_SUBJECT
from .schemas import DocumentChunk


STAGES = (
    "queued",
    "uploading",
    "parsing",
    "summarizing",
    "chunking",
    "classifying",
    "assigning_repository",
    "vectorizing",
    "analyzing",
    "generating_resources",
    "generating_graph",
    "publishing",
    "ready",
)

DOCUMENT_ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "concepts": {"type": "array", "items": {"type": "string"}, "maxItems": 12},
        "prerequisites": {"type": "array", "items": {"type": "string"}, "maxItems": 8},
        "learning_objectives": {"type": "array", "items": {"type": "string"}, "maxItems": 10},
        "difficulty": {"type": "string"},
        "estimated_minutes": {"type": "integer"},
    },
    "required": ["title", "concepts", "prerequisites", "learning_objectives"],
}

LEARNING_PACK_SCHEMA = {
    "type": "object",
    "properties": {
        "resources": {
            "type": "array",
            "maxItems": 3,
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string"},
                    "title": {"type": "string"},
                    "content": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                    "difficulty": {"type": "string"},
                },
                "required": ["type", "title", "content"],
            },
        },
        "questions": {
            "type": "array",
            "maxItems": 6,
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "content": {"type": "string"},
                    "question_type": {"type": "string"},
                    "options": {"type": "array", "items": {"type": "string"}},
                    "answer": {"type": "string"},
                    "explanation": {"type": "string"},
                    "difficulty": {"type": "string"},
                    "citations": {"type": "array", "items": {"type": "integer"}},
                },
                "required": ["title", "answer"],
            },
        },
    },
    "required": ["resources", "questions"],
}

LEARNING_RESOURCES_SCHEMA = {
    "type": "object",
    "properties": {"resources": LEARNING_PACK_SCHEMA["properties"]["resources"]},
    "required": ["resources"],
}

LEARNING_QUESTIONS_SCHEMA = {
    "type": "object",
    "properties": {"questions": LEARNING_PACK_SCHEMA["properties"]["questions"]},
    "required": ["questions"],
}

KNOWLEDGE_GRAPH_SCHEMA = {
    "type": "object",
    "properties": {
        "nodes": {
            "type": "array",
            "minItems": 2,
            "maxItems": 18,
            "items": {
                "type": "object",
                "properties": {
                    "key": {"type": "string"},
                    "label": {"type": "string"},
                    "type": {"type": "string"},
                    "description": {"type": "string"},
                    "importance": {"type": "number"},
                },
                "required": ["key", "label", "type"],
            },
        },
        "edges": {
            "type": "array",
            "minItems": 1,
            "maxItems": 28,
            "items": {
                "type": "object",
                "properties": {
                    "source_key": {"type": "string"},
                    "target_key": {"type": "string"},
                    "relation": {"type": "string"},
                    "label": {"type": "string"},
                    "evidence": {"type": "string"},
                },
                "required": ["source_key", "target_key", "relation"],
            },
        },
    },
    "required": ["nodes", "edges"],
}


class KnowledgePipeline:
    """Two-worker, checkpointed document-to-learning-material state machine."""

    stages = STAGES

    def __init__(
        self,
        repository,
        chatdoc,
        spark,
        publisher,
        *,
        concurrency: int = 2,
        poll_interval: float = 1.5,
        max_poll_attempts: int = 80,
        max_stage_attempts: int = 1,
        retry_delays: tuple[float, ...] = (0.5, 1.0),
        model_task_timeout: float = 75.0,
    ):
        self.repository = repository
        self.chatdoc = chatdoc
        self.spark = spark
        self.publisher = publisher
        self.poll_interval = poll_interval
        self.max_poll_attempts = max_poll_attempts
        self.max_stage_attempts = max(1, max_stage_attempts)
        self.retry_delays = retry_delays
        self.model_task_timeout = max(0.01, float(model_task_timeout))
        self.classifier = SubjectClassifier(spark)
        self.queue: asyncio.Queue[int | None] = asyncio.Queue()
        self._queued: set[int] = set()
        self._active: set[int] = set()
        self._state_lock = asyncio.Lock()
        self._semaphore = asyncio.Semaphore(concurrency)
        self._workers: list[asyncio.Task] = []
        self.handlers: dict[str, Callable[[int], Awaitable[None]]] = {
            "uploading": self._upload,
            "parsing": self._parse,
            "summarizing": self._summarize,
            "chunking": self._chunk,
            "classifying": self._classify_subject,
            "assigning_repository": self._assign_repository,
            "vectorizing": self._vectorize,
            "analyzing": self._analyze,
            "generating_resources": self._generate_resources,
            "generating_graph": self._generate_graph,
            "publishing": self._publish,
            "ready": self._ready,
        }

    async def enqueue(self, job_id: int) -> bool:
        async with self._state_lock:
            if job_id in self._queued or job_id in self._active:
                return False
            self._queued.add(job_id)
            await self.queue.put(job_id)
            return True

    async def run(self, job_id: int) -> None:
        async with self._state_lock:
            if job_id in self._active:
                return
            self._active.add(job_id)
            self._queued.discard(job_id)
        try:
            async with self._semaphore:
                job = self.repository.claim_job(job_id)
                if not job:
                    return
                start_stage = getattr(job, "last_successful_stage", None) or job.stage
                try:
                    start = STAGES.index(start_stage)
                except ValueError:
                    start = 0
                try:
                    for stage in STAGES[start + 1 :]:
                        if hasattr(self.repository, "mark_job_stage"):
                            self.repository.mark_job_stage(job.id, stage)
                        await self._execute_stage(stage, job.document_id, job.id)
                        self.repository.update_job_stage(
                            job.id, stage, checkpoint={"completed_stage": stage}
                        )
                except KnowledgeJobPaused:
                    pass
                except KnowledgeError as exc:
                    code, message, retryable = self._classify_error(exc)
                    self.repository.record_failure(
                        job.id,
                        error_code=code,
                        message=message,
                        retryable=retryable,
                        diagnostic=self._failure_diagnostic(stage, exc),
                    )
                except Exception as exc:
                    self.repository.record_failure(
                        job.id,
                        error_code="internal_error",
                        message="知识资料处理出现内部错误，请重试。",
                        retryable=True,
                        diagnostic=self._failure_diagnostic(stage, exc),
                    )
        finally:
            async with self._state_lock:
                self._active.discard(job_id)

    async def _execute_stage(self, stage: str, document_id: int, job_id: int) -> None:
        for attempt in range(self.max_stage_attempts):
            try:
                await self.handlers[stage](document_id)
                return
            except XfyunTransientError:
                if attempt + 1 >= self.max_stage_attempts:
                    if stage == "classifying":
                        self.repository.save_classification(
                            document_id,
                            subject=None,
                            category=None,
                            confidence=0,
                            candidates=[],
                            evidence="AI 科目识别暂时不可用，请手动确认科目。",
                            language=None,
                        )
                        self.repository.pause_for_subject(job_id)
                        raise KnowledgeJobPaused()
                    raise
                delay = self.retry_delays[min(attempt, len(self.retry_delays) - 1)] if self.retry_delays else 0
                if delay:
                    await asyncio.sleep(delay)

    async def retry(self, job_id: int, *, run_immediately: bool = False) -> bool:
        job = self.repository.get_job(job_id)
        if job and job.status == "failed" and hasattr(self.repository, "rewind_job"):
            document = self._document(job.document_id)
            stored_chunks = self.repository.list_chunks(
                document.id, document.user_id
            )
            remote_chunks = [
                DocumentChunk(
                    index=chunk.chunk_index,
                    content=chunk.content,
                    chunk_id=chunk.remote_chunk_id,
                    metadata=chunk.chunk_metadata or {},
                )
                for chunk in stored_chunks
            ]
            preferred_chunks = self._prefer_local_docx_chunks(
                document, remote_chunks
            )
            if preferred_chunks is not remote_chunks and any(
                chunk.metadata.get("source") == "local_docx_fallback"
                for chunk in preferred_chunks
            ):
                self.repository.rewind_job(job_id, "vectorizing")
        if not self.repository.requeue_retryable_job(job_id):
            return False
        if run_immediately:
            await self.run(job_id)
        else:
            await self.enqueue(job_id)
        return True

    async def recover_pending(self) -> list[int]:
        if hasattr(self.repository, "requeue_recoverable_provider_failures"):
            self.repository.requeue_recoverable_provider_failures()
        job_ids = self.repository.recoverable_job_ids()
        for job_id in job_ids:
            await self.enqueue(job_id)
        return job_ids

    async def start_workers(self, count: int = 2) -> None:
        if self._workers:
            return
        await self.recover_pending()
        self._workers = [
            asyncio.create_task(self._worker(), name=f"knowledge-worker-{index + 1}")
            for index in range(count)
        ]

    async def stop_workers(self) -> None:
        workers, self._workers = self._workers, []
        for _ in workers:
            await self.queue.put(None)
        if workers:
            await asyncio.gather(*workers, return_exceptions=True)

    async def _worker(self) -> None:
        while True:
            job_id = await self.queue.get()
            try:
                if job_id is None:
                    return
                await self.run(job_id)
            finally:
                self.queue.task_done()

    @staticmethod
    def _classify_error(exc: KnowledgeError) -> tuple[str, str, bool]:
        if isinstance(exc, XfyunTransientError):
            return "provider_transient", "AI 模型服务暂时不可用，任务可重试。", True
        if isinstance(exc, XfyunQuotaError):
            return "provider_quota", "AI 服务额度不足或能力未开通。", False
        if isinstance(exc, (XfyunAuthorizationError, KnowledgeConfigurationError)):
            return "provider_authorization", "AI 服务鉴权失败或能力未开通。", False
        return "provider_error", "AI 模型服务处理失败。", False

    def _document(self, document_id: int):
        document = (
            self.repository.get_document_internal(document_id)
            if hasattr(self.repository, "get_document_internal")
            else self.repository.get_document(document_id, 1)
        )
        if not document:
            raise KnowledgeError("document not found")
        return document

    @staticmethod
    def _model_id_for_document(document, *, task: str = "general") -> str:
        requested = getattr(document, "processing_model", None) or "lite"
        if requested == "hybrid":
            # Lite remains the low-cost path for compact classification.
            # Document learning artifacts all require strict JSON contracts;
            # Flash is substantially more reliable for those outputs.
            return (
                "spark-x-flash"
                if task in {"analysis", "resources", "questions", "graph"}
                else "lite"
            )
        return requested

    def _spark_for_document(self, document, *, task: str = "general"):
        if hasattr(self.spark, "for_model"):
            return self.spark.for_model(
                self._model_id_for_document(document, task=task)
            )
        return self.spark

    async def _structured_for_document(
        self, document, *, task: str, result_validator=None, **kwargs
    ):
        primary = self._spark_for_document(document, task=task)

        async def invoke(client):
            try:
                result = await asyncio.wait_for(
                    client.structured(**kwargs), timeout=self.model_task_timeout
                )
                if result_validator is not None:
                    result_validator(result)
                return result
            except TimeoutError as exc:
                raise XfyunTransientError(
                    f"Xfyun Spark model {getattr(client, 'model_id', 'unknown')} timed out."
                ) from exc

        try:
            return await invoke(primary)
        except XfyunTransientError:
            if getattr(document, "processing_model", None) != "hybrid" or not hasattr(
                self.spark, "for_model"
            ):
                raise
            primary_id = getattr(primary, "model_id", None)
            fallback_id = "spark-x-flash" if primary_id == "lite" else "lite"
            fallback = self.spark.for_model(fallback_id)
            return await invoke(fallback)

    @staticmethod
    def _failure_diagnostic(stage: str, exc: Exception) -> dict[str, Any]:
        return {
            "stage": stage,
            "type": type(exc).__name__,
            "provider_code": getattr(exc, "code", None),
        }

    async def _upload(self, document_id: int) -> None:
        document = self._document(document_id)
        if document.remote_file_id:
            return
        uploaded = await self.chatdoc.upload_document(
            document.file_name,
            bytes(document.file_content or b""),
            None,
        )
        self.repository.set_remote_document(
            document.id, uploaded.file_id, uploaded.parse_type
        )

    async def _wait_for_file_status(
        self,
        document_id: int,
        accepted: set[str],
        *,
        failed_is_terminal: bool = True,
    ) -> str:
        for _ in range(self.max_poll_attempts):
            document = self._document(document_id)
            statuses = await self.chatdoc.get_file_status([document.remote_file_id])
            status = statuses[0].status if statuses else "unknown"
            if status in accepted:
                return status
            if status == "failed" and failed_is_terminal:
                raise KnowledgeError("remote document processing failed")
            await asyncio.sleep(self.poll_interval)
        raise XfyunTransientError("remote document processing timed out")

    async def _parse(self, document_id: int) -> None:
        await self._wait_for_file_status(document_id, {"splited", "vectored"})

    async def _summarize(self, document_id: int) -> None:
        document = self._document(document_id)
        summary = await self.chatdoc.query_summary(document.remote_file_id)
        if summary.status == "unsummary":
            await self.chatdoc.start_summary(document.remote_file_id)
        for _ in range(self.max_poll_attempts):
            summary = await self.chatdoc.query_summary(document.remote_file_id)
            if summary.status == "done":
                self.repository.update_document_analysis(document.id, summary=summary.content)
                return
            if summary.status in {"failed", "illegal"}:
                raise KnowledgeError("remote summary failed")
            await asyncio.sleep(self.poll_interval)
        raise XfyunTransientError("remote summary timed out")

    async def _chunk(self, document_id: int) -> None:
        document = self._document(document_id)
        accepted = {"splited", "vectored"}
        statuses = await self.chatdoc.get_file_status([document.remote_file_id])
        if statuses and statuses[0].status in accepted:
            return
        try:
            await self.chatdoc.split_document(
                document.remote_file_id,
                chunk_size=1600,
                min_chunk_size=200,
            )
        except (XfyunAuthorizationError, XfyunQuotaError):
            raise
        except XfyunAPIError:
            await self._wait_for_file_status(
                document_id, accepted, failed_is_terminal=False
            )
            return
        await self._wait_for_file_status(
            document_id, accepted, failed_is_terminal=False
        )

    async def _classify_subject(self, document_id: int) -> None:
        document = self._document(document_id)
        if document.subject != PENDING_SUBJECT and document.subject_source == "user":
            return
        chunks = await self.chatdoc.list_chunks(document.remote_file_id)
        classification = await self.classifier.classify(
            document.file_name,
            document.summary or "",
            [chunk.content for chunk in chunks[:24]],
            spark=self._spark_for_document(document),
        )
        self.repository.save_classification(
            document.id,
            subject=classification.subject,
            category=classification.category,
            confidence=classification.confidence,
            candidates=classification.alternatives,
            evidence=classification.evidence,
            language=classification.language,
        )
        self._record_usage(document.id, classification.usage)
        if not classification.auto_confirm:
            job = self.repository.get_latest_job(document.id, document.user_id)
            self.repository.pause_for_subject(job.id)
            raise KnowledgeJobPaused()
        self.repository.confirm_subject_locally(
            document.id, document.user_id, classification.subject, source="ai"
        )

    async def _assign_repository(self, document_id: int) -> None:
        document = self._document(document_id)
        if document.subject == PENDING_SUBJECT:
            raise KnowledgeJobPaused("subject is not confirmed")
        repository = self.repository.get_repository(document.repository_id)
        if not repository.remote_repo_id:
            try:
                remote_repo_id = await self.chatdoc.create_repository(
                    repository.name,
                    description=f"{repository.subject} 学习资料",
                    tags=[repository.subject, "智能学习平台"],
                )
            except XfyunAPIError as exc:
                if str(getattr(exc, "code", "")) != "64001":
                    raise
                repository = self.repository.rename_repository(
                    repository.id,
                    f"{repository.name}-{uuid.uuid4().hex[:8]}",
                )
                remote_repo_id = await self.chatdoc.create_repository(
                    repository.name,
                    description=f"{repository.subject} 学习资料",
                    tags=[repository.subject, "智能学习平台"],
                )
            self.repository.set_remote_repository(repository.id, remote_repo_id)
            repository = self.repository.get_repository(repository.id)
        failed = await self.chatdoc.add_files_to_repository(
            repository.remote_repo_id, [document.remote_file_id]
        )
        if failed:
            raise XfyunTransientError("remote repository rejected document")

    async def _vectorize(self, document_id: int) -> None:
        document = self._document(document_id)
        statuses = await self.chatdoc.get_file_status([document.remote_file_id])
        if not statuses or statuses[0].status != "vectored":
            await self.chatdoc.vectorize([document.remote_file_id])
            await self._wait_for_file_status(document_id, {"vectored"})

    async def _analyze(self, document_id: int) -> None:
        document = self._document(document_id)
        try:
            remote_chunks = await self.chatdoc.list_chunks(document.remote_file_id)
        except XfyunAPIError:
            chunks = self._prefer_local_docx_chunks(document, [])
            if not chunks:
                raise
        else:
            chunks = self._prefer_local_docx_chunks(document, remote_chunks)
        self.repository.replace_chunks(
            document.id,
            document.user_id,
            [
                {
                    "index": chunk.index,
                    "content": chunk.content,
                    "remote_chunk_id": chunk.chunk_id,
                    "source_key": f"{document.remote_file_id}:{chunk.index}",
                    "metadata": chunk.metadata,
                }
                for chunk in chunks
            ],
        )
        spark = self._spark_for_document(document, task="analysis")
        excerpt_limit = 6500 if getattr(spark, "model_id", None) == "lite" else 48000
        excerpt = "\n\n".join(
            f"[分段 {chunk.index}] {chunk.content}" for chunk in chunks
        )[:excerpt_limit]
        result = await self._structured_for_document(
            document,
            task="analysis",
            messages=[
                {
                    "role": "system",
                    "content": "你是课程知识工程师。只依据文档分段分析，不得补造事实；prerequisites 只能填写正文明确出现的前置知识，否则返回空数组。",
                },
                {"role": "user", "content": excerpt},
            ],
            tool_name="submit_document_analysis",
            schema=DOCUMENT_ANALYSIS_SCHEMA,
            thinking="disabled",
            max_tokens=3000,
        )
        self.repository.update_document_analysis(document.id, analysis=result.data)
        self._record_usage(document.id, result.usage)

    @staticmethod
    def _prefer_local_docx_chunks(document, remote_chunks):
        if not str(document.file_name or "").lower().endswith(".docx"):
            return remote_chunks
        try:
            with zipfile.ZipFile(io.BytesIO(bytes(document.file_content or b""))) as archive:
                xml = archive.read("word/document.xml")
            root = ElementTree.fromstring(xml)
        except (KeyError, OSError, ValueError, zipfile.BadZipFile, ElementTree.ParseError):
            return remote_chunks

        namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        body = root.find(f"{namespace}body")
        if body is None:
            return remote_chunks
        lines = []
        for block in list(body):
            text = "".join(
                node.text or "" for node in block.iter(f"{namespace}t")
            ).strip()
            if text:
                lines.append(text)
        local_text = "\n".join(lines)
        remote_size = sum(len(str(chunk.content or "")) for chunk in remote_chunks)
        if len(local_text) < max(2000, remote_size * 2):
            return remote_chunks

        chunks = []
        current = []
        current_size = 0
        for line in lines:
            if current and current_size + len(line) + 1 > 1400:
                content = "\n".join(current)
                chunks.append(
                    DocumentChunk(
                        index=len(chunks),
                        content=content,
                        chunk_id=f"local-docx-{len(chunks)}",
                        metadata={"source": "local_docx_fallback"},
                    )
                )
                current = []
                current_size = 0
            current.append(line)
            current_size += len(line) + 1
        if current:
            chunks.append(
                DocumentChunk(
                    index=len(chunks),
                    content="\n".join(current),
                    chunk_id=f"local-docx-{len(chunks)}",
                    metadata={"source": "local_docx_fallback"},
                )
            )
        return chunks or remote_chunks

    async def _generate_resources(self, document_id: int) -> None:
        document = self._document(document_id)
        chunks = self.repository.list_chunks(document.id, document.user_id)
        context = self._build_generation_context(
            document,
            chunks,
            model_id=self._model_id_for_document(document, task="resources"),
        )
        analysis = dict(document.analysis or {})
        learning_pack = dict(analysis.get("learning_pack") or {})
        resources = list(learning_pack.get("resources") or [])[:3]
        questions = list(learning_pack.get("questions") or [])[:6]

        if not resources:
            resource_result = await self._structured_for_document(
                document,
                task="resources",
                messages=[
                    {
                        "role": "system",
                        "content": "只生成不超过3份可直接学习的精简资料。每份正文不超过500字，结论需能回溯到分段编号。禁止自拟数值例题、地址、公式结果或资料中未出现的事实；需要示例时只能改写明确提供的原题。",
                    },
                    {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
                ],
                tool_name="submit_learning_pack",
                schema=LEARNING_RESOURCES_SCHEMA,
                thinking="disabled",
                max_tokens=2200,
            )
            resources = list(resource_result.data.get("resources") or [])[:3]
            analysis["learning_pack"] = {"resources": resources, "questions": questions}
            self.repository.update_document_analysis(document.id, analysis=analysis)
            self._record_usage(document.id, resource_result.usage)

        if not questions:
            question_result = await self._structured_for_document(
                document,
                task="questions",
                messages=[
                    {
                        "role": "system",
                        "content": "只生成不超过6道私有练习题。题目必须依据分段，答案与解析简短，每题都给出 citations 分段编号。",
                    },
                    {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
                ],
                tool_name="submit_learning_pack",
                schema=LEARNING_QUESTIONS_SCHEMA,
                thinking="disabled",
                max_tokens=2200,
            )
            questions = list(question_result.data.get("questions") or [])[:6]
            analysis["learning_pack"] = {"resources": resources, "questions": questions}
            self.repository.update_document_analysis(document.id, analysis=analysis)
            self._record_usage(document.id, question_result.usage)

    @staticmethod
    def _build_generation_context(document, chunks, *, model_id: str):
        limit = 5600 if model_id == "lite" else 28000
        analysis = dict(document.analysis or {})
        analysis.pop("learning_pack", None)
        context = {
            "summary": str(document.summary or "")[:1200 if model_id == "lite" else 5000],
            "analysis": analysis,
            "source_chunks": [],
        }
        for chunk in chunks[:20]:
            content = str(chunk.content or "")
            candidate = {
                "index": chunk.chunk_index,
                "content": content[:1800 if model_id == "lite" else 5000],
            }
            context["source_chunks"].append(candidate)
            encoded = json.dumps(context, ensure_ascii=False)
            if len(encoded) <= limit:
                continue
            context["source_chunks"].pop()
            remaining = limit - len(json.dumps(context, ensure_ascii=False)) - 80
            if remaining > 160:
                context["source_chunks"].append(
                    {"index": chunk.chunk_index, "content": content[:remaining]}
                )
            break
        return context

    async def _generate_graph(self, document_id: int) -> None:
        document = self._document(document_id)
        chunks = self.repository.list_chunks(document.id, document.user_id)
        context = {
            "analysis": document.analysis,
            "chunks": [
                {"index": chunk.chunk_index, "content": chunk.content}
                for chunk in chunks[:30]
            ],
        }
        def normalize_graph(data):
            blocked_labels = {"前置", "组成", "关系", "方法", "概念", "应用"}
            nodes = [
                item
                for item in list(data.get("nodes") or [])
                if isinstance(item, dict)
                and str(item.get("key") or "").strip()
                and str(item.get("label") or "").strip() not in blocked_labels
            ]
            valid_keys = {str(item.get("key")) for item in nodes}

            def normalized(value):
                return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", str(value).lower())

            aliases = {}
            for item in nodes:
                key = str(item.get("key"))
                aliases[normalized(key)] = key
                aliases[normalized(item.get("label"))] = key

            edges = []
            for item in list(data.get("edges") or []):
                if not isinstance(item, dict):
                    continue
                source = str(item.get("source_key") or "")
                target = str(item.get("target_key") or "")
                source = source if source in valid_keys else aliases.get(normalized(source), "")
                target = target if target in valid_keys else aliases.get(normalized(target), "")
                if not source or not target or source == target:
                    continue
                edges.append({**item, "source_key": source, "target_key": target})
            return nodes, edges

        def validate_graph(result):
            nodes, edges = normalize_graph(result.data)
            if len(nodes) < 2 or not edges:
                raise XfyunTransientError(
                    "Xfyun Spark returned a graph without valid relationships."
                )

        result = await self._structured_for_document(
            document,
            task="graph",
            result_validator=validate_graph,
            messages=[
                {
                    "role": "system",
                    "content": "抽取6至18个核心概念及至少5条有效关系。节点 label 必须是正文中原样出现的学科术语；每条边的 source_key 和 target_key 必须逐字复制自 nodes[].key，禁止另造键名；禁止把“前置、组成、关系、方法、概念”等关系词单独当节点。",
                },
                {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
            ],
            tool_name="submit_knowledge_graph",
            schema=KNOWLEDGE_GRAPH_SCHEMA,
            thinking="disabled",
            max_tokens=3000,
        )
        nodes, edges = normalize_graph(result.data)
        self.repository.replace_graph(
            document.id,
            document.user_id,
            nodes,
            edges,
        )
        self._record_usage(document.id, result.usage)

    async def _publish(self, document_id: int) -> None:
        document = self._document(document_id)
        for method_name in ("publish_resources", "publish_questions", "publish_graph"):
            result = getattr(self.publisher, method_name)(document.id, document.user_id)
            if inspect.isawaitable(result):
                await result

    async def _ready(self, document_id: int) -> None:
        return None

    def _record_usage(self, document_id: int, usage) -> None:
        self.repository.add_token_usage(
            document_id,
            provider="spark",
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            total_tokens=usage.total_tokens,
        )
