import json
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, User
from knowledge.config import XfyunSettings
from knowledge.errors import XfyunAPIError, XfyunTransientError
from knowledge.retriever import KnowledgeRetriever
from knowledge.router import get_knowledge_services, knowledge_router, serialize_job
from knowledge.repository import KnowledgeRepositoryStore
from knowledge.schemas import ChatFrame, SearchHit
from knowledge.subject_assignment import SubjectAssignmentService


def test_failed_job_progress_points_to_the_stage_that_failed():
    payload = serialize_job(SimpleNamespace(
        id=7,
        document_id=3,
        stage="generating_graph",
        last_successful_stage="generating_resources",
        status="failed",
        retryable=True,
        attempts=2,
        error_code="provider_transient",
        error_message="讯飞服务暂时不可用，任务可重试。",
        updated_at=None,
    ))

    assert payload["progress"] == 88
    assert payload["failed_stage"] == "generating_graph"


class FakePipeline:
    def __init__(self):
        self.enqueued = []
        self.retried = []

    async def enqueue(self, job_id):
        self.enqueued.append(job_id)
        return True

    async def retry(self, job_id):
        self.retried.append(job_id)
        return True


class FakeChatDoc:
    def __init__(self):
        self.delete_error = None

    async def hybrid_search(self, query, **kwargs):
        return [SearchHit(file_id="remote-f1", content="DFS使用栈", score=93, chunk_index=1)]

    async def delete_documents(self, file_ids):
        if self.delete_error:
            raise self.delete_error

    async def stream_chat(self, **kwargs):
        yield ChatFrame(status=1, content="根据资料，DFS使用栈。")
        yield ChatFrame(status=99, file_references={"remote-f1": [1]})
        yield ChatFrame(status=2)


def make_client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    user = User(username="api-user", email="api@example.com", hashed_password="x")
    other = User(username="api-other", email="api-other@example.com", hashed_password="x")
    session.add_all([user, other])
    session.commit()
    store = KnowledgeRepositoryStore(session)
    chatdoc = FakeChatDoc()
    pipeline = FakePipeline()
    retriever = KnowledgeRetriever(session_factory, chatdoc)
    services = SimpleNamespace(
        repository=store,
        pipeline=pipeline,
        retriever=retriever,
        chatdoc=chatdoc,
        categories=store.categories,
        assignment=SubjectAssignmentService(store, chatdoc),
        settings=XfyunSettings(
            chatdoc_app_id="app",
            chatdoc_secret="secret",
            chatdoc_base_url="https://chatdoc.test",
            spark_api_password="x2-password",
            spark_base_url="https://spark.test/x2",
            spark_model="spark-x",
            spark_lite_api_password="lite-password",
            spark_flash_api_password="x2-password",
        ),
    )
    app = FastAPI()
    app.include_router(knowledge_router)
    app.dependency_overrides[get_knowledge_services] = lambda: services
    return TestClient(app), services, store, session, user, other


def test_upload_returns_document_and_job_and_rejects_unsupported_files():
    client, services, _, session, user, _ = make_client()
    try:
        response = client.post(
            "/api/knowledge/documents",
            data={
                "user_id": user.id,
                "subject": "数据结构",
                "processing_model": "lite",
            },
            files={"file": ("tree.pdf", b"pdf", "application/pdf")},
        )
        assert response.status_code == 202
        assert set(response.json()) >= {"document_id", "job_id", "status", "created"}
        assert services.pipeline.enqueued == [response.json()["job_id"]]
        document = services.repository.get_document(response.json()["document_id"], user.id)
        assert document.processing_model == "lite"

        rejected = client.post(
            "/api/knowledge/documents",
            data={"user_id": user.id, "subject": "算法"},
            files={"file": ("a.exe", b"x", "application/octet-stream")},
        )
        assert rejected.status_code == 400
    finally:
        session.close()


def test_document_api_reports_lite_for_legacy_empty_model():
    client, _, store, session, user, _ = make_client()
    try:
        created = store.create_document(
            user.id,
            "计算机网络",
            "legacy.pdf",
            b"legacy-pdf",
            processing_model="lite",
        )
        created.document.processing_model = ""
        session.commit()

        response = client.get(
            f"/api/knowledge/documents/{created.document.id}",
            params={"user_id": user.id},
        )

        assert response.status_code == 200
        assert response.json()["processing_model"] == "lite"
    finally:
        session.close()


def test_upload_rejects_unknown_or_unconfigured_model():
    client, services, _, session, user, _ = make_client()
    try:
        unknown = client.post(
            "/api/knowledge/documents",
            data={"user_id": user.id, "processing_model": "unknown"},
            files={"file": ("unknown.pdf", b"pdf", "application/pdf")},
        )
        services.settings = XfyunSettings(
            chatdoc_app_id="app",
            chatdoc_secret="secret",
            chatdoc_base_url="https://chatdoc.test",
            spark_api_password="x2-password",
            spark_base_url="https://spark.test/x2",
            spark_model="spark-x",
        )
        unavailable = client.post(
            "/api/knowledge/documents",
            data={"user_id": user.id, "processing_model": "lite"},
            files={"file": ("lite.pdf", b"pdf", "application/pdf")},
        )

        assert unknown.status_code == 400
        assert unavailable.status_code == 400
    finally:
        session.close()


def test_upload_accepts_hybrid_when_lite_and_flash_are_both_configured():
    client, services, _, session, user, _ = make_client()
    try:
        response = client.post(
            "/api/knowledge/documents",
            data={"user_id": user.id, "processing_model": "hybrid"},
            files={"file": ("hybrid.pdf", b"hybrid-pdf", "application/pdf")},
        )

        assert response.status_code == 202
        document = services.repository.get_document(
            response.json()["document_id"], user.id
        )
        assert document.processing_model == "hybrid"
    finally:
        session.close()


def test_upload_accepts_explicit_flash_model():
    client, services, _, session, user, _ = make_client()
    try:
        response = client.post(
            "/api/knowledge/documents",
            data={"user_id": user.id, "processing_model": "spark-x-flash"},
            files={"file": ("flash.pdf", b"flash-pdf", "application/pdf")},
        )

        assert response.status_code == 202
        document = services.repository.get_document(
            response.json()["document_id"], user.id
        )
        assert document.processing_model == "spark-x-flash"
    finally:
        session.close()


def test_retry_can_switch_failed_document_to_lite():
    client, services, store, session, user, _ = make_client()
    try:
        created = store.create_document(
            user.id,
            "算法",
            "retry.pdf",
            b"pdf",
            processing_model="spark-x",
        )
        store.record_failure(
            created.job.id,
            error_code="provider_transient",
            message="temporary",
            retryable=True,
        )

        response = client.post(
            f"/api/knowledge/jobs/{created.job.id}/retry",
            params={"user_id": user.id, "processing_model": "lite"},
        )

        assert response.status_code == 202
        assert store.get_document(created.document.id, user.id).processing_model == "lite"
        assert services.pipeline.retried == [created.job.id]
    finally:
        session.close()


def test_retry_rejects_a_job_after_its_document_was_deleted():
    client, services, store, session, user, _ = make_client()
    try:
        created = store.create_document(user.id, "算法", "deleted.pdf", b"pdf")
        store.record_failure(
            created.job.id,
            error_code="provider_transient",
            message="temporary",
            retryable=True,
        )
        store.mark_document_deleted(created.document.id, user.id)

        response = client.post(
            f"/api/knowledge/jobs/{created.job.id}/retry",
            params={"user_id": user.id, "processing_model": "lite"},
        )

        assert response.status_code == 409
        assert services.pipeline.retried == []
    finally:
        session.close()


def test_manual_retry_allows_generic_provider_failure_from_checkpoint():
    client, services, store, session, user, _ = make_client()
    try:
        created = store.create_document(
            user.id,
            "数学",
            "provider-error.pdf",
            b"provider-error",
            processing_model="lite",
        )
        store.record_failure(
            created.job.id,
            error_code="provider_error",
            message="讯飞服务处理失败。",
            retryable=False,
        )

        detail = client.get(
            f"/api/knowledge/documents/{created.document.id}",
            params={"user_id": user.id},
        )
        response = client.post(
            f"/api/knowledge/jobs/{created.job.id}/retry",
            params={"user_id": user.id, "processing_model": "hybrid"},
        )

        assert detail.json()["job"]["retryable"] is True
        assert response.status_code == 202
        assert services.pipeline.retried == [created.job.id]
        assert store.get_document(created.document.id, user.id).processing_model == "hybrid"
    finally:
        session.close()


def test_upload_without_subject_and_confirm_ambiguous_document():
    client, services, store, session, user, _ = make_client()
    try:
        response = client.post(
            "/api/knowledge/documents",
            data={"user_id": user.id},
            files={"file": ("limits.pdf", b"pdf", "application/pdf")},
        )
        assert response.status_code == 202
        document_id = response.json()["document_id"]
        store.save_classification(
            document_id,
            subject="高等数学",
            category="微积分",
            confidence=0.70,
            candidates=[{"subject": "高等数学", "confidence": 0.70}],
            evidence="极限与导数",
            language="zh",
        )
        store.pause_for_subject(response.json()["job_id"])

        detail = client.get(
            f"/api/knowledge/documents/{document_id}", params={"user_id": user.id}
        )
        assert detail.json()["subject"] is None
        assert detail.json()["requires_subject_confirmation"] is True
        assert detail.json()["classification"]["subject"] == "高等数学"

        confirmed = client.post(
            f"/api/knowledge/documents/{document_id}/subject/confirm",
            json={"user_id": user.id, "subject": "高数"},
        )
        assert confirmed.status_code == 202
        assert confirmed.json()["subject"] == "高等数学"
        assert confirmed.json()["subject_category"]["category_code"].startswith("subject_")
        assert services.pipeline.enqueued[-1] == response.json()["job_id"]
    finally:
        session.close()


def test_subject_confirmation_rejects_another_user():
    client, _, store, session, user, other = make_client()
    try:
        created = store.create_document(user.id, None, "x.pdf", b"pdf")
        store.pause_for_subject(created.job.id)
        response = client.post(
            f"/api/knowledge/documents/{created.document.id}/subject/confirm",
            json={"user_id": other.id, "subject": "数学"},
        )
        assert response.status_code == 404
    finally:
        session.close()


def test_list_detail_and_job_enforce_ownership():
    client, _, store, session, user, other = make_client()
    try:
        created = store.create_document(user.id, "算法", "lesson.pdf", b"pdf")
        listing = client.get("/api/knowledge/documents", params={"user_id": user.id})
        detail = client.get(
            f"/api/knowledge/documents/{created.document.id}", params={"user_id": user.id}
        )
        job = client.get(f"/api/knowledge/jobs/{created.job.id}", params={"user_id": user.id})
        forbidden = client.get(
            f"/api/knowledge/documents/{created.document.id}", params={"user_id": other.id}
        )

        assert listing.status_code == 200 and len(listing.json()["documents"]) == 1
        assert detail.status_code == 200
        assert job.status_code == 200 and job.json()["progress"] == 0
        assert forbidden.status_code == 404
    finally:
        session.close()


def test_search_graph_and_chat_return_traceable_citations():
    client, _, store, session, user, _ = make_client()
    try:
        created = store.create_document(user.id, "数据结构", "tree.pdf", b"pdf")
        store.set_remote_document(created.document.id, "remote-f1", "TEXT")
        store.replace_chunks(
            created.document.id,
            user.id,
            [{"index": 1, "content": "DFS使用栈", "source_key": "remote-f1:1"}],
        )
        store.replace_graph(
            created.document.id,
            user.id,
            [{"key": "dfs", "label": "DFS"}],
            [],
        )

        search = client.post(
            "/api/knowledge/search",
            json={"user_id": user.id, "query": "DFS", "document_ids": [created.document.id]},
        )
        graph = client.get(
            f"/api/knowledge/documents/{created.document.id}/graph",
            params={"user_id": user.id},
        )
        chat = client.post(
            "/api/knowledge/chat",
            json={
                "user_id": user.id,
                "messages": [{"role": "user", "content": "DFS使用什么？"}],
                "document_ids": [created.document.id],
            },
        )

        assert search.status_code == 200
        assert search.json()["results"][0]["citation"]["document_id"] == created.document.id
        assert search.json()["results"][0]["citation"]["chunk_index"] == 1
        assert graph.json()["nodes"][0]["key"] == "dfs"
        assert chat.headers["content-type"].startswith("text/event-stream")
        events = [json.loads(line[6:]) for line in chat.text.splitlines() if line.startswith("data: ")]
        assert events[0]["type"] == "content"
        assert events[1]["type"] == "citations"
        assert events[1]["citations"][0]["document_id"] == created.document.id
    finally:
        session.close()


def test_search_falls_back_to_persisted_document_chunks_when_chatdoc_retrieval_fails():
    client, services, store, session, user, _ = make_client()
    try:
        created = store.create_document(user.id, "计算机组成原理", "io.pdf", b"pdf")
        store.set_remote_document(created.document.id, "remote-io", "TEXT")
        store.replace_chunks(
            created.document.id,
            user.id,
            [{"index": 2, "content": "I/O占主存地址空间时使用访存指令。", "source_key": "remote-io:2"}],
        )

        async def unavailable_search(*args, **kwargs):
            raise XfyunAPIError("ChatDoc retrieval unavailable", code=64010)

        services.chatdoc.hybrid_search = unavailable_search
        response = client.post(
            "/api/knowledge/search",
            json={"user_id": user.id, "query": "I/O占主存地址空间", "subject": "计算机组成原理", "top_n": 3},
        )

        assert response.status_code == 200
        assert response.json()["results"][0]["content"] == "I/O占主存地址空间时使用访存指令。"
        assert response.json()["results"][0]["citation"]["document_id"] == created.document.id
    finally:
        session.close()


def test_delete_only_marks_local_state_after_remote_success():
    client, services, store, session, user, _ = make_client()
    try:
        created = store.create_document(user.id, "算法", "lesson.pdf", b"pdf")
        store.set_remote_document(created.document.id, "remote-f1", "TEXT")
        services.chatdoc.delete_error = XfyunTransientError("temporary")
        failed = client.delete(
            f"/api/knowledge/documents/{created.document.id}", params={"user_id": user.id}
        )
        assert failed.status_code == 502
        assert store.get_document(created.document.id, user.id) is not None

        services.chatdoc.delete_error = None
        deleted = client.delete(
            f"/api/knowledge/documents/{created.document.id}", params={"user_id": user.id}
        )
        assert deleted.status_code == 200
        assert store.get_document(created.document.id, user.id) is None
    finally:
        session.close()
