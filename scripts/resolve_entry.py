from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from api_client import ApiClient
from config_loader import load_runtime_config


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
FORM_KEYWORDS = ("表单", "form")


def _is_url(value: str) -> bool:
    return value.startswith("http://") or value.startswith("https://")


def _is_image_url(value: str) -> bool:
    lowered = value.lower()
    return any(lowered.endswith(ext) for ext in IMAGE_SUFFIXES)


def _looks_like_qrcode_url(value: str) -> bool:
    parsed = urlparse(value)
    host = (parsed.netloc or "").lower()
    if re.fullmatch(r"qr\d+\.cn", host):
        return True
    if host.endswith(".cli.im") or host == "cli.im":
        return True
    return False


def _looks_like_form_number(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z]+\d+", value))


def _normalize_form_number(value: str) -> str:
    candidate = value.strip()
    match = re.fullmatch(r"([A-Za-z]+)(\d+)", candidate)
    if not match:
        return candidate
    return f"{match.group(1).upper()}{match.group(2)}"


def _extract_form_number(text: str) -> str | None:
    candidate = text.strip()
    direct = re.search(r"(?:表单|form)\s*[:：#]?\s*([A-Za-z]+\d+)", candidate, flags=re.IGNORECASE)
    if direct:
        return _normalize_form_number(direct.group(1))
    reversed_match = re.search(r"([A-Za-z]+\d+)\s*(?:表单|form)", candidate, flags=re.IGNORECASE)
    if reversed_match:
        return _normalize_form_number(reversed_match.group(1))
    matches = re.findall(r"[A-Za-z]+\d+", candidate)
    if len(matches) == 1 and any(keyword in candidate.lower() for keyword in FORM_KEYWORDS):
        return _normalize_form_number(matches[0])
    return None


def _looks_like_qrcode_coding(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{4,64}", value)) and not _looks_like_form_number(value)


def _template_candidate(template_response: dict[str, Any], tpl_id: int, operation: dict[str, Any] | None = None) -> dict[str, Any]:
    data = template_response.get("data", {}) or {}
    form = (data.get("data", {}) or {}).get("form") or data.get("form") or {}
    return {
        "tpl_id": tpl_id,
        "id": form.get("id") or data.get("tpl_id") or tpl_id,
        "name": form.get("name"),
        "number": form.get("number"),
        "type": form.get("type"),
        "type_text": form.get("type_text"),
        "description": form.get("description"),
        "operation_name": (operation or {}).get("operation_name"),
        "operation_description": (operation or {}).get("operation_description"),
    }


def resolve_qrcode(client: ApiClient, qrcode: str) -> dict[str, Any]:
    content = client.get_qrcode_content(qrcode, fmt="json")
    meta = content.get("data", {}).get("meta", {})
    operation_response = client.get_qrcode_operation(qrcode)
    operations = operation_response.get("data", [])
    seen: set[int] = set()
    candidates: list[dict[str, Any]] = []
    for operation in operations:
        if operation.get("element_type") != 2:
            continue
        tpl_id = int(operation.get("element_value"))
        if tpl_id in seen:
            continue
        seen.add(tpl_id)
        template = client.get_form_template(tpl_id)
        candidates.append(_template_candidate(template, tpl_id, operation))
    selected = candidates[0] if len(candidates) == 1 else None
    return {
        "ok": True,
        "entry_type": "qrcode",
        "input": qrcode,
        "code_id": meta.get("id"),
        "meta": meta,
        "form_candidates": candidates,
        "selected_form": selected,
        "can_sync_code_scope": bool(meta.get("id")),
        "needs_form_confirmation": len(candidates) > 1,
        "next_action": "sync-records" if meta.get("id") else "no-qrcode-found",
    }


def resolve_form(client: ApiClient, form_query: str | None = None, form_number: str | None = None) -> dict[str, Any]:
    normalized_form_number = _normalize_form_number(form_number) if form_number else None
    current_page = 1
    candidates: list[dict[str, Any]] = []
    last_page = 1
    while current_page <= last_page and current_page <= 5:
        response = client.get_form_list(page=current_page, size=20, search_key=form_query, number=normalized_form_number)
        data = response.get("data", {})
        last_page = int(data.get("page", {}).get("last_page", 1))
        for item in data.get("list", []):
            candidates.append({
                "tpl_id": item.get("id"),
                "name": item.get("name"),
                "number": item.get("number"),
                "note": item.get("note"),
                "type": item.get("type"),
                "type_text": item.get("type_text"),
                "project": item.get("project"),
            })
        current_page += 1
    selected = candidates[0] if len(candidates) == 1 else None
    return {
        "ok": True,
        "entry_type": "form",
        "input": normalized_form_number or form_query,
        "form_candidates": candidates,
        "selected_form": selected,
        "next_action": "sync-records" if selected else "confirm-form",
    }


def resolve_template(client: ApiClient, tpl_id: int) -> dict[str, Any]:
    template = client.get_form_template(tpl_id)
    candidate = _template_candidate(template, tpl_id)
    return {
        "ok": True,
        "entry_type": "template",
        "input": tpl_id,
        "form_candidates": [candidate],
        "selected_form": candidate,
        "next_action": "sync-records",
    }


def resolve_input(
    client: ApiClient,
    *,
    input_value: str | None = None,
    image_path: str | None = None,
    image_url: str | None = None,
    qrcode: str | None = None,
    form_query: str | None = None,
    form_number: str | None = None,
    tpl_id: int | None = None,
) -> dict[str, Any]:
    if tpl_id:
        return resolve_template(client, tpl_id)
    if qrcode:
        return resolve_qrcode(client, qrcode)
    if form_number:
        return resolve_form(client, form_number=form_number)
    if form_query:
        return resolve_form(client, form_query=form_query)
    if image_url:
        decoded = client.read_qr_code_url(image_url)
        contents = decoded.get("data", {}).get("contents", [])
        return {
            "ok": True,
            "entry_type": "image-url",
            "input": image_url,
            "contents": contents,
            "first_content": contents[0] if contents else None,
            "next_action": "resolve-qrcode" if contents else "no-qrcode-found",
        }
    if image_path:
        decoded = client.read_qr_code_file(image_path)
        contents = decoded.get("data", {}).get("contents", [])
        return {
            "ok": True,
            "entry_type": "image-path",
            "input": str(Path(image_path).resolve()),
            "contents": contents,
            "first_content": contents[0] if contents else None,
            "next_action": "resolve-qrcode" if contents else "no-qrcode-found",
        }
    if input_value:
        candidate = input_value.strip()
        extracted_form_number = _extract_form_number(candidate)
        if Path(candidate).exists():
            decoded = client.read_qr_code_file(candidate)
            contents = decoded.get("data", {}).get("contents", [])
            return {
                "ok": True,
                "entry_type": "image-path",
                "input": str(Path(candidate).resolve()),
                "contents": contents,
                "first_content": contents[0] if contents else None,
                "next_action": "resolve-qrcode" if contents else "no-qrcode-found",
            }
        if _is_url(candidate) and _is_image_url(candidate):
            decoded = client.read_qr_code_url(candidate)
            contents = decoded.get("data", {}).get("contents", [])
            return {
                "ok": True,
                "entry_type": "image-url",
                "input": candidate,
                "contents": contents,
                "first_content": contents[0] if contents else None,
                "next_action": "resolve-qrcode" if contents else "no-qrcode-found",
            }
        if _is_url(candidate) and _looks_like_qrcode_url(candidate):
            return resolve_qrcode(client, candidate)
        if _is_url(candidate):
            return {
                "ok": True,
                "entry_type": "generic-url",
                "input": candidate,
                "next_action": "need-qrcode-or-form",
            }
        if _looks_like_qrcode_coding(candidate):
            return resolve_qrcode(client, candidate)
        if _looks_like_form_number(candidate):
            return resolve_form(client, form_number=candidate)
        if extracted_form_number:
            return resolve_form(client, form_number=extracted_form_number)
        return resolve_form(client, form_query=candidate)
    raise RuntimeError("Please provide one of --input, --image-path, --image-url, --qrcode, --form-query, --form-number, --tpl-id")


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve user entry into code_id / tpl_id candidates")
    parser.add_argument("--config", help="Path to config.yaml")
    parser.add_argument("--input", help="Auto detect from file path, URL, coding, form name or form number")
    parser.add_argument("--image-path")
    parser.add_argument("--image-url")
    parser.add_argument("--qrcode")
    parser.add_argument("--form-query")
    parser.add_argument("--form-number")
    parser.add_argument("--tpl-id", type=int)
    args = parser.parse_args()

    config = load_runtime_config(config_path=args.config)
    client = ApiClient(config)

    try:
        result = resolve_input(
            client,
            input_value=args.input,
            image_path=args.image_path,
            image_url=args.image_url,
            qrcode=args.qrcode,
            form_query=args.form_query,
            form_number=args.form_number,
            tpl_id=args.tpl_id,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
