from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from config_loader import load_runtime_config
from snapshot_utils import latest_manifest_path, load_manifest, load_records, status_text
from template_catalog import (
    describe_selector,
    extract_meta_values,
    extract_selector_values,
    load_template_snapshots_from_manifest,
    match_template_selectors,
    normalize_text_key,
    resolve_meta_field,
    build_template_selectors,
)


DEFAULT_ABNORMAL_KEYWORDS = ["异常", "失败", "驳回", "不通过", "风险", "告警", "待处理", "待审核"]


class FieldResolutionError(RuntimeError):
    def __init__(self, payload: dict[str, Any]):
        super().__init__(payload.get("error", "Field resolution failed"))
        self.payload = payload


def _is_abnormal(record: dict[str, Any], keywords: list[str]) -> bool:
    st = status_text(record)
    return bool(st) and any(keyword in st for keyword in keywords)


def _sample(record: dict[str, Any]) -> dict[str, Any]:
    template = record.get("record_template") or {}
    qrcode = record.get("qrcode") or {}
    return {
        "record_id": record.get("record_id"),
        "record_number": record.get("record_number"),
        "submit_at_iso": record.get("submit_at_iso"),
        "form_name": template.get("name"),
        "form_number": template.get("number"),
        "qrcode_name": qrcode.get("name"),
        "process_status_text": status_text(record),
    }


def _manifest_selectors(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    selectors: list[dict[str, Any]] = []
    for snapshot in load_template_snapshots_from_manifest(manifest):
        selectors.extend(build_template_selectors(snapshot))
    return selectors


def _candidate_payload(matches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    payload: list[dict[str, Any]] = []
    for item in matches[:20]:
        payload.append({
            "selector_kind": item.get("selector_kind"),
            "template_number": item.get("template_number"),
            "template_name": item.get("template_name"),
            "path_label": item.get("path_label"),
            "field_id": item.get("field_id"),
            "nested_id": item.get("nested_id"),
        })
    return payload


def _resolve_field_spec(query: str, selectors: list[dict[str, Any]]) -> dict[str, Any]:
    meta_field = resolve_meta_field(query)
    matches = match_template_selectors(query, selectors)
    if meta_field and matches:
        raise FieldResolutionError({
            "ok": False,
            "error": f"Field query is ambiguous between a meta field and component fields: {query}",
            "query": query,
            "meta_field": meta_field,
            "candidates": _candidate_payload(matches),
        })
    if meta_field:
        return {
            "resolution_kind": "meta",
            "query": query,
            "meta_field": meta_field,
            "label": meta_field,
        }
    if not matches:
        raise FieldResolutionError({
            "ok": False,
            "error": f"Field not found in template snapshots: {query}",
            "query": query,
        })
    if len(matches) > 1:
        raise FieldResolutionError({
            "ok": False,
            "error": f"Field query matches multiple template fields. Use a more specific path or field id: {query}",
            "query": query,
            "candidates": _candidate_payload(matches),
        })
    match = matches[0]
    return {
        "resolution_kind": "selector",
        "query": query,
        "selector": match,
        "label": describe_selector(match),
    }


def _values_for_spec(record: dict[str, Any], spec: dict[str, Any]) -> list[str]:
    if spec.get("resolution_kind") == "meta":
        return extract_meta_values(record, spec["meta_field"])
    return extract_selector_values(record, spec["selector"])


def _render_resolution(spec: dict[str, Any] | None) -> dict[str, Any] | None:
    if not spec:
        return None
    if spec.get("resolution_kind") == "meta":
        return {
            "resolution_kind": "meta",
            "query": spec.get("query"),
            "meta_field": spec.get("meta_field"),
        }
    selector = spec.get("selector") or {}
    return {
        "resolution_kind": "selector",
        "query": spec.get("query"),
        "selector_kind": selector.get("selector_kind"),
        "template_number": selector.get("template_number"),
        "template_name": selector.get("template_name"),
        "path_label": selector.get("path_label"),
        "field_id": selector.get("field_id"),
        "nested_id": selector.get("nested_id"),
    }


def aggregate_field_stats(
    config: dict[str, Any],
    manifest_path: Path,
    *,
    group_field: str,
    metric_field: str | None = None,
    filter_field: str | None = None,
    filter_value: str | None = None,
    only_group_value: str | None = None,
    top: int = 20,
    sort_by: str = "count",
    abnormal_keywords: list[str] | None = None,
) -> dict[str, Any]:
    manifest = load_manifest(manifest_path)
    records = load_records(manifest["raw_jsonl_path"])
    selectors = _manifest_selectors(manifest)
    if not selectors:
        raise RuntimeError("No template snapshots are attached to this manifest. Re-run sync_records.py to capture templates first.")

    group_spec = _resolve_field_spec(group_field, selectors)
    metric_spec = _resolve_field_spec(metric_field, selectors) if metric_field else None
    filter_spec = _resolve_field_spec(filter_field, selectors) if filter_field else None

    keywords = abnormal_keywords or DEFAULT_ABNORMAL_KEYWORDS
    groups: dict[str, dict[str, Any]] = {}
    filtered_count = 0

    normalized_filter_value = normalize_text_key(filter_value or "")
    normalized_only_group_value = normalize_text_key(only_group_value or "")

    for record in records:
        if filter_spec and filter_value is not None:
            filter_values = _values_for_spec(record, filter_spec)
            if normalized_filter_value not in {normalize_text_key(item) for item in filter_values}:
                continue
        filtered_count += 1
        group_values = _values_for_spec(record, group_spec)
        if not group_values:
            group_values = ["<empty>"]
        if normalized_only_group_value:
            group_values = [value for value in group_values if normalize_text_key(value) == normalized_only_group_value]
            if not group_values:
                continue
        metric_values = _values_for_spec(record, metric_spec) if metric_spec else []
        metric_filled = bool(metric_values)
        abnormal = _is_abnormal(record, keywords)
        sample = _sample(record)
        for value in group_values:
            bucket = groups.setdefault(value, {
                "group_value": value,
                "record_count": 0,
                "metric_filled": 0,
                "metric_missing": 0,
                "abnormal_count": 0,
                "samples": [],
            })
            bucket["record_count"] += 1
            if metric_spec:
                if metric_filled:
                    bucket["metric_filled"] += 1
                else:
                    bucket["metric_missing"] += 1
            if abnormal:
                bucket["abnormal_count"] += 1
            if len(bucket["samples"]) < 5:
                bucket["samples"].append(sample)

    items = list(groups.values())
    for item in items:
        record_count = item["record_count"] or 0
        item["abnormal_rate"] = round(item["abnormal_count"] / record_count, 4) if record_count else 0
        if metric_spec:
            item["metric_fill_rate"] = round(item["metric_filled"] / record_count, 4) if record_count else 0
            item["metric_missing_rate"] = round(item["metric_missing"] / record_count, 4) if record_count else 0

    if sort_by == "abnormal":
        items.sort(key=lambda item: (item["abnormal_count"], item["record_count"]), reverse=True)
    elif sort_by == "missing":
        items.sort(key=lambda item: (item["metric_missing"], item["record_count"]), reverse=True)
    else:
        items.sort(key=lambda item: item["record_count"], reverse=True)

    return {
        "ok": True,
        "run_id": manifest.get("run_id"),
        "manifest_path": str(manifest_path),
        "partial": bool(manifest.get("partial")),
        "completeness": manifest.get("completeness", {}),
        "group_field": group_field,
        "metric_field": metric_field,
        "filter_field": filter_field,
        "filter_value": filter_value,
        "group_resolution": _render_resolution(group_spec),
        "metric_resolution": _render_resolution(metric_spec),
        "filter_resolution": _render_resolution(filter_spec),
        "filtered_record_count": filtered_count,
        "group_count": len(items),
        "top_groups": items[: max(top, 0)],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Aggregate local snapshot stats by field dimension")
    parser.add_argument("--config", help="Path to config.yaml")
    parser.add_argument("--manifest", help="Path to sync manifest JSON")
    parser.add_argument("--group-field", required=True, help="Template field title/path/id or meta field name")
    parser.add_argument("--metric-field", help="Optional field used for fill/miss statistics")
    parser.add_argument("--filter-field", help="Optional field for record filtering")
    parser.add_argument("--filter-value", help="Optional field value for record filtering")
    parser.add_argument("--only-group-value", help="Only keep one grouped value")
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--sort-by", choices=["count", "abnormal", "missing"], default="count")
    parser.add_argument("--abnormal-keywords", default=",".join(DEFAULT_ABNORMAL_KEYWORDS))
    args = parser.parse_args()

    config = load_runtime_config(config_path=args.config)
    storage = config.get("storage", {})
    manifests_dir = Path(storage["manifests_dir"])
    manifest_path = Path(args.manifest).resolve() if args.manifest else latest_manifest_path(manifests_dir)
    keywords = [item.strip() for item in args.abnormal_keywords.split(",") if item.strip()]

    try:
        result = aggregate_field_stats(
            config,
            manifest_path,
            group_field=args.group_field,
            metric_field=args.metric_field,
            filter_field=args.filter_field,
            filter_value=args.filter_value,
            only_group_value=args.only_group_value,
            top=args.top,
            sort_by=args.sort_by,
            abnormal_keywords=keywords,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except FieldResolutionError as exc:
        print(json.dumps(exc.payload, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
