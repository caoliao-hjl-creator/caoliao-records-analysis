from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from config_loader import load_runtime_config
from snapshot_utils import latest_manifest_path, load_manifest, load_records


def _flatten(record: dict[str, Any]) -> dict[str, Any]:
    template = record.get("record_template") or {}
    qrcode = record.get("qrcode") or {}
    process_status = record.get("process_status") or {}
    org = record.get("org") or {}
    return {
        "record_id": record.get("record_id"),
        "record_number": record.get("record_number"),
        "submit_at_iso": record.get("submit_at_iso"),
        "form_name": template.get("name"),
        "form_number": template.get("number"),
        "qrcode_name": qrcode.get("name"),
        "process_status_text": process_status.get("text"),
        "org_name": org.get("name"),
        "record_url": record.get("record_url"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Export latest snapshot to CSV or JSONL")
    parser.add_argument("--config", help="Path to config.yaml")
    parser.add_argument("--manifest", help="Path to sync manifest JSON")
    parser.add_argument("--format", choices=["csv", "jsonl"], default="csv")
    args = parser.parse_args()

    config = load_runtime_config(config_path=args.config)
    storage = config.get("storage", {})
    manifests_dir = Path(storage["manifests_dir"])
    manifest_path = Path(args.manifest).resolve() if args.manifest else latest_manifest_path(manifests_dir)
    manifest = load_manifest(manifest_path)
    records = load_records(manifest["raw_jsonl_path"])
    export_dir = Path(storage["export_dir"])
    output_path = export_dir / f"{manifest['run_id']}.{'csv' if args.format == 'csv' else 'jsonl'}"

    if args.format == "csv":
        rows = [_flatten(record) for record in records]
        with output_path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()) if rows else ["record_id"])
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
    else:
        with output_path.open("w", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(json.dumps({"ok": True, "export_path": str(output_path), "format": args.format}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
