from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from config_loader import load_runtime_config
from snapshot_utils import format_timestamp, latest_manifest_path, load_manifest, load_records, resolve_timezone, status_text


def _is_interesting_status(text: str) -> bool:
    if not text:
        return False
    if text in {"正常", "完成", "已完成"}:
        return False
    keywords = ["异常", "待", "失败", "驳回", "拒绝", "不通过", "风险", "告警"]
    return any(keyword in text for keyword in keywords)


def _sample_record(record: dict[str, Any]) -> dict[str, Any]:
    template = record.get("record_template") or {}
    qrcode = record.get("qrcode") or {}
    return {
        "record_id": record.get("record_id"),
        "record_number": record.get("record_number"),
        "record_url": record.get("record_url"),
        "submit_at": record.get("submit_at"),
        "submit_at_iso": record.get("submit_at_iso"),
        "form_name": template.get("name"),
        "form_number": template.get("number"),
        "qrcode_name": qrcode.get("name"),
        "process_status_text": status_text(record),
    }


def build_context_from_manifest(
    config: dict[str, Any],
    manifest_path: Path,
    *,
    sample_size: int | None = None,
) -> dict[str, Any]:
    storage = config.get("storage", {})
    analysis = config.get("analysis", {})
    manifest = load_manifest(manifest_path)
    records = load_records(manifest["raw_jsonl_path"])
    records.sort(key=lambda item: item.get("submit_at") or 0, reverse=True)

    tz = resolve_timezone(config)
    effective_sample_size = sample_size or int(analysis.get("sample_size", 12))
    by_form = Counter()
    by_status = Counter()
    by_day = Counter()
    interesting: list[dict[str, Any]] = []
    min_submit = None
    max_submit = None

    for record in records:
        template = record.get("record_template") or {}
        form_label = template.get("number") or template.get("name") or "UNKNOWN"
        by_form[form_label] += 1
        st = status_text(record) or "<empty>"
        by_status[st] += 1
        submit_at = record.get("submit_at")
        if isinstance(submit_at, int):
            day = datetime.fromtimestamp(submit_at, tz=tz).strftime("%Y-%m-%d")
            by_day[day] += 1
            min_submit = submit_at if min_submit is None else min(min_submit, submit_at)
            max_submit = submit_at if max_submit is None else max(max_submit, submit_at)
        if _is_interesting_status(st):
            interesting.append(_sample_record(record))

    context = {
        "run_id": manifest.get("run_id"),
        "created_at": datetime.now(tz).isoformat(),
        "manifest_path": str(manifest_path),
        "record_count": len(records),
        "reported_total": manifest.get("total"),
        "scope": manifest.get("scope", {}),
        "completeness": manifest.get("completeness", {}),
        "partial": bool(manifest.get("partial")),
        "warnings": manifest.get("warnings", []),
        "template_snapshots": manifest.get("template_snapshots", []),
        "time_range": {
            "min_submit_at": min_submit,
            "max_submit_at": max_submit,
            "min_submit_at_iso": format_timestamp(min_submit, tz) if isinstance(min_submit, int) else None,
            "max_submit_at_iso": format_timestamp(max_submit, tz) if isinstance(max_submit, int) else None,
        },
        "by_form": by_form.most_common(),
        "by_status": by_status.most_common(),
        "by_day": sorted(by_day.items()),
        "interesting_samples": interesting[:effective_sample_size],
        "latest_samples": [_sample_record(item) for item in records[:effective_sample_size]],
    }

    output_path = Path(storage["context_dir"]) / f"{manifest['run_id']}.context.json"
    output_path.write_text(json.dumps(context, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "context_path": str(output_path),
        "record_count": len(records),
        "partial": bool(manifest.get("partial")),
        "reported_total": manifest.get("total"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a compact context from a sync manifest")
    parser.add_argument("--config", help="Path to config.yaml")
    parser.add_argument("--manifest", help="Path to sync manifest JSON")
    parser.add_argument("--sample-size", type=int)
    args = parser.parse_args()

    config = load_runtime_config(config_path=args.config)
    storage = config.get("storage", {})
    manifests_dir = Path(storage["manifests_dir"])
    manifest_path = Path(args.manifest).resolve() if args.manifest else latest_manifest_path(manifests_dir)

    result = build_context_from_manifest(config, manifest_path, sample_size=args.sample_size)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
