from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from analysis_runtime import dump_error, latest_manifest_path, sync_scope_to_manifest
from api_client import ApiClient
from config_loader import load_runtime_config
from field_stats import aggregate_field_stats


def _render_field_markdown(result: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"# 字段分析 {result.get('run_id', '')}")
    lines.append("")
    lines.append(f"- 分组字段：{result.get('group_field')}")
    if result.get("metric_field"):
        lines.append(f"- 指标字段：{result.get('metric_field')}")
    if result.get("filter_field"):
        lines.append(f"- 过滤条件：{result.get('filter_field')} = {result.get('filter_value')}")
    lines.append(f"- 记录数：{result.get('filtered_record_count', 0)}")
    lines.append(f"- 完整性：{(result.get('completeness') or {}).get('status') or ('partial' if result.get('partial') else 'complete')}")
    lines.append("")
    lines.append("## Top Groups")
    top_groups = result.get("top_groups", [])
    if not top_groups:
        lines.append("- 无可用分组结果")
    else:
        for item in top_groups[:10]:
            extra = []
            if "abnormal_rate" in item:
                extra.append(f"异常率={item.get('abnormal_rate')}")
            if "metric_fill_rate" in item:
                extra.append(f"填写率={item.get('metric_fill_rate')}")
            lines.append(
                f"- {item.get('group_value')}: 记录数={item.get('record_count')}, 异常数={item.get('abnormal_count')}"
                + (f", {'; '.join(extra)}" if extra else "")
            )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run end-to-end field analysis from scope resolution to grouped stats")
    parser.add_argument("--config", help="Path to config.yaml")
    parser.add_argument("--manifest", help="Reuse an existing sync manifest instead of re-syncing")
    parser.add_argument("--input", help="Auto detect from file path, URL, coding, form name or form number")
    parser.add_argument("--image-path")
    parser.add_argument("--image-url")
    parser.add_argument("--qrcode")
    parser.add_argument("--form-query")
    parser.add_argument("--form-number")
    parser.add_argument("--tpl-id", type=int)
    parser.add_argument("--code-id", type=int)
    parser.add_argument("--constraint-form-query", help="Optional form constraint when the base scope is a qrcode/code scope")
    parser.add_argument("--constraint-form-number", help="Optional form-number constraint when the base scope is a qrcode/code scope")
    parser.add_argument("--constraint-tpl-id", type=int, help="Optional tpl_id constraint when the base scope is a qrcode/code scope")
    parser.add_argument("--days", type=int)
    parser.add_argument("--start-time")
    parser.add_argument("--end-time")
    parser.add_argument("--search-key")
    parser.add_argument("--process-status")
    parser.add_argument("--record-type", type=int, default=0)
    parser.add_argument("--page-size", type=int)
    parser.add_argument("--max-pages", type=int)
    parser.add_argument("--refresh-templates", action="store_true")
    parser.add_argument("--group-field", required=True)
    parser.add_argument("--metric-field")
    parser.add_argument("--filter-field")
    parser.add_argument("--filter-value")
    parser.add_argument("--only-group-value")
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--sort-by", choices=["count", "abnormal", "missing"], default="count")
    parser.add_argument("--abnormal-keywords", default="")
    parser.add_argument("--format", choices=["json", "markdown"], default="json")
    parser.add_argument("--write-file", action="store_true")
    args = parser.parse_args()

    config = load_runtime_config(config_path=args.config)
    storage = config.get("storage", {})
    keywords = [item.strip() for item in args.abnormal_keywords.split(",") if item.strip()] or None

    try:
        if args.manifest:
            manifest_path = Path(args.manifest).resolve()
        elif any([
            args.input, args.image_path, args.image_url, args.qrcode, args.form_query,
            args.form_number, args.tpl_id, args.code_id,
        ]):
            client = ApiClient(config)
            manifest = sync_scope_to_manifest(
                config,
                client,
                input_value=args.input,
                image_path=args.image_path,
                image_url=args.image_url,
                qrcode=args.qrcode,
                form_query=args.form_query,
                form_number=args.form_number,
                tpl_id=args.tpl_id,
                code_id=args.code_id,
                constraint_tpl_id=args.constraint_tpl_id,
                constraint_form_number=args.constraint_form_number,
                constraint_form_query=args.constraint_form_query,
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
            manifest_path = Path(manifest["manifest_path"]).resolve()
        else:
            manifest_path = latest_manifest_path(storage)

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
        markdown = _render_field_markdown(result)
        payload = {
            "ok": True,
            "manifest_path": str(manifest_path),
            "result": result,
            "markdown": markdown,
        }
        if args.write_file:
            output_path = Path(storage["export_dir"]) / f"{result.get('run_id', 'field-analysis')}.field.md"
            output_path.write_text(markdown, encoding="utf-8")
            payload["summary_path"] = str(output_path)

        if args.format == "markdown":
            print(markdown)
        else:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(dump_error(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
