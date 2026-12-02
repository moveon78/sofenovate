import importlib
from datetime import datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, GeneratedResource, User


main = importlib.import_module("main")


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_source_resource_and_review_route_aliases_are_kept():
    paths = {route.path for route in main.app.routes}
    for path in {
        "/api/resources/{resource_id}/presentation",
        "/api/resources/{resource_id}/permanent",
        "/api/reviews",
        "/api/reviews/{user_id}",
        "/api/reviews/task/{task_id}",
        "/api/reviews/{task_id}/check",
        "/api/reviews/{task_id}/submit",
    }:
        assert path in paths


def test_source_style_resource_restore_and_permanent_delete_keep_user_scope():
    db = make_session()
    owner = User(username="alias-owner", email="alias-owner@example.com", hashed_password="x")
    other = User(username="alias-other", email="alias-other@example.com", hashed_password="x")
    db.add_all([owner, other])
    db.flush()
    resource = GeneratedResource(
        user_id=owner.id,
        resource_type="lecture_doc",
        title="待恢复资源",
        content="内容",
        source_agent="test",
        deleted_at=datetime.utcnow(),
    )
    db.add(resource)
    db.commit()

    restored = main.restore_resource(resource.id, None, db=db, user_id=owner.id)
    assert restored["resource"]["id"] == resource.id
    db.refresh(resource)
    assert resource.deleted_at is None

    resource.deleted_at = datetime.utcnow()
    db.commit()
    deleted = main.permanently_delete_resource_legacy(resource.id, owner.id, db)
    assert deleted["message"] == "资源已永久删除"
    assert db.query(GeneratedResource).filter(GeneratedResource.id == resource.id).first() is None
    db.close()


def test_resource_interactions_keep_favorite_and_view_state_without_changing_read_status():
    db = make_session()
    owner = User(username="resource-state-owner", email="resource-state-owner@example.com", hashed_password="x")
    db.add(owner)
    db.flush()
    resource = GeneratedResource(
        user_id=owner.id,
        resource_type="animation_script",
        title="动画分镜",
        content="## 步骤 1\n观察状态",
        source_agent="test",
        progress_percent=0,
        learning_status="active",
    )
    db.add(resource)
    db.commit()

    result = main.update_resource_progress(
        resource.id,
        {
            "user_id": owner.id,
            "is_favorited": True,
            "interaction_state": {"animation_step": 1},
        },
        db=db,
    )

    db.refresh(resource)
    assert resource.is_favorited is True
    assert resource.interaction_state["animation_step"] == 1
    assert resource.progress_percent == 0
    assert result["is_favorited"] is True
    assert result["interaction_state"]["animation_step"] == 1
    db.close()
