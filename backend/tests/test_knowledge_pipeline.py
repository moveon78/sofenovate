import asyncio
import io
import json
import zipfile
from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base, User
from knowledge.errors import XfyunAPIError, XfyunAuthorizationError, XfyunTransientError
from knowledge.pipeline import (
    DOCUMENT_ANALYSIS_SCHEMA,
    KNOWLEDGE_GRAPH_SCHEMA,
    LEARNING_PACK_SCHEMA,
    KnowledgePipeline,
)
from knowledge.repository import KnowledgeRepositoryStore
from knowledge.schemas import (
    DocumentChunk,
    DocumentSummary,
    RemoteFileStatus,
    StructuredResult,
    TokenUsage,
    UploadedDocument,
)


class FakeChatDoc:
    def __init__(self):
        self.upload_calls = 0
        self.vectorize_calls = 0
        self.vectorized = False
        self.failure = None
        self.add_calls = []
        self.split_calls = 0

    async def create_repository(self, name, **kwargs):
        return "repo-remote"

    async def upload_document(self, filename, content, repo_ids=None):
        self.upload_calls += 1
        if self.failure:
            raise self.failure
        return UploadedDocument("file-remote", "TEXT", 1)

    async def get_file_status(self, file_ids):
        status = "vectored" if self.vectorized else "splited"
        return [RemoteFileStatus(file_ids[0], status)]

    async def start_summary(self, file_id):
        return None

    async def query_summary(self, file_id):
        return DocumentSummary("done", "这是一份树结构课程概要")

    async def split_document(self, file_id, **kwargs):
        self.split_calls += 1
        return None

    async def vectorize(self, file_ids):
        self.vectorize_calls += 1
        self.vectorized = True

    async def list_chunks(self, file_id, **kwargs):
        return [
            DocumentChunk(index=0, content="树由节点和边组成", chunk_id="c0"),
            DocumentChunk(index=1, content="深度优先遍历使用栈", chunk_id="c1"),
        ]

    async def add_files_to_repository(self, repo_id, file_ids):
        self.add_calls.append((repo_id, file_ids))
        return []


def test_lite_generation_schemas_bound_large_collections_to_fit_4k_output():
    assert DOCUMENT_ANALYSIS_SCHEMA["properties"]["concepts"]["maxItems"] <= 12
    assert LEARNING_PACK_SCHEMA["properties"]["resources"]["maxItems"] <= 4
    assert LEARNING_PACK_SCHEMA["properties"]["questions"]["maxItems"] <= 8
    assert KNOWLEDGE_GRAPH_SCHEMA["properties"]["nodes"]["maxItems"] <= 20
    assert KNOWLEDGE_GRAPH_SCHEMA["properties"]["edges"]["maxItems"] <= 30


def test_sparse_remote_docx_chunks_fall_back_to_local_document_text():
    paragraphs = [f"第{index}段 计算机网络协议与可靠传输知识。" * 8 for index in range(20)]
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body>'
        + "".join(f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>" for text in paragraphs)
        + "</w:body></w:document>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", document_xml)
    document = SimpleNamespace(file_name="network.docx", file_content=buffer.getvalue())
    remote = [DocumentChunk(index=0, content="尾部答案片段", chunk_id="remote-0")]

    chunks = KnowledgePipeline._prefer_local_docx_chunks(document, remote)

    assert len(chunks) >= 2
    assert chunks[0].metadata["source"] == "local_docx_fallback"
    assert "第0段" in chunks[0].content


def test_analysis_uses_local_docx_when_remote_chunk_api_is_unavailable():
    pipeline, store, session, user, created, chatdoc, _ = make_pipeline()
    paragraphs = [f"第{index}段 信号卷积与频域分析。" * 10 for index in range(30)]
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body>'
        + "".join(f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>" for text in paragraphs)
        + "</w:body></w:document>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", document_xml)

    async def unavailable_chunks(file_id, **kwargs):
        raise XfyunAPIError("chunk service unavailable", code=60020)

    try:
        document = store.get_document_internal(created.document.id)
        document.file_name = "signals.docx"
        document.file_content = buffer.getvalue()
        document.remote_file_id = "remote-signals"
        session.commit()
        chatdoc.list_chunks = unavailable_chunks

        asyncio.run(pipeline._analyze(document.id))

        chunks = store.list_chunks(document.id, user.id)
        assert len(chunks) >= 2
        assert chunks[0].chunk_metadata["source"] == "local_docx_fallback"
        assert "第0段" in chunks[0].content
    finally:
        session.close()


def test_retry_rewinds_sparse_docx_to_vectorizing_before_reanalysis():
    pipeline, store, session, user, created, _, _ = make_pipeline()
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body>'
        + "".join(
            f"<w:p><w:r><w:t>第{index}段 信号卷积与傅里叶变换详细推导。</w:t></w:r></w:p>"
            for index in range(160)
        )
        + "</w:body></w:document>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", document_xml)
    try:
        document = store.get_document_internal(created.document.id)
        document.file_name = "signals.docx"
        document.file_content = buffer.getvalue()
        session.commit()
        store.replace_chunks(
            document.id,
            user.id,
            [{"index": 0, "content": "尾部答案片段", "source_key": "remote:0"}],
        )
        store.update_job_stage(created.job.id, "analyzing")
        store.record_failure(
            created.job.id,
            error_code="provider_transient",
            message="temporary",
            retryable=True,
        )

        assert asyncio.run(pipeline.retry(created.job.id)) is True

        job = store.get_job(created.job.id, user.id)
        assert job.stage == "vectorizing"
        assert job.last_successful_stage == "vectorizing"
    finally:
        session.close()


def test_lite_generation_context_stays_inside_a_compact_input_budget():
    pipeline, store, session, user, created, _, _ = make_pipeline()
    try:
        document = store.get_document(created.document.id, user.id)
        document.summary = "信号与系统课程概要" * 30
        document.analysis = {
            "title": "信号与系统",
            "concepts": ["卷积", "傅里叶变换", "频谱"],
            "learning_objectives": ["掌握卷积计算"],
        }
        chunks = [
            SimpleNamespace(chunk_index=index, content=f"分段{index} " + "连续时间信号分析" * 180)
            for index in range(8)
        ]

        context = pipeline._build_generation_context(
            document, chunks, model_id="lite"
        )
        encoded = json.dumps(context, ensure_ascii=False)

        assert len(encoded) <= 6200
        assert context["source_chunks"]
        assert context["analysis"]["concepts"] == ["卷积", "傅里叶变换", "频谱"]
    finally:
        session.close()


class FakeSpark:
    def __init__(self, classification=None):
        self.calls = []
        self.classification = classification or {
            "subject": "数据结构",
            "category": "计算机基础",
            "confidence": 0.94,
            "alternatives": [{"subject": "算法", "confidence": 0.55}],
            "evidence": "内容讨论树结构和深度优先遍历",
            "language": "zh",
        }

    async def structured(self, *, tool_name, **kwargs):
        self.calls.append({"tool_name": tool_name, **kwargs})
        if tool_name == "submit_subject_classification":
            data = self.classification
        elif tool_name == "submit_document_analysis":
            data = {
                "title": "树结构",
                "concepts": ["树", "深度优先遍历"],
                "prerequisites": ["栈"],
                "learning_objectives": ["掌握遍历"],
            }
        elif tool_name == "submit_learning_pack":
            data = {
                "resources": [{"type": "lecture_doc", "title": "树结构讲义", "content": "内容"}],
                "questions": [{"title": "DFS使用什么结构？", "answer": "栈"}],
            }
        else:
            data = {
                "nodes": [
                    {"key": "tree", "label": "树", "type": "concept"},
                    {"key": "dfs", "label": "深度优先遍历", "type": "method"},
                ],
                "edges": [
                    {"source_key": "tree", "target_key": "dfs", "relation": "includes"}
                ],
            }
        return StructuredResult(data, TokenUsage(10, 5, 15), "sid")


class FakePublisher:
    def __init__(self):
        self.calls = []

    def publish_resources(self, document_id, user_id):
        self.calls.append("resources")

    def publish_questions(self, document_id, user_id):
        self.calls.append("questions")

    def publish_graph(self, document_id, user_id):
        self.calls.append("graph")


def make_pipeline():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    user = User(username="learner", email="learner@example.com", hashed_password="x")
    session.add(user)
    session.commit()
    store = KnowledgeRepositoryStore(session)
    created = store.create_document(user.id, "数据结构", "tree.pdf", b"pdf")
    chatdoc = FakeChatDoc()
    publisher = FakePublisher()
    pipeline = KnowledgePipeline(
        store,
        chatdoc,
        FakeSpark(),
        publisher,
        poll_interval=0,
        max_poll_attempts=2,
    )
    return pipeline, store, session, user, created, chatdoc, publisher


def test_pipeline_relies_on_client_retries_without_multiplying_whole_ai_stages():
    pipeline, _, session, _, _, _, _ = make_pipeline()
    try:
        assert pipeline.max_stage_attempts == 1
    finally:
        session.close()


def make_provisional_pipeline(classification):
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    user = User(username="learner", email="learner@example.com", hashed_password="x")
    session.add(user)
    session.commit()
    store = KnowledgeRepositoryStore(session)
    created = store.create_document(user.id, None, "lesson.pdf", b"pdf")
    chatdoc = FakeChatDoc()
    publisher = FakePublisher()
    pipeline = KnowledgePipeline(
        store,
        chatdoc,
        FakeSpark(classification),
        publisher,
        poll_interval=0,
        max_poll_attempts=2,
    )
    return pipeline, store, session, user, created, chatdoc, publisher


def test_pipeline_reaches_ready_and_records_checkpoints():
    pipeline, store, session, user, created, _, publisher = make_pipeline()
    try:
        asyncio.run(pipeline.run(created.job.id))

        job = store.get_job(created.job.id, user.id)
        document = store.get_document(created.document.id, user.id)
        assert job.stage == "ready"
        assert job.status == "completed"
        assert document.status == "ready"
        assert document.summary == "这是一份树结构课程概要"
        assert publisher.calls == ["resources", "questions", "graph"]
        assert len(store.list_chunks(document.id, user.id)) == 2
        assert len(store.get_graph(document.id, user.id).nodes) == 2
    finally:
        session.close()


def test_low_confidence_pauses_before_vectorizing():
    pipeline, store, session, user, created, chatdoc, publisher = make_provisional_pipeline(
        {
            "subject": "人工智能",
            "category": "机器学习",
            "confidence": 0.76,
            "alternatives": [{"subject": "数据结构", "confidence": 0.69}],
            "evidence": "同时出现模型与树算法",
            "language": "zh",
        }
    )
    try:
        asyncio.run(pipeline.run(created.job.id))
        job = store.get_job(created.job.id, user.id)
        document = store.get_document(created.document.id, user.id)
        assert job.stage == "awaiting_subject_confirmation"
        assert job.status == "awaiting_input"
        assert document.detected_subject == "人工智能"
        assert chatdoc.vectorize_calls == 0
        assert publisher.calls == []
    finally:
        session.close()


def test_high_confidence_assigns_repository_then_finishes():
    pipeline, store, session, user, created, chatdoc, _ = make_provisional_pipeline(
        {
            "subject": "量子信息",
            "category": "量子计算",
            "confidence": 0.93,
            "alternatives": [{"subject": "物理", "confidence": 0.50}],
            "evidence": "讨论量子比特和量子门",
            "language": "zh",
        }
    )
    try:
        asyncio.run(pipeline.run(created.job.id))
        document = store.get_document(created.document.id, user.id)
        assert document.subject == "量子信息"
        assert document.subject_category_id is not None
        assert chatdoc.add_calls == [("repo-remote", ["file-remote"])]
        assert store.get_job(created.job.id, user.id).stage == "ready"
    finally:
        session.close()


def test_retry_resumes_after_last_successful_stage_without_reupload():
    pipeline, store, session, user, created, chatdoc, _, = make_pipeline()
    try:
        store.set_remote_repository(created.document.repository_id, "repo-remote")
        store.set_remote_document(created.document.id, "file-remote", "TEXT")
        store.update_job_stage(created.job.id, "chunking")
        store.record_failure(
            created.job.id,
            error_code="temporary",
            message="temporary",
            retryable=True,
        )

        asyncio.run(pipeline.retry(created.job.id, run_immediately=True))

        assert store.get_job(created.job.id, user.id).stage == "ready"
        assert chatdoc.upload_calls == 0
        assert chatdoc.vectorize_calls == 1
    finally:
        session.close()


def test_chunk_skips_duplicate_split_when_remote_is_already_splited():
    pipeline, store, session, _, created, chatdoc, _ = make_pipeline()
    try:
        store.set_remote_document(created.document.id, "file-remote", "TEXT")

        asyncio.run(pipeline._chunk(created.document.id))

        assert chatdoc.split_calls == 0
    finally:
        session.close()


def test_chunk_waits_for_remote_completion_after_ambiguous_provider_error():
    pipeline, store, session, _, created, chatdoc, _ = make_pipeline()
    statuses = iter(["parsing", "parsing", "splited"])

    async def changing_status(file_ids):
        return [RemoteFileStatus(file_ids[0], next(statuses))]

    async def accepted_but_response_failed(file_id, **kwargs):
        chatdoc.split_calls += 1
        raise XfyunAPIError("ambiguous provider response", code=1001)

    chatdoc.get_file_status = changing_status
    chatdoc.split_document = accepted_but_response_failed
    store.set_remote_document(created.document.id, "file-remote", "TEXT")
    try:
        asyncio.run(pipeline._chunk(created.document.id))

        assert chatdoc.split_calls == 1
    finally:
        session.close()


def test_startup_requeues_ambiguous_chunk_failure_without_reupload():
    pipeline, store, session, user, created, chatdoc, _ = make_pipeline()
    try:
        store.set_remote_document(created.document.id, "file-remote", "TEXT")
        store.update_job_stage(created.job.id, "summarizing")
        store.record_failure(
            created.job.id,
            error_code="provider_error",
            message="讯飞服务处理失败。",
            retryable=False,
        )

        recovered = asyncio.run(pipeline.recover_pending())
        job = store.get_job(created.job.id, user.id)

        assert recovered == [created.job.id]
        assert job.status == "pending"
        assert job.retryable is True
        assert chatdoc.upload_calls == 0
    finally:
        session.close()


def test_startup_requeues_legacy_structured_output_failure():
    pipeline, store, session, user, created, _, _ = make_pipeline()
    try:
        store.set_remote_document(created.document.id, "file-remote", "TEXT")
        store.update_job_stage(created.job.id, "chunking")
        store.record_failure(
            created.job.id,
            error_code="provider_error",
            message="讯飞服务处理失败。",
            retryable=False,
        )

        recovered = asyncio.run(pipeline.recover_pending())
        job = store.get_job(created.job.id, user.id)

        assert recovered == [created.job.id]
        assert job.status == "pending"
        assert job.stage == "chunking"
        assert job.retryable is True
    finally:
        session.close()


def test_startup_requeues_learning_pack_failure_after_analysis():
    pipeline, store, session, user, created, _, _ = make_pipeline()
    try:
        store.set_remote_document(created.document.id, "file-remote", "TEXT")
        store.update_job_stage(created.job.id, "analyzing")
        store.record_failure(
            created.job.id,
            error_code="provider_error",
            message="讯飞服务处理失败。",
            retryable=False,
        )

        recovered = asyncio.run(pipeline.recover_pending())
        job = store.get_job(created.job.id, user.id)

        assert recovered == [created.job.id]
        assert job.status == "pending"
        assert job.stage == "analyzing"
        assert job.retryable is True
    finally:
        session.close()


def test_learning_pack_generation_splits_resources_and_questions_for_lite():
    pipeline, _, session, _, created, _, _ = make_pipeline()
    try:
        asyncio.run(pipeline._generate_resources(created.document.id))

        calls = [
            item for item in pipeline.spark.calls
            if item["tool_name"] == "submit_learning_pack"
        ]
        assert len(calls) == 2
        assert all(call["max_tokens"] == 2200 for call in calls)
        assert calls[0]["schema"]["required"] == ["resources"]
        assert calls[1]["schema"]["required"] == ["questions"]
    finally:
        session.close()


def test_startup_requeues_graph_failure_after_learning_pack():
    pipeline, store, session, user, created, _, _ = make_pipeline()
    try:
        store.set_remote_document(created.document.id, "file-remote", "TEXT")
        store.update_job_stage(created.job.id, "generating_resources")
        store.record_failure(
            created.job.id,
            error_code="provider_error",
            message="讯飞服务处理失败。",
            retryable=False,
        )

        recovered = asyncio.run(pipeline.recover_pending())
        job = store.get_job(created.job.id, user.id)

        assert recovered == [created.job.id]
        assert job.status == "pending"
        assert job.stage == "generating_resources"
        assert job.retryable is True
    finally:
        session.close()


def test_graph_generation_caps_output_and_avoids_forced_thinking():
    pipeline, _, session, _, created, _, _ = make_pipeline()
    try:
        asyncio.run(pipeline._generate_graph(created.document.id))

        call = next(
            item for item in pipeline.spark.calls
            if item["tool_name"] == "submit_knowledge_graph"
        )
        assert call["max_tokens"] == 3000
        assert call["thinking"] == "disabled"
    finally:
        session.close()


def test_repository_assignment_recovers_from_remote_duplicate_name():
    pipeline, store, session, user, created, chatdoc, _ = make_pipeline()
    names = []

    async def duplicate_then_create(name, **kwargs):
        names.append(name)
        if len(names) == 1:
            raise XfyunAPIError("duplicate repository", code=64001)
        return "repo-recovered"

    chatdoc.create_repository = duplicate_then_create
    try:
        store.set_remote_document(created.document.id, "file-remote", "TEXT")
        asyncio.run(pipeline._assign_repository(created.document.id))

        repository = store.get_repository(created.document.repository_id)
        assert names[0] != names[1]
        assert repository.name == names[1]
        assert repository.remote_repo_id == "repo-recovered"
        assert chatdoc.add_calls == [("repo-recovered", ["file-remote"])]
    finally:
        session.close()


def test_learning_pack_uses_document_persisted_model():
    pipeline, store, session, user, created, _, _ = make_pipeline()
    selected_models = []
    client = pipeline.spark

    class ModelRouter:
        def for_model(self, model):
            selected_models.append(model)
            return client

    try:
        store.set_processing_model(created.document.id, user.id, "lite")
        pipeline.spark = ModelRouter()

        asyncio.run(pipeline._generate_resources(created.document.id))

        assert selected_models == ["lite", "lite"]
    finally:
        session.close()


def test_learning_pack_uses_lite_for_legacy_document_without_model():
    pipeline, store, session, user, created, _, _ = make_pipeline()
    selected_models = []
    client = pipeline.spark

    class ModelRouter:
        def for_model(self, model):
            selected_models.append(model)
            return client

    try:
        document = store.get_document(created.document.id, user.id)
        document.processing_model = ""
        session.commit()
        pipeline.spark = ModelRouter()

        asyncio.run(pipeline._generate_resources(created.document.id))

        assert selected_models == ["lite", "lite"]
    finally:
        session.close()


def test_hybrid_document_uses_flash_for_all_strict_learning_artifacts():
    pipeline, store, session, user, created, _, _ = make_pipeline()
    selected_models = []
    client = pipeline.spark

    class ModelRouter:
        def for_model(self, model):
            selected_models.append(model)
            return client

    try:
        store.set_processing_model(created.document.id, user.id, "hybrid")
        pipeline.spark = ModelRouter()

        asyncio.run(pipeline._generate_resources(created.document.id))
        asyncio.run(pipeline._generate_graph(created.document.id))

        assert selected_models == ["spark-x-flash", "spark-x-flash", "spark-x-flash"]
    finally:
        session.close()


def test_hybrid_graph_falls_back_to_lite_after_flash_transient_failure():
    pipeline, store, session, user, created, _, _ = make_pipeline()
    selected_models = []

    class GraphClient:
        def __init__(self, model_id):
            self.model_id = model_id

        async def structured(self, **kwargs):
            selected_models.append(self.model_id)
            if self.model_id == "spark-x-flash":
                raise XfyunTransientError("empty X2 tool response")
            return StructuredResult(
                {
                    "nodes": [
                        {"key": "tree", "label": "树", "type": "concept"},
                        {"key": "dfs", "label": "深度优先遍历", "type": "method"},
                    ],
                    "edges": [
                        {"source_key": "tree", "target_key": "dfs", "relation": "includes"}
                    ],
                },
                TokenUsage(10, 5, 15),
                "sid-lite",
            )

    class ModelRouter:
        def for_model(self, model):
            return GraphClient(model)

    try:
        store.set_processing_model(created.document.id, user.id, "hybrid")
        pipeline.spark = ModelRouter()

        asyncio.run(pipeline._generate_graph(created.document.id))

        graph = store.get_graph(created.document.id, user.id)
        assert selected_models == ["spark-x-flash", "lite"]
        assert len(graph.nodes) == 2
        assert len(graph.edges) == 1
    finally:
        session.close()


def test_hybrid_analysis_falls_back_to_lite_after_flash_transient_failure():
    pipeline, store, session, user, created, _, _ = make_pipeline()
    selected_models = []

    class AnalysisClient:
        def __init__(self, model_id):
            self.model_id = model_id

        async def structured(self, **kwargs):
            selected_models.append(self.model_id)
            if self.model_id == "spark-x-flash":
                raise XfyunTransientError("invalid Lite structured output")
            return StructuredResult(
                {
                    "title": "计算机网络",
                    "concepts": ["TCP"],
                    "prerequisites": [],
                    "learning_objectives": ["理解可靠传输"],
                },
                TokenUsage(10, 5, 15),
                "sid-flash",
            )

    class ModelRouter:
        def for_model(self, model):
            return AnalysisClient(model)

    try:
        store.set_processing_model(created.document.id, user.id, "hybrid")
        pipeline.spark = ModelRouter()

        asyncio.run(pipeline._analyze(created.document.id))

        document = store.get_document(created.document.id, user.id)
        assert selected_models == ["spark-x-flash", "lite"]
        assert document.analysis["title"] == "计算机网络"
    finally:
        session.close()


def test_hybrid_primary_model_timeout_is_bounded_before_fallback():
    pipeline, store, session, user, created, _, _ = make_pipeline()
    selected_models = []

    class SlowClient:
        def __init__(self, model_id):
            self.model_id = model_id

        async def structured(self, **kwargs):
            selected_models.append(self.model_id)
            if self.model_id == "spark-x-flash":
                await asyncio.sleep(1)
            return StructuredResult(
                {
                    "title": "网络",
                    "concepts": [],
                    "prerequisites": [],
                    "learning_objectives": ["完成复习"],
                },
                TokenUsage(10, 5, 15),
                "sid-flash",
            )

    class ModelRouter:
        def for_model(self, model):
            return SlowClient(model)

    try:
        store.set_processing_model(created.document.id, user.id, "hybrid")
        pipeline.spark = ModelRouter()
        pipeline.model_task_timeout = 0.01

        asyncio.run(pipeline._analyze(created.document.id))

        assert selected_models == ["spark-x-flash", "lite"]
    finally:
        session.close()


def test_learning_pack_persists_resources_before_both_question_models_fail():
    pipeline, store, session, user, created, _, _ = make_pipeline()

    class PackClient:
        def __init__(self, model_id):
            self.model_id = model_id

        async def structured(self, *, schema, **kwargs):
            if schema["required"] == ["resources"]:
                return StructuredResult(
                    {"resources": [{"type": "lecture_doc", "title": "树结构讲义", "content": "内容"}]},
                    TokenUsage(10, 5, 15),
                    "sid-resource",
                )
            raise XfyunTransientError(f"{self.model_id} question failure")

    class ModelRouter:
        def for_model(self, model):
            return PackClient(model)

    try:
        store.set_processing_model(created.document.id, user.id, "hybrid")
        pipeline.spark = ModelRouter()

        try:
            asyncio.run(pipeline._generate_resources(created.document.id))
        except XfyunTransientError:
            pass
        else:
            raise AssertionError("question generation should fail after resources are saved")

        document = store.get_document(created.document.id, user.id)
        pack = (document.analysis or {}).get("learning_pack") or {}
        assert len(pack.get("resources") or []) == 1
        assert pack.get("questions") == []
    finally:
        session.close()


def test_learning_pack_retry_reuses_persisted_resources():
    pipeline, store, session, user, created, _, _ = make_pipeline()
    document = store.get_document(created.document.id, user.id)
    document.analysis = {
        "learning_pack": {
            "resources": [{"type": "lecture_doc", "title": "已生成讲义", "content": "保留内容"}],
            "questions": [],
        }
    }
    session.commit()
    required_calls = []

    class PackClient:
        model_id = "lite"

        async def structured(self, *, schema, **kwargs):
            required_calls.append(schema["required"])
            return StructuredResult(
                {"questions": [{"title": "DFS 使用什么结构？", "answer": "栈"}]},
                TokenUsage(10, 5, 15),
                "sid-question",
            )

    class ModelRouter:
        def for_model(self, model):
            return PackClient()

    try:
        pipeline.spark = ModelRouter()

        asyncio.run(pipeline._generate_resources(created.document.id))

        refreshed = store.get_document(created.document.id, user.id)
        pack = refreshed.analysis["learning_pack"]
        assert required_calls == [["questions"]]
        assert pack["resources"][0]["title"] == "已生成讲义"
        assert len(pack["questions"]) == 1
    finally:
        session.close()


def test_pipeline_failure_records_current_stage_and_safe_provider_diagnostic():
    pipeline, store, session, user, created, _, _ = make_pipeline()

    async def graph_timeout(document_id):
        raise XfyunTransientError("upstream read timeout", code=504)

    try:
        store.update_job_stage(created.job.id, "generating_resources")
        pipeline.handlers["generating_graph"] = graph_timeout

        asyncio.run(pipeline.run(created.job.id))

        job = store.get_job(created.job.id, user.id)
        diagnostic = (job.checkpoint or {}).get("last_failure") or {}
        assert job.stage == "generating_graph"
        assert diagnostic["stage"] == "generating_graph"
        assert diagnostic["type"] == "XfyunTransientError"
        assert diagnostic["provider_code"] == 504
        assert "upstream read timeout" not in (job.error_message or "")
    finally:
        session.close()


def test_transient_and_authorization_failures_are_classified():
    for error, retryable in [
        (XfyunTransientError("provider timeout"), True),
        (XfyunAuthorizationError("invalid capability"), False),
    ]:
        pipeline, store, session, user, created, chatdoc, _ = make_pipeline()
        try:
            chatdoc.failure = error
            asyncio.run(pipeline.run(created.job.id))
            job = store.get_job(created.job.id, user.id)
            assert job.status == "failed"
            assert job.retryable is retryable
            assert "provider timeout" not in (job.error_message or "")
            assert "invalid capability" not in (job.error_message or "")
        finally:
            session.close()


def test_recovery_enqueues_pending_jobs_once():
    pipeline, _, session, _, created, _, _ = make_pipeline()

    async def scenario():
        recovered = await pipeline.recover_pending()
        duplicate = await pipeline.enqueue(created.job.id)
        return recovered, duplicate, pipeline.queue.qsize()

    try:
        recovered, duplicate, queue_size = asyncio.run(scenario())
        assert recovered == [created.job.id]
        assert duplicate is False
        assert queue_size == 1
    finally:
        session.close()


def test_concurrency_is_capped_at_two():
    active = 0
    maximum = 0

    class SlowRepository:
        def claim_job(self, job_id):
            return SimpleNamespace(id=job_id, document_id=job_id, user_id=1, stage="queued")

        def get_document(self, document_id, user_id):
            return SimpleNamespace(
                id=document_id,
                user_id=user_id,
                repository_id=1,
                remote_file_id="f",
                file_name="x.pdf",
                file_content=b"x",
                analysis={},
            )

        def update_job_stage(self, job_id, stage, checkpoint=None):
            return None

        def record_failure(self, *args, **kwargs):
            raise AssertionError("unexpected failure")

    pipeline = KnowledgePipeline(SlowRepository(), FakeChatDoc(), FakeSpark(), FakePublisher())

    async def slow_handler(document_id):
        nonlocal active, maximum
        active += 1
        maximum = max(maximum, active)
        await asyncio.sleep(0.01)
        active -= 1

    pipeline.handlers = {stage: slow_handler for stage in pipeline.stages[1:]}

    async def scenario():
        await asyncio.gather(*(pipeline.run(index) for index in range(1, 6)))

    asyncio.run(scenario())
    assert maximum == 2
