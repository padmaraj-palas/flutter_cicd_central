"""Validate the job's public Flutter compile-time configuration."""
import json
from pathlib import Path
import re


def validate_defines(value):
    if not isinstance(value, str):
        raise ValueError("DART_DEFINES must be a JSON object with string values.")
    if not value.strip():
        return {}

    def unique_keys(pairs):
        result = {}
        for key, item in pairs:
            if key in result:
                raise ValueError("DART_DEFINES contains a duplicate key.")
            result[key] = item
        return result

    try:
        defines = json.loads(value, object_pairs_hook=unique_keys)
    except (json.JSONDecodeError, RecursionError):
        raise ValueError("DART_DEFINES must contain valid JSON.") from None
    if not isinstance(defines, dict):
        raise ValueError("DART_DEFINES must be a JSON object with string values.")
    for key, item in defines.items():
        if not key or not key.isprintable() or "=" in key:
            raise ValueError("Dart define keys must be nonempty printable strings without an equals sign.")
        if not isinstance(item, str) or re.search(r"[\x00\ud800-\udfff]", item):
            raise ValueError("Dart define values must be Unicode strings without NUL characters.")
    return defines


def validate_define_file(value):
    if value == "":
        return value
    if (not isinstance(value, str) or value != value.strip()
            or not re.fullmatch(r"[A-Za-z0-9_. /-]+", value)
            or any(part in ("", ".", "..") for part in value.split("/"))):
        raise ValueError("DART_DEFINE_FILE must be empty or a Flutter-project-relative file path without traversal.")
    return value


def resolve_define_file(project, value):
    if not validate_define_file(value):
        return None
    root = Path(project).resolve()
    try:
        path = (root / value).resolve(strict=True)
    except (OSError, RuntimeError):
        raise ValueError("DART_DEFINE_FILE could not be resolved inside the selected Flutter project.") from None
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("DART_DEFINE_FILE must be a regular file inside the selected Flutter project.")
    return path


def define_arguments(defines, file_path=None):
    arguments = [f"--dart-define-from-file={file_path}"] if file_path is not None else []
    arguments.extend(f"--dart-define={key}={value}" for key, value in defines.items())
    return arguments
