from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from config_loader import load_runtime_config
from snapshot_utils import latest_manifest_path, load_manifest, load_records, status_text
from template_catalog import build_template_selectors, describe_selector, extract_selector_values, load_template_snapshots_from_manifest


DEFAULT_ABNORMAL_KEYWORDS = ["异常", "失败", "驳回", "不通过", "风险", "告警", "待处理", "待审核", "需要关注"]
NORMAL_STATUS_TEXTS = {"正常", "完成", "已完成", "无需处理"}


def _build_template_rule_index(manifest: dict[str, Any]) -> dict[int, dict[str, list[dict[str, Any]]]]:
    rules_by_template: dict[int, dict[str, list[dict[str, Any]]]] = {}
    for snapshot in load_template_snapshots_from_manifest(manifest):
        selectors = build_template_selectors(snapshot)
        if not selectors:
            continue
        template_id = int(selectors[0]["template_id"])
        rules_by_template[template_id] = {
            "required_fields": [item for item in selectors if item.get("selector_kind") == "field" and item.get("required")],
            "attention_fields": [
                item for item in selectors
                if item.get("selector_kind") == "field" and (item.get("is_result") or item.get("is_highlight"))
            ],
            "checklist_items": [item for item in selectors if item.get("selector_kind") == "checklist_item"],
        }
    return rules_by_template


def _keyword_hits(values: list[str], keywords: list[str]) -> list[str]:
    hits: list[str] = []
    for value in values:
        if value in NORMAL_STATUS_TEXTS:
            continue
        if any(keyword in value for keyword in keywords):
            hits.append(value)
    return hits


def analyze_manifest_anomalies(
    config: dict[str, Any],
    manifest_path: Path,
    *,
    top: int = 20,
    abnormal_keywords: list[str] | None = None,
) -> dict[str, Any]:
    manifest = load_manifest(manifest_path)
    records = load_records(manifest["raw_jsonl_path"])
    keywords = abnormal_keywords or DEFAULT_ABNORMAL_KEYWORDS
    rules_by_template = _build_template_rule_index(manifest)

    rule_counts = Counter()
    field_counts = Counter()
    anomaly_records: list[dict[str, Any]] = []

    for record in records:
        template = record.get("record_template") or {}
        template_id = template.get("id")
        template_rules = rules_by_template.get(int(template_id)) if template_id is not None else None
        reasons: list[dict[str, Any]] = []

        st = status_text(record)
        if st and st not in NORMAL_STATUS_TEXTS and any(keyword in st for keyword in keywords):
            reasons.append({
                "rule": "process-status",
                "label": "处理状态",
                "values": [st],
            })

        if template_rules:
            for selector in template_rules["required_fields"]:
                values = extract_selector_values(record, selector)
                if values:
                    continue
                reasons.append({
                    "rule": "required-missing",
                    "label": describe_selector(selector),
                    "values": [],
                })

            for selector in template_rules["attention_fields"]:
                values = extract_selector_values(record, selector)
                hits = _keyword_hits(values, keywords)
                if not hits:
                    continue
                reasons.append({
                    "rule": "result-field-keyword",
                    "label": describe_selector(selector),
                    "values": hits[:3],
                })

            for selector in template_rules["checklist_items"]:
                values = extract_selector_values(record, selector)
                hits = _keyword_hits(values, keywords)
                if not hits:
                    continue
                reasons.append({
                    "rule": "checklist-keyword",
                    "label": describe_selector(selector),
                    "values": hits[:3],
                })

        if not reasons:
            continue

        for reason in reasons:
            rule_counts[reason["rule"]] += 1
            field_counts[f"{reason['rule']} | {reason['label']}"] += 1

        anomaly_records.append({
            "record_id": record.get("record_id"),
            "record_number": record.get("record_number"),
            "submit_at_iso": record.get("submit_at_iso"),
            "form_name": template.get("name"),
            "form_number": template.get("number"),
            "qrcode_name": (record.get("qrcode") or {}).get("name"),
            "process_status_text": st,
            "reason_count": len(reasons),
            "reasons": reasons[:8],
        })

    anomaly_records.sort(key=lambda item: (item["reason_count"], item.get("submit_at_iso") or ""), reverse=True)
    record_count = len(records)
    anomaly_count = len(anomaly_records)
    return {
        "ok": True,
        "run_id": manifest.get("run_id"),
        "manifest_path": str(manifest_path),
        "record_count": record_count,
        "anomaly_record_count": anomaly_count,
        "anomaly_ratio": round(anomaly_count / record_count, 4) if record_count else 0,
        "partial": bool(manifest.get("partial")),
        "completeness": manifest.get("completeness", {}),
        "rule_counts": rule_counts.most_common(),
        "field_counts": field_counts.most_common(20),
        "top_records": anomaly_records[: max(top, 0)],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze snapshot anomalies from local records and template rules")
    parser.add_argument("--config", help="Path to config.yaml")
    parser.add_argument("--manifest", help="Path to sync manifest JSON")
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--abnormal-keywords", default=",".join(DEFAULT_ABNORMAL_KEYWORDS))
    parser.add_argument("--write-file", action="store_true")
    args = parser.parse_args()

    config = load_runtime_config(config_path=args.config)
    storage = config.get("storage", {})
    manifests_dir = Path(storage["manifests_dir"])
    manifest_path = Path(args.manifest).resolve() if args.manifest else latest_manifest_path(manifests_dir)
    keywords = [item.strip() for item in args.abnormal_keywords.split(",") if item.strip()]

    try:
        result = analyze_manifest_anomalies(config, manifest_path, top=args.top, abnormal_keywords=keywords)
        if args.write_file:
            output_path = Path(storage["export_dir"]) / f"{result['run_id']}.anomaly.json"
            output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps({"ok": True, "anomaly_path": str(output_path), **result}, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
