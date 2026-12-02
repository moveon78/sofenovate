from __future__ import annotations

import hashlib
import re
import unicodedata

from sqlalchemy.exc import IntegrityError

from database import SubjectCategory


DEFAULT_SUBJECTS: dict[str, list[str]] = {
    "Python": ["python编程", "python语言"],
    "数据结构": ["数据结构与算法"],
    "高等数学": ["高数", "大学高数"],
    "线性代数": ["线代"],
    "大学英语": ["英语", "大学英文"],
    "物理": ["大学物理"],
    "人工智能": ["AI", "机器智能"],
}


def normalize_subject_name(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value or "").strip().casefold()
    return re.sub(r"[\s\-_·]+", "", normalized)


def category_code_for(name: str) -> str:
    normalized = normalize_subject_name(name)
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return f"subject_{digest[:12]}"


class SubjectCategoryRegistry:
    def __init__(self, session):
        self.session = session

    def _find(self, normalized_name: str) -> SubjectCategory | None:
        direct = self.session.query(SubjectCategory).filter(
            SubjectCategory.normalized_name == normalized_name,
            SubjectCategory.is_active.is_(True),
        ).first()
        if direct:
            return direct
        for category in self.session.query(SubjectCategory).filter(
            SubjectCategory.is_active.is_(True)
        ).all():
            if normalized_name in {
                normalize_subject_name(alias) for alias in (category.aliases or [])
            }:
                return category
        return None

    def _create(
        self,
        name: str,
        *,
        aliases: list[str] | None = None,
        source: str,
        created_by_user_id: int | None = None,
    ) -> SubjectCategory:
        normalized_name = normalize_subject_name(name)
        category = SubjectCategory(
            category_code=category_code_for(name),
            name=unicodedata.normalize("NFKC", name).strip(),
            normalized_name=normalized_name,
            aliases=list(dict.fromkeys(aliases or [])),
            source=source,
            created_by_user_id=created_by_user_id,
            is_active=True,
        )
        self.session.add(category)
        try:
            self.session.commit()
            self.session.refresh(category)
            return category
        except IntegrityError:
            self.session.rollback()
            existing = self._find(normalized_name)
            if existing:
                return existing
            raise

    def ensure_defaults(self) -> None:
        for name, aliases in DEFAULT_SUBJECTS.items():
            normalized = normalize_subject_name(name)
            if not self._find(normalized):
                self._create(name, aliases=aliases, source="system")

    def resolve(
        self,
        name: str,
        *,
        source: str,
        created_by_user_id: int | None = None,
    ) -> SubjectCategory:
        normalized = normalize_subject_name(name)
        if not normalized:
            raise ValueError("科目名称不能为空")
        self.ensure_defaults()
        existing = self._find(normalized)
        if existing:
            return existing
        return self._create(
            name,
            source=source,
            created_by_user_id=created_by_user_id,
        )

    def get(self, category_id: int | None) -> SubjectCategory | None:
        if not category_id:
            return None
        return self.session.query(SubjectCategory).filter(
            SubjectCategory.id == category_id,
            SubjectCategory.is_active.is_(True),
        ).first()

    def list_active(self) -> list[SubjectCategory]:
        self.ensure_defaults()
        return self.session.query(SubjectCategory).filter(
            SubjectCategory.is_active.is_(True)
        ).order_by(SubjectCategory.name.asc()).all()

    @staticmethod
    def serialize(category: SubjectCategory | None) -> dict | None:
        if not category:
            return None
        return {
            "id": category.id,
            "category_code": category.category_code,
            "name": category.name,
            "aliases": category.aliases or [],
            "source": category.source,
        }
