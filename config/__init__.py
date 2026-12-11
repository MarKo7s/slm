"""Load app settings and resolve ProgramData paths for ModMux configs."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

_PACKAGE_SETTINGS_FILE = Path(__file__).resolve().parent / "appSettings.json"


def program_data_root() -> Path:
    return Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData"))


def lab_root() -> Path:
    return program_data_root() / "LAB"


@lru_cache(maxsize=1)
def _package_app_settings() -> dict[str, Any]:
    with _PACKAGE_SETTINGS_FILE.open(encoding="utf-8") as f:
        return json.load(f)


def reload_app_settings() -> dict[str, Any]:
    """Drop caches and re-read settings (useful after edits)."""
    _package_app_settings.cache_clear()
    load_app_settings.cache_clear()
    return load_app_settings()


def module_root() -> Path:
    """``%PROGRAMDATA%/LAB/hardware/SLM`` (from ``base_path``)."""
    base = _package_app_settings().get("base_path", "hardware/SLM")
    return lab_root() / Path(base)


def runtime_settings_path() -> Path:
    """Writable settings copy under ProgramData (authoritative once created)."""
    return module_root() / "appSettings.json"


@lru_cache(maxsize=1)
def load_app_settings() -> dict[str, Any]:
    """Return runtime ProgramData settings if present, else the package template."""
    runtime = runtime_settings_path()
    if runtime.is_file():
        with runtime.open(encoding="utf-8") as f:
            return json.load(f)
    return dict(_package_app_settings())


def save_app_settings(data: dict[str, Any]) -> None:
    """Write settings to ProgramData and refresh the load cache."""
    path = runtime_settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    load_app_settings.cache_clear()


def library_dir() -> Path:
    """ModMux config library folder under the module ProgramData root."""
    cfg = load_app_settings().get("library", {})
    subdir = cfg.get("subdir", "config")
    return module_root() / Path(subdir)


def default_modmux_filename() -> str:
    return load_app_settings().get("library", {}).get(
        "default_filename", "modmux_config.json"
    )


def path_to_settings_ref(path: Path | str) -> str:
    """Store paths relative to module_root when possible, else absolute."""
    path = Path(path).resolve()
    root = module_root().resolve()
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def resolve_settings_ref(ref: str | Path) -> Path:
    """Resolve a settings path ref against module_root when relative."""
    path = Path(ref)
    if path.is_absolute():
        return path
    return module_root() / path


def modmux_config_default_path() -> Path:
    """Last-loaded ModMux config file, falling back to the library default name."""
    settings = load_app_settings()
    last = settings.get("last_loaded_config")
    if last:
        return resolve_settings_ref(last)
    return library_dir() / default_modmux_filename()


def set_last_loaded_config(path: Path | str) -> str:
    """Remember the working ModMux config in ProgramData appSettings."""
    data = load_app_settings()
    template = _package_app_settings()
    for key, value in template.items():
        data.setdefault(key, value)
    ref = path_to_settings_ref(path)
    data["last_loaded_config"] = ref
    save_app_settings(data)
    return ref
