from sqlalchemy import (
    create_engine, Column, Integer, String, Text, DateTime, ForeignKey, Float,
    Boolean, JSON, LargeBinary, UniqueConstraint, inspect, text
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime

import os

SQLALCHEMY_DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./learning_platform.db")

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    active_subject = Column(String, nullable=True)
    active_path_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    practice_records = relationship("PracticeRecord", back_populates="user")
    learning_progress = relationship("LearningProgress", back_populates="user")


class SubjectCategory(Base):
    __tablename__ = "subject_categories"

    id = Column(Integer, primary_key=True, index=True)
    category_code = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, unique=True, nullable=False, index=True)
    normalized_name = Column(String, unique=True, nullable=False, index=True)
    aliases = Column(JSON, default=list)
    source = Column(String, default="system", index=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    is_active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    content = Column(Text)
    question_type = Column(String)  # single_choice, multiple_choice, fill_blank, essay
    difficulty = Column(String)  # easy, medium, hard
    subject = Column(String)  # math, physics, chemistry, etc.
    subject_category_id = Column(Integer, ForeignKey("subject_categories.id"), nullable=True, index=True)
    category = Column(String, index=True)  # 专业方向/专题题库
    question_bank_id = Column(Integer, ForeignKey("question_banks.id"), nullable=True, index=True)
    ai_generated = Column(Boolean, default=False, index=True)
    source_topic = Column(String, nullable=True)
    source_document_id = Column(Integer, ForeignKey("knowledge_documents.id"), nullable=True, index=True)
    is_public_seed = Column(Boolean, nullable=False, default=False, server_default="0")
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    source_key = Column(String, nullable=True, index=True)
    options = Column(Text)  # JSON string for options
    type_config = Column(Text, nullable=True)
    answer_config = Column(Text, nullable=True)
    correct_answer = Column(Text)
    explanation = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True, index=True)

    practice_records = relationship("PracticeRecord", back_populates="question")


class QuestionBank(Base):
    __tablename__ = "question_banks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    subject = Column(String, nullable=False)
    parent_id = Column(Integer, ForeignKey("question_banks.id"), nullable=True, index=True)
    node_type = Column(String, default="bank", nullable=False)  # directory / bank
    topic = Column(String, nullable=True)
    difficulty = Column(String, default="medium")
    question_type = Column(String, default="single_choice")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True, index=True)

class PracticeRecord(Base):
    __tablename__ = "practice_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    question_id = Column(Integer, ForeignKey("questions.id"))
    user_answer = Column(Text)
    answer_data = Column(Text, nullable=True)
    is_correct = Column(Boolean)
    score = Column(Float, nullable=True)
    grading_detail = Column(Text, nullable=True)
    ai_feedback = Column(Text, nullable=True)
    time_spent = Column(Integer)  # seconds
    ai_analysis = Column(Text)  # AI-generated analysis
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="practice_records")
    question = relationship("Question", back_populates="practice_records")


class WrongQuestion(Base):
    __tablename__ = "wrong_questions"
    __table_args__ = (UniqueConstraint("user_id", "question_id", name="uq_wrong_question_user_question"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    question_id = Column(Integer, ForeignKey("questions.id"), index=True, nullable=False)
    user_answer = Column(Text, default="")
    correct_answer = Column(Text, default="")
    error_time = Column(DateTime, default=datetime.utcnow, index=True)
    question_type = Column(String, nullable=False)
    subject = Column(String, index=True, nullable=True)
    question_bank_path = Column(String, index=True, nullable=True)
    knowledge_point = Column(String, index=True, nullable=True)
    error_count = Column(Integer, default=1, nullable=False)
    latest_error_reason = Column(Text, default="")
    mastery_status = Column(String, default="needs_reinforcement", index=True)
    correct_streak = Column(Integer, default=0, nullable=False)
    last_correct_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="wrong_questions")
    question = relationship("Question", backref="wrong_question_entries")


class ReviewTask(Base):
    __tablename__ = "review_tasks"
    __table_args__ = (UniqueConstraint("user_id", "source_type", "source_id", name="uq_review_task_user_source"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    question_id = Column(Integer, ForeignKey("questions.id"), index=True, nullable=True)
    source_type = Column(String, index=True, nullable=False)
    source_id = Column(String, index=True, nullable=False)
    title = Column(String, nullable=False)
    subject = Column(String, nullable=True)
    source_content = Column(Text, default="")
    correct_answer = Column(Text, nullable=True)
    explanation = Column(Text, default="")
    options = Column(Text, nullable=True)
    question_type = Column(String, nullable=True)
    type_config = Column(Text, nullable=True)
    answer_config = Column(Text, nullable=True)
    review_stage = Column(Integer, default=0, nullable=False)
    current_interval = Column(Integer, default=10, nullable=False)
    last_review_at = Column(DateTime, nullable=True)
    next_review_at = Column(DateTime, index=True, nullable=False, default=datetime.utcnow)
    lapse_count = Column(Integer, default=0, nullable=False)
    status = Column(String, index=True, default="active")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="review_tasks")
    question = relationship("Question", backref="review_tasks")
    histories = relationship("ReviewHistory", back_populates="task", cascade="all, delete-orphan")


class ReviewHistory(Base):
    __tablename__ = "review_histories"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("review_tasks.id"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    user_answer = Column(Text, default="")
    answer_data = Column(Text, nullable=True)
    is_correct = Column(Boolean, nullable=True)
    score = Column(Float, nullable=True)
    grading_detail = Column(Text, nullable=True)
    rating = Column(String, nullable=False)
    time_spent = Column(Integer, default=0, nullable=False)
    reviewed_at = Column(DateTime, default=datetime.utcnow)

    task = relationship("ReviewTask", back_populates="histories")
    user = relationship("User", backref="review_histories")

class LearningProgress(Base):
    __tablename__ = "learning_progress"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    subject = Column(String)
    total_questions = Column(Integer, default=0)
    correct_count = Column(Integer, default=0)
    accuracy_rate = Column(Float, default=0.0)
    weak_points = Column(Text)  # JSON string
    recommendations = Column(Text)  # AI recommendations
    updated_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="learning_progress")


class LearningDiagnosis(Base):
    __tablename__ = "learning_diagnoses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    dimension = Column(String, nullable=False)
    range_key = Column(String, nullable=False)
    data_snapshot = Column(Text, nullable=False)
    diagnosis = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    user = relationship("User", backref="learning_diagnoses")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    Base.metadata.create_all(bind=engine)
    _run_lightweight_migrations()


def _run_lightweight_migrations():
    inspector = inspect(engine)
    if "questions" in inspector.get_table_names():
        if "is_public_seed" not in {col["name"] for col in inspector.get_columns("questions")}:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE questions ADD COLUMN is_public_seed BOOLEAN NOT NULL DEFAULT 0"))
    if "users" in inspector.get_table_names():
        user_columns = {column["name"] for column in inspector.get_columns("users")}
        with engine.begin() as connection:
            if "active_subject" not in user_columns:
                connection.execute(text("ALTER TABLE users ADD COLUMN active_subject VARCHAR"))
            if "active_path_id" not in user_columns:
                connection.execute(text("ALTER TABLE users ADD COLUMN active_path_id INTEGER"))

    if "questions" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("questions")}
    with engine.begin() as connection:
        if "category" not in columns:
            connection.execute(text("ALTER TABLE questions ADD COLUMN category VARCHAR"))
        if "ai_generated" not in columns:
            connection.execute(text("ALTER TABLE questions ADD COLUMN ai_generated BOOLEAN DEFAULT 0"))
        if "source_topic" not in columns:
            connection.execute(text("ALTER TABLE questions ADD COLUMN source_topic VARCHAR"))
        if "source_document_id" not in columns:
            connection.execute(text("ALTER TABLE questions ADD COLUMN source_document_id INTEGER"))
        if "owner_user_id" not in columns:
            connection.execute(text("ALTER TABLE questions ADD COLUMN owner_user_id INTEGER"))
        if "source_key" not in columns:
            connection.execute(text("ALTER TABLE questions ADD COLUMN source_key VARCHAR"))
        if "subject_category_id" not in columns:
            connection.execute(text("ALTER TABLE questions ADD COLUMN subject_category_id INTEGER"))

    if "generated_resources" in inspector.get_table_names():
        resource_columns = {column["name"] for column in inspector.get_columns("generated_resources")}
        with engine.begin() as connection:
            if "citations" not in resource_columns:
                connection.execute(text("ALTER TABLE generated_resources ADD COLUMN citations JSON"))
            if "workflow_id" not in resource_columns:
                connection.execute(text("ALTER TABLE generated_resources ADD COLUMN workflow_id VARCHAR"))
            if "learning_status" not in resource_columns:
                connection.execute(text("ALTER TABLE generated_resources ADD COLUMN learning_status VARCHAR DEFAULT 'active'"))
            if "progress_percent" not in resource_columns:
                connection.execute(text("ALTER TABLE generated_resources ADD COLUMN progress_percent INTEGER DEFAULT 0"))
            if "last_studied_at" not in resource_columns:
                connection.execute(text("ALTER TABLE generated_resources ADD COLUMN last_studied_at DATETIME"))
            if "completed_at" not in resource_columns:
                connection.execute(text("ALTER TABLE generated_resources ADD COLUMN completed_at DATETIME"))
            if "source_document_id" not in resource_columns:
                connection.execute(text("ALTER TABLE generated_resources ADD COLUMN source_document_id INTEGER"))
            if "source_key" not in resource_columns:
                connection.execute(text("ALTER TABLE generated_resources ADD COLUMN source_key VARCHAR"))
            if "subject_category_id" not in resource_columns:
                connection.execute(text("ALTER TABLE generated_resources ADD COLUMN subject_category_id INTEGER"))

    additive_columns = {
        "knowledge_repositories": {"subject_category_id": "INTEGER"},
        "stage_assessment_answers": {
            "attempted_answers": "JSON",
            "attempt_count": "INTEGER DEFAULT 0",
            "earned_points": "FLOAT DEFAULT 0",
        },
        "knowledge_documents": {
            "subject_category_id": "INTEGER",
            "detected_subject_category_id": "INTEGER",
            "detected_subject": "VARCHAR",
            "detected_category": "VARCHAR",
            "classification_confidence": "FLOAT",
            "classification_candidates": "JSON",
            "classification_evidence": "TEXT",
            "classification_language": "VARCHAR",
            "subject_source": "VARCHAR",
            "subject_confirmed_at": "DATETIME",
            "processing_model": "VARCHAR DEFAULT 'lite'",
        },
    }
    for table_name, declarations in additive_columns.items():
        if table_name not in inspector.get_table_names():
            continue
        existing = {column["name"] for column in inspector.get_columns(table_name)}
        with engine.begin() as connection:
            for column_name, declaration in declarations.items():
                if column_name not in existing:
                    connection.execute(text(
                        f"ALTER TABLE {table_name} ADD COLUMN {column_name} {declaration}"
                    ))

    source_learning_columns = {
        "questions": {
            "question_bank_id": "INTEGER",
            "type_config": "TEXT",
            "answer_config": "TEXT",
            "deleted_at": "DATETIME",
        },
        "practice_records": {
            "answer_data": "TEXT",
            "score": "FLOAT",
            "grading_detail": "TEXT",
            "ai_feedback": "TEXT",
        },
        "student_profiles": {
            "portrait_dimensions": "JSON",
            "portrait_history": "JSON",
            "portrait_settings": "JSON",
        },
        "generated_resources": {
            "generation_params": "JSON",
            "related_knowledge_points": "JSON",
            "generation_reason": "TEXT DEFAULT ''",
            "source_path": "VARCHAR",
            "is_favorited": "BOOLEAN DEFAULT 0",
            "interaction_state": "JSON",
            "deleted_at": "DATETIME",
        },
        "learning_paths": {"question_bank_id": "INTEGER"},
        "course_materials": {
            "chatdoc_file_id": "VARCHAR",
            "chatdoc_status": "VARCHAR",
        },
    }
    for table_name, declarations in source_learning_columns.items():
        if table_name not in inspector.get_table_names():
            continue
        existing = {column["name"] for column in inspector.get_columns(table_name)}
        with engine.begin() as connection:
            for column_name, declaration in declarations.items():
                if column_name not in existing:
                    connection.execute(text(
                        f"ALTER TABLE {table_name} ADD COLUMN {column_name} {declaration}"
                    ))

    with engine.begin() as connection:
        if "questions" in inspector.get_table_names():
            connection.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_questions_question_bank_id "
                "ON questions (question_bank_id)"
            ))
        if "learning_paths" in inspector.get_table_names():
            connection.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_learning_paths_question_bank_id "
                "ON learning_paths (question_bank_id)"
            ))


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True)
    knowledge_base = Column(JSON, default=dict)
    cognitive_style = Column(String, nullable=True)
    learning_pace = Column(String, nullable=True)
    weak_points = Column(JSON, default=list)
    goal_orientation = Column(String, nullable=True)
    subject_interests = Column(JSON, default=list)
    chat_history = Column(JSON, default=list)
    portrait_dimensions = Column(JSON, default=dict)
    portrait_history = Column(JSON, default=list)
    portrait_settings = Column(JSON, default=dict)
    profile_completeness = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="profile")


class KnowledgeGraphAnnotation(Base):
    __tablename__ = "knowledge_graph_annotations"
    __table_args__ = (UniqueConstraint("user_id", "course_key", "entry_key", name="uq_graph_annotation_entry"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    course_key = Column(String, index=True, nullable=False)
    entry_key = Column(String, nullable=False)
    entry_type = Column(String, default="node", nullable=False)
    payload = Column(JSON, default=dict)
    source = Column(String, default="AI 生成", nullable=False)
    confidence = Column(Float, default=0.5)
    review_status = Column(String, default="pending_review", index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="knowledge_graph_annotations")


class ChatConversation(Base):
    __tablename__ = "chat_conversations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    scenario = Column(String, index=True)  # tutor / practice_followup
    conversation_key = Column(String, index=True, nullable=True)
    subject = Column(String, index=True, nullable=True)
    title = Column(String, nullable=True)
    context_summary = Column(Text, nullable=True)
    messages = Column(JSON, default=list)
    extra = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="chat_conversations")


class TutorKnowledgeCard(Base):
    __tablename__ = "tutor_knowledge_cards"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    conversation_key = Column(String, index=True, nullable=True)
    subject = Column(String, nullable=True)
    title = Column(String, default="本轮知识概括", nullable=False)
    summary = Column(Text, default="", nullable=False)
    keywords = Column(JSON, default=list)
    source_messages = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="tutor_knowledge_cards")


class KnowledgeTree(Base):
    __tablename__ = "knowledge_trees"
    __table_args__ = (UniqueConstraint("user_id", "question_id", name="uq_knowledge_tree_user_question"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    question_id = Column(Integer, ForeignKey("questions.id"), index=True, nullable=False)
    root_node_id = Column(Integer, nullable=True)
    last_viewed_card_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="knowledge_trees")
    question = relationship("Question", backref="knowledge_trees")
    cards = relationship("KnowledgeCard", back_populates="tree", cascade="all, delete-orphan")


class KnowledgeCard(Base):
    __tablename__ = "knowledge_cards"

    id = Column(Integer, primary_key=True, index=True)
    tree_id = Column(Integer, ForeignKey("knowledge_trees.id"), index=True, nullable=False)
    question_id = Column(Integer, ForeignKey("questions.id"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    parent_id = Column(Integer, ForeignKey("knowledge_cards.id"), index=True, nullable=True)
    title = Column(String, default="知识探索")
    summary = Column(Text, default="")
    keywords = Column(JSON, default=list)
    source_content = Column(Text, default="")
    source_message_id = Column(Integer, nullable=True)
    depth = Column(Integer, default=0)
    child_count = Column(Integer, default=0)
    sort_order = Column(Integer, default=0)
    status = Column(String, default="active")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)

    tree = relationship("KnowledgeTree", back_populates="cards")
    user = relationship("User", backref="knowledge_cards")
    question = relationship("Question", backref="knowledge_cards")
    parent = relationship("KnowledgeCard", remote_side=[id], backref="children")
    messages = relationship("KnowledgeCardMessage", back_populates="card", cascade="all, delete-orphan")


class KnowledgeCardMessage(Base):
    __tablename__ = "knowledge_card_messages"

    id = Column(Integer, primary_key=True, index=True)
    card_id = Column(Integer, ForeignKey("knowledge_cards.id"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    role = Column(String, nullable=False)
    content = Column(Text, default="")
    sequence = Column(Integer, default=1)
    context_snapshot = Column(Text, default="")
    citations = Column(JSON, default=list)
    status = Column(String, default="completed")
    created_at = Column(DateTime, default=datetime.utcnow)

    card = relationship("KnowledgeCard", back_populates="messages")
    user = relationship("User", backref="knowledge_card_messages")


class LearningPath(Base):
    __tablename__ = "learning_paths"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    question_bank_id = Column(Integer, ForeignKey("question_banks.id"), nullable=True, index=True)
    subject = Column(String, nullable=True)
    title = Column(String)
    description = Column(Text)
    stages = Column(JSON, default=list)
    total_estimated_hours = Column(Float, default=0.0)
    current_stage = Column(Integer, default=1)
    status = Column(String, default="active")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="learning_paths")


class GeneratedResource(Base):
    __tablename__ = "generated_resources"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    resource_type = Column(String, index=True)
    title = Column(String)
    content = Column(Text)
    tags = Column(JSON, default=list)
    difficulty = Column(String, default="medium")
    subject = Column(String, nullable=True)
    subject_category_id = Column(Integer, ForeignKey("subject_categories.id"), nullable=True, index=True)
    topic = Column(String, nullable=True)
    estimated_minutes = Column(Integer, default=5)
    safety_status = Column(String, default="passed")
    source_agent = Column(String)
    citations = Column(JSON, default=list)
    workflow_id = Column(String, nullable=True, index=True)
    source_document_id = Column(Integer, ForeignKey("knowledge_documents.id"), nullable=True, index=True)
    source_key = Column(String, nullable=True, index=True)
    generation_params = Column(JSON, default=dict)
    related_knowledge_points = Column(JSON, default=list)
    generation_reason = Column(Text, default="")
    source_path = Column(String, nullable=True)
    is_favorited = Column(Boolean, default=False, index=True)
    interaction_state = Column(JSON, default=dict)
    learning_status = Column(String, default="active", index=True)  # active / in_progress / completed
    progress_percent = Column(Integer, default=0)
    last_studied_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    deleted_at = Column(DateTime, nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", backref="generated_resources")


class StageObjective(Base):
    __tablename__ = "stage_objectives"
    __table_args__ = (
        UniqueConstraint("path_id", "stage_index", "objective_key", name="uq_stage_objective_key"),
    )

    id = Column(Integer, primary_key=True, index=True)
    path_id = Column(Integer, ForeignKey("learning_paths.id"), nullable=False, index=True)
    stage_index = Column(Integer, nullable=False, index=True)
    objective_key = Column(String, nullable=False)
    title = Column(String, nullable=False)
    is_prerequisite = Column(Boolean, default=False, nullable=False)
    weight = Column(Float, default=1.0, nullable=False)
    legacy_derived = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class StageResourceBinding(Base):
    __tablename__ = "stage_resource_bindings"
    __table_args__ = (
        UniqueConstraint("resource_id", "objective_id", name="uq_stage_resource_objective"),
    )

    id = Column(Integer, primary_key=True, index=True)
    path_id = Column(Integer, ForeignKey("learning_paths.id"), nullable=False, index=True)
    stage_index = Column(Integer, nullable=False, index=True)
    resource_id = Column(Integer, ForeignKey("generated_resources.id"), nullable=False, index=True)
    objective_id = Column(Integer, ForeignKey("stage_objectives.id"), nullable=False, index=True)
    verification_status = Column(String, default="explicit", nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class StageQuestionBinding(Base):
    __tablename__ = "stage_question_bindings"
    __table_args__ = (
        UniqueConstraint("question_id", "objective_id", "assessment_type", name="uq_stage_question_objective_type"),
    )

    id = Column(Integer, primary_key=True, index=True)
    path_id = Column(Integer, ForeignKey("learning_paths.id"), nullable=False, index=True)
    stage_index = Column(Integer, nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=False, index=True)
    objective_id = Column(Integer, ForeignKey("stage_objectives.id"), nullable=False, index=True)
    assessment_type = Column(String, nullable=False, index=True)
    variant_key = Column(String, nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class StageAssessmentAttempt(Base):
    __tablename__ = "stage_assessment_attempts"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_assessment_attempt_idempotency"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    path_id = Column(Integer, ForeignKey("learning_paths.id"), nullable=False, index=True)
    stage_index = Column(Integer, nullable=False, index=True)
    assessment_type = Column(String, nullable=False, index=True)
    resource_id = Column(Integer, ForeignKey("generated_resources.id"), nullable=True, index=True)
    idempotency_key = Column(String, nullable=False)
    attempt_number = Column(Integer, default=1, nullable=False)
    status = Column(String, default="in_progress", nullable=False, index=True)
    question_ids = Column(JSON, default=list)
    score_percent = Column(Float, nullable=True)
    passed = Column(Boolean, nullable=True)
    remediation_count = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)


class StageAssessmentAnswer(Base):
    __tablename__ = "stage_assessment_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_assessment_answer_question"),
    )

    id = Column(Integer, primary_key=True, index=True)
    attempt_id = Column(Integer, ForeignKey("stage_assessment_attempts.id"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=False, index=True)
    objective_id = Column(Integer, ForeignKey("stage_objectives.id"), nullable=False, index=True)
    user_answer = Column(Text, nullable=True)
    is_correct = Column(Boolean, nullable=False)
    confidence = Column(String, nullable=True)
    attempted_answers = Column(JSON, default=list)
    attempt_count = Column(Integer, default=0, nullable=False)
    earned_points = Column(Float, default=0.0, nullable=False)
    time_spent = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class ObjectiveMastery(Base):
    __tablename__ = "objective_mastery"
    __table_args__ = (
        UniqueConstraint("user_id", "objective_id", name="uq_user_objective_mastery"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    path_id = Column(Integer, ForeignKey("learning_paths.id"), nullable=False, index=True)
    stage_index = Column(Integer, nullable=False, index=True)
    objective_id = Column(Integer, ForeignKey("stage_objectives.id"), nullable=False, index=True)
    state = Column(String, default="not_started", nullable=False, index=True)
    score_percent = Column(Float, default=0.0, nullable=False)
    evidence = Column(JSON, default=list)
    next_review_at = Column(DateTime, nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ImportRecord(Base):
    __tablename__ = "import_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    import_type = Column(String, default="questions")  # questions / materials
    file_name = Column(String, nullable=True)
    source = Column(String, default="manual")  # manual / json_file / csv_file
    total_count = Column(Integer, default=0)
    success_count = Column(Integer, default=0)
    failed_count = Column(Integer, default=0)
    subjects_covered = Column(JSON, default=list)
    status = Column(String, default="completed")  # pending / processing / completed / failed
    error_log = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", backref="import_records")


class CourseMaterial(Base):
    __tablename__ = "course_materials"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    title = Column(String, index=True)
    subject = Column(String, index=True)
    source_type = Column(String, default="text")  # markdown / txt / pdf / manual
    source_name = Column(String, nullable=True)
    source_url = Column(String, nullable=True)
    chapters = Column(JSON, default=list)
    knowledge_points = Column(JSON, default=list)
    content = Column(Text)
    chunk_count = Column(Integer, default=0)
    chatdoc_file_id = Column(String, nullable=True, index=True)
    chatdoc_status = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="course_materials")


class TutorAttachment(Base):
    __tablename__ = "tutor_attachments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    file_name = Column(String, nullable=False)
    file_type = Column(String, nullable=False)
    size_bytes = Column(Integer, default=0)
    storage_path = Column(String, nullable=True)
    status = Column(String, default="processing", index=True)
    error_message = Column(Text, nullable=True)
    extracted_text = Column(Text, default="")
    material_id = Column(Integer, ForeignKey("course_materials.id"), nullable=True, index=True)
    chatdoc_file_id = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="tutor_attachments")
    material = relationship("CourseMaterial", backref="tutor_attachments")


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id = Column(Integer, primary_key=True, index=True)
    material_id = Column(Integer, ForeignKey("course_materials.id"), index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    subject = Column(String, index=True)
    chapter_title = Column(String, nullable=True)
    chunk_index = Column(Integer, default=0)
    content = Column(Text)
    keywords = Column(JSON, default=list)
    source_title = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

    material = relationship("CourseMaterial", backref="chunks")
    user = relationship("User", backref="knowledge_chunks")


class KnowledgeRepository(Base):
    __tablename__ = "knowledge_repositories"
    __table_args__ = (
        UniqueConstraint("user_id", "subject", name="uq_knowledge_repo_user_subject"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    subject = Column(String, nullable=False, index=True)
    subject_category_id = Column(Integer, ForeignKey("subject_categories.id"), nullable=True, index=True)
    name = Column(String, nullable=False)
    remote_repo_id = Column(String, nullable=True, unique=True, index=True)
    status = Column(String, default="local", index=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    repository_id = Column(Integer, ForeignKey("knowledge_repositories.id"), nullable=False, index=True)
    remote_file_id = Column(String, unique=True, nullable=True, index=True)
    remote_parse_type = Column(String, nullable=True)
    file_sha256 = Column(String(64), index=True, nullable=False)
    file_name = Column(String, nullable=False)
    mime_type = Column(String, default="application/octet-stream")
    file_size = Column(Integer, default=0)
    file_content = Column(LargeBinary, nullable=True)
    processing_model = Column(String, default="lite", nullable=False, index=True)
    subject = Column(String, index=True, nullable=False)
    subject_category_id = Column(Integer, ForeignKey("subject_categories.id"), nullable=True, index=True)
    status = Column(String, default="queued", index=True)
    summary = Column(Text, nullable=True)
    detected_subject = Column(String, nullable=True, index=True)
    detected_category = Column(String, nullable=True)
    detected_subject_category_id = Column(Integer, ForeignKey("subject_categories.id"), nullable=True, index=True)
    classification_confidence = Column(Float, nullable=True)
    classification_candidates = Column(JSON, default=list)
    classification_evidence = Column(Text, nullable=True)
    classification_language = Column(String, nullable=True)
    subject_source = Column(String, nullable=True)
    subject_confirmed_at = Column(DateTime, nullable=True)
    analysis = Column(JSON, default=dict)
    token_usage = Column(JSON, default=dict)
    error_code = Column(String, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True, index=True)


class KnowledgeJob(Base):
    __tablename__ = "knowledge_jobs"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("knowledge_documents.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    stage = Column(String, default="queued", index=True)
    last_successful_stage = Column(String, default="queued")
    status = Column(String, default="pending", index=True)
    attempts = Column(Integer, default=0)
    retryable = Column(Boolean, default=True)
    checkpoint = Column(JSON, default=dict)
    error_code = Column(String, nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class KnowledgeDocumentChunk(Base):
    __tablename__ = "knowledge_document_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "source_key", name="uq_knowledge_chunk_source"),
    )

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("knowledge_documents.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    source_key = Column(String, nullable=False)
    remote_chunk_id = Column(String, nullable=True)
    chunk_index = Column(Integer, default=0)
    content = Column(Text, nullable=False)
    chunk_metadata = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)


class KnowledgeNode(Base):
    __tablename__ = "knowledge_nodes"
    __table_args__ = (
        UniqueConstraint("document_id", "key", name="uq_knowledge_node_key"),
    )

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("knowledge_documents.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    key = Column(String, nullable=False)
    label = Column(String, nullable=False)
    node_type = Column(String, default="concept")
    description = Column(Text, nullable=True)
    importance = Column(Float, default=0.5)
    node_metadata = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)


class KnowledgeEdge(Base):
    __tablename__ = "knowledge_edges"
    __table_args__ = (
        UniqueConstraint(
            "document_id", "source_key", "target_key", "relation",
            name="uq_knowledge_edge_relation",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("knowledge_documents.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    source_key = Column(String, nullable=False)
    target_key = Column(String, nullable=False)
    relation = Column(String, nullable=False)
    label = Column(String, nullable=True)
    evidence = Column(Text, nullable=True)
    edge_metadata = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)


class AgentWorkflowLog(Base):
    __tablename__ = "agent_workflow_logs"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(String, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    scenario = Column(String, index=True)  # profile / resource / tutor / path / evaluate
    step_name = Column(String)
    agent_name = Column(String)
    status = Column(String, default="completed")
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)
    citations = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", backref="agent_workflow_logs")


class LearningEvaluation(Base):
    __tablename__ = "learning_evaluations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    subject = Column(String, index=True, nullable=True)
    overall_score = Column(Float, default=0.0)
    dimensions = Column(JSON, default=dict)
    strengths = Column(JSON, default=list)
    weaknesses_to_address = Column(JSON, default=list)
    specific_feedback = Column(Text)
    next_focus_recommendations = Column(JSON, default=list)
    motivational_message = Column(Text)
    quick_stats = Column(JSON, default=dict)
    report = Column(Text)
    adjusted_path_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", backref="learning_evaluations")
