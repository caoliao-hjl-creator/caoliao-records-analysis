from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable


QUERY_SEPARATORS = ("/", "\\", ">", "|", ".")
_PREFERRED_TEXT_KEYS = (
    "option_text",
    "text",
    "value",
    "name",
    "label",
    "title",
    "file_name",
    "full_address",
    "detail",
    "address",
    "url",
    "contentUrl",
)
_ID_QUERY_PATTERNS = (
    ("field", re.compile(r"^(?:field(?:[_-]?id)?|字段(?:id)?)[:#=-]?(\d+)$", flags=re.IGNORECASE)),
    ("column", re.compile(r"^(?:column(?:[_-]?id)?|列(?:id)?)[:#=-]?(\d+)$", flags=re.IGNORECASE)),
    ("item", re.compile(r"^(?:item(?:[_-]?id)?|项目(?:id)?)[:#=-]?(\d+)$", flags=re.IGNORECASE)),
)


META_FIELD_ALIASES = {
    "recorder_name": ["recorder_name", "填表人", "填表人姓名", "巡检人", "巡检人姓名"],
    "process_status": ["process_status", "status", "状态", "处理状态"],
    "form_name": ["form_name", "表单名称"],
    "form_number": ["form_number", "表单编号"],
    "qrcode_name": ["qrcode_name", "二维码名称", "码名称"],
    "record_number": ["record_number", "记录编号"],
}


def normalize_text_key(value: str) -> str:
    return "".join(value.lower().split())


def normalize_path_key(value: str) -> str:
    text = value.strip()
    if not text:
        return ""
    normalized = text
    for separator in QUERY_SEPARATORS:
        normalized = normalized.replace(separator, "/")
    parts = [normalize_text_key(part) for part in normalized.split("/") if part.strip()]
    return "/".join(parts)


def dedupe_texts(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        cleaned = value.strip()
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        result.append(cleaned)
    return result


def value_to_texts(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, bool):
        return ["true" if value else "false"]
    if isinstance(value, (int, float)):
        return [str(value)]
    if isinstance(value, str):
        cleaned = value.strip()
        return [cleaned] if cleaned else []
    if isinstance(value, list):
        result: list[str] = []
        for item in value:
            result.extend(value_to_texts(item))
        return dedupe_texts(result)
    if isinstance(value, dict):
        if "item_title" in value and "value" in value:
            item_title = str(value.get("item_title") or "").strip()
            nested = value_to_texts(value.get("value"))
            if item_title and nested:
                return dedupe_texts([f"{item_title}={item}" for item in nested])
            return nested or ([item_title] if item_title else [])
        if "column_title" in value and "value" in value:
            column_title = str(value.get("column_title") or "").strip()
            nested = value_to_texts(value.get("value"))
            if column_title and nested:
                return dedupe_texts([f"{column_title}={item}" for item in nested])
            return nested or ([column_title] if column_title else [])
        if "values" in value:
            return value_to_texts(value.get("values"))
        if "items" in value:
            return value_to_texts(value.get("items"))
        if "rows" in value:
            return value_to_texts(value.get("rows"))
        if "columns" in value and isinstance(value.get("columns"), list):
            return value_to_texts(value.get("columns"))
        result: list[str] = []
        for key in _PREFERRED_TEXT_KEYS:
            if key in value:
                result.extend(value_to_texts(value.get(key)))
        if result:
            return dedupe_texts(result)
        for nested in value.values():
            result.extend(value_to_texts(nested))
        return dedupe_texts(result)
    return [str(value)]


def has_meaningful_value(value: Any) -> bool:
    return bool(value_to_texts(value))


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def load_template_snapshot(path: str | Path) -> dict[str, Any]:
    return load_json(Path(path))


def load_template_snapshots_from_manifest(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    snapshots: list[dict[str, Any]] = []
    for item in manifest.get("template_snapshots", []):
        path = item.get("path")
        if not path:
            continue
        snapshot_path = Path(path)
        if not snapshot_path.exists():
            continue
        snapshot = load_template_snapshot(snapshot_path)
        if snapshot:
            snapshots.append(snapshot)
    return snapshots


def _join_path(*parts: str) -> str:
    return " / ".join(part for part in parts if part)


def _base_selector(
    *,
    selector_kind: str,
    form: dict[str, Any],
    group: dict[str, Any],
    field: dict[str, Any],
    nested_title: str | None = None,
    nested_type: str | None = None,
    nested_id: int | None = None,
) -> dict[str, Any]:
    group_title = str(group.get("group_title") or "").strip()
    field_title = str(field.get("field_title") or "").strip()
    title_label = nested_title or field_title
    path_label = _join_path(group_title, field_title, nested_title or "")
    settings = field.get("settings") or {}
    return {
        "selector_kind": selector_kind,
        "template_id": form.get("id"),
        "template_name": form.get("name"),
        "template_number": form.get("number"),
        "group_id": group.get("group_id"),
        "group_title": group_title,
        "field_id": field.get("field_id"),
        "field_title": field_title,
        "field_type": field.get("field_type"),
        "field_short_name": field.get("field_short_name"),
        "required": bool(settings.get("is_required")),
        "is_result": bool(settings.get("is_result")),
        "is_highlight": bool(settings.get("is_highlight")),
        "nested_id": nested_id,
        "nested_title": nested_title,
        "nested_type": nested_type,
        "title_label": title_label,
        "path_label": path_label or title_label,
        "title_key": normalize_text_key(title_label),
        "path_key": normalize_path_key(path_label or title_label),
    }


def build_template_selectors(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    response = snapshot.get("response", snapshot)
    response_data = response.get("data") or {}
    data = (response_data.get("data") or {})
    form = data.get("form") or response_data.get("form") or {}
    if form and not form.get("id"):
        form = {**form, "id": response_data.get("tpl_id") or snapshot.get("tpl_id")}
    groups = data.get("groups") or []
    flat_fields = response_data.get("fields") or []
    selectors: list[dict[str, Any]] = []

    if flat_fields and not groups:
        groups = [{
            "group_id": response_data.get("tpl_id") or form.get("id") or snapshot.get("tpl_id"),
            "group_title": "",
            "fields": [
                {
                    "field_id": item.get("field_id"),
                    "field_title": item.get("field_title") or item.get("title"),
                    "field_type": item.get("field_type") or item.get("type"),
                    "field_short_name": item.get("field_short_name") or "",
                    "settings": item.get("settings") or {},
                }
                for item in flat_fields
                if isinstance(item, dict)
            ],
        }]
        if not form:
            form = {
                "id": response_data.get("tpl_id") or snapshot.get("tpl_id"),
                "name": (response_data.get("form") or {}).get("name"),
                "number": (response_data.get("form") or {}).get("number"),
            }

    for group in groups:
        for field in group.get("fields") or []:
            if not isinstance(field, dict):
                continue
            selectors.append(_base_selector(selector_kind="field", form=form, group=group, field=field))
            settings = field.get("settings") or {}
            field_type = str(field.get("field_type") or "")
            if field_type == "checklist":
                for item in settings.get("checklist_items") or []:
                    selectors.append(_base_selector(
                        selector_kind="checklist_item",
                        form=form,
                        group=group,
                        field=field,
                        nested_title=str(item.get("item_title") or "").strip(),
                        nested_type="checklist_item",
                        nested_id=item.get("item_id"),
                    ))
            elif field_type == "matrix":
                for column in settings.get("columns") or []:
                    selectors.append(_base_selector(
                        selector_kind="matrix_column",
                        form=form,
                        group=group,
                        field=field,
                        nested_title=str(column.get("column_title") or "").strip(),
                        nested_type=str(column.get("column_type") or "").strip(),
                        nested_id=column.get("column_id"),
                    ))
            elif field_type == "dynamic_matrix":
                for column in settings.get("columns") or []:
                    selectors.append(_base_selector(
                        selector_kind="dynamic_matrix_column",
                        form=form,
                        group=group,
                        field=field,
                        nested_title=str(column.get("column_title") or "").strip(),
                        nested_type=str(column.get("column_type") or "").strip(),
                        nested_id=column.get("column_id"),
                    ))
            elif field_type.startswith("ocr_"):
                for item in settings.get("ocr_items") or []:
                    selectors.append(_base_selector(
                        selector_kind="ocr_item",
                        form=form,
                        group=group,
                        field=field,
                        nested_title=str(item.get("item_title") or "").strip(),
                        nested_type="ocr_item",
                        nested_id=item.get("item_id"),
                    ))
    return selectors


def build_manifest_selector_catalog(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    selectors: list[dict[str, Any]] = []
    for snapshot in load_template_snapshots_from_manifest(manifest):
        selectors.extend(build_template_selectors(snapshot))
    return selectors


def parse_selector_id_query(query: str) -> tuple[str, int] | None:
    candidate = query.strip()
    for selector_kind, pattern in _ID_QUERY_PATTERNS:
        match = pattern.fullmatch(candidate)
        if match:
            return selector_kind, int(match.group(1))
    if candidate.isdigit():
        return "any", int(candidate)
    return None


def match_template_selectors(query: str, selectors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidate = query.strip()
    if not candidate:
        return []

    id_query = parse_selector_id_query(candidate)
    if id_query:
        selector_kind, numeric_id = id_query
        matches: list[dict[str, Any]] = []
        for item in selectors:
            if selector_kind in {"field", "any"} and item.get("field_id") == numeric_id:
                matches.append(item)
            if selector_kind in {"column", "item", "any"} and item.get("nested_id") == numeric_id:
                matches.append(item)
        return matches

    if any(separator in candidate for separator in QUERY_SEPARATORS):
        path_key = normalize_path_key(candidate)
        path_matches = [item for item in selectors if item.get("path_key") == path_key]
        if path_matches:
            return path_matches

    title_key = normalize_text_key(candidate)
    exact_matches = [item for item in selectors if item.get("title_key") == title_key]
    if exact_matches:
        return exact_matches

    partial_matches = [
        item for item in selectors
        if title_key and (
            title_key in str(item.get("title_key") or "")
            or title_key in str(item.get("path_key") or "")
        )
    ]
    return partial_matches


def describe_selector(selector: dict[str, Any]) -> str:
    template_number = selector.get("template_number") or ""
    template_name = selector.get("template_name") or ""
    template_label = template_number or template_name or "unknown-template"
    return f"{template_label} | {selector.get('path_label') or selector.get('title_label')}"


def build_meta_alias_index() -> dict[str, str]:
    index: dict[str, str] = {}
    for canonical, aliases in META_FIELD_ALIASES.items():
        for alias in aliases:
            index[normalize_text_key(alias)] = canonical
    return index


META_ALIAS_INDEX = build_meta_alias_index()


def resolve_meta_field(query: str) -> str | None:
    return META_ALIAS_INDEX.get(normalize_text_key(query))


def extract_meta_values(record: dict[str, Any], meta_field: str) -> list[str]:
    recorder = record.get("recorder") or {}
    template = record.get("record_template") or {}
    qrcode = record.get("qrcode") or {}
    process_status = record.get("process_status") or {}
    mapping = {
        "recorder_name": recorder.get("name"),
        "process_status": process_status.get("text"),
        "form_name": template.get("name"),
        "form_number": template.get("number"),
        "qrcode_name": qrcode.get("name"),
        "record_number": record.get("record_number"),
    }
    return dedupe_texts(value_to_texts(mapping.get(meta_field)))


def iter_record_fields(record: dict[str, Any]) -> Iterable[dict[str, Any]]:
    for group in record.get("tpl_groups") or []:
        for field in group.get("fields") or []:
            if isinstance(field, dict):
                yield field


def find_record_field(record: dict[str, Any], field_id: int | None) -> dict[str, Any] | None:
    if field_id is None:
        return None
    for field in iter_record_fields(record):
        if field.get("field_id") == field_id:
            return field
    return None


def _extract_checklist_item_values(field: dict[str, Any], item_id: int | None) -> list[str]:
    values: list[str] = []
    for item in field.get("field_value") or []:
        if item_id is not None and item.get("item_id") != item_id:
            continue
        values.extend(value_to_texts(item.get("value")))
    return dedupe_texts(values)


def _extract_matrix_column_values(field: dict[str, Any], column_id: int | None) -> list[str]:
    payload = field.get("field_value") or {}
    values: list[str] = []
    for column in payload.get("columns") or []:
        if column_id is not None and column.get("column_id") != column_id:
            continue
        values.extend(value_to_texts(column.get("value")))
    return dedupe_texts(values)


def _extract_dynamic_matrix_column_values(field: dict[str, Any], column_id: int | None) -> list[str]:
    payload = field.get("field_value") or {}
    values: list[str] = []
    for row in payload.get("rows") or []:
        for column in row.get("columns") or []:
            if column_id is not None and column.get("column_id") != column_id:
                continue
            values.extend(value_to_texts(column.get("value")))
    return dedupe_texts(values)


def _extract_ocr_item_values(field: dict[str, Any], item_id: int | None) -> list[str]:
    payload = field.get("field_value") or {}
    values: list[str] = []
    for item in payload.get("items") or []:
        if item_id is not None and item.get("item_id") != item_id:
            continue
        values.extend(value_to_texts(item.get("value")))
    return dedupe_texts(values)


def extract_selector_values(record: dict[str, Any], selector: dict[str, Any]) -> list[str]:
    field = find_record_field(record, selector.get("field_id"))
    if not field:
        return []

    selector_kind = selector.get("selector_kind")
    if selector_kind == "field":
        return dedupe_texts(value_to_texts(field.get("field_value")))
    if selector_kind == "checklist_item":
        return _extract_checklist_item_values(field, selector.get("nested_id"))
    if selector_kind == "matrix_column":
        return _extract_matrix_column_values(field, selector.get("nested_id"))
    if selector_kind == "dynamic_matrix_column":
        return _extract_dynamic_matrix_column_values(field, selector.get("nested_id"))
    if selector_kind == "ocr_item":
        return _extract_ocr_item_values(field, selector.get("nested_id"))
    return []
