"""Server-side sessions and ownership policy for the legacy and study APIs."""

import hashlib
import os
import secrets
from contextvars import ContextVar
from datetime import datetime, timedelta
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    event,
    inspect,
    or_,
)
from sqlalchemy.orm import Session, with_loader_criteria

from database import Base, Question, SubjectCategory, User, get_db

actor = ContextVar("authenticated_user", default=None)
COOKIE = "study_session"


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    digest = Column(String(64), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    expires = Column(DateTime, nullable=False, index=True)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def sign_in(response: Response, db, uid):
    token = secrets.token_urlsafe(32)
    db.query(AuthSession).filter(AuthSession.expires <= datetime.utcnow()).delete()
    db.add(
        AuthSession(
            digest=digest(token),
            user_id=uid,
            expires=datetime.utcnow() + timedelta(days=7),
        )
    )
    db.commit()
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        samesite="strict",
        max_age=604800,
        secure=os.getenv("COOKIE_SECURE", "0") == "1",
        path="/api",
    )


async def authenticate(request: Request, db: Session = Depends(get_db)):
    path = request.scope["route"].path
    origin = request.headers.get("origin")
    if (
        request.method not in {"GET", "HEAD", "OPTIONS"}
        and origin
        and urlsplit(origin).netloc != request.headers.get("host")
    ):
        raise HTTPException(403, "请求来源与当前站点不一致")
    if not path.startswith("/api/") or path in {"/api/register", "/api/login"}:
        yield
        return
    token = request.cookies.get(COOKIE, "")
    session = db.get(AuthSession, digest(token)) if token else None
    if not session or session.expires <= datetime.utcnow():
        raise HTTPException(401, "请重新登录")
    uid = session.user_id
    claims = [
        request.path_params.get("user_id"),
        *request.query_params.getlist("user_id"),
    ]
    kind = request.headers.get("content-type", "").split(";")[0]
    if kind == "application/json":
        data = await request.json()
        if isinstance(data, dict):
            claims.append(data.get("user_id"))
    elif kind in {"multipart/form-data", "application/x-www-form-urlencoded"}:
        claims.extend((await request.form()).getlist("user_id"))
    if any(str(value) != str(uid) for value in claims if value is not None):
        raise HTTPException(403, "只能操作当前账号的数据")
    request.state.user_id = uid
    scope = actor.set(uid)
    try:
        yield
    finally:
        actor.reset(scope)


@event.listens_for(Session, "do_orm_execute")
def restrict_rows(operation):
    uid = actor.get()
    if uid is None:
        return
    if operation.is_update or operation.is_delete:
        model = operation.bind_mapper.class_ if operation.bind_mapper else None
        if model is Question:
            operation.statement = operation.statement.where(
                Question.owner_user_id == uid
            )
        elif model is not None and hasattr(model, "user_id"):
            operation.statement = operation.statement.where(model.user_id == uid)
        return
    if not operation.is_select:
        return
    statement = operation.statement
    for mapper in Base.registry.mappers:
        model = mapper.class_
        if model is Question:
            rule = or_(
                Question.owner_user_id == uid,
                (Question.owner_user_id.is_(None) & Question.is_public_seed.is_(True)),
            )
        elif model is SubjectCategory:
            rule = or_(
                SubjectCategory.created_by_user_id == uid,
                SubjectCategory.created_by_user_id.is_(None),
            )
        elif model is User:
            rule = User.id == uid
        elif hasattr(model, "user_id"):
            rule = model.user_id == uid
        else:
            continue
        statement = statement.options(
            with_loader_criteria(model, rule, include_aliases=True)
        )
    operation.statement = statement


@event.listens_for(Session, "before_flush")
def protect_writes(db, *_):
    uid = actor.get()
    if uid is None:
        return
    for obj in db.new | db.dirty | db.deleted:
        if isinstance(obj, Question):
            if obj in db.new:
                obj.is_public_seed = False
                obj.owner_user_id = uid
            elif (
                obj.owner_user_id != uid
                or db.is_modified(obj)
                and inspect(obj).attrs.owner_user_id.history.deleted
            ):
                raise HTTPException(403, "公共题库仅供阅读")
        elif hasattr(obj, "user_id") and obj.user_id != uid:
            raise HTTPException(403, "无法修改其他账号的数据")
