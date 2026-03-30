from __future__ import annotations

import argparse
import json
import os
import struct
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
JPEG_SOF_MARKERS = {
    0xC0,
    0xC1,
    0xC2,
    0xC3,
    0xC5,
    0xC6,
    0xC7,
    0xC9,
    0xCA,
    0xCB,
    0xCD,
    0xCE,
    0xCF,
}


def _iso8601(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).astimezone().isoformat()


def _iter_search_dirs(explicit_dirs: list[str], workspace_root: str | None) -> list[Path]:
    candidates: list[Path] = []
    seen: set[str] = set()

    def add(path_value: str | None) -> None:
        if not path_value:
            return
        try:
            path = Path(path_value).expanduser().resolve()
        except OSError:
            return
        key = str(path).lower()
        if key in seen or not path.exists() or not path.is_dir():
            return
        seen.add(key)
        candidates.append(path)

    for item in explicit_dirs:
        add(item)

    add(workspace_root)
    add(os.getcwd())

    codex_home = os.environ.get("CODEX_HOME")
    add(codex_home)
    if codex_home:
        add(str(Path(codex_home) / "tmp"))
    add(str(Path.home() / ".codex"))
    add(str(Path.home() / ".codex" / "tmp"))

    for env_name in ("TMPDIR", "TMP", "TEMP", "LOCALAPPDATA"):
        value = os.environ.get(env_name)
        if not value:
            continue
        if env_name == "LOCALAPPDATA":
            add(str(Path(value) / "Temp"))
        else:
            add(value)

    for fallback in ("/tmp", "/var/tmp"):
        add(fallback)

    return candidates


def _read_png_size(path: Path) -> tuple[int, int] | None:
    with path.open("rb") as handle:
        header = handle.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    width = int.from_bytes(header[16:20], "big")
    height = int.from_bytes(header[20:24], "big")
    return width, height


def _read_gif_size(path: Path) -> tuple[int, int] | None:
    with path.open("rb") as handle:
        header = handle.read(10)
    if len(header) < 10 or header[:6] not in {b"GIF87a", b"GIF89a"}:
        return None
    width = int.from_bytes(header[6:8], "little")
    height = int.from_bytes(header[8:10], "little")
    return width, height


def _read_bmp_size(path: Path) -> tuple[int, int] | None:
    with path.open("rb") as handle:
        header = handle.read(26)
    if len(header) < 26 or header[:2] != b"BM":
        return None
    width = int.from_bytes(header[18:22], "little", signed=True)
    height = int.from_bytes(header[22:26], "little", signed=True)
    return abs(width), abs(height)


def _read_webp_size(path: Path) -> tuple[int, int] | None:
    with path.open("rb") as handle:
        header = handle.read(64)
    if len(header) < 30 or header[:4] != b"RIFF" or header[8:12] != b"WEBP":
        return None
    chunk = header[12:16]
    if chunk == b"VP8 " and len(header) >= 30:
        if header[20:23] != b"\x9d\x01\x2a":
            return None
        width = struct.unpack("<H", header[26:28])[0] & 0x3FFF
        height = struct.unpack("<H", header[28:30])[0] & 0x3FFF
        return width, height
    if chunk == b"VP8L" and len(header) >= 25:
        bits = int.from_bytes(header[21:25], "little")
        width = (bits & 0x3FFF) + 1
        height = ((bits >> 14) & 0x3FFF) + 1
        return width, height
    if chunk == b"VP8X" and len(header) >= 30:
        width = int.from_bytes(header[24:27], "little") + 1
        height = int.from_bytes(header[27:30], "little") + 1
        return width, height
    return None


def _read_jpeg_size(path: Path) -> tuple[int, int] | None:
    with path.open("rb") as handle:
        if handle.read(2) != b"\xff\xd8":
            return None
        while True:
            marker_prefix = handle.read(1)
            if not marker_prefix:
                return None
            if marker_prefix != b"\xff":
                continue
            marker = handle.read(1)
            while marker == b"\xff":
                marker = handle.read(1)
            if not marker or marker in {b"\xd8", b"\xd9"}:
                continue
            length_bytes = handle.read(2)
            if len(length_bytes) != 2:
                return None
            segment_length = int.from_bytes(length_bytes, "big")
            if segment_length < 2:
                return None
            marker_value = marker[0]
            if marker_value in JPEG_SOF_MARKERS:
                payload = handle.read(segment_length - 2)
                if len(payload) < 5:
                    return None
                height = int.from_bytes(payload[1:3], "big")
                width = int.from_bytes(payload[3:5], "big")
                return width, height
            handle.seek(segment_length - 2, os.SEEK_CUR)


def _read_image_size(path: Path) -> tuple[int, int] | None:
    suffix = path.suffix.lower()
    try:
        if suffix == ".png":
            return _read_png_size(path)
        if suffix in {".jpg", ".jpeg"}:
            return _read_jpeg_size(path)
        if suffix == ".gif":
            return _read_gif_size(path)
        if suffix == ".bmp":
            return _read_bmp_size(path)
        if suffix == ".webp":
            return _read_webp_size(path)
    except OSError:
        return None
    return None


def _iter_files(search_dirs: Iterable[Path], recursive: bool) -> Iterable[Path]:
    for base_dir in search_dirs:
        walker = base_dir.rglob("*") if recursive else base_dir.glob("*")
        for path in walker:
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                yield path


def main() -> int:
    parser = argparse.ArgumentParser(description="Find likely local image files for uploaded attachments")
    parser.add_argument("--dir", dest="dirs", action="append", default=[], help="Directory to scan. May be repeated.")
    parser.add_argument("--workspace-root", help="Workspace root to include in the search set.")
    parser.add_argument("--limit", type=int, default=20, help="Maximum number of candidates to return.")
    parser.add_argument("--since-minutes", type=int, default=180, help="Only include files modified within this many minutes.")
    parser.add_argument("--name-contains", help="Optional case-insensitive filename substring filter.")
    parser.add_argument("--min-width", type=int, help="Optional minimum image width.")
    parser.add_argument("--min-height", type=int, help="Optional minimum image height.")
    parser.add_argument("--no-recursive", action="store_true", help="Only scan the top level of each directory.")
    args = parser.parse_args()

    search_dirs = _iter_search_dirs(args.dirs, args.workspace_root)
    cutoff = datetime.now().astimezone() - timedelta(minutes=max(args.since_minutes, 0))
    name_filter = (args.name_contains or "").lower().strip()
    candidates: list[dict[str, object]] = []

    for path in _iter_files(search_dirs, recursive=not args.no_recursive):
        try:
            stat = path.stat()
        except OSError:
            continue
        modified_at = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).astimezone()
        if modified_at < cutoff:
            continue
        if name_filter and name_filter not in path.name.lower():
            continue
        dimensions = _read_image_size(path)
        width = dimensions[0] if dimensions else None
        height = dimensions[1] if dimensions else None
        if args.min_width is not None and (width is None or width < args.min_width):
            continue
        if args.min_height is not None and (height is None or height < args.min_height):
            continue
        candidates.append(
            {
                "path": str(path),
                "name": path.name,
                "size_bytes": stat.st_size,
                "modified_at": _iso8601(stat.st_mtime),
                "width": width,
                "height": height,
            }
        )

    candidates.sort(key=lambda item: str(item["modified_at"]), reverse=True)
    candidates = candidates[: max(args.limit, 0)]
    payload = {
        "ok": True,
        "search_dirs": [str(path) for path in search_dirs],
        "candidate_count": len(candidates),
        "candidates": candidates,
        "best_guess": candidates[0] if candidates else None,
    }
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
