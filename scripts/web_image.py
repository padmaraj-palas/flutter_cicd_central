#!/usr/bin/env python3
"""Package a verified Flutter Web ZIP with central assets and push it to ACR."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
import uuid

from build_metadata import verify_artifact_hash
from project_layout import flutter_directory, validate_directory
from upload import artifact_path
from upload_settings import validate

CENTRAL = Path(__file__).resolve().parents[1]
# Docker context/TLS selection may be needed by a native Mac controller.
DOCKER_ENV = ("PATH", "SYSTEMROOT", "WINDIR", "TMP", "TEMP", "TMPDIR", "HOME",
              "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH",
              "SSL_CERT_FILE", "SSL_CERT_DIR")


def image_reference(values):
    prefix = values.get("WEB_IMAGE_TAG", "")
    if prefix and not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,39}", prefix):
        raise ValueError("WEB_IMAGE_TAG must be an optional Docker tag prefix of at most 40 characters.")
    commit, number = values.get("APP_COMMIT", ""), values.get("WEB_BUILD_NUMBER", "")
    if not re.fullmatch(r"[a-fA-F0-9]{40,64}", commit):
        raise ValueError("Web image references require the exact APP_COMMIT.")
    if not re.fullmatch(r"[1-9][0-9]{0,9}", number) or int(number) > 2100000000:
        raise ValueError("Web image references require the persistent WEB_BUILD_NUMBER reservation.")
    repository = values.get("CI_APP_REPOSITORY") or values.get("APP_REPOSITORY_URL", "")
    if not repository or repository != repository.strip() or any(ord(c) < 32 for c in repository):
        raise ValueError("Web image references require the app repository scope.")
    directory = validate_directory(values.get("FLUTTER_PROJECT_DIR", ""))
    scope = hashlib.sha256((repository + "\n" + directory).encode("utf-8")).hexdigest()[:12]
    suffix = f"{scope}-b{number}-{commit[:12].lower()}-{uuid.uuid4().hex[:24]}"
    tag = f"{prefix}-{suffix}" if prefix else suffix
    if len(tag) > 128:
        raise ValueError("Generated Web image tag exceeds Docker's 128-character limit.")
    return f"{values['ACR_LOGIN_SERVER']}/{values['WEB_IMAGE_REPOSITORY']}:{tag}"


def verified_metadata(artifact, values):
    try:
        metadata = json.loads(artifact.with_name("BUILD.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError("Web image publishing requires valid BUILD.json provenance beside the Web ZIP.") from None
    if not isinstance(metadata, dict) or any(metadata.get(key) != expected for key, expected in (
            ("platform", "web"), ("build_mode", values["BUILD_MODE"]),
            ("app_commit", values["APP_COMMIT"]), ("build_number", values["WEB_BUILD_NUMBER"]))):
        raise ValueError("Web ZIP provenance does not match the platform, build mode, revision and reserved build number.")
    if values.get("CI_RESERVATION_TOKEN") and metadata.get("reservation_token") != values["CI_RESERVATION_TOKEN"]:
        raise ValueError("Web ZIP provenance does not match this Jenkins run's reservation token.")
    verify_artifact_hash(artifact, metadata)
    return metadata


def pushed_digest(output, image):
    tag = image.rsplit(":", 1)[1]
    matches = re.findall(r"^" + re.escape(tag) + r": digest: (sha256:[a-f0-9]{64}) size: [0-9]+\s*$", output, re.M)
    if len(matches) != 1:
        raise ValueError("Docker push did not report exactly one valid digest for the published image tag.")
    return matches[0]


def write_receipt(path, data):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix=".IMAGE-", suffix=".json",
                                         dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            json.dump(data, output, indent=2)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def extract_site(artifact, destination):
    """Reject links and ambiguous paths rather than extracting app-controlled metadata."""
    with zipfile.ZipFile(artifact) as archive:
        seen = set()
        for member in archive.infolist():
            name = member.filename
            parts = PurePosixPath(name).parts
            mode = member.external_attr >> 16
            if (not parts or name.startswith("/") or "\\" in name
                    or any(part in (".", "..") for part in name.rstrip("/").split("/"))
                    or ":" in parts[0] or stat.S_ISLNK(mode)
                    or (stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR))
                    or name in seen):
                raise ValueError("Web ZIP contains an unsafe or duplicate member.")
            seen.add(name)
            path = destination.joinpath(*parts)
            if member.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source, path.open("xb") as target:
                    shutil.copyfileobj(source, target)
    if not (destination / "index.html").is_file():
        raise ValueError("Web ZIP must contain index.html at its root.")


def docker(command, env, password=None, capture=False):
    try:
        result = subprocess.run(["docker", *command], env=env, check=True,
                       input=password, text=True, stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
                       stderr=subprocess.PIPE if capture else subprocess.DEVNULL)
        return ((result.stdout or "") + "\n" + (result.stderr or "")) if capture else ""
    except FileNotFoundError as error:
        raise ValueError("Docker CLI is required on the Web publishing Jenkins node.") from error
    except subprocess.CalledProcessError as error:
        raise ValueError(f"Web Docker {command[0]} failed (exit {error.returncode}); inspect registry access, Docker availability and image settings.") from error


def publish(project, environ=None):
    environ = os.environ if environ is None else environ
    values = validate(environ)
    if values.get("PLATFORM") not in ("web", "all"):
        raise ValueError("Web image publishing requires PLATFORM=web or all.")
    if values["WEB_UPLOAD_DESTINATION"] == "none":
        print("web: image publishing disabled.")
        return
    if values["WEB_UPLOAD_DESTINATION"] != "acr":
        raise ValueError("Unsupported Web image destination.")
    root = flutter_directory(project, environ.get("FLUTTER_PROJECT_DIR", "."))
    # Remove a stale success receipt before any failed publishing attempt can reuse it.
    if values.get("BUILD_MODE") not in ("debug", "release"):
        raise ValueError("Invalid Web image build mode.")
    receipt = root / "build" / "ci" / values["BUILD_MODE"] / "web" / "IMAGE.json"
    if not receipt.parent.resolve().is_relative_to(root) or any(p.is_symlink() for p in receipt.parents if p != root and p.is_relative_to(root)):
        raise ValueError("Web image receipt must remain inside the selected Flutter checkout.")
    receipt.unlink(missing_ok=True)
    artifact = artifact_path(root, values, "web")
    image = image_reference(values)
    verified_metadata(artifact, values)
    username, password = environ.get("ACR_USERNAME", ""), environ.get("ACR_PASSWORD", "")
    if not username or not password:
        raise ValueError("Bind ACR_USERNAME and ACR_PASSWORD using the selected Jenkins username/password credential.")
    with tempfile.TemporaryDirectory(prefix="central-web-image-") as temporary:
        work = Path(temporary)
        context = work / "context"
        context.mkdir()
        site = context / "site"
        site.mkdir()
        extract_site(artifact, site)
        for name in ("Dockerfile", "nginx.conf"):
            shutil.copyfile(CENTRAL / "scripts/web" / name, context / name)
        config = work / "docker-config"
        config.mkdir(mode=0o700)
        # Preserve daemon/context selection without importing any registry logins.
        original_config = Path(environ.get("DOCKER_CONFIG") or str(Path(environ.get("HOME", str(Path.home()))) / ".docker"))
        original_settings = original_config / "config.json"
        selected_context = environ.get("DOCKER_CONTEXT", "")
        if original_settings.is_file():
            try:
                settings = json.loads(original_settings.read_text())
                selected_context = selected_context or settings.get("currentContext", "")
            except (ValueError, OSError):
                raise ValueError("Cannot read Docker context settings on the publishing node.") from None
        if selected_context and selected_context != "default":
            contexts = original_config / "contexts"
            if contexts.is_dir():
                shutil.copytree(contexts, config / "contexts")
            (config / "config.json").write_text(json.dumps({"currentContext": selected_context}))
        child = {key: environ[key] for key in DOCKER_ENV if environ.get(key)}
        child["DOCKER_CONFIG"] = str(config)
        # Credentials are absent from every child environment and from build context.
        iidfile = work / "image-id"
        docker(["build", "--pull", "--platform", "linux/amd64", "--tag", image,
                "--iidfile", str(iidfile), str(context)], child)
        try:
            image_id = iidfile.read_text().strip()
        except OSError:
            raise ValueError("Docker build did not write its image ID.") from None
        if not re.fullmatch(r"sha256:[a-f0-9]{64}", image_id):
            raise ValueError("Docker build reported an invalid image ID.")
        docker(["login", values["ACR_LOGIN_SERVER"], "--username", username, "--password-stdin"], child,
               password=password)
        digest = pushed_digest(docker(["push", image], child, capture=True), image)
        digest_reference = image.rsplit(":", 1)[0] + "@" + digest
        scope = hashlib.sha256(((values.get("CI_APP_REPOSITORY") or values["APP_REPOSITORY_URL"]) + "\n" +
                                validate_directory(values.get("FLUTTER_PROJECT_DIR", ""))).encode("utf-8")).hexdigest()[:12]
        data = dict(image_reference=image, digest=digest, digest_reference=digest_reference, image_id=image_id,
                    build_mode=values["BUILD_MODE"], app_commit=values["APP_COMMIT"],
                    build_number=values["WEB_BUILD_NUMBER"], repository_scope=scope,
                    artifact_sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(),
                    jenkins_job=values.get("JOB_NAME", ""), jenkins_build=values.get("BUILD_NUMBER", ""),
                    jenkins_url=values.get("BUILD_URL", ""),
                    reservation_token=values.get("CI_RESERVATION_TOKEN", ""))
        write_receipt(receipt, data)
    print(f"web: pushed {image} ({digest_reference})")
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    args = parser.parse_args()
    try:
        publish(args.project)
    except (ValueError, OSError, zipfile.BadZipFile) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
