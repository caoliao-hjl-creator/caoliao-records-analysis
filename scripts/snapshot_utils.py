from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Iterator


def latest_manifest_path(manifests_dir: str | Path) -> Path:
    directory = Path(manifests_dir)
    candidates = sorted(directory.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidates:
        raise RuntimeError(f"No manifest files found in {directory}")
    return candidates[0]


def load_manifest(manifest_path: str | Path) -> dict[str, Any]:
    return json.loads(Path(manifest_path).read_text(encoding="utf-8"))


def iter_records(raw_path: str | Path) -> Iterator[dict[str, Any]]:
    """Yield records one by one from a JSONL snapshot file (memory-efficient)."""
    with Path(raw_path).open(encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped:
                continue
            item = json.loads(stripped)
            if isinstance(item, dict):
                yield item


def load_records(raw_path: str | Path) -> list[dict[str, Any]]:
    return list(iter_records(raw_path))


def status_text(record: dict[str, Any]) -> str:
    return str(((record.get("process_status") or {}).get("text") or "")).strip()


def resolve_timezone(config: dict[str, Any]) -> timezone:
    """Return a timezone object from profile.timezone (e.g. 'Asia/Shanghai' -> UTC+8)."""
    tz_name = (config.get("profile") or {}).get("timezone", "")
    _FIXED_OFFSETS = {
        "asia/shanghai": timezone(timedelta(hours=8)),
        "asia/hong_kong": timezone(timedelta(hours=8)),
        "asia/tokyo": timezone(timedelta(hours=9)),
        "america/new_york": timezone(timedelta(hours=-5)),
        "america/los_angeles": timezone(timedelta(hours=-8)),
        "europe/london": timezone.utc,
    }
    if tz_name:
        fixed = _FIXED_OFFSETS.get(tz_name.lower().strip())
        if fixed:
            return fixed
    return timezone.utc


def format_timestamp(ts: int | None, tz: timezone) -> str | None:
    if ts is None or not isinstance(ts, int):
        return None
    return datetime.fromtimestamp(ts, tz=tz).strftime("%Y-%m-%d %H:%M:%S")
