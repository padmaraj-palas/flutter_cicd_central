"""Record CI build provenance and verify the payload handed to Jenkins."""
import argparse
import json
import hashlib
import os
from pathlib import Path
import re
import sys


def build_number(environ=None):
    env = os.environ if environ is None else environ
    value = env.get("CI_APP_BUILD_NUMBER", "")
    if not re.fullmatch(r"[1-9][0-9]{0,9}", value) or int(value) > 2100000000:
        raise ValueError("CI_APP_BUILD_NUMBER must be a reserved integer from 1 to 2100000000.")
    return value


def app_version(project):
    content = (Path(project) / "pubspec.yaml").read_text(encoding="utf-8")
    matches = re.findall(r'^version:\s*[\'"]?([0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.-]+)?)(?:\+[A-Za-z0-9.-]+)?[\'"]?\s*(?:#.*)?$', content, re.M)
    if len(matches) != 1:
        raise ValueError("pubspec.yaml must contain one literal version: major.minor.patch[+build].")
    return matches[0]


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_artifact_hash(artifact, metadata):
    if (not isinstance(metadata, dict) or metadata.get("artifact_name") != Path(artifact).name
            or not isinstance(metadata.get("artifact_sha256"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", metadata["artifact_sha256"])
            or sha256_file(artifact) != metadata["artifact_sha256"]):
        raise ValueError("Artifact bytes do not match their verified build metadata.")


def verify_archive(output, artifact_name):
    """Check the workspace-relative paths that archiveArtifacts is about to read."""
    output = Path(output)
    if output.is_absolute() or ".." in output.parts or output.resolve() != Path.cwd() / output:
        raise ValueError("Archive output must be a workspace-relative directory without symlinks.")
    mode, platform = output.parent.name, output.name
    if mode not in ("debug", "release") or platform not in ("android", "ios", "web"):
        raise ValueError("Invalid archive build mode or platform.")
    names = {"android": ("app.aab", "app.apk"), "web": ("app.zip",),
             "ios": ("app.zip" if mode == "debug" else "app.ipa",)}
    if artifact_name not in names[platform]:
        raise ValueError("Invalid archive artifact name for the selected platform.")
    artifact = output / artifact_name
    metadata = output / "BUILD.json"
    marker = output / "SUCCESS"
    for path in (artifact, metadata, marker):
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Archive requires a nonempty regular file: {path.name}")
    if marker.read_bytes() != f"{mode} {platform}\n".encode():
        raise ValueError("Archive SUCCESS marker differs from the selected mode and platform.")
    data = json.loads(metadata.read_text(encoding="utf-8"))
    verify_artifact_hash(artifact, data)
    if data.get("build_mode") != mode or data.get("platform") != platform:
        raise ValueError("Archive build metadata differs from the selected mode and platform.")


def write_metadata(output, project, platform, environ=None, verified=None, artifact=None):
    env = os.environ if environ is None else environ
    mode = env.get("BUILD_MODE")
    if mode not in ("debug", "release"):
        raise ValueError("BUILD.json requires BUILD_MODE to be debug or release.")
    data = dict(app_version=app_version(project), build_number=build_number(env),
                platform=platform, build_mode=mode,
                app_commit=env.get("APP_COMMIT", ""), ci_commit=env.get("CI_COMMIT", ""),
                jenkins_job=env.get("JOB_NAME", ""), jenkins_build=env.get("BUILD_NUMBER", ""),
                jenkins_url=env.get("BUILD_URL", ""),
                reservation_token=env.get("CI_RESERVATION_TOKEN", ""))
    if platform in ("android", "ios"):
        expected_id = env.get("ANDROID_APPLICATION_ID" if platform == "android" else "IOS_BUNDLE_ID", "")
        if (not isinstance(verified, dict) or verified.get("app_version") != data["app_version"]
                or verified.get("build_number") != data["build_number"]
                or not expected_id or verified.get("application_id") != expected_id
                or not isinstance(verified.get("signature"), dict)):
            raise ValueError("Native BUILD.json requires matching verified artifact version, number, identity and signature.")
        status = verified["signature"].get("status")
        if status != "verified" and not (status == "unsigned-simulator" and platform == "ios" and mode == "debug"):
            raise ValueError("Native BUILD.json requires a verified signature or an unsigned iOS simulator build.")
        if artifact is None:
            raise ValueError("Native BUILD.json requires the exact artifact for hashing.")
    if verified is not None:
        data["verified"] = verified
    if artifact is not None:
        artifact = Path(artifact)
        if not artifact.is_file() or not artifact.stat().st_size:
            raise ValueError("Cannot record an empty or missing artifact.")
        data["artifact_sha256"] = sha256_file(artifact)
        data["artifact_name"] = artifact.name
    (Path(output) / "BUILD.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify-archive",))
    parser.add_argument("--output", required=True)
    parser.add_argument("--artifact", required=True)
    args = parser.parse_args()
    try:
        verify_archive(args.output, args.artifact)
    except (ValueError, OSError) as error:
        sys.exit(f"ERROR: {error}")
