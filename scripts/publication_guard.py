#!/usr/bin/env python3
"""Run a native publication-state transition on the trusted counter host."""
import os
import sys
from publication_state import begin, finish
from reserve_builds import counter_database, reservation_run_id


def transition(environ):
    platform = environ.get("CI_PUBLISH_PLATFORM", "")
    action = environ.get("CI_PUBLISH_ACTION", "")
    if platform not in ("android", "ios") or action not in ("begin", "finish"):
        raise ValueError("Publication guard requires native platform and begin/finish action.")
    identity = environ.get("ANDROID_APPLICATION_ID" if platform == "android" else "IOS_BUNDLE_ID", "")
    if not identity:
        raise ValueError("Missing native app identity for publication.")
    text = environ.get(platform.upper() + "_BUILD_NUMBER", "")
    if not text.isdigit() or not 1 <= int(text) <= 2100000000:
        raise ValueError("Missing reserved app number for publication.")
    method = begin if action == "begin" else finish
    method(counter_database(environ), f"{platform}:{identity}", reservation_run_id(environ), int(text))
    return f"Publication {action} recorded for {platform}:{identity} build {text}"


if __name__ == "__main__":
    try:
        print(transition(os.environ))
    except (ValueError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
