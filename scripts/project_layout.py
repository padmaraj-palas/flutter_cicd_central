"""Select a Flutter directory inside a disposable Git checkout."""
from pathlib import Path
import re


def validate_directory(value):
    if value in ("", "."):
        return "."
    if (not isinstance(value, str) or not value or value != value.strip()
            or not re.fullmatch(r"[A-Za-z0-9_. /-]+", value)
            or any(part in ("", ".", "..") for part in value.split("/"))):
        raise ValueError("FLUTTER_PROJECT_DIR must be empty, . or a repository-relative directory without traversal.")
    return value


def flutter_directory(checkout, value="."):
    validate_directory(value)
    root = Path(checkout).resolve()
    project = (root / value).resolve()
    if not project.is_relative_to(root) or not (project / "pubspec.yaml").is_file():
        raise ValueError("FLUTTER_PROJECT_DIR must contain pubspec.yaml inside the app checkout.")
    return project
