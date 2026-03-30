from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any


SKILL_ROOT = Path(__file__).resolve().parents[1]


class ConfigError(RuntimeError):
    pass


def _parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if value == "":
        return ""
    if value.startswith(('"', "'")) and value.endswith(('"', "'")) and len(value) >= 2:
        return value[1:-1]
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if lowered in {"null", "none"}:
        return None
    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        return value


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    root: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(-1, root)]
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.strip()
        if line.startswith("- "):
            raise ConfigError(f"Unsupported YAML list at line {lineno}: {raw_line}")
        if ":" not in line:
            raise ConfigError(f"Invalid YAML line {lineno}: {raw_line}")
        key, value = line.split(":", 1)
        while stack and indent <= stack[-1][0]:
            stack.pop()
        if not stack:
            raise ConfigError(f"Bad indentation at line {lineno}: {raw_line}")
        container = stack[-1][1]
        key = key.strip()
        if value.strip() == "":
            new_map: dict[str, Any] = {}
            container[key] = new_map
            stack.append((indent, new_map))
        else:
            container[key] = _parse_scalar(value)
    return root


def _load_data(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return {}
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(text)
    else:
        try:
            import yaml  # type: ignore
        except ImportError:
            data = _parse_simple_yaml(text)
        else:
            loaded = yaml.safe_load(text)
            data = loaded if isinstance(loaded, dict) else {}
    if not isinstance(data, dict):
        raise ConfigError(f"Config file must contain an object: {path}")
    return data


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def _resolve_storage_paths(config: dict[str, Any], config_dir: Path) -> None:
    storage = config.setdefault("storage", {})
    for key, value in list(storage.items()):
        if not isinstance(value, str):
            continue
        resolved = (config_dir / value).resolve()
        storage[key] = str(resolved)


def ensure_runtime_dirs(config: dict[str, Any]) -> None:
    storage = config.get("storage", {})
    for key in ["snapshots_dir", "raw_dir", "manifests_dir", "context_dir", "export_dir", "logs_dir", "templates_dir"]:
        path = storage.get(key)
        if path:
            Path(path).mkdir(parents=True, exist_ok=True)
    sqlite_path = storage.get("sqlite_path")
    if sqlite_path:
        Path(sqlite_path).parent.mkdir(parents=True, exist_ok=True)


def _resolve_default_path(explicit_path: str | None, preferred: Path) -> Path:
    if explicit_path:
        return Path(explicit_path).resolve()
    if preferred.exists():
        return preferred
    return preferred


def _apply_env_overrides(config: dict[str, Any]) -> None:
    api = config.setdefault("api", {})
    env_api_key = os.environ.get("CAOLIAO_API_KEY")
    if env_api_key and env_api_key.strip():
        api["api_key"] = env_api_key.strip()


def load_runtime_config(config_path: str | None = None, profile_path: str | None = None) -> dict[str, Any]:
    skill_root = SKILL_ROOT
    config_file = _resolve_default_path(
        config_path,
        skill_root / "config" / "config.yaml",
    )
    profile_file = _resolve_default_path(
        profile_path,
        skill_root / "config" / "profile.yaml",
    )
    example_config = _resolve_default_path(
        None,
        skill_root / "config" / "config.example.yaml",
    )
    example_profile = _resolve_default_path(
        None,
        skill_root / "config" / "profile.example.yaml",
    )

    base_config = _load_data(example_config) if example_config.exists() else {}
    local_config = _load_data(config_file) if config_file.exists() else {}
    merged = _deep_merge(base_config, local_config)

    base_profile = _load_data(example_profile) if example_profile.exists() else {}
    local_profile = _load_data(profile_file) if profile_file.exists() else {}
    profile = _deep_merge(base_profile, local_profile)
    merged["profile"] = _deep_merge(merged.get("profile", {}), profile.get("profile", profile))

    merged.setdefault("api", {})
    merged.setdefault("qr", {})
    merged.setdefault("defaults", {})
    merged.setdefault("storage", {})
    merged.setdefault("analysis", {})
    _apply_env_overrides(merged)
    merged["_meta"] = {
        "package_root": str(skill_root),
        "skill_root": str(skill_root),
        "config_path": str(config_file),
        "profile_path": str(profile_file),
    }
    _resolve_storage_paths(merged, config_file.parent)
    ensure_runtime_dirs(merged)
    return merged
