"""SQLite 索引：素材元数据、检索记录、失败记录。"""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any, Iterable

from .dedupe import url_key
from .models import STATUS_DOWNLOADED, Material
from .util import now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS materials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    url_key TEXT NOT NULL,
    media_type TEXT NOT NULL,
    title TEXT NOT NULL,
    page_url TEXT NOT NULL,
    download_url TEXT,
    author TEXT,
    published_at TEXT,
    duration REAL,
    width INTEGER,
    height INTEGER,
    tags TEXT NOT NULL DEFAULT '[]',
    license_json TEXT NOT NULL DEFAULT '{}',
    variants_json TEXT NOT NULL DEFAULT '[]',
    description TEXT,
    extra_json TEXT NOT NULL DEFAULT '{}',
    local_path TEXT,
    sha256 TEXT,
    size_bytes INTEGER,
    status TEXT NOT NULL DEFAULT 'new',
    error TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_materials_url_key ON materials(url_key);
CREATE UNIQUE INDEX IF NOT EXISTS ux_materials_uid ON materials(uid);
CREATE INDEX IF NOT EXISTS ix_materials_sha256 ON materials(sha256);
CREATE INDEX IF NOT EXISTS ix_materials_source ON materials(source);
CREATE INDEX IF NOT EXISTS ix_materials_status ON materials(status);

CREATE TABLE IF NOT EXISTS searches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request TEXT,
    query TEXT NOT NULL,
    language TEXT,
    media_type TEXT,
    source TEXT NOT NULL,
    result_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS failures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    stage TEXT NOT NULL,
    target TEXT,
    error TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_failures_source ON failures(source);
"""

_METADATA_FIELDS = (
    "source",
    "source_id",
    "media_type",
    "title",
    "page_url",
    "download_url",
    "author",
    "published_at",
    "duration",
    "width",
    "height",
    "tags",
    "license_json",
    "variants_json",
    "description",
    "extra_json",
    "url_key",
)


class Store:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False, timeout=30)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    # ---------- 素材 ----------

    def upsert_material(self, material: Material) -> tuple[Material, bool]:
        """写入或刷新素材；返回 (库内记录, 是否新插入)。"""
        key = url_key(material.page_url or material.download_url or material.uid)
        material.extra.setdefault("url_key", key)
        timestamp = now_iso()
        values = {
            "uid": material.uid,
            "source": material.source,
            "source_id": material.source_id,
            "url_key": key,
            "media_type": material.media_type,
            "title": material.title,
            "page_url": material.page_url,
            "download_url": material.download_url,
            "author": material.author,
            "published_at": material.published_at,
            "duration": material.duration,
            "width": material.width,
            "height": material.height,
            "tags": _json(material.tags),
            "license_json": _json(material.license.to_dict()),
            "variants_json": _json([v.to_dict() for v in material.variants]),
            "description": material.description,
            "extra_json": _json(material.extra),
            "local_path": material.local_path,
            "sha256": material.sha256,
            "size_bytes": material.size_bytes,
            "status": material.status,
            "error": material.error,
            "created_at": timestamp,
            "updated_at": timestamp,
        }
        columns = ", ".join(values)
        placeholders = ", ".join("?" for _ in values)
        with self._lock:
            cur = self._conn.execute(
                f"INSERT INTO materials ({columns}) VALUES ({placeholders}) "
                "ON CONFLICT DO NOTHING",
                list(values.values()),
            )
            inserted = cur.rowcount > 0
            if not inserted:
                self._refresh_metadata(material, key, timestamp)
            self._conn.commit()
        existing = self.find_by_url_key(key)
        return (existing or material), inserted

    def _refresh_metadata(self, material: Material, key: str, timestamp: str) -> None:
        self._conn.execute(
            """
            UPDATE materials SET
                title = ?, download_url = ?, author = ?, published_at = ?, duration = ?,
                width = ?, height = ?, tags = ?, license_json = ?, variants_json = ?,
                description = ?, extra_json = ?, updated_at = ?
            WHERE url_key = ?
            """,
            (
                material.title,
                material.download_url,
                material.author,
                material.published_at,
                material.duration,
                material.width,
                material.height,
                _json(material.tags),
                _json(material.license.to_dict()),
                _json([v.to_dict() for v in material.variants]),
                material.description,
                _json(material.extra),
                timestamp,
                key,
            ),
        )

    def update_download(
        self,
        uid: str,
        *,
        local_path: str | None,
        sha256: str | None,
        size_bytes: int | None,
        status: str = STATUS_DOWNLOADED,
        error: str | None = None,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                UPDATE materials SET local_path = ?, sha256 = ?, size_bytes = ?,
                    status = ?, error = ?, updated_at = ?
                WHERE uid = ?
                """,
                (local_path, sha256, size_bytes, status, error, now_iso(), uid),
            )
            self._conn.commit()

    def mark_status(self, uid: str, status: str, error: str | None = None) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE materials SET status = ?, error = ?, updated_at = ? WHERE uid = ?",
                (status, error, now_iso(), uid),
            )
            self._conn.commit()

    def get(self, uid: str) -> Material | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM materials WHERE uid = ?", (uid,)).fetchone()
        return Material.from_row(row) if row else None

    def find_by_url_key(self, key: str) -> Material | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM materials WHERE url_key = ?", (key,)
            ).fetchone()
        return Material.from_row(row) if row else None

    def find_by_sha256(self, digest: str) -> Material | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM materials WHERE sha256 = ? AND status = ? ORDER BY id LIMIT 1",
                (digest, STATUS_DOWNLOADED),
            ).fetchone()
        return Material.from_row(row) if row else None

    def list_materials(
        self,
        *,
        source: str | Iterable[str] | None = None,
        media_type: str | None = None,
        status: str | None = None,
        query: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Material]:
        sql = "SELECT * FROM materials WHERE 1=1"
        params: list[Any] = []
        if source:
            sources = [source] if isinstance(source, str) else list(source)
            sql += f" AND source IN ({', '.join('?' for _ in sources)})"
            params.extend(sources)
        if media_type:
            sql += " AND media_type = ?"
            params.append(media_type)
        if status:
            sql += " AND status = ?"
            params.append(status)
        if query:
            sql += " AND (title LIKE ? OR description LIKE ? OR tags LIKE ?)"
            pattern = f"%{query}%"
            params.extend([pattern, pattern, pattern])
        sql += " ORDER BY id DESC LIMIT ? OFFSET ?"
        params.extend([max(1, int(limit)), max(0, int(offset))])
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [Material.from_row(row) for row in rows]

    # ---------- 检索与失败 ----------

    def record_search(
        self,
        *,
        source: str,
        query: str,
        request: str | None = None,
        language: str | None = None,
        media_type: str | None = None,
        result_count: int = 0,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO searches (request, query, language, media_type, source, result_count, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (request, query, language, media_type, source, result_count, now_iso()),
            )
            self._conn.commit()

    def record_failure(
        self,
        *,
        source: str,
        stage: str,
        error: str,
        target: str | None = None,
        attempts: int = 1,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO failures (source, stage, target, error, attempts, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (source, stage, target, error[:2000], max(1, int(attempts)), now_iso()),
            )
            self._conn.commit()

    def list_failures(self, *, source: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        sql = "SELECT * FROM failures"
        params: list[Any] = []
        if source:
            sql += " WHERE source = ?"
            params.append(source)
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(max(1, int(limit)))
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    # ---------- 统计 ----------

    def stats(self) -> dict[str, Any]:
        with self._lock:
            total = self._conn.execute("SELECT COUNT(*) FROM materials").fetchone()[0]
            by_source = {
                row["source"]: row["n"]
                for row in self._conn.execute(
                    "SELECT source, COUNT(*) AS n FROM materials GROUP BY source"
                )
            }
            by_status = {
                row["status"]: row["n"]
                for row in self._conn.execute(
                    "SELECT status, COUNT(*) AS n FROM materials GROUP BY status"
                )
            }
            by_media = {
                row["media_type"]: row["n"]
                for row in self._conn.execute(
                    "SELECT media_type, COUNT(*) AS n FROM materials GROUP BY media_type"
                )
            }
            downloaded = self._conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM materials WHERE status = ?",
                (STATUS_DOWNLOADED,),
            ).fetchone()
            failures = self._conn.execute("SELECT COUNT(*) FROM failures").fetchone()[0]
        return {
            "materials": total,
            "by_source": by_source,
            "by_status": by_status,
            "by_media_type": by_media,
            "downloaded": downloaded[0],
            "downloaded_bytes": downloaded[1],
            "failures": failures,
        }


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
