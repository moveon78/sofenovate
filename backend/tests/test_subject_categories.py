from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base, User

try:
    from knowledge.subject_categories import (
        SubjectCategoryRegistry,
        category_code_for,
        normalize_subject_name,
    )
except ImportError:
    SubjectCategoryRegistry = None
    category_code_for = None
    normalize_subject_name = None


def make_registry():
    assert SubjectCategoryRegistry is not None, "SubjectCategoryRegistry is not implemented"
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    user = User(username="category-user", email="category@example.com", hashed_password="x")
    session.add(user)
    session.commit()
    return SubjectCategoryRegistry(session), session, user


def test_normalization_and_code_are_deterministic():
    assert normalize_subject_name is not None, "subject normalization is not implemented"
    assert normalize_subject_name("  高 等-数学 ") == "高等数学"
    assert category_code_for("经济学") == category_code_for(" 经 济 学 ")
    assert category_code_for("经济学").startswith("subject_")


def test_new_subject_gets_one_stable_category_code():
    registry, session, user = make_registry()
    try:
        first = registry.resolve("经济学", source="ai", created_by_user_id=user.id)
        second = registry.resolve(" 经济学 ", source="user", created_by_user_id=user.id)
        assert first.id == second.id
        assert first.category_code == second.category_code
        assert first.name == "经济学"
    finally:
        session.close()


def test_known_alias_reuses_canonical_category():
    registry, session, user = make_registry()
    try:
        canonical = registry.resolve("高等数学", source="system")
        alias = registry.resolve("高数", source="user", created_by_user_id=user.id)
        assert alias.id == canonical.id
        assert alias.category_code == canonical.category_code
        assert alias.name == "高等数学"
        assert "高数" in alias.aliases
    finally:
        session.close()


def test_serialized_categories_expose_stable_identity():
    registry, session, _ = make_registry()
    try:
        category = registry.resolve("生物信息学", source="ai")
        assert registry.serialize(category) == {
            "id": category.id,
            "category_code": category.category_code,
            "name": "生物信息学",
            "aliases": [],
            "source": "ai",
        }
    finally:
        session.close()
