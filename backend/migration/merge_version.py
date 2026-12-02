"""Idempotently import the current project's SQLite records into merge_version.

The importer deliberately has no provider dependency.  It never contacts Spark or
ChatDoc; uploaded remote identifiers are retained as data and target-only document
tables are left untouched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from sqlalchemy import create_engine

import database


STATE_TABLE = "merge_migration_state"


def _utc_stamp() -> str:
    return datetime.utcnow().strftime("%Y%m%d-%H%M%S")


def _normalise(value: Any) -> str:
    return str(value or "").strip().casefold()


def _connect(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _table_exists(connection: sqlite3.Connection, table: str) -> bool:
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone() is not None


def _columns(connection: sqlite3.Connection, table: str) -> set[str]:
    if not _table_exists(connection, table):
        return set()
    return {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}


def _ensure_target_schema(path: Path) -> None:
    engine = create_engine(f"sqlite:///{path}")
    database.Base.metadata.create_all(engine)
    previous_engine = database.engine
    try:
        database.engine = engine
        database._run_lightweight_migrations()
    finally:
        database.engine = previous_engine
        engine.dispose()


def _ensure_state_table(connection: sqlite3.Connection) -> None:
    connection.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {STATE_TABLE} (
            source_identity TEXT NOT NULL,
            source_table TEXT NOT NULL,
            source_id INTEGER NOT NULL,
            target_id INTEGER NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (source_identity, source_table, source_id)
        )
        """
    )


def _state_target_id(
    connection: sqlite3.Connection, source_identity: str, table: str, source_id: int
) -> int | None:
    row = connection.execute(
        f"SELECT target_id FROM {STATE_TABLE} WHERE source_identity = ? AND source_table = ? AND source_id = ?",
        (source_identity, table, source_id),
    ).fetchone()
    return int(row["target_id"]) if row else None


def _remember_state(
    connection: sqlite3.Connection,
    source_identity: str,
    table: str,
    source_id: int,
    target_id: int,
) -> None:
    connection.execute(
        f"""
        INSERT INTO {STATE_TABLE} (source_identity, source_table, source_id, target_id, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(source_identity, source_table, source_id)
        DO UPDATE SET target_id = excluded.target_id, updated_at = excluded.updated_at
        """,
        (source_identity, table, source_id, target_id, datetime.utcnow().isoformat()),
    )


def _report(source: Path, target: Path, dry_run: bool) -> dict[str, Any]:
    return {
        "source": str(source),
        "target": str(target),
        "dry_run": dry_run,
        "started_at": datetime.utcnow().isoformat(),
        "preflight": {"source_exists": source.exists(), "target_exists": target.exists()},
        "created": defaultdict(int),
        "overwritten": defaultdict(int),
        "skipped": defaultdict(int),
        "failures": [],
        "id_maps": defaultdict(int),
        "integrity": {"foreign_key_violations": [], "orphan_count": 0},
        "runtime_files": {"copied": 0, "deduplicated": 0},
    }


def _json_ready(value: Any) -> Any:
    if isinstance(value, defaultdict):
        return dict(value)
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"Unsupported report value: {type(value)!r}")


def _backup_target(target: Path, backup_dir: Path) -> Path | None:
    if not target.exists():
        return None
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / f"target-before-merge-{_utc_stamp()}.db"
    shutil.copy2(target, backup)
    return backup


def _temporary_target(target: Path) -> tuple[Path, tempfile.TemporaryDirectory[str] | None]:
    directory = tempfile.TemporaryDirectory(prefix="merge-version-dry-run-")
    working = Path(directory.name) / target.name
    if target.exists():
        shutil.copy2(target, working)
    return working, directory


def _find_one(
    connection: sqlite3.Connection, table: str, conditions: dict[str, Any]
) -> sqlite3.Row | None:
    if not conditions:
        return None
    expressions: list[str] = []
    values: list[Any] = []
    for column, value in conditions.items():
        if value is None:
            expressions.append(f"{column} IS NULL")
        else:
            expressions.append(f"{column} = ?")
            values.append(value)
    return connection.execute(
        f"SELECT * FROM {table} WHERE {' AND '.join(expressions)} ORDER BY id LIMIT 1", values
    ).fetchone()


def _insert(connection: sqlite3.Connection, table: str, values: dict[str, Any]) -> int:
    columns = list(values)
    placeholders = ", ".join("?" for _ in columns)
    connection.execute(
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})",
        [values[column] for column in columns],
    )
    return int(connection.execute("SELECT last_insert_rowid()").fetchone()[0])


def _update(connection: sqlite3.Connection, table: str, target_id: int, values: dict[str, Any]) -> None:
    if not values:
        return
    assignments = ", ".join(f"{column} = ?" for column in values)
    connection.execute(
        f"UPDATE {table} SET {assignments} WHERE id = ?",
        [*values.values(), target_id],
    )


def _source_rows(connection: sqlite3.Connection, table: str) -> list[dict[str, Any]]:
    if not _table_exists(connection, table):
        return []
    return [dict(row) for row in connection.execute(f"SELECT * FROM {table} ORDER BY id")]


def _mapped_value(value: Any, mapping: dict[int, int]) -> Any:
    if value is None:
        return None
    return mapping.get(int(value))


def _clean_values(values: dict[str, Any]) -> dict[str, Any]:
    """SQLite source exports represent absent datetime fields as empty strings."""
    return {
        key: None if value == "" and (key.endswith("_at") or key in {"error_time", "deleted_at"}) else value
        for key, value in values.items()
    }


def _copy_entity_rows(
    source: sqlite3.Connection,
    target: sqlite3.Connection,
    report: dict[str, Any],
    source_identity: str,
    table: str,
    *,
    foreign_maps: dict[str, dict[int, int]] | None = None,
    identity: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    transform: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[int, int]:
    if not _table_exists(source, table):
        return {}
    target_columns = _columns(target, table)
    mappings: dict[int, int] = {}
    for row in _source_rows(source, table):
        source_id = int(row["id"])
        values = _clean_values({
            key: value for key, value in row.items() if key in target_columns and key != "id"
        })
        for foreign_key, foreign_mapping in (foreign_maps or {}).items():
            if foreign_key in values:
                mapped = _mapped_value(values[foreign_key], foreign_mapping)
                if values[foreign_key] is not None and mapped is None:
                    report["skipped"][table] += 1
                    report["failures"].append({
                        "table": table,
                        "source_id": source_id,
                        "reason": f"unresolved foreign key {foreign_key}={values[foreign_key]}",
                    })
                    values = {}
                    break
                values[foreign_key] = mapped
        if not values and row:
            continue
        if transform:
            values = transform(values)

        target_id = _state_target_id(target, source_identity, table, source_id)
        existing = None
        if target_id is not None:
            existing = _find_one(target, table, {"id": target_id})
        if existing is None and identity:
            existing = _find_one(target, table, identity(values))
        if existing is None:
            target_id = _insert(target, table, values)
            report["created"][table] += 1
        else:
            target_id = int(existing["id"])
            _update(target, table, target_id, values)
            report["overwritten"][table] += 1
        _remember_state(target, source_identity, table, source_id, target_id)
        mappings[source_id] = target_id
        report["id_maps"][table] += 1
    return mappings


def _copy_users(
    source: sqlite3.Connection, target: sqlite3.Connection, report: dict[str, Any], source_identity: str
) -> dict[int, int]:
    mappings: dict[int, int] = {}
    target_columns = _columns(target, "users")
    for row in _source_rows(source, "users"):
        source_id = int(row["id"])
        values = _clean_values({
            key: value for key, value in row.items() if key in target_columns and key != "id"
        })
        email = _normalise(values.get("email"))
        username = _normalise(values.get("username"))
        existing = _state_target_id(target, source_identity, "users", source_id)
        target_row = _find_one(target, "users", {"id": existing}) if existing else None
        if target_row is None and email:
            target_row = target.execute("SELECT * FROM users WHERE lower(email) = ? LIMIT 1", (email,)).fetchone()
        if target_row is None and username:
            target_row = target.execute("SELECT * FROM users WHERE lower(username) = ? LIMIT 1", (username,)).fetchone()
        if target_row is None:
            target_id = _insert(target, "users", values)
            report["created"]["users"] += 1
        else:
            target_id = int(target_row["id"])
            if username:
                conflicting = target.execute(
                    "SELECT id FROM users WHERE lower(username) = ? AND id != ?", (username, target_id)
                ).fetchone()
                if conflicting:
                    target.execute(
                        "UPDATE users SET username = ? WHERE id = ?",
                        (f"archived-target-{conflicting['id']}", conflicting["id"]),
                    )
            _update(target, "users", target_id, values)
            report["overwritten"]["users"] += 1
        _remember_state(target, source_identity, "users", source_id, target_id)
        mappings[source_id] = target_id
        report["id_maps"]["users"] += 1
    return mappings


def _copy_question_banks(
    source: sqlite3.Connection, target: sqlite3.Connection, report: dict[str, Any],
    source_identity: str, user_map: dict[int, int],
) -> dict[int, int]:
    pending = _source_rows(source, "question_banks")
    mappings: dict[int, int] = {}
    target_columns = _columns(target, "question_banks")
    while pending:
        progressed = False
        for row in pending[:]:
            parent_source_id = row.get("parent_id")
            if parent_source_id is not None and int(parent_source_id) not in mappings:
                continue
            source_id = int(row["id"])
            values = _clean_values({
                key: value for key, value in row.items() if key in target_columns and key != "id"
            })
            values["user_id"] = _mapped_value(row.get("user_id"), user_map)
            values["parent_id"] = _mapped_value(parent_source_id, mappings)
            if values["user_id"] is None:
                report["skipped"]["question_banks"] += 1
                pending.remove(row)
                continue
            target_id = _state_target_id(target, source_identity, "question_banks", source_id)
            existing = _find_one(target, "question_banks", {"id": target_id}) if target_id else None
            if existing is None:
                existing = _find_one(target, "question_banks", {
                    "user_id": values["user_id"], "parent_id": values["parent_id"],
                    "name": values.get("name"), "subject": values.get("subject"),
                    "node_type": values.get("node_type"),
                })
            if existing is None:
                target_id = _insert(target, "question_banks", values)
                report["created"]["question_banks"] += 1
            else:
                target_id = int(existing["id"])
                _update(target, "question_banks", target_id, values)
                report["overwritten"]["question_banks"] += 1
            _remember_state(target, source_identity, "question_banks", source_id, target_id)
            mappings[source_id] = target_id
            report["id_maps"]["question_banks"] += 1
            pending.remove(row)
            progressed = True
        if not progressed:
            raise ValueError("Question-bank tree contains an unresolved parent reference.")
    return mappings


def _copy_knowledge_cards(
    source: sqlite3.Connection, target: sqlite3.Connection, report: dict[str, Any], source_identity: str,
    user_map: dict[int, int], question_map: dict[int, int], tree_map: dict[int, int],
) -> dict[int, int]:
    pending = _source_rows(source, "knowledge_cards")
    mappings: dict[int, int] = {}
    target_columns = _columns(target, "knowledge_cards")
    while pending:
        progressed = False
        for row in pending[:]:
            parent_source_id = row.get("parent_id")
            if parent_source_id is not None and int(parent_source_id) not in mappings:
                continue
            values = _clean_values({
                key: value for key, value in row.items() if key in target_columns and key != "id"
            })
            values["user_id"] = _mapped_value(row.get("user_id"), user_map)
            values["question_id"] = _mapped_value(row.get("question_id"), question_map)
            values["tree_id"] = _mapped_value(row.get("tree_id"), tree_map)
            values["parent_id"] = _mapped_value(parent_source_id, mappings)
            if None in (values["user_id"], values["question_id"], values["tree_id"]):
                report["skipped"]["knowledge_cards"] += 1
                pending.remove(row)
                continue
            source_id = int(row["id"])
            target_id = _state_target_id(target, source_identity, "knowledge_cards", source_id)
            existing = _find_one(target, "knowledge_cards", {"id": target_id}) if target_id else None
            if existing is None:
                target_id = _insert(target, "knowledge_cards", values)
                report["created"]["knowledge_cards"] += 1
            else:
                target_id = int(existing["id"])
                _update(target, "knowledge_cards", target_id, values)
                report["overwritten"]["knowledge_cards"] += 1
            _remember_state(target, source_identity, "knowledge_cards", source_id, target_id)
            mappings[source_id] = target_id
            report["id_maps"]["knowledge_cards"] += 1
            pending.remove(row)
            progressed = True
        if not progressed:
            raise ValueError("Knowledge-card tree contains an unresolved parent reference.")
    return mappings


def _copy_runtime_files(source_path: Path, target_path: Path, report: dict[str, Any]) -> None:
    source_uploads = source_path.parent / "uploads"
    if not source_uploads.exists():
        return
    target_uploads = target_path.parent / "uploads"
    for source_file in source_uploads.rglob("*"):
        if not source_file.is_file():
            continue
        relative = source_file.relative_to(source_uploads)
        destination = target_uploads / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and _file_hash(destination) == _file_hash(source_file):
            report["runtime_files"]["deduplicated"] += 1
            continue
        shutil.copy2(source_file, destination)
        report["runtime_files"]["copied"] += 1


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate(target: sqlite3.Connection, report: dict[str, Any]) -> None:
    violations = [dict(row) for row in target.execute("PRAGMA foreign_key_check")]
    report["integrity"] = {
        "foreign_key_violations": violations,
        "orphan_count": len(violations),
        "sqlite_integrity": target.execute("PRAGMA integrity_check").fetchone()[0],
    }
    if violations:
        raise ValueError(f"Foreign key validation failed for {len(violations)} row(s).")


def migrate(
    source_path: str | Path,
    target_path: str | Path,
    *,
    dry_run: bool = True,
    backup_dir: str | Path = ".migration-backups",
) -> dict[str, Any]:
    source_path = Path(source_path).resolve()
    target_path = Path(target_path).resolve()
    if not source_path.exists():
        raise FileNotFoundError(f"Source database does not exist: {source_path}")
    if source_path == target_path:
        raise ValueError("Source and target databases must be different files.")

    report = _report(source_path, target_path, dry_run)
    working_path, temporary_directory = _temporary_target(target_path) if dry_run else (target_path, None)
    backup = None if dry_run else _backup_target(target_path, Path(backup_dir))
    if backup:
        report["backup"] = str(backup)
    _ensure_target_schema(working_path)
    source_identity = str(source_path)

    try:
        source = _connect(source_path)
        target = _connect(working_path)
        _ensure_state_table(target)
        user_map = _copy_users(source, target, report, source_identity)
        bank_map = _copy_question_banks(source, target, report, source_identity, user_map)
        question_map = _copy_entity_rows(
            source, target, report, source_identity, "questions",
            foreign_maps={"question_bank_id": bank_map},
            transform=lambda values: {
                **values,
                "owner_user_id": values.get("owner_user_id") or (
                    _find_one(target, "question_banks", {"id": values.get("question_bank_id")})["user_id"]
                    if values.get("question_bank_id") else None
                ),
            },
        )
        _copy_entity_rows(source, target, report, source_identity, "practice_records",
                          foreign_maps={"user_id": user_map, "question_id": question_map})
        _copy_entity_rows(source, target, report, source_identity, "wrong_questions",
                          foreign_maps={"user_id": user_map, "question_id": question_map},
                          identity=lambda values: {"user_id": values.get("user_id"), "question_id": values.get("question_id")})
        _copy_entity_rows(source, target, report, source_identity, "learning_progress",
                          foreign_maps={"user_id": user_map},
                          identity=lambda values: {"user_id": values.get("user_id"), "subject": values.get("subject")})
        _copy_entity_rows(source, target, report, source_identity, "student_profiles",
                          foreign_maps={"user_id": user_map}, identity=lambda values: {"user_id": values.get("user_id")})
        _copy_entity_rows(source, target, report, source_identity, "knowledge_graph_annotations",
                          foreign_maps={"user_id": user_map}, identity=lambda values: {
                              "user_id": values.get("user_id"), "course_key": values.get("course_key"), "entry_key": values.get("entry_key")})
        _copy_entity_rows(source, target, report, source_identity, "chat_conversations",
                          foreign_maps={"user_id": user_map}, identity=lambda values: {
                              "user_id": values.get("user_id"), "scenario": values.get("scenario"),
                              "conversation_key": values.get("conversation_key")})
        path_map = _copy_entity_rows(source, target, report, source_identity, "learning_paths",
                                     foreign_maps={"user_id": user_map, "question_bank_id": bank_map},
                                     identity=lambda values: {"user_id": values.get("user_id"), "title": values.get("title")})
        resource_map = _copy_entity_rows(source, target, report, source_identity, "generated_resources",
                                         foreign_maps={"user_id": user_map}, identity=lambda values: {
                                             "user_id": values.get("user_id"), "resource_type": values.get("resource_type"),
                                             "title": values.get("title"), "created_at": values.get("created_at")})
        material_map = _copy_entity_rows(source, target, report, source_identity, "course_materials",
                                         foreign_maps={"user_id": user_map}, identity=lambda values: {
                                             "user_id": values.get("user_id"), "title": values.get("title"),
                                             "source_name": values.get("source_name")})
        _copy_entity_rows(source, target, report, source_identity, "tutor_attachments",
                          foreign_maps={"user_id": user_map, "material_id": material_map})
        _copy_entity_rows(source, target, report, source_identity, "knowledge_chunks",
                          foreign_maps={"user_id": user_map, "material_id": material_map})
        _copy_entity_rows(source, target, report, source_identity, "import_records",
                          foreign_maps={"user_id": user_map})
        _copy_entity_rows(source, target, report, source_identity, "agent_workflow_logs",
                          foreign_maps={"user_id": user_map})
        _copy_entity_rows(source, target, report, source_identity, "learning_evaluations",
                          foreign_maps={"user_id": user_map})
        _copy_entity_rows(source, target, report, source_identity, "tutor_knowledge_cards",
                          foreign_maps={"user_id": user_map}, identity=lambda values: {
                              "user_id": values.get("user_id"), "conversation_key": values.get("conversation_key"),
                              "title": values.get("title")})
        tree_map = _copy_entity_rows(source, target, report, source_identity, "knowledge_trees",
                                     foreign_maps={"user_id": user_map, "question_id": question_map},
                                     identity=lambda values: {"user_id": values.get("user_id"), "question_id": values.get("question_id")},
                                     transform=lambda values: {**values, "root_node_id": None, "last_viewed_card_id": None})
        card_map = _copy_knowledge_cards(source, target, report, source_identity, user_map, question_map, tree_map)
        _copy_entity_rows(source, target, report, source_identity, "knowledge_card_messages",
                          foreign_maps={"user_id": user_map, "card_id": card_map})
        _copy_entity_rows(source, target, report, source_identity, "review_tasks",
                          foreign_maps={"user_id": user_map, "question_id": question_map},
                          identity=lambda values: {"user_id": values.get("user_id"), "source_type": values.get("source_type"), "source_id": values.get("source_id")})
        review_task_map = {
            source_id: _state_target_id(target, source_identity, "review_tasks", source_id)
            for source_id in (row["id"] for row in _source_rows(source, "review_tasks"))
        }
        _copy_entity_rows(source, target, report, source_identity, "review_histories",
                          foreign_maps={"user_id": user_map, "task_id": review_task_map})
        _validate(target, report)
        target.commit()
        source.close()
        target.close()
        if not dry_run:
            _copy_runtime_files(source_path, target_path, report)
    except Exception:
        if 'target' in locals():
            target.rollback()
            target.close()
        if 'source' in locals():
            source.close()
        raise
    finally:
        if temporary_directory is not None:
            temporary_directory.cleanup()

    report["finished_at"] = datetime.utcnow().isoformat()
    report_path = Path(backup_dir) / f"merge-migration-report-{_utc_stamp()}.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=_json_ready), encoding="utf-8")
    report["report_path"] = str(report_path)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Import 01_7_16 SQLite records into merge_version.")
    parser.add_argument("--source", required=True, help="Path to the source learning_platform.db")
    parser.add_argument("--target", required=True, help="Path to the target learning_platform.db")
    parser.add_argument("--apply", action="store_true", help="Write to the target instead of using a temporary dry-run copy")
    parser.add_argument("--backup-dir", default=".migration-backups")
    args = parser.parse_args()
    print(json.dumps(
        migrate(args.source, args.target, dry_run=not args.apply, backup_dir=args.backup_dir),
        ensure_ascii=False, indent=2, default=_json_ready,
    ))


if __name__ == "__main__":
    main()
