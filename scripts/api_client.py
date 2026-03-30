from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import uuid
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from config_loader import load_runtime_config


class ApiError(RuntimeError):
    pass


API_KEY_PAGE_URL = "https://user.cli.im/opendata?withNav=1"
AUTH_ERROR_KEYWORDS = (
    "api key",
    "authorization",
    "unauthorized",
    "forbidden",
    "bearer",
    "token",
    "密钥",
    "鉴权",
    "认证",
    "授权",
    "权限",
    "未授权",
    "无权限",
)
PLACEHOLDER_API_KEYS = {
    "",
    "yourapikey",
    "yourapikeyhere",
    "yourcaoliaoapikeyhere",
}


class ApiClient:
    def __init__(self, config: dict[str, Any]):
        self.config = config
        api = config.get("api", {})
        qr = config.get("qr", {})
        self.base_url = str(api.get("base_url", "https://open.cli.im")).rstrip("/")
        self.api_key = str(api.get("api_key", "")).strip()
        self.timeout = int(api.get("timeout_seconds", 30))
        self.decode_url = str(qr.get("decode_url", "https://api.2dcode.biz/v1/read-qr-code")).rstrip("/")

    def _config_path(self) -> str:
        return str(self.config.get("_meta", {}).get("config_path") or "config/config.yaml")

    def _normalize_api_key(self, value: str) -> str:
        return "".join(ch for ch in value.lower() if ch.isalnum())

    def _api_key_is_missing_or_placeholder(self) -> bool:
        return self._normalize_api_key(self.api_key) in PLACEHOLDER_API_KEYS

    def _missing_api_key_message(self) -> str:
        return (
            "草料 API Key 未配置，或仍然是占位值。"
            f" 请先打开 {self._config_path()}，把 api.api_key 从空值、YOUR_API_KEY、your-caoliao-api-key-here 之类的默认值改成真实可用的 Key。"
            f" 获取或创建 API Key：{API_KEY_PAGE_URL}"
            " 配置修正前，不要继续查询二维码、表单或记录。"
        )

    def _invalid_api_key_message(self, detail: str | None = None, status_code: int | None = None) -> str:
        parts = [
            "草料 API Key 无效、已过期，或当前 Key 没有目标企业的数据权限。",
        ]
        if status_code is not None:
            parts.append(f"接口返回 HTTP {status_code}。")
        if detail:
            parts.append(f"接口详情：{detail}")
        parts.append(f"请先检查 {self._config_path()} 里的 api.api_key 是否填写了当前企业的真实可用 Key。")
        parts.append(f"获取或重建 API Key：{API_KEY_PAGE_URL}")
        parts.append("在 Key 修正前，不要继续尝试查询二维码、表单或记录。")
        return " ".join(parts)

    def _extract_error_detail(self, data: dict[str, Any] | None, raw_payload: str = "") -> str:
        if isinstance(data, dict):
            for key in ("message", "msg", "error", "detail"):
                value = data.get(key)
                if value:
                    code = data.get("code")
                    return f"{value} (code={code})" if code not in {None, ""} else str(value)
            code = data.get("code")
            if code not in {None, ""}:
                return f"code={code}"
        payload = raw_payload.strip()
        if not payload:
            return ""
        return payload[:400]

    def _looks_like_auth_error(self, data: dict[str, Any] | None = None, detail: str = "") -> bool:
        if isinstance(data, dict) and data.get("code") in {401, 403, "401", "403"}:
            return True
        candidates: list[str] = []
        if isinstance(data, dict):
            for key in ("message", "msg", "error", "detail", "code"):
                value = data.get(key)
                if value is not None and value != "":
                    candidates.append(str(value))
        if detail:
            candidates.append(detail)
        haystack = " ".join(candidates).lower()
        return any(keyword in haystack for keyword in AUTH_ERROR_KEYWORDS)

    def _request_json(self, request: Request) -> dict[str, Any]:
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = response.read().decode("utf-8")
        except HTTPError as exc:
            raw_payload = exc.read().decode("utf-8", errors="replace")
            try:
                data = json.loads(raw_payload) if raw_payload else {}
            except json.JSONDecodeError:
                data = {}
            detail = self._extract_error_detail(data, raw_payload)
            if exc.code in {401, 403} or self._looks_like_auth_error(data, detail):
                raise ApiError(self._invalid_api_key_message(detail=detail, status_code=exc.code)) from exc
            raise ApiError(detail or f"HTTP {exc.code}") from exc
        except URLError as exc:
            raise ApiError(f"Network request failed: {exc.reason}") from exc
        data = json.loads(payload)
        if not isinstance(data, dict):
            raise ApiError("Unexpected response payload")
        return data

    def _auth_headers(self) -> dict[str, str]:
        if self._api_key_is_missing_or_placeholder():
            raise ApiError(self._missing_api_key_message())
        return {"Authorization": f"Bearer {self.api_key}"}

    def _openapi_post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/api/v2/rpc/{path.lstrip('/')}"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json", **self._auth_headers()}
        request = Request(url, data=body, headers=headers, method="POST")
        data = self._request_json(request)
        if data.get("code") != 0:
            detail = self._extract_error_detail(data)
            if self._looks_like_auth_error(data, detail):
                raise ApiError(self._invalid_api_key_message(detail=detail))
            raise ApiError(json.dumps(data, ensure_ascii=False))
        return data

    def read_qr_code_url(self, image_url: str) -> dict[str, Any]:
        url = f"{self.decode_url}?file_url={quote(image_url, safe='')}"
        request = Request(url, headers={"Accept": "application/json"}, method="GET")
        data = self._request_json(request)
        if data.get("code") != 0:
            raise ApiError(json.dumps(data, ensure_ascii=False))
        return data

    def read_qr_code_file(self, image_path: str) -> dict[str, Any]:
        path = Path(image_path).resolve()
        if not path.exists():
            raise ApiError(f"Image file not found: {path}")
        boundary = f"----CaoliaoBoundary{uuid.uuid4().hex}"
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        file_bytes = path.read_bytes()
        body = b"".join([
            f"--{boundary}\r\n".encode("utf-8"),
            f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'.encode("utf-8"),
            f"Content-Type: {mime}\r\n\r\n".encode("utf-8"),
            file_bytes,
            b"\r\n",
            f"--{boundary}--\r\n".encode("utf-8"),
        ])
        headers = {"Content-Type": f"multipart/form-data; boundary={boundary}", "Accept": "application/json"}
        request = Request(self.decode_url, data=body, headers=headers, method="POST")
        data = self._request_json(request)
        if data.get("code") != 0:
            raise ApiError(json.dumps(data, ensure_ascii=False))
        return data

    def get_qrcode_content(self, qrcode: str, fmt: str = "json") -> dict[str, Any]:
        return self._openapi_post("qrcodes/getContent", {"qrcode": qrcode, "format": fmt})

    def get_qrcode_operation(self, qrcode: str) -> dict[str, Any]:
        return self._openapi_post("qrcodes/getOperation", {"qrcode": qrcode})

    def get_form_list(self, page: int = 1, size: int = 10, search_key: str | None = None, number: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"page": page, "size": size}
        if search_key:
            payload["search_key"] = search_key
        if number:
            payload["number"] = number
        return self._openapi_post("record/getFormList", payload)

    def get_form_template(self, tpl_id: int) -> dict[str, Any]:
        return self._openapi_post("forms/getTemplate", {"tpl_id": tpl_id})

    def get_records(
        self,
        filters: dict[str, Any] | None = None,
        fmt: str = "json",
        search_key: str | None = None,
        record_type: int = 0,
        start_time: str | int | None = None,
        end_time: str | int | None = None,
        page_size: int = 50,
        page_token: str | None = None,
        last_record_id: int | None = None,
        order_by: str = "submit_at,desc",
        get_total_count: int = 1,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "format": fmt,
            "record_type": record_type,
            "page_size": page_size,
            "order_by": order_by,
            "get_total_count": get_total_count,
        }
        if filters:
            payload["filters"] = filters
        if search_key:
            payload["search_key"] = search_key
        if start_time is not None:
            payload["start_time"] = start_time
        if end_time is not None:
            payload["end_time"] = end_time
        if page_token:
            payload["page_token"] = page_token
        if last_record_id is not None:
            payload["last_record_id"] = last_record_id
        return self._openapi_post("record/getRecords", payload)

    def ping(self) -> dict[str, Any]:
        response = self.get_form_list(page=1, size=1)
        forms = response.get("data", {}).get("list", [])
        return {
            "ok": True,
            "message": "API key is valid",
            "visible_forms": len(forms),
            "sample_form": forms[0] if forms else None,
        }


def _print(data: dict[str, Any]) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _normalize_global_args(argv: list[str]) -> list[str]:
    # Some clients/models naturally append global options after the subcommand.
    # Move --config back to the front so argparse accepts either order.
    global_args: list[str] = []
    remaining: list[str] = []
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == "--config":
            global_args.append(token)
            if index + 1 < len(argv):
                global_args.append(argv[index + 1])
                index += 2
                continue
        elif token.startswith("--config="):
            global_args.append(token)
            index += 1
            continue
        remaining.append(token)
        index += 1
    return global_args + remaining


def main() -> int:
    parser = argparse.ArgumentParser(description="Caoliao API client")
    parser.add_argument("--config", help="Path to config.yaml")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("ping")

    p_form_list = sub.add_parser("get-form-list")
    p_form_list.add_argument("--page", type=int, default=1)
    p_form_list.add_argument("--size", type=int, default=10)
    p_form_list.add_argument("--search-key")
    p_form_list.add_argument("--number")

    p_form_template = sub.add_parser("get-form-template")
    p_form_template.add_argument("--tpl-id", type=int, required=True)

    p_qrcode_content = sub.add_parser("get-qrcode-content")
    p_qrcode_content.add_argument("--qrcode", required=True)
    p_qrcode_content.add_argument("--format", default="json")

    p_qrcode_operation = sub.add_parser("get-qrcode-operation")
    p_qrcode_operation.add_argument("--qrcode", required=True)

    p_records = sub.add_parser("get-records")
    p_records.add_argument("--filters-json")
    p_records.add_argument("--format", default="json")
    p_records.add_argument("--search-key")
    p_records.add_argument("--record-type", type=int, default=0)
    p_records.add_argument("--start-time")
    p_records.add_argument("--end-time")
    p_records.add_argument("--page-size", type=int, default=50)
    p_records.add_argument("--page-token")
    p_records.add_argument("--last-record-id", type=int)
    p_records.add_argument("--order-by", default="submit_at,desc")
    p_records.add_argument("--get-total-count", type=int, default=1)

    p_qr_url = sub.add_parser("read-qr-url")
    p_qr_url.add_argument("--image-url", required=True)

    p_qr_file = sub.add_parser("read-qr-file")
    p_qr_file.add_argument("--image-path", required=True)

    args = parser.parse_args(_normalize_global_args(sys.argv[1:]))
    config = load_runtime_config(config_path=args.config)
    client = ApiClient(config)

    try:
        if args.command == "ping":
            _print(client.ping())
        elif args.command == "get-form-list":
            _print(client.get_form_list(page=args.page, size=args.size, search_key=args.search_key, number=args.number))
        elif args.command == "get-form-template":
            _print(client.get_form_template(args.tpl_id))
        elif args.command == "get-qrcode-content":
            _print(client.get_qrcode_content(args.qrcode, fmt=args.format))
        elif args.command == "get-qrcode-operation":
            _print(client.get_qrcode_operation(args.qrcode))
        elif args.command == "get-records":
            filters = json.loads(args.filters_json) if args.filters_json else None
            _print(client.get_records(
                filters=filters,
                fmt=args.format,
                search_key=args.search_key,
                record_type=args.record_type,
                start_time=args.start_time,
                end_time=args.end_time,
                page_size=args.page_size,
                page_token=args.page_token,
                last_record_id=args.last_record_id,
                order_by=args.order_by,
                get_total_count=args.get_total_count,
            ))
        elif args.command == "read-qr-url":
            _print(client.read_qr_code_url(args.image_url))
        elif args.command == "read-qr-file":
            _print(client.read_qr_code_file(args.image_path))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
