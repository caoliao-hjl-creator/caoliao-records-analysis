from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from config_loader import load_runtime_config


def _latest_context(context_dir: Path) -> Path:
    candidates = sorted(context_dir.glob("*.context.json"), key=lambda item: item.stat().st_mtime, reverse=True)
    if not candidates:
        raise RuntimeError(f"No context files found in {context_dir}")
    return candidates[0]


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a markdown summary from the latest context")
    parser.add_argument("--config", help="Path to config.yaml")
    parser.add_argument("--context", help="Path to context JSON")
    parser.add_argument("--write-file", action="store_true")
    args = parser.parse_args()

    config = load_runtime_config(config_path=args.config)
    storage = config.get("storage", {})
    context_dir = Path(storage["context_dir"])
    context_path = Path(args.context).resolve() if args.context else _latest_context(context_dir)
    context = json.loads(context_path.read_text(encoding="utf-8"))

    lines = []
    lines.append(f"# 范围摘要 {context.get('run_id', '')}")
    lines.append("")
    lines.append(f"- 记录总数：{context.get('record_count', 0)}")
    if context.get("reported_total") is not None:
        lines.append(f"- 接口返回总量：{context.get('reported_total')}")
    completeness = context.get("completeness", {}) or {}
    lines.append(f"- 完整性：{completeness.get('status') or ('partial' if context.get('partial') else 'complete')}")
    lines.append(f"- 范围：`{json.dumps(context.get('scope', {}), ensure_ascii=False)}`")
    time_range = context.get("time_range", {}) or {}
    if time_range.get("min_submit_at_iso") or time_range.get("max_submit_at_iso"):
        lines.append(f"- 时间范围：{time_range.get('min_submit_at_iso') or '-'} -> {time_range.get('max_submit_at_iso') or '-'}")
    for warning in context.get("warnings", [])[:3]:
        lines.append(f"- 注意：{warning}")
    lines.append("")
    lines.append("## 表单分布")
    for form, count in context.get("by_form", [])[:10]:
        lines.append(f"- {form}: {count}")
    lines.append("")
    lines.append("## 状态分布")
    for status, count in context.get("by_status", [])[:10]:
        lines.append(f"- {status}: {count}")
    lines.append("")
    lines.append("## 异常样本")
    samples = context.get("interesting_samples", [])
    if not samples:
        lines.append("- 未发现明显异常状态样本")
    else:
        for sample in samples[:10]:
            lines.append(
                f"- {sample.get('submit_at_iso', '')} | {sample.get('form_name') or sample.get('form_number')} | {sample.get('process_status_text') or '<empty>'} | record_id={sample.get('record_id')}"
            )

    markdown = "\n".join(lines) + "\n"
    if args.write_file:
        output_path = Path(storage["export_dir"]) / f"{context.get('run_id', 'summary')}.summary.md"
        output_path.write_text(markdown, encoding="utf-8")
        print(json.dumps({"ok": True, "summary_path": str(output_path)}, ensure_ascii=False, indent=2))
    else:
        print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
