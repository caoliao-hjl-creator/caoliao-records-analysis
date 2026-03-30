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
from analyze_anomaly import analyze_manifest_anomalies
from api_client import ApiClient
from build_context import build_context_from_manifest
from config_loader import load_runtime_config


def _load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _render_scope_markdown(context: dict[str, Any], anomaly: dict[str, Any]) -> str:
    completeness = context.get("completeness", {}) or {}
    scope = context.get("scope", {}) or {}
    lines: list[str] = []
    lines.append(f"# 范围分析 {context.get('run_id', '')}")
    lines.append("")
    lines.append(f"- 记录数：{context.get('record_count', 0)}")
    if context.get("reported_total") is not None:
        lines.append(f"- 接口返回总量：{context.get('reported_total')}")
    lines.append(f"- 完整性：{completeness.get('status') or ('partial' if context.get('partial') else 'complete')}")
    lines.append(f"- 范围：`{json.dumps(scope, ensure_ascii=False)}`")
    time_range = context.get("time_range", {}) or {}
    if time_range.get("min_submit_at_iso") or time_range.get("max_submit_at_iso"):
        lines.append(f"- 时间范围：{time_range.get('min_submit_at_iso') or '-'} -> {time_range.get('max_submit_at_iso') or '-'}")
    for warning in context.get("warnings", [])[:3]:
        lines.append(f"- 注意：{warning}")
    lines.append("")
    lines.append("## 关键发现")
    top_forms = context.get("by_form", [])[:5]
    if top_forms:
        lines.append(f"- 高频表单：{', '.join(f'{name}({count})' for name, count in top_forms)}")
    top_status = context.get("by_status", [])[:5]
    if top_status:
        lines.append(f"- 状态分布：{', '.join(f'{name}({count})' for name, count in top_status)}")
    lines.append(f"- 异常记录数：{anomaly.get('anomaly_record_count', 0)} / {anomaly.get('record_count', 0)}")
    rule_counts = anomaly.get("rule_counts", [])[:5]
    if rule_counts:
        lines.append(f"- 异常类型：{', '.join(f'{name}({count})' for name, count in rule_counts)}")
    lines.append("")
    lines.append("## 异常样本")
    top_records = anomaly.get("top_records", [])[:8]
    if not top_records:
        lines.append("- 未发现明确异常样本")
    else:
        for item in top_records:
            reason_labels = "；".join(
                f"{reason.get('rule')}:{reason.get('label')}" for reason in item.get("reasons", [])[:3]
            )
            lines.append(
                f"- {item.get('submit_at_iso') or ''} | {item.get('form_name') or item.get('form_number')} | "
                f"record_id={item.get('record_id')} | {reason_labels}"
            )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run end-to-end scope analysis from entry resolution to summary")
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
    parser.add_argument("--sample-size", type=int)
    parser.add_argument("--anomaly-top", type=int, default=20)
    parser.add_argument("--format", choices=["json", "markdown"], default="json")
    parser.add_argument("--write-file", action="store_true")
    args = parser.parse_args()

    config = load_runtime_config(config_path=args.config)
    storage = config.get("storage", {})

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

        context_result = build_context_from_manifest(config, manifest_path, sample_size=args.sample_size)
        context = _load_json(context_result["context_path"])
        anomaly = analyze_manifest_anomalies(config, manifest_path, top=args.anomaly_top)
        markdown = _render_scope_markdown(context, anomaly)
        payload = {
            "ok": True,
            "manifest_path": str(manifest_path),
            "context_path": context_result["context_path"],
            "context": context,
            "anomaly": anomaly,
            "markdown": markdown,
        }

        if args.write_file:
            output_path = Path(storage["export_dir"]) / f"{context.get('run_id', 'scope-analysis')}.analysis.md"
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
