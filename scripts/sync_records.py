from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from api_client import ApiClient
from config_loader import load_runtime_config


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _compute_time_range(days: int) -> tuple[int, int]:
    end_dt = _utc_now()
    start_dt = end_dt - timedelta(days=days)
    return int(start_dt.timestamp()), int(end_dt.timestamp())


def _safe_name(value: str | None) -> str:
    if not value:
        return "scope"
    safe = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in value)
    return safe.strip("-") or "scope"


def _load_entry_json(path: str | None) -> dict[str, Any]:
    if not path:
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _ensure_db(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sync_runs (
            run_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            manifest_path TEXT NOT NULL,
            raw_jsonl_path TEXT NOT NULL,
            record_count INTEGER NOT NULL,
            page_count INTEGER NOT NULL,
            total INTEGER,
            scope_json TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS records (
            record_id INTEGER PRIMARY KEY,
            sync_run_id TEXT NOT NULL,
            code_id INTEGER,
            tpl_id INTEGER,
            form_name TEXT,
            form_number TEXT,
            qrcode_name TEXT,
            org_name TEXT,
            process_status_text TEXT,
            submit_at INTEGER,
            submit_at_iso TEXT,
            record_number TEXT,
            record_url TEXT,
            raw_json TEXT NOT NULL
        )
        """
    )
    return conn


def _extract_record_meta(record: dict[str, Any]) -> dict[str, Any]:
    qrcode = record.get("qrcode", {}) or {}
    template = record.get("record_template", {}) or {}
    org = record.get("org", {}) or {}
    process_status = record.get("process_status", {}) or {}
    return {
        "record_id": record.get("record_id"),
        "code_id": qrcode.get("id"),
        "tpl_id": template.get("id"),
        "form_name": template.get("name"),
        "form_number": template.get("number"),
        "qrcode_name": qrcode.get("name"),
        "org_name": org.get("name"),
        "process_status_text": process_status.get("text"),
        "submit_at": record.get("submit_at"),
        "submit_at_iso": record.get("submit_at_iso"),
        "record_number": record.get("record_number"),
        "record_url": record.get("record_url"),
    }


def _upsert_record(conn: sqlite3.Connection, run_id: str, record: dict[str, Any]) -> None:
    meta = _extract_record_meta(record)
    conn.execute(
        """
        INSERT INTO records (
            record_id, sync_run_id, code_id, tpl_id, form_name, form_number,
            qrcode_name, org_name, process_status_text, submit_at, submit_at_iso,
            record_number, record_url, raw_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(record_id) DO UPDATE SET
            sync_run_id=excluded.sync_run_id,
            code_id=excluded.code_id,
            tpl_id=excluded.tpl_id,
            form_name=excluded.form_name,
            form_number=excluded.form_number,
            qrcode_name=excluded.qrcode_name,
            org_name=excluded.org_name,
            process_status_text=excluded.process_status_text,
            submit_at=excluded.submit_at,
            submit_at_iso=excluded.submit_at_iso,
            record_number=excluded.record_number,
            record_url=excluded.record_url,
            raw_json=excluded.raw_json
        """,
        (
            meta["record_id"], run_id, meta["code_id"], meta["tpl_id"], meta["form_name"], meta["form_number"],
            meta["qrcode_name"], meta["org_name"], meta["process_status_text"], meta["submit_at"], meta["submit_at_iso"],
            meta["record_number"], meta["record_url"], json.dumps(record, ensure_ascii=False),
        ),
    )


def _template_snapshot_path(storage: dict[str, Any], tpl_id: int) -> Path:
    templates_dir = Path(storage["templates_dir"])
    return templates_dir / f"{tpl_id}.template.json"


def _read_template_snapshot_meta(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    response = payload.get("response", payload)
    data = response.get("data") or {}
    form = (data.get("data") or {}).get("form") or data.get("form") or {}
    return {
        "tpl_id": form.get("id") or data.get("tpl_id"),
        "form_name": form.get("name"),
        "form_number": form.get("number"),
        "path": str(path),
        "cached": True,
    }


def _persist_template_snapshots(
    client: ApiClient,
    storage: dict[str, Any],
    template_ids: set[int],
    *,
    refresh_templates: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    snapshots: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    for tpl_id in sorted(template_ids):
        if not tpl_id:
            continue
        output_path = _template_snapshot_path(storage, tpl_id)
        try:
            if output_path.exists() and not refresh_templates:
                snapshots.append(_read_template_snapshot_meta(output_path))
                continue
            response = client.get_form_template(tpl_id)
            data = response.get("data") or {}
            form = (data.get("data") or {}).get("form") or data.get("form") or {}
            payload = {
                "tpl_id": tpl_id,
                "fetched_at": _utc_now().isoformat(),
                "response": response,
            }
            output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            snapshots.append({
                "tpl_id": form.get("id") or data.get("tpl_id") or tpl_id,
                "form_name": form.get("name"),
                "form_number": form.get("number"),
                "path": str(output_path),
                "cached": False,
            })
        except Exception as exc:
            errors.append({
                "tpl_id": tpl_id,
                "error": str(exc),
                "path": str(output_path),
            })
    return snapshots, errors


def sync_records_to_snapshot(
    config: dict[str, Any],
    *,
    entry: dict[str, Any] | None = None,
    code_id: int | None = None,
    tpl_id: int | None = None,
    days: int | None = None,
    start_time: str | int | None = None,
    end_time: str | int | None = None,
    search_key: str | None = None,
    process_status: str | None = None,
    record_type: int = 0,
    page_size: int | None = None,
    max_pages: int | None = None,
    refresh_templates: bool = False,
) -> dict[str, Any]:
    defaults = config.get("defaults", {})
    storage = config.get("storage", {})
    entry = entry or {}
    selected = entry.get("selected_form") or {}
    meta = entry.get("meta") or {}

    effective_code_id = code_id or entry.get("code_id")
    effective_tpl_id = tpl_id or selected.get("tpl_id")
    effective_page_size = page_size or int(defaults.get("page_size", 50))
    effective_max_pages = max_pages or int(defaults.get("max_pages_per_sync", 100))

    if (start_time is None) ^ (end_time is None):
        raise RuntimeError("--start-time and --end-time must be provided together")

    if start_time is not None and end_time is not None:
        effective_start_time = start_time
        effective_end_time = end_time
    elif days is not None:
        if days <= 0:
            raise RuntimeError("--days must be greater than 0")
        effective_start_time, effective_end_time = _compute_time_range(days)
    else:
        effective_start_time = None
        effective_end_time = None

    filters: dict[str, Any] = {}
    if effective_code_id:
        filters.setdefault("qrcode", {})["id"] = effective_code_id
    if effective_tpl_id:
        filters.setdefault("record_template", {})["id"] = effective_tpl_id
    if process_status:
        filters.setdefault("process_status", {})["text"] = process_status

    client = ApiClient(config)
    run_id = _utc_now().strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    scope_name = _safe_name(selected.get("number") or selected.get("name") or meta.get("coding") or str(effective_code_id or "enterprise"))
    raw_path = Path(storage["raw_dir"]) / f"{run_id}-{scope_name}.jsonl"
    manifest_path = Path(storage["manifests_dir"]) / f"{run_id}-{scope_name}.json"
    sqlite_path = Path(storage["sqlite_path"])

    conn = _ensure_db(sqlite_path)
    page_token = None
    page_count = 0
    record_count = 0
    total = None
    encountered_template_ids: set[int] = {int(effective_tpl_id)} if effective_tpl_id else set()

    try:
        with raw_path.open("w", encoding="utf-8") as handle:
            while page_count < effective_max_pages:
                response = client.get_records(
                    filters=filters or None,
                    fmt=str(defaults.get("format_batch", "json")),
                    search_key=search_key,
                    record_type=record_type,
                    start_time=effective_start_time,
                    end_time=effective_end_time,
                    page_size=effective_page_size,
                    page_token=page_token,
                    get_total_count=1,
                )
                data = response.get("data", {})
                records = data.get("list", [])
                total = data.get("total", total)
                for record in records:
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                    if isinstance(record, dict) and record.get("record_id") is not None:
                        _upsert_record(conn, run_id, record)
                    template = (record.get("record_template") or {})
                    tpl_value = template.get("id")
                    if tpl_value:
                        encountered_template_ids.add(int(tpl_value))
                    record_count += 1
                conn.commit()
                page_count += 1
                page_token = data.get("next_page_token") or ""
                if not page_token:
                    break

        has_more = bool(page_token)
        partial = has_more or (isinstance(total, int) and total > record_count)
        max_pages_reached = page_count >= effective_max_pages and has_more
        template_snapshots, template_fetch_errors = _persist_template_snapshots(
            client,
            storage,
            encountered_template_ids,
            refresh_templates=refresh_templates,
        )
        warnings: list[str] = []
        if partial:
            warnings.append("Record sync is partial. Downstream analysis must state that the snapshot is incomplete.")
        if template_fetch_errors:
            warnings.append("Some template snapshots could not be fetched. Field-level analysis may be degraded.")

        manifest = {
            "run_id": run_id,
            "created_at": _utc_now().isoformat(),
            "entry": entry,
            "scope": {
                "code_id": effective_code_id,
                "tpl_id": effective_tpl_id,
                "search_key": search_key,
                "process_status": process_status,
                "record_type": record_type,
                "start_time": effective_start_time,
                "end_time": effective_end_time,
            },
            "record_count": record_count,
            "page_count": page_count,
            "page_size": effective_page_size,
            "total": total,
            "partial": partial,
            "truncated": partial,
            "has_more": has_more,
            "next_page_token": page_token or None,
            "max_pages_reached": max_pages_reached,
            "completeness": {
                "status": "partial" if partial else "complete",
                "record_count": record_count,
                "reported_total": total,
                "has_more": has_more,
                "max_pages_reached": max_pages_reached,
            },
            "template_snapshots": template_snapshots,
            "template_fetch_errors": template_fetch_errors,
            "warnings": warnings,
            "raw_jsonl_path": str(raw_path),
            "sqlite_path": str(sqlite_path),
        }
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        conn.execute(
            "INSERT OR REPLACE INTO sync_runs (run_id, created_at, manifest_path, raw_jsonl_path, record_count, page_count, total, scope_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, manifest["created_at"], str(manifest_path), str(raw_path), record_count, page_count, total, json.dumps(manifest["scope"], ensure_ascii=False)),
        )
        conn.commit()
        manifest["manifest_path"] = str(manifest_path)
        return manifest
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync records into local snapshots")
    parser.add_argument("--config", help="Path to config.yaml")
    parser.add_argument("--entry-json", help="Output file from resolve_entry.py")
    parser.add_argument("--code-id", type=int)
    parser.add_argument("--tpl-id", type=int)
    parser.add_argument("--days", type=int, help="Limit records to the most recent N days")
    parser.add_argument("--start-time", help="Start of time filter (unix timestamp or API-accepted value)")
    parser.add_argument("--end-time", help="End of time filter (unix timestamp or API-accepted value)")
    parser.add_argument("--search-key")
    parser.add_argument("--process-status")
    parser.add_argument("--record-type", type=int, default=0)
    parser.add_argument("--page-size", type=int)
    parser.add_argument("--max-pages", type=int)
    parser.add_argument("--refresh-templates", action="store_true")
    args = parser.parse_args()

    config = load_runtime_config(config_path=args.config)
    entry = _load_entry_json(args.entry_json)

    try:
        manifest = sync_records_to_snapshot(
            config,
            entry=entry,
            code_id=args.code_id,
            tpl_id=args.tpl_id,
            days=args.days,
            start_time=args.start_time,
            end_time=args.end_time,
            search_key=args.search_key,
            process_status=args.process_status,
            record_type=args.record_type,
            page_size=args.page_size,
            max_pages=args.max_pages,
            refresh_templates=args.refresh_templates,
        )
        print(json.dumps({"ok": True, **manifest}, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
