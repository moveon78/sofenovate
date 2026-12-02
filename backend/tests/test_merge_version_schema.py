from sqlalchemy import create_engine, inspect, text

import database


def test_merge_schema_keeps_knowledge_tables_and_adds_learning_tree_tables(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'merged-schema.db'}")
    database.Base.metadata.create_all(engine)
    table_names = set(inspect(engine).get_table_names())

    assert {
        "knowledge_documents",
        "knowledge_jobs",
        "knowledge_document_chunks",
        "knowledge_nodes",
        "knowledge_edges",
    } <= table_names
    assert {
        "question_banks",
        "wrong_questions",
        "review_tasks",
        "review_histories",
        "tutor_knowledge_cards",
        "knowledge_trees",
        "knowledge_cards",
        "knowledge_card_messages",
        "tutor_attachments",
        "knowledge_graph_annotations",
    } <= table_names


def test_merge_schema_has_source_learning_fields_without_removing_target_fields():
    assert {
        "question_bank_id",
        "type_config",
        "answer_config",
        "deleted_at",
    } <= {column.name for column in database.Question.__table__.columns}
    assert {
        "answer_data",
        "score",
        "grading_detail",
        "ai_feedback",
    } <= {column.name for column in database.PracticeRecord.__table__.columns}
    assert {
        "portrait_dimensions",
        "portrait_history",
        "portrait_settings",
    } <= {column.name for column in database.StudentProfile.__table__.columns}
    assert {
        "generation_params",
        "related_knowledge_points",
        "generation_reason",
        "source_path",
        "is_favorited",
        "interaction_state",
        "deleted_at",
    } <= {column.name for column in database.GeneratedResource.__table__.columns}


def test_lightweight_migration_adds_source_fields_to_existing_target_tables(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy-target.db'}")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE questions (id INTEGER PRIMARY KEY, title VARCHAR)"))
        connection.execute(text("CREATE TABLE practice_records (id INTEGER PRIMARY KEY, user_answer TEXT)"))
        connection.execute(text("CREATE TABLE student_profiles (id INTEGER PRIMARY KEY, user_id INTEGER)"))
        connection.execute(text("CREATE TABLE generated_resources (id INTEGER PRIMARY KEY, title VARCHAR)"))
        connection.execute(text("CREATE TABLE learning_paths (id INTEGER PRIMARY KEY, title VARCHAR)"))
        connection.execute(text("CREATE TABLE course_materials (id INTEGER PRIMARY KEY, title VARCHAR)"))

    monkeypatch.setattr(database, "engine", engine)
    database._run_lightweight_migrations()

    inspector = inspect(engine)
    assert {"question_bank_id", "type_config", "answer_config", "deleted_at"} <= {
        column["name"] for column in inspector.get_columns("questions")
    }
    assert {"answer_data", "score", "grading_detail", "ai_feedback"} <= {
        column["name"] for column in inspector.get_columns("practice_records")
    }
    assert {"portrait_dimensions", "portrait_history", "portrait_settings"} <= {
        column["name"] for column in inspector.get_columns("student_profiles")
    }
