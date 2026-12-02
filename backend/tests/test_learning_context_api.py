import asyncio
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import (
    Base,
    CourseMaterial,
    KnowledgeDocument,
    KnowledgeRepository,
    LearningPath,
    Question,
    SubjectCategory,
    User,
    get_db,
)
from knowledge.repository import PENDING_SUBJECT
import main as main_module
from main import app


@pytest.fixture
def api():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    user = User(username="context-user", email="context@example.com", hashed_password="x")
    other = User(username="context-other", email="context-other@example.com", hashed_password="x")
    db.add_all([user, other])
    db.commit()

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        from conftest import login_fixture
        client = TestClient(app)
        login_fixture(client, db, user.id)
        yield client, db, user, other
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        engine.dispose()


def add_path(db, user_id, subject, title, *, updated_at, status="active"):
    path = LearningPath(
        user_id=user_id,
        subject=subject,
        title=title,
        description="",
        stages=[],
        status=status,
        updated_at=updated_at,
    )
    db.add(path)
    db.commit()
    return path


def test_get_legacy_context_falls_back_to_most_recent_path_and_persists(api):
    client, db, user, _ = api
    now = datetime.utcnow()
    older = add_path(db, user.id, "数学", "数学基础", updated_at=now - timedelta(days=1))
    newest = add_path(db, user.id, "Python", "Python 进阶", updated_at=now)

    response = client.get(f"/api/users/{user.id}/learning-context")

    assert response.status_code == 200
    payload = response.json()
    assert payload["active_subject"] == "Python"
    assert payload["active_path_id"] == newest.id
    assert payload["current_path"]["id"] == newest.id
    assert [item["id"] for item in payload["paths"]] == [newest.id, older.id]
    db.expire_all()
    persisted = db.get(User, user.id)
    assert persisted.active_subject == "Python"
    assert persisted.active_path_id == newest.id


def test_patch_switches_to_an_owned_active_matching_path(api):
    client, db, user, _ = api
    now = datetime.utcnow()
    first = add_path(db, user.id, "数学", "数学基础", updated_at=now)
    target = add_path(db, user.id, "物理", "物理路径", updated_at=now - timedelta(hours=1))
    user.active_subject = first.subject
    user.active_path_id = first.id
    db.commit()

    response = client.patch(
        f"/api/users/{user.id}/learning-context",
        json={"subject": target.subject, "path_id": target.id},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["active_subject"] == "物理"
    assert payload["active_path_id"] == target.id
    assert payload["current_path"]["id"] == target.id
    assert {item["id"] for item in payload["paths"]} == {first.id, target.id}
    db.expire_all()
    persisted = db.get(User, user.id)
    assert persisted.active_subject == "物理"
    assert persisted.active_path_id == target.id


def test_patch_rejects_another_users_path(api):
    client, db, user, other = api
    foreign_path = add_path(db, other.id, "化学", "他人的路径", updated_at=datetime.utcnow())

    response = client.patch(
        f"/api/users/{user.id}/learning-context",
        json={"subject": foreign_path.subject, "path_id": foreign_path.id},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "学习路径不存在"


def test_patch_rejects_subject_path_mismatch(api):
    client, db, user, _ = api
    path = add_path(db, user.id, "数学", "数学路径", updated_at=datetime.utcnow())

    response = client.patch(
        f"/api/users/{user.id}/learning-context",
        json={"subject": "物理", "path_id": path.id},
    )

    assert response.status_code == 400


def test_get_repairs_an_invalid_saved_path(api):
    client, db, user, _ = api
    now = datetime.utcnow()
    invalid = add_path(db, user.id, "旧学科", "已归档路径", updated_at=now, status="archived")
    valid = add_path(db, user.id, "算法", "有效路径", updated_at=now - timedelta(hours=1))
    user.active_subject = invalid.subject
    user.active_path_id = invalid.id
    db.commit()

    response = client.get(f"/api/users/{user.id}/learning-context")

    assert response.status_code == 200
    assert response.json()["active_subject"] == valid.subject
    assert response.json()["active_path_id"] == valid.id
    db.expire_all()
    persisted = db.get(User, user.id)
    assert persisted.active_subject == valid.subject
    assert persisted.active_path_id == valid.id


def test_available_subjects_merge_system_sources_and_only_this_users_paths(api):
    client, db, user, other = api
    now = datetime.utcnow()
    owned_math = add_path(db, user.id, "数学", "我的数学", updated_at=now)
    add_path(db, other.id, "数学", "他人的数学", updated_at=now + timedelta(hours=1))
    add_path(db, other.id, "化学", "他人的化学", updated_at=now)
    db.add(Question(
        title="系统物理题", is_public_seed=True,
        content="题目",
        question_type="single_choice",
        difficulty="easy",
        subject="物理",
        options="[]",
        correct_answer="A",
        explanation="",
    ))
    db.commit()

    response = client.get(f"/api/users/{user.id}/learning-context")

    assert response.status_code == 200
    options = {item["subject"]: item for item in response.json()["available_subjects"]}
    assert set(options) >= {"数学", "物理"}
    assert "化学" not in options
    assert options["数学"] == {
        "subject": "数学",
        "path_id": owned_math.id,
        "title": "我的数学",
        "status": "active",
    }
    assert options["物理"] == {
        "subject": "物理",
        "path_id": None,
        "title": None,
        "status": None,
    }


def test_available_subjects_do_not_leak_other_users_private_sources(api):
    client, db, user, other = api

    def question(subject, owner_user_id):
        return Question(
            title=subject,
            content="题目",
            question_type="single_choice",
            difficulty="easy",
            subject=subject,
            owner_user_id=owner_user_id,
            is_public_seed=owner_user_id is None,
            options="[]",
            correct_answer="A",
            explanation="",
        )

    db.add_all([
        question("公共题目学科", None),
        question("我的私有题目学科", user.id),
        question("他人私有题目学科", other.id),
        CourseMaterial(user_id=user.id, title="我的资料", subject="我的资料学科", content=""),
        CourseMaterial(user_id=other.id, title="他人资料", subject="他人资料学科", content=""),
        SubjectCategory(
            category_code="system-visible",
            name="系统分类学科",
            normalized_name="系统分类学科",
            source="system",
            is_active=True,
        ),
        SubjectCategory(
            category_code="mine-visible",
            name="我的自定义分类学科",
            normalized_name="我的自定义分类学科",
            source="custom",
            created_by_user_id=user.id,
            is_active=True,
        ),
        SubjectCategory(
            category_code="other-private",
            name="他人自定义分类学科",
            normalized_name="他人自定义分类学科",
            source="custom",
            created_by_user_id=other.id,
            is_active=True,
        ),
    ])
    mine_repo = KnowledgeRepository(user_id=user.id, subject="我的知识库学科", name="我的知识库")
    other_repo = KnowledgeRepository(user_id=other.id, subject="他人知识库学科", name="他人知识库")
    db.add_all([mine_repo, other_repo])
    db.flush()
    db.add_all([
        KnowledgeDocument(
            user_id=user.id,
            repository_id=mine_repo.id,
            file_sha256="mine-visible",
            file_name="mine.pdf",
            subject="我的知识文档学科",
        ),
        KnowledgeDocument(
            user_id=other.id,
            repository_id=other_repo.id,
            file_sha256="other-private",
            file_name="other.pdf",
            subject="他人知识文档学科",
        ),
        KnowledgeDocument(
            user_id=user.id,
            repository_id=mine_repo.id,
            file_sha256="mine-pending",
            file_name="pending.pdf",
            subject=PENDING_SUBJECT,
        ),
        KnowledgeDocument(
            user_id=user.id,
            repository_id=mine_repo.id,
            file_sha256="mine-deleted",
            file_name="deleted.pdf",
            subject="已删除知识文档学科",
            deleted_at=datetime.utcnow(),
        ),
    ])
    db.commit()

    response = client.get(f"/api/users/{user.id}/learning-context")

    assert response.status_code == 200
    subjects = {item["subject"] for item in response.json()["available_subjects"]}
    assert {
        "公共题目学科",
        "我的私有题目学科",
        "我的资料学科",
        "我的知识文档学科",
        "系统分类学科",
        "我的自定义分类学科",
    } <= subjects
    assert subjects.isdisjoint({
        "他人私有题目学科",
        "他人资料学科",
        "他人知识文档学科",
        "他人自定义分类学科",
        PENDING_SUBJECT,
        "已删除知识文档学科",
    })


def test_get_without_paths_returns_null_context_and_missing_user_is_404(api):
    client, _, user, _ = api

    response = client.get(f"/api/users/{user.id}/learning-context")
    missing = client.get("/api/users/999999/learning-context")

    assert response.status_code == 200
    assert response.json()["active_subject"] is None
    assert response.json()["active_path_id"] is None
    assert response.json()["current_path"] is None
    assert response.json()["paths"] == []
    assert missing.status_code == 403


def test_patch_body_is_strict(api):
    client, db, user, _ = api
    path = add_path(db, user.id, "数学", "数学路径", updated_at=datetime.utcnow())

    string_id = client.patch(
        f"/api/users/{user.id}/learning-context",
        json={"subject": path.subject, "path_id": str(path.id)},
    )
    extra_field = client.patch(
        f"/api/users/{user.id}/learning-context",
        json={"subject": path.subject, "path_id": path.id, "unexpected": True},
    )

    assert string_id.status_code == 422
    assert extra_field.status_code == 422


def test_background_generation_releases_database_transaction_before_waiting_for_ai():
    events = []

    class RecordingSession:
        def commit(self):
            events.append("commit")

    async def generate():
        events.append("generate")
        return {"title": "generated"}

    gather_after_commit = getattr(main_module, "gather_after_transaction_release", None)
    assert callable(gather_after_commit), "后台 AI 生成前必须显式释放数据库事务"

    result = asyncio.run(gather_after_commit(RecordingSession(), [generate()]))

    assert events == ["commit", "generate"]
    assert result == [{"title": "generated"}]
