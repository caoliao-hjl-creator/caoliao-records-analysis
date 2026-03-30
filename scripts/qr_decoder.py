from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from api_client import ApiClient
from config_loader import load_runtime_config


def main() -> int:
    parser = argparse.ArgumentParser(description="Decode a QR image by file path or image URL")
    parser.add_argument("--config", help="Path to config.yaml")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--image-path")
    group.add_argument("--image-url")
    args = parser.parse_args()

    config = load_runtime_config(config_path=args.config)
    client = ApiClient(config)

    try:
        if args.image_path:
            response = client.read_qr_code_file(args.image_path)
            source_type = "image_path"
            source_value = str(Path(args.image_path).resolve())
        else:
            response = client.read_qr_code_url(args.image_url)
            source_type = "image_url"
            source_value = args.image_url
        contents = response.get("data", {}).get("contents", [])
        payload = {
            "ok": True,
            "source_type": source_type,
            "source_value": source_value,
            "contents": contents,
            "first_content": contents[0] if contents else None,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
