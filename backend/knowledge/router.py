from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from database import GeneratedResource, KnowledgeJob, Question, User

from .config import XfyunSettings
from .errors import KnowledgeError, XfyunAPIError
from .services import get_knowledge_services
from .repository import PENDING_SUBJECT


integration_router = APIRouter(prefix="/api/integrations/xfyun", tags=["Xfyun"])
knowledge_router = APIRouter(prefix="/api/knowledge", tags=["Knowledge"])

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
SUPPORTED_EXTENSIONS = {
    ".txt", ".md", ".doc", ".docx", ".pdf", ".xls", ".xlsx", ".csv",
    ".jpg", ".jpeg", ".png", ".bmp", ".ppt", ".pptx",
}
STAGE_PROGRESS = {
    "queued": 0,
    "uploading": 8,
    "parsing": 18,
    "summarizing": 30,
    "chunking": 42,
    "classifying": 45,
    "awaiting_subject_confirmation": 48,
    "assigning_repository": 51,
    "vectorizing": 55,
    "analyzing": 68,
    "generating_resources": 78,
    "generating_graph": 88,
    "publishing": 96,
    "ready": 100,
}


class KnowledgeSearchRequest(BaseModel):
    user_id: int
    query: str = Field(min_length=1, max_length=2000)
    subject: str | None = None
    document_ids: list[int] = Field(default_factory=list)
    top_n: int = Field(default=6, ge=1, le=20)


class KnowledgeChatRequest(BaseModel):
    user_id: int
    messages: list[dict[str, str]]
    document_ids: list[int] = Field(default_factory=list)
    subject: str | None = None
    thinking_output: bool = False


class SubjectAssignmentRequest(BaseModel):
    user_id: int
    subject: str = Field(min_length=1, max_length=100)


@integration_router.get("/status")
def get_xfyun_status() -> dict[str, Any]:
    return XfyunSettings.from_env().public_status()


def validate_upload(filename: str, content: bytes) -> None:
    if Path(filename).suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="不支持的文件格式")
    if not content:
        raise HTTPException(status_code=400, detail="文件内容为空")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="单个文件不能超过 20MB")


def serialize_job(job: KnowledgeJob) -> dict[str, Any]:
    stage = "failed" if job.status == "failed" else job.stage
    progress_stage = job.stage
    return {
        "id": job.id,
        "document_id": job.document_id,
        "stage": stage,
        "failed_stage": job.stage if job.status == "failed" else None,
        "last_successful_stage": job.last_successful_stage,
        "status": job.status,
        "progress": STAGE_PROGRESS.get(progress_stage, 0),
        "retryable": bool(
            job.status == "failed"
            and (
                job.retryable
                or job.error_code in {"provider_error", "provider_transient"}
            )
        ),
        "attempts": int(job.attempts or 0),
        "error_code": job.error_code,
        "error_summary": job.error_message,
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
    }


def serialize_document(document, services, *, detailed: bool = False) -> dict[str, Any]:
    job = (
        services.repository.session.query(KnowledgeJob)
        .filter_by(document_id=document.id)
        .order_by(KnowledgeJob.id.desc())
        .first()
    )
    payload = {
        "id": document.id,
        "file_name": document.file_name,
        "subject": None if document.subject == PENDING_SUBJECT else document.subject,
        "subject_category": services.categories.serialize(
            services.categories.get(document.subject_category_id)
        ),
        "classification": {
            "subject": document.detected_subject,
            "category": document.detected_category,
            "confidence": document.classification_confidence,
            "candidates": document.classification_candidates or [],
            "evidence": document.classification_evidence,
            "language": document.classification_language,
            "source": document.subject_source,
        },
        "requires_subject_confirmation": bool(
            job and job.stage == "awaiting_subject_confirmation"
        ),
        "status": document.status,
        "file_size": document.file_size,
        "processing_model": document.processing_model or "lite",
        "parse_type": document.remote_parse_type,
        "summary": document.summary,
        "token_usage": document.token_usage or {},
        "created_at": document.created_at.isoformat() if document.created_at else None,
        "job": serialize_job(job) if job else None,
    }
    if detailed:
        chunks = services.repository.list_chunks(document.id, document.user_id)
        graph = services.repository.get_graph(document.id, document.user_id)
        resources = (
            services.repository.session.query(GeneratedResource)
            .filter_by(source_document_id=document.id, user_id=document.user_id)
            .all()
        )
        questions = (
            services.repository.session.query(Question)
            .filter_by(source_document_id=document.id, owner_user_id=document.user_id)
            .all()
        )
        payload.update(
            {
                "analysis": document.analysis or {},
                "chunks": [
                    {
                        "index": chunk.chunk_index,
                        "content": chunk.content,
                        "source_key": chunk.source_key,
                    }
                    for chunk in chunks
                ],
                "resource_ids": [row.id for row in resources],
                "question_ids": [row.id for row in questions],
                "graph_counts": {"nodes": len(graph.nodes), "edges": len(graph.edges)},
            }
        )
    return payload


@knowledge_router.post("/documents", status_code=202)
async def upload_document(
    user_id: int = Form(...),
    subject: str | None = Form(None),
    processing_model: str | None = Form(None),
    file: UploadFile = File(...),
    services=Depends(get_knowledge_services),
):
    if not services.repository.session.query(User).filter_by(id=user_id).first():
        raise HTTPException(status_code=404, detail="用户不存在")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    filename = file.filename or "document"
    validate_upload(filename, content)
    settings = getattr(services, "settings", XfyunSettings.from_env())
    model = (processing_model or settings.default_spark_model).strip()
    if model not in {"deepseek", "hybrid", "lite", "spark-x-flash", "spark-x"}:
        raise HTTPException(status_code=400, detail="不支持的 AI 模型")
    if not settings.is_model_configured(model):
        raise HTTPException(status_code=400, detail=f"AI 模型 {model} 尚未配置")
    result = services.repository.create_document(
        user_id,
        subject,
        filename,
        content,
        mime_type=file.content_type or "application/octet-stream",
        processing_model=model,
    )
    if result.created:
        await services.pipeline.enqueue(result.job.id)
    return {
        "document_id": result.document.id,
        "job_id": result.job.id,
        "status": result.job.status,
        "created": result.created,
    }


@knowledge_router.get("/subject-categories")
def list_subject_categories(services=Depends(get_knowledge_services)):
    return {
        "categories": [
            services.categories.serialize(category)
            for category in services.categories.list_active()
        ]
    }


@knowledge_router.post("/documents/{document_id}/subject/confirm", status_code=202)
async def confirm_document_subject(
    document_id: int,
    request: SubjectAssignmentRequest,
    services=Depends(get_knowledge_services),
):
    document = services.repository.get_document(document_id, request.user_id)
    if not document:
        raise HTTPException(status_code=404, detail="知识文档不存在")
    if not services.repository.requires_subject_confirmation(document_id, request.user_id):
        raise HTTPException(status_code=409, detail="当前资料不需要科目确认")
    updated = services.assignment.confirm_pending(
        document_id, request.user_id, request.subject, source="user"
    )
    job = services.repository.resume_after_subject(document_id, request.user_id)
    await services.pipeline.enqueue(job.id)
    return {
        "document_id": updated.id,
        "job_id": job.id,
        "subject": updated.subject,
        "subject_category": services.categories.serialize(
            services.categories.get(updated.subject_category_id)
        ),
        "status": "resumed",
    }


@knowledge_router.patch("/documents/{document_id}/subject")
async def update_document_subject(
    document_id: int,
    request: SubjectAssignmentRequest,
    services=Depends(get_knowledge_services),
):
    document = services.repository.get_document(document_id, request.user_id)
    if not document:
        raise HTTPException(status_code=404, detail="知识文档不存在")
    if document.status != "ready":
        raise HTTPException(status_code=409, detail="资料处理完成后才能修改科目")
    try:
        updated = await services.assignment.migrate_ready(
            document_id, request.user_id, request.subject
        )
    except XfyunAPIError as exc:
        raise HTTPException(status_code=502, detail="讯飞知识库迁移失败，本地科目未改动") from exc
    return {
        "document_id": updated.id,
        "subject": updated.subject,
        "subject_category": services.categories.serialize(
            services.categories.get(updated.subject_category_id)
        ),
        "status": "updated",
    }


@knowledge_router.get("/documents")
def list_documents(
    user_id: int,
    subject: str | None = None,
    services=Depends(get_knowledge_services),
):
    documents = services.repository.list_documents(user_id, subject=subject)
    return {"documents": [serialize_document(document, services) for document in documents]}


@knowledge_router.get("/documents/{document_id}")
def get_document(
    document_id: int,
    user_id: int,
    services=Depends(get_knowledge_services),
):
    document = services.repository.get_document(document_id, user_id)
    if not document:
        raise HTTPException(status_code=404, detail="知识文档不存在")
    return serialize_document(document, services, detailed=True)


@knowledge_router.get("/jobs/{job_id}")
def get_job(job_id: int, user_id: int, services=Depends(get_knowledge_services)):
    job = services.repository.get_job(job_id, user_id)
    if not job:
        raise HTTPException(status_code=404, detail="处理任务不存在")
    return serialize_job(job)


@knowledge_router.post("/jobs/{job_id}/retry", status_code=202)
async def retry_job(
    job_id: int,
    user_id: int,
    processing_model: str | None = None,
    services=Depends(get_knowledge_services),
):
    job = services.repository.get_job(job_id, user_id)
    if not job:
        raise HTTPException(status_code=404, detail="处理任务不存在")
    if not services.repository.get_document(job.document_id, user_id):
        raise HTTPException(status_code=409, detail="资料已删除，不能继续重试")
    if processing_model:
        settings = getattr(services, "settings", XfyunSettings.from_env())
        if processing_model not in {"deepseek", "hybrid", "lite", "spark-x-flash", "spark-x"}:
            raise HTTPException(status_code=400, detail="不支持的 AI 模型")
        if not settings.is_model_configured(processing_model):
            raise HTTPException(
                status_code=400, detail=f"AI 模型 {processing_model} 尚未配置"
            )
        services.repository.set_processing_model(
            job.document_id, user_id, processing_model
        )
    if not await services.pipeline.retry(job_id):
        raise HTTPException(status_code=409, detail="当前任务不可重试")
    return {
        "job_id": job_id,
        "status": "pending",
        "processing_model": processing_model,
    }


@knowledge_router.post("/search")
async def search(request: KnowledgeSearchRequest, services=Depends(get_knowledge_services)):
    results = await services.retriever.search(
        user_id=request.user_id,
        subject=request.subject,
        query=request.query,
        document_ids=request.document_ids,
        top_n=request.top_n,
    )
    return {"results": [item.to_dict() for item in results]}


@knowledge_router.get("/documents/{document_id}/graph")
def get_graph(
    document_id: int,
    user_id: int,
    services=Depends(get_knowledge_services),
):
    if not services.repository.get_document(document_id, user_id):
        raise HTTPException(status_code=404, detail="知识文档不存在")
    graph = services.repository.get_graph(document_id, user_id)
    return {
        "nodes": [
            {
                "id": node.id,
                "key": node.key,
                "label": node.label,
                "type": node.node_type,
                "description": node.description,
                "importance": node.importance,
            }
            for node in graph.nodes
        ],
        "edges": [
            {
                "id": edge.id,
                "source": edge.source_key,
                "target": edge.target_key,
                "relation": edge.relation,
                "label": edge.label,
                "evidence": edge.evidence,
            }
            for edge in graph.edges
        ],
    }


@knowledge_router.post("/chat")
async def chat(request: KnowledgeChatRequest, services=Depends(get_knowledge_services)):
    scope, repo_ids = services.retriever._scope(
        request.user_id,
        subject=request.subject,
        document_ids=request.document_ids,
    )
    if not scope:
        raise HTTPException(status_code=404, detail="没有可问答的知识文档")

    async def events():
        try:
            async for frame in services.chatdoc.stream_chat(
                messages=request.messages,
                repo_ids=repo_ids,
                file_ids=[item["file_id"] for item in scope],
                thinking_output=request.thinking_output,
            ):
                if frame.content:
                    yield f"data: {json.dumps({'type': 'content', 'content': frame.content}, ensure_ascii=False)}\n\n"
                if frame.file_references:
                    citations = services.retriever.resolve_references(
                        request.user_id, frame.file_references
                    )
                    yield f"data: {json.dumps({'type': 'citations', 'citations': citations}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"
        except KnowledgeError:
            yield f"data: {json.dumps({'type': 'error', 'message': '知识问答暂时不可用'}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@knowledge_router.delete("/documents/{document_id}")
async def delete_document(
    document_id: int,
    user_id: int,
    services=Depends(get_knowledge_services),
):
    document = services.repository.get_document(document_id, user_id)
    if not document:
        raise HTTPException(status_code=404, detail="知识文档不存在")
    if document.remote_file_id:
        try:
            await services.chatdoc.delete_documents([document.remote_file_id])
        except XfyunAPIError as exc:
            raise HTTPException(status_code=502, detail="讯飞远端文档删除失败，本地数据未改动") from exc
    services.repository.mark_document_deleted(document_id, user_id)
    return {"document_id": document_id, "status": "deleted"}
