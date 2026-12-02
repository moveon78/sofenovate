import sqlite3

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import database
from migration.merge_version import migrate


def _source_connection(path):
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, email TEXT, hashed_password TEXT, created_at TEXT);
        CREATE TABLE question_banks (
            id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT, subject TEXT, parent_id INTEGER,
            node_type TEXT, topic TEXT, difficulty TEXT, question_type TEXT, created_at TEXT,
            updated_at TEXT, deleted_at TEXT
        );
        CREATE TABLE questions (
            id INTEGER PRIMARY KEY, title TEXT, content TEXT, question_type TEXT, difficulty TEXT,
            subject TEXT, category TEXT, question_bank_id INTEGER, ai_generated INTEGER, source_topic TEXT,
            options TEXT, type_config TEXT, answer_config TEXT, correct_answer TEXT, explanation TEXT,
            created_at TEXT, deleted_at TEXT
        );
        CREATE TABLE practice_records (
            id INTEGER PRIMARY KEY, user_id INTEGER, question_id INTEGER, user_answer TEXT, answer_data TEXT,
            is_correct INTEGER, score REAL, grading_detail TEXT, ai_feedback TEXT, time_spent INTEGER,
            ai_analysis TEXT, created_at TEXT
        );
        CREATE TABLE wrong_questions (
            id INTEGER PRIMARY KEY, user_id INTEGER, question_id INTEGER, user_answer TEXT,
            correct_answer TEXT, error_time TEXT, question_type TEXT, subject TEXT, question_bank_path TEXT,
            knowledge_point TEXT, error_count INTEGER, latest_error_reason TEXT, mastery_status TEXT,
            correct_streak INTEGER, last_correct_at TEXT, created_at TEXT, updated_at TEXT
        );
        """
    )
    connection.execute(
        "INSERT INTO users VALUES (9, 'source-learner', 'learner@example.com', 'hash', '2026-07-19T00:00:00')"
    )
    connection.execute(
        "INSERT INTO question_banks VALUES (10, 9, 'Python', 'Python', NULL, 'directory', NULL, 'medium', 'single_choice', '', '', NULL)"
    )
    connection.execute(
        "INSERT INTO question_banks VALUES (11, 9, '函数', 'Python', 10, 'bank', '函数', 'medium', 'single_choice', '', '', NULL)"
    )
    connection.execute(
        "INSERT INTO questions VALUES (12, '函数调用', '函数如何调用？', 'single_choice', 'medium', 'Python', '函数', 11, 0, '函数', '[\"A\",\"B\"]', '{}', '{}', 'A', '解析', '', NULL)"
    )
    connection.execute(
        "INSERT INTO questions VALUES (15, '函数调用', '函数如何调用？', 'single_choice', 'medium', 'Python', '函数', 11, 0, '函数', '[\"A\",\"B\"]', '{}', '{}', 'A', '解析', '', NULL)"
    )
    connection.execute(
        "INSERT INTO practice_records VALUES (13, 9, 12, 'B', '{}', 0, 0, '{}', '', 20, '', '')"
    )
    connection.execute(
        "INSERT INTO practice_records VALUES (16, 9, 15, 'A', '{}', 1, 1, '{}', '', 12, '', '')"
    )
    connection.execute(
        "INSERT INTO wrong_questions VALUES (14, 9, 12, 'B', 'A', '', 'single_choice', 'Python', 'Python / 函数', '函数调用', 3, '混淆调用格式', 'needs_reinforcement', 0, NULL, '', '')"
    )
    connection.commit()
    return connection


def _seed_target(path):
    engine = create_engine(f"sqlite:///{path}")
    database.Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    user = database.User(username="target-learner", email="learner@example.com", hashed_password="old")
    session.add(user)
    session.flush()
    repository = database.KnowledgeRepository(
        user_id=user.id, subject="Python", name="已有资料库", remote_repo_id="remote-existing"
    )
    session.add(repository)
    session.flush()
    session.add(database.KnowledgeDocument(
        user_id=user.id, repository_id=repository.id, file_sha256="a" * 64,
        file_name="existing.pdf", subject="Python", status="ready"
    ))
    session.commit()
    session.close()


def test_source_user_overwrites_conflict_and_preserves_target_knowledge_ownership(tmp_path):
    source_path = tmp_path / "source.db"
    target_path = tmp_path / "target.db"
    _source_connection(source_path).close()
    _seed_target(target_path)

    report = migrate(source_path, target_path, dry_run=False, backup_dir=tmp_path / "backups")

    engine = create_engine(f"sqlite:///{target_path}")
    session = sessionmaker(bind=engine)()
    user = session.query(database.User).filter_by(email="learner@example.com").one()
    document = session.query(database.KnowledgeDocument).one()
    assert user.username == "source-learner"
    assert document.user_id == user.id
    assert report["overwritten"]["users"] == 1


def test_tree_practice_and_wrong_question_migration_is_idempotent(tmp_path):
    source_path = tmp_path / "source.db"
    target_path = tmp_path / "target.db"
    _source_connection(source_path).close()

    first = migrate(source_path, target_path, dry_run=False, backup_dir=tmp_path / "backups")
    second = migrate(source_path, target_path, dry_run=False, backup_dir=tmp_path / "backups")

    engine = create_engine(f"sqlite:///{target_path}")
    session = sessionmaker(bind=engine)()
    assert session.query(database.QuestionBank).count() == 2
    assert session.query(database.Question).count() == 2
    assert session.query(database.PracticeRecord).count() == 2
    wrong = session.query(database.WrongQuestion).one()
    assert wrong.error_count == 3
    assert first["created"]["question_banks"] == 2
    assert second["created"]["question_banks"] == 0
