"""JSONL + CSV 双格式输出，按主键去重，支持断点续采。"""

from __future__ import annotations

import csv
import json
from collections.abc import Iterable
from pathlib import Path

WORK_FIELDS = [
    "work_id",
    "share_url",
    "desc",
    "author_nickname",
    "author_sec_uid",
    "create_time",
    "digg_count",
    "comment_count",
    "collect_count",
    "share_count",
    "play_count",
    "media_type",
    "media_url",
    "video_path",
    "download_status",
    "source",
    "collected_at",
]

COMMENT_FIELDS = [
    "work_id",
    "comment_id",
    "text",
    "author_nickname",
    "author_uid",
    "create_time",
    "digg_count",
    "reply_count",
    "ip_label",
    "source",
    "collected_at",
]


class DatasetWriter:
    """同一份数据同时写 JSONL 与 CSV；以 key 字段去重。"""

    def __init__(
        self,
        directory: Path,
        name: str,
        fields: Iterable[str],
        key: str,
        *,
        resume: bool = True,
    ):
        self.fields = list(fields)
        self.key = key
        self.jsonl_path = directory / f"{name}.jsonl"
        self.csv_path = directory / f"{name}.csv"
        directory.mkdir(parents=True, exist_ok=True)
        self._jsonl = None
        self._csv = None
        self._known: set[str] = set()
        self.new_count = 0
        self.duplicate_count = 0

        if resume:
            self._known = self._load_known()
        else:
            self.jsonl_path.write_text("", encoding="utf-8")
            self.csv_path.unlink(missing_ok=True)

    def _load_known(self) -> set[str]:
        known: set[str] = set()
        if not self.jsonl_path.is_file():
            return known
        with self.jsonl_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                value = record.get(self.key)
                if value:
                    known.add(str(value))
        return known

    def _open(self) -> None:
        if self._jsonl is None:
            self._jsonl = self.jsonl_path.open("a", encoding="utf-8")
        if self._csv is None:
            need_header = not self.csv_path.is_file() or self.csv_path.stat().st_size == 0
            self._csv = self.csv_path.open("a", encoding="utf-8", newline="")
            if need_header:
                writer = csv.DictWriter(self._csv, fieldnames=self.fields)
                writer.writeheader()
                self._csv.flush()

    def is_known(self, key_value) -> bool:
        return str(key_value or "") in self._known

    def add(self, record: dict) -> bool:
        key_value = str(record.get(self.key) or "")
        if not key_value:
            return False
        if key_value in self._known:
            self.duplicate_count += 1
            return False
        self._open()
        assert self._jsonl is not None and self._csv is not None
        self._jsonl.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._jsonl.flush()
        writer = csv.DictWriter(self._csv, fieldnames=self.fields, extrasaction="ignore")
        writer.writerow({key: ("" if record.get(key) is None else record.get(key)) for key in self.fields})
        self._csv.flush()
        self._known.add(key_value)
        self.new_count += 1
        return True

    def close(self) -> None:
        for handle in (self._jsonl, self._csv):
            if handle is not None:
                handle.close()
        self._jsonl = None
        self._csv = None

    def __enter__(self) -> DatasetWriter:
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()
