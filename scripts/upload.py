#!/usr/bin/env python3
"""Upload only verified central artifacts; never execute application checkout code."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from build_metadata import verify_artifact_hash
from reserve_builds import reservation_run_id
from project_layout import flutter_directory
from upload_settings import android_artifact_type, validate

CENTRAL = Path(__file__).resolve().parents[1]
# Explicit allowlist excludes signing secrets and ambient service credentials/config.
HOST_ENV = ("PATH", "SYSTEMROOT", "WINDIR", "TMP", "TEMP", "TMPDIR", "LANG", "LC_ALL", "JAVA_HOME", "DEVELOPER_DIR", "SSL_CERT_FILE", "SSL_CERT_DIR", "GEM_HOME", "GEM_PATH", "BUNDLE_PATH")


def artifact_path(project, values, platform):
    root = Path(project)
    if not root.is_absolute() or not root.is_dir():
        raise ValueError("--project must be an absolute disposable checkout directory.")
    root = root.resolve()
    if root == CENTRAL or root.is_relative_to(CENTRAL) or CENTRAL.is_relative_to(root):
        raise ValueError("Upload checkout must be separate from central tooling.")
    mode = values.get("BUILD_MODE")
    if mode not in ("debug", "release"):
        raise ValueError("Invalid upload build mode.")
    folder = root / "build" / "ci" / mode / platform
    suffix = android_artifact_type(values) if platform == "android" else ("zip" if platform == "web" else "ipa")
    artifact = folder / f"app.{suffix}"
    marker = folder / "SUCCESS"
    for path in (artifact, marker):
        if not path.resolve().is_relative_to(root) or any(p.is_symlink() for p in (path, *path.parents) if p != root and p.is_relative_to(root)):
            raise ValueError("Upload artifacts must not use symlinks or escape the checkout.")
        if not path.is_file() or not path.stat().st_size:
            raise ValueError("Upload requires a nonempty artifact and SUCCESS marker.")
    if marker.read_text(encoding="utf-8") != f"{mode} {platform}\n":
        raise ValueError("SUCCESS marker does not match this build mode and platform.")
    return artifact


def credential_file(environ, key):
    value = environ.get(key, "")
    path = Path(value)
    if not value or not path.is_absolute() or not path.is_file() or not path.stat().st_size:
        raise ValueError(f"{key} must bind a nonempty Jenkins secret JSON file.")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError) as error:
        raise ValueError(f"{key} must contain valid JSON.") from error
    fields = ("key_id", "issuer_id", "key") if key == "APPSTORE_API_KEY_FILE" else ("type", "project_id", "client_email", "private_key")
    if not isinstance(data, dict) or any(not isinstance(data.get(field), str) or not data[field] for field in fields):
        raise ValueError(f"{key} is missing required credential fields.")
    if key != "APPSTORE_API_KEY_FILE" and data["type"] != "service_account":
        raise ValueError(f"{key} must contain a service-account JSON key.")
    return str(path.resolve())


def verify_publication_provenance(artifact, platform, values, require_gate=True):
    if require_gate and values.get("CI_PUBLICATION_ALLOWED") != "true":
        raise ValueError("Native uploads must run inside the Jenkins ordered publication gate.")
    reservation_run_id(values)
    number = values.get(platform.upper() + "_BUILD_NUMBER", "")
    if not number.isdigit() or not 1 <= int(number) <= 2100000000:
        raise ValueError("Native upload requires its reserved platform build number.")
    metadata = artifact.with_name("BUILD.json")
    if metadata.is_symlink() or not metadata.resolve().is_relative_to(artifact.parent.resolve()):
        raise ValueError("Native upload metadata must stay beside the verified artifact.")
    try:
        data = json.loads(metadata.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        raise ValueError("Native uploads require valid BUILD.json provenance.") from None
    verify_artifact_hash(artifact, data)
    expected_id = values.get("ANDROID_APPLICATION_ID" if platform == "android" else "IOS_BUNDLE_ID", "")
    verified = data.get("verified", {})
    if (not isinstance(verified, dict) or verified.get("application_id") != expected_id
            or not expected_id or verified.get("app_version") != data.get("app_version")
            or verified.get("build_number") != number
            or not isinstance(verified.get("signature"), dict)
            or verified["signature"].get("status") != "verified"):
        raise ValueError("Native upload requires verified final artifact identity, version, build number and signature.")
    expected = dict(platform=platform, build_mode=values["BUILD_MODE"],
                    build_number=number, reservation_token=values["CI_RESERVATION_TOKEN"],
                    app_commit=values.get("APP_COMMIT", ""))
    if not isinstance(data, dict) or any(data.get(key) != value for key, value in expected.items()):
        raise ValueError("Native artifact provenance does not match the ordered publication reservation.")


def upload(project, platform, environ=None):
    environ = os.environ if environ is None else environ
    values = validate(environ)
    if platform not in ("android", "ios", "web") or values["PLATFORM"] not in (platform, "all"):
        raise ValueError("Upload platform must be selected by the job.")
    destination = values[f"{platform.upper()}_UPLOAD_DESTINATION"]
    if destination == "none":
        print(f"{platform}: upload disabled.")
        return
    project = flutter_directory(project, environ.get("FLUTTER_PROJECT_DIR", "."))
    artifact = artifact_path(project, values, platform)
    verify_publication_provenance(artifact, platform, values)
    binding = {"firebase": "FIREBASE_CREDENTIALS_FILE", "google": "GOOGLE_PLAY_CREDENTIALS_FILE", "appstore": "APPSTORE_API_KEY_FILE"}[destination]
    credential = credential_file(environ, binding)
    with tempfile.TemporaryDirectory(prefix="central-upload-") as temporary:
        work = Path(temporary)
        child = {key: environ[key] for key in HOST_ENV if environ.get(key)}
        child.setdefault("LANG", "en_US.UTF-8")
        child.update(HOME=str(work), USERPROFILE=str(work), XDG_CONFIG_HOME=str(work / "config"), CI="true", FASTLANE_OPT_OUT_USAGE="1", FASTLANE_SKIP_UPDATE_CHECK="1", FASTLANE_DISABLE_COLORS="1")
        child.update({key: values.get(key, "") for key in ("ANDROID_APPLICATION_ID", "IOS_BUNDLE_ID", "GOOGLE_PLAY_TRACK", "GOOGLE_PLAY_RELEASE_STATUS", "UPLOAD_RELEASE_NOTES", "FIREBASE_ANDROID_APP_ID", "FIREBASE_IOS_APP_ID", "FIREBASE_GROUPS")})
        (work / "metadata").mkdir()
        child[binding] = credential
        child.update(BUNDLE_GEMFILE=str(CENTRAL / "scripts/upload/Gemfile"), BUNDLE_FROZEN="true", CI_UPLOAD_DESTINATION=destination, CI_UPLOAD_PLATFORM=platform, CI_UPLOAD_ARTIFACT=str(artifact), CI_UPLOAD_METADATA=str(work / "metadata"))
        if destination == "google" and values["UPLOAD_RELEASE_NOTES"]:
            changelogs = work / "metadata/en-US/changelogs"
            changelogs.mkdir(parents=True)
            (changelogs / "default.txt").write_text(values["UPLOAD_RELEASE_NOTES"], encoding="utf-8")
        command = ["bundle", "exec", "ruby", str(CENTRAL / "scripts/upload/run.rb")]
        # Service tools may print key material in diagnostics. Do not forward their output.
        try:
            subprocess.run(command, cwd=work, env=child, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except FileNotFoundError as error:
            raise ValueError(f"Upload tool is missing for {destination}; provision the central upload dependencies.") from error
        except subprocess.CalledProcessError as error:
            raise ValueError(f"{destination} upload failed (exit {error.returncode}); check service access, signing, app registration and version uniqueness. Tool output was suppressed to protect credentials.") from error
    print(f"{platform}: {destination} accepted the upload command; processing/review may still be pending.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "verify", "upload"))
    parser.add_argument("--project")
    parser.add_argument("--platform", choices=("android", "ios", "web"))
    args = parser.parse_args()
    try:
        if args.action == "validate":
            validate(os.environ)
            print("Upload settings validated.")
        elif args.action == "verify":
            if not args.project or args.platform not in ("android", "ios"):
                raise ValueError("verify requires --project and a native --platform.")
            values = validate(os.environ)
            project = flutter_directory(args.project, os.environ.get("FLUTTER_PROJECT_DIR", "."))
            verify_publication_provenance(artifact_path(project, values, args.platform), args.platform, values, require_gate=False)
            print("Native upload provenance verified; publishing is not authorized by this check.")
        else:
            if not args.project or not args.platform:
                raise ValueError("upload requires --project and --platform.")
            upload(args.project, args.platform)
    except (ValueError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
