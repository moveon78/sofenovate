import importlib

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm.attributes import flag_modified
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, LearningPath, QuestionBank, User


main = importlib.import_module("main")


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def make_directory_path(db):
    owner = User(username="path-owner", email="path-owner@example.com", hashed_password="x")
    stranger = User(username="path-stranger", email="path-stranger@example.com", hashed_password="x")
    db.add_all([owner, stranger])
    db.flush()
    directory = QuestionBank(
        user_id=owner.id,
        name="Python 基础",
        subject="Python",
        node_type="directory",
    )
    db.add(directory)
    db.flush()
    path = LearningPath(
        user_id=owner.id,
        question_bank_id=directory.id,
        subject="Python",
        title="Python 基础学习路径",
        stages=[
            {
                "id": "stage-active",
                "name": "夯实基础",
                "status": "active",
                "sort_order": 1,
                "tasks": [{"id": "task-existing", "title": "完成变量练习", "target_count": 3, "completed": False}],
            },
            {
                "id": "stage-pending",
                "name": "函数进阶",
                "status": "pending",
                "sort_order": 2,
                "tasks": [],
            },
        ],
    )
    db.add(path)
    db.commit()
    return owner, stranger, directory, path


def test_directory_path_stage_order_and_tasks_are_user_scoped():
    db = make_session()
    owner, stranger, _directory, path = make_directory_path(db)

    reordered = main.reorder_path_stages(
        path.id,
        {"user_id": owner.id, "stage_ids": ["stage-pending", "stage-active"]},
        db,
    )
    assert [stage["id"] for stage in reordered["stages"]] == ["stage-pending", "stage-active"]
    assert reordered["stages"][0]["sort_order"] == 1

    task = main.create_path_task(
        path.id,
        {
            "user_id": owner.id,
            "stage_id": "stage-pending",
            "title": "完成函数调用练习",
            "target_count": 5,
            "question_ids": [1, 2],
        },
        db,
    )
    assert task["title"] == "完成函数调用练习"
    assert task["target_count"] == 5

    updated = main.update_path_task(
        path.id,
        task["id"],
        {"user_id": owner.id, "stage_id": "stage-pending", "completed": True},
        db,
    )
    assert updated["completed"] is True
    assert main.delete_path_task(path.id, task["id"], owner.id, db) == {"deleted": True, "id": task["id"]}

    with pytest.raises(HTTPException) as blocked:
        main.create_path_task(
            path.id,
            {"user_id": stranger.id, "stage_id": "stage-pending", "title": "越权任务"},
            db,
        )
    assert blocked.value.status_code == 404
    db.close()


def test_completed_directory_stage_cannot_be_reordered_or_changed():
    db = make_session()
    owner, _stranger, _directory, path = make_directory_path(db)
    path.stages[0]["status"] = "completed"
    flag_modified(path, "stages")
    db.commit()

    with pytest.raises(HTTPException) as reorder_blocked:
        main.reorder_path_stages(
            path.id,
            {"user_id": owner.id, "stage_ids": ["stage-pending", "stage-active"]},
            db,
        )
    assert reorder_blocked.value.status_code == 400

    with pytest.raises(HTTPException) as task_blocked:
        main.create_path_task(
            path.id,
            {"user_id": owner.id, "stage_id": "stage-active", "title": "不应新增"},
            db,
        )
    assert task_blocked.value.status_code == 400
    db.close()


def test_directory_paths_do_not_replace_the_default_subject_path_list():
    db = make_session()
    owner, _stranger, _directory, _directory_path = make_directory_path(db)
    generic_path = LearningPath(
        user_id=owner.id,
        subject="Python",
        title="Python 综合学习路径",
        stages=[],
    )
    db.add(generic_path)
    db.commit()

    payload = main.get_paths(owner.id, db)
    assert [path["id"] for path in payload["paths"]] == [generic_path.id]
    db.close()
