from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from api_client import ApiClient
from resolve_entry import resolve_form, resolve_input, resolve_qrcode, resolve_template
from snapshot_utils import latest_manifest_path as _latest_manifest_path
from sync_records import sync_records_to_snapshot


class EntryResolutionError(RuntimeError):
    def __init__(self, payload: dict[str, Any]):
        super().__init__(payload.get("error", "Entry resolution failed"))
        self.payload = payload


def latest_manifest_path(storage: dict[str, Any]) -> Path:
    return _latest_manifest_path(storage["manifests_dir"])


def _build_candidate_payload(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "tpl_id": item.get("tpl_id"),
            "name": item.get("name"),
            "number": item.get("number"),
            "type_text": item.get("type_text"),
        }
        for item in candidates[:20]
    ]


def _resolve_form_constraint(
    client: ApiClient,
    *,
    constraint_tpl_id: int | None = None,
    constraint_form_number: str | None = None,
    constraint_form_query: str | None = None,
) -> dict[str, Any] | None:
    if constraint_tpl_id:
        return resolve_template(client, constraint_tpl_id)
    if constraint_form_number:
        return resolve_form(client, form_number=constraint_form_number)
    if constraint_form_query:
        return resolve_form(client, form_query=constraint_form_query)
    return None


def resolve_scope(
    client: ApiClient,
    *,
    input_value: str | None = None,
    image_path: str | None = None,
    image_url: str | None = None,
    qrcode: str | None = None,
    form_query: str | None = None,
    form_number: str | None = None,
    tpl_id: int | None = None,
    code_id: int | None = None,
    constraint_tpl_id: int | None = None,
    constraint_form_number: str | None = None,
    constraint_form_query: str | None = None,
) -> dict[str, Any]:
    entry: dict[str, Any] = {}
    effective_code_id = code_id
    effective_tpl_id = tpl_id

    if any([input_value, image_path, image_url, qrcode, form_query, form_number, tpl_id]):
        entry = resolve_input(
            client,
            input_value=input_value,
            image_path=image_path,
            image_url=image_url,
            qrcode=qrcode,
            form_query=form_query,
            form_number=form_number,
            tpl_id=tpl_id,
        )
        if entry.get("entry_type") in {"image-path", "image-url"}:
            first_content = entry.get("first_content")
            if not first_content:
                raise EntryResolutionError({
                    "ok": False,
                    "error": "No QR code content was found in the provided image input.",
                    "entry": entry,
                })
            entry = resolve_qrcode(client, str(first_content))
        if entry.get("entry_type") == "generic-url":
            raise EntryResolutionError({
                "ok": False,
                "error": "The provided URL does not look like a Caoliao qrcode URL. Provide a qrcode URL, qrcode coding, form query, or image input instead.",
                "entry": entry,
            })

        if entry.get("entry_type") == "form":
            if effective_tpl_id is None and not entry.get("selected_form"):
                raise EntryResolutionError({
                    "ok": False,
                    "error": "Form query matched multiple candidates. Provide a more specific form number or tpl_id.",
                    "entry": entry,
                    "candidates": _build_candidate_payload(entry.get("form_candidates", [])),
                })
            effective_tpl_id = effective_tpl_id or (entry.get("selected_form") or {}).get("tpl_id")
        elif entry.get("entry_type") == "qrcode":
            effective_code_id = effective_code_id or entry.get("code_id")

    constraint_entry = _resolve_form_constraint(
        client,
        constraint_tpl_id=constraint_tpl_id,
        constraint_form_number=constraint_form_number,
        constraint_form_query=constraint_form_query,
    )
    if constraint_entry:
        if not constraint_entry.get("selected_form"):
            raise EntryResolutionError({
                "ok": False,
                "error": "Form constraint matched multiple candidates. Provide a more specific form number or tpl_id.",
                "constraint": constraint_entry,
                "candidates": _build_candidate_payload(constraint_entry.get("form_candidates", [])),
            })
        effective_tpl_id = (constraint_entry.get("selected_form") or {}).get("tpl_id")

    return {
        "entry": entry,
        "code_id": effective_code_id,
        "tpl_id": effective_tpl_id,
    }


def sync_scope_to_manifest(
    config: dict[str, Any],
    client: ApiClient,
    *,
    input_value: str | None = None,
    image_path: str | None = None,
    image_url: str | None = None,
    qrcode: str | None = None,
    form_query: str | None = None,
    form_number: str | None = None,
    tpl_id: int | None = None,
    code_id: int | None = None,
    constraint_tpl_id: int | None = None,
    constraint_form_number: str | None = None,
    constraint_form_query: str | None = None,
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
    scope = resolve_scope(
        client,
        input_value=input_value,
        image_path=image_path,
        image_url=image_url,
        qrcode=qrcode,
        form_query=form_query,
        form_number=form_number,
        tpl_id=tpl_id,
        code_id=code_id,
        constraint_tpl_id=constraint_tpl_id,
        constraint_form_number=constraint_form_number,
        constraint_form_query=constraint_form_query,
    )
    return sync_records_to_snapshot(
        config,
        entry=scope["entry"],
        code_id=scope["code_id"],
        tpl_id=scope["tpl_id"],
        days=days,
        start_time=start_time,
        end_time=end_time,
        search_key=search_key,
        process_status=process_status,
        record_type=record_type,
        page_size=page_size,
        max_pages=max_pages,
        refresh_templates=refresh_templates,
    )


def dump_error(exc: Exception) -> str:
    payload = getattr(exc, "payload", None)
    if isinstance(payload, dict):
        return json.dumps(payload, ensure_ascii=False, indent=2)
    return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2)
