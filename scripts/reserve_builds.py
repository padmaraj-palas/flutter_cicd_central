#!/usr/bin/env python3
"""Reserve platform numbers on the dedicated persistent counter agent."""
import os
from pathlib import Path
import sys
import uuid
from build_numbers import database_path, reserve
from project_layout import validate_directory


def counter_database(environ):
    db = environ.get("CI_BUILD_COUNTER_DB", "")
    if not db:
        raise ValueError("Set CI_BUILD_COUNTER_DB to the migrated or initialized database on the counter agent.")
    path = database_path(db)
    workspace = environ.get("WORKSPACE")
    if workspace and path.resolve().is_relative_to(Path(workspace).resolve()):
        raise ValueError("CI_BUILD_COUNTER_DB must be on persistent storage outside the build workspace.")
    return str(path)


def reservation_run_id(environ):
    token = environ.get("CI_RESERVATION_TOKEN", "")
    try:
        parsed = uuid.UUID(token)
    except (ValueError, AttributeError, TypeError):
        raise ValueError("CI_RESERVATION_TOKEN must be the UUID4 persisted on this Jenkins run.") from None
    if parsed.version != 4 or str(parsed) != token:
        raise ValueError("CI_RESERVATION_TOKEN must be a canonical UUID4 persisted on this Jenkins run.")
    # Namespaced tokens cannot collide with legacy URL-based reservation rows.
    return "jenkins-run-v1:" + token


def reserve_selected(environ):
    selected = environ.get("CI_SELECTED_PLATFORM", "")
    if selected not in ("android", "ios", "web", "all"):
        raise ValueError("Invalid platform for build-number reservation.")
    db = counter_database(environ)
    run = reservation_run_id(environ)
    directory = validate_directory(environ.get("FLUTTER_PROJECT_DIR", ""))
    repository = environ.get("CI_APP_REPOSITORY", "")
    if selected in ("web", "all") and (not repository or repository != repository.strip()
            or any(ord(char) < 32 or ord(char) == 127 for char in repository)):
        raise ValueError("CI_APP_REPOSITORY is required for the selected Web counter scope.")
    identities = {"android": environ.get("ANDROID_APPLICATION_ID", ""),
                  "ios": environ.get("IOS_BUNDLE_ID", ""),
                  "web": repository + "#" + directory}
    output = []
    for platform in ("web", "android", "ios"):
        if selected not in (platform, "all"):
            continue
        if not identities[platform]:
            raise ValueError("Missing app identity for build-number reservation.")
        number = reserve(db, f"{platform}:{identities[platform]}", run)
        output.append(f"{platform.upper()}_BUILD_NUMBER={number}")
    return output


if __name__ == "__main__":
    try:
        print("\n".join(reserve_selected(os.environ)))
    except (ValueError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
