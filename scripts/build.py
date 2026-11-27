#!/usr/bin/env python3
"""Build a disposable Flutter checkout using public Jenkins parameters only."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile
from upload_settings import android_artifact_type
from android_signatures import verify_signature
from build_metadata import build_number, app_version, write_metadata
from project_layout import flutter_directory
from dart_defines import define_arguments, resolve_define_file, validate_define_file, validate_defines

CENTRAL = Path(__file__).resolve().parents[1]
ANDROID_NS = "http://schemas.android.com/apk/res/android"
PUBLIC = ("BUILD_MODE", "ANDROID_APPLICATION_ID", "IOS_BUNDLE_ID")


def settings(environ=None, platform=None):
    env = os.environ if environ is None else environ
    selected = platform or env.get("PLATFORM", "all")
    if selected not in ("android", "ios", "web", "all"):
        raise ValueError("PLATFORM must be android, ios, web or all.")
    values = {key: env.get(key, "") for key in PUBLIC}
    if values["BUILD_MODE"] not in ("debug", "release"):
        raise ValueError("BUILD_MODE must be debug or release.")
    if selected in ("android", "all") or values["ANDROID_APPLICATION_ID"]:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", values["ANDROID_APPLICATION_ID"]):
            raise ValueError("ANDROID_APPLICATION_ID must be a dotted Android application ID.")
    if selected in ("ios", "all") or values["IOS_BUNDLE_ID"]:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*(?:\.[A-Za-z0-9][A-Za-z0-9-]*)+", values["IOS_BUNDLE_ID"]):
            raise ValueError("IOS_BUNDLE_ID must be a dotted Apple bundle ID.")
    values["DART_DEFINES"] = validate_defines(env.get("DART_DEFINES", "{}"))
    values["DART_DEFINE_FILE"] = validate_define_file(env.get("DART_DEFINE_FILE", ""))
    for key, default in (("ANDROID_FLAVOR", ""), ("IOS_SCHEME", "Runner")):
        value = env.get(key, default)
        if (not value and key == "IOS_SCHEME") or (value and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", value)):
            raise ValueError(f"{key} must be a simple existing native flavor/scheme name.")
        values[key] = value
    values["ANDROID_ARTIFACT_TYPE"] = android_artifact_type(env)
    return values


def project_path(value):
    path = Path(value)
    if not path.is_absolute():
        raise ValueError("--project must be an absolute disposable checkout path.")
    path = path.resolve()
    if path == CENTRAL or CENTRAL.is_relative_to(path) or path.is_relative_to(CENTRAL):
        raise ValueError("Flutter checkout must be separate from the central CI repository.")
    return flutter_directory(path, os.environ.get("FLUTTER_PROJECT_DIR", "."))


def inside(project, relative):
    path = project / relative
    if not path.resolve().is_relative_to(project):
        raise ValueError(f"Build path escapes disposable checkout: {relative}")
    return path


def run(args, project, **kwargs):
    return subprocess.run([str(arg) for arg in args], cwd=project, check=True, **kwargs)


def clean(project, relative):
    path = inside(project, relative)
    if path.is_symlink():
        raise ValueError(f"Refusing symlink output: {relative}")
    if path.exists():
        shutil.rmtree(path)


def quality(project, defines, define_file=""):
    file_path = resolve_define_file(project, define_file)
    public_child = os.environ.copy()
    public_child.pop("DART_DEFINES", None)
    for credential in ("IOS_P12_FILE", "IOS_P12_PASSWORD", "IOS_PROFILE_FILE", "ANDROID_KEYSTORE_FILE", "ANDROID_STORE_PASSWORD", "ANDROID_KEY_ALIAS", "ANDROID_KEY_PASSWORD"):
        public_child.pop(credential, None)
    run(["flutter", "pub", "get"], project, env=public_child)
    run(["dart", "format", "--output=none", "--set-exit-if-changed", "lib", *(["test"] if (project / "test").is_dir() else [])], project)
    run(["flutter", "analyze", "--no-pub"], project, env=public_child)
    if (project / "test").is_dir():
        run(["flutter", "test", "--no-pub", *define_arguments(defines, file_path)], project, env=public_child)
    else:
        print("No test/ directory; Flutter unit tests were not run.")


def prepare_android(project):
    candidates = [inside(project, f"android/app/{file}") for file in ("build.gradle", "build.gradle.kts")]
    found = [p for p in candidates if p.is_file()]
    if len(found) != 1:
        raise ValueError("Expected one standard android/app/build.gradle or build.gradle.kts.")
    gradle = found[0]
    content = gradle.read_text(encoding="utf-8")
    marker = "// CENTRAL_FLUTTER_CI_IDENTITY"
    if marker in content:
        raise ValueError("Checkout already has central build edits; use a fresh checkout.")
    script = (CENTRAL / "scripts/android/override.gradle").as_posix()
    if any(char in script for char in ('"', '$', '\n', '\r')):
        raise ValueError("Central repository path contains unsupported Gradle interpolation characters.")
    statement = f'apply(from = "{script}")' if gradle.suffix == ".kts" else f'apply from: "{script}"'
    gradle.write_text(content + "\n" + marker + "\n" + statement + "\n", encoding="utf-8")


def proto_fields(data):
    """Read protobuf wire fields; no generated code or external runtime required."""
    position = 0
    def varint():
        nonlocal position
        value = 0
        for shift in range(0, 70, 7):
            if position >= len(data):
                raise ValueError("Truncated Android bundle manifest.")
            byte = data[position]
            position += 1
            value |= (byte & 127) << shift
            if byte < 128:
                return value
        raise ValueError("Invalid protobuf varint.")
    result = {}
    while position < len(data):
        tag = varint()
        field, wire = tag >> 3, tag & 7
        if not field:
            raise ValueError("Invalid protobuf field.")
        if wire == 0:
            value = varint()
        elif wire in (1, 2, 5):
            size = varint() if wire == 2 else (8 if wire == 1 else 4)
            if position + size > len(data):
                raise ValueError("Truncated Android bundle manifest field.")
            value = data[position:position + size]
            position += size
        else:
            raise ValueError("Unsupported protobuf wire type.")
        result.setdefault(field, []).append(value)
    return result


def bundle_element(node):
    # AAPT2 Resources.proto: XmlNode.element=1; XmlElement name=3, attribute=4, child=5.
    # https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/tools/aapt2/Resources.proto
    fields = proto_fields(node)
    if 1 not in fields:
        return None
    element = proto_fields(fields[1][0])
    attributes = {}
    for raw in element.get(4, []):
        attr = proto_fields(raw)
        namespace = attr.get(1, [b""])[0].decode()
        name = attr.get(2, [b""])[0].decode()
        value = attr.get(3, [b""])[0].decode()
        # Resources.proto: XmlAttribute.compiled_item=6, Item.prim=7;
        # Primitive.int_decimal_value=6 and int_hexadecimal_value=7. Compiled
        # values describe the packaged attribute, including when raw text exists.
        if 6 in attr:
            item = proto_fields(attr[6][0])
            for string_field in (2, 3):
                if string_field in item:
                    value = proto_fields(item[string_field][0]).get(1, [b""])[0].decode()
            if 7 in item:
                primitive = proto_fields(item[7][0])
                numeric = [field for field in (6, 7) if field in primitive]
                if len(numeric) == 1:
                    number = primitive[numeric[0]][0]
                    if not isinstance(number, int) or not 0 <= number <= 0xffffffff:
                        raise ValueError("Invalid compiled Android integer attribute.")
                    value = str(number)
        attributes[(namespace, name)] = value
    return element.get(3, [b""])[0].decode(), attributes, element.get(5, [])


def verify_android(artifact, values, project):
    package = values["ANDROID_APPLICATION_ID"]
    expected_number, expected_version = build_number(), app_version(project)
    if artifact.suffix == ".apk":
        sdk = os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME")
        candidates = list(Path(sdk).glob("build-tools/*/aapt")) if sdk else []
        if not candidates:
            raise ValueError("Android SDK aapt is required to verify the APK identity.")
        aapt = max(candidates, key=lambda p: tuple(int(n) for n in re.findall(r"\d+", p.parent.name)))
        output = run([aapt, "dump", "badging", artifact], project, capture_output=True, text=True).stdout
        match_package = re.search(r"^package: name='([^']*)'", output, re.M)
        if not match_package or match_package[1] != package:
            raise ValueError("APK application ID does not match Jenkins parameters.")
        package_line = next((line for line in output.splitlines() if line.startswith("package: ")), "")
        version_code = re.findall(r"(?:^| )versionCode='([^']*)'", package_line)
        version_name = re.findall(r"(?:^| )versionName='([^']*)'", package_line)
        if len(version_code) != 1 or len(version_name) != 1:
            raise ValueError("APK must report exactly one versionCode and versionName.")
        actual_number, actual_version = version_code[0], version_name[0]
    else:
        with zipfile.ZipFile(artifact) as archive:
            info = archive.getinfo("base/manifest/AndroidManifest.xml")
            if info.file_size > 16 * 1024 * 1024:
                raise ValueError("Android bundle manifest unexpectedly large.")
            manifest = bundle_element(archive.read(info))
        if not manifest or manifest[0] != "manifest" or manifest[1].get(("", "package")) != package:
            raise ValueError("AAB application ID does not match Jenkins parameters.")
        children = (bundle_element(node) for node in manifest[2])
        if sum(1 for child in children if child and child[0] == "application") != 1:
            raise ValueError("AAB manifest must contain exactly one application.")
        actual_number = manifest[1].get((ANDROID_NS, "versionCode"), "")
        actual_version = manifest[1].get((ANDROID_NS, "versionName"), "")
        if manifest[1].get((ANDROID_NS, "versionCodeMajor"), "0") not in ("", "0"):
            raise ValueError("Android versionCodeMajor is not supported by the central build counter.")
    if actual_number != expected_number or actual_version != expected_version:
        raise ValueError("Built Android versionCode/versionName does not match the reserved number and source app version.")
    return dict(app_version=actual_version, build_number=actual_number, application_id=package)


def validate_android_signing(values, environ=None):
    if values["BUILD_MODE"] != "release":
        return
    env = os.environ if environ is None else environ
    selection = env.get("ANDROID_RELEASE_SIGNING", "")
    if selection not in ("jenkins", "project"):
        raise ValueError("Android release builds require ANDROID_RELEASE_SIGNING=jenkins or project explicitly.")
    if selection == "jenkins":
        keys = ("ANDROID_KEYSTORE_FILE", "ANDROID_STORE_PASSWORD", "ANDROID_KEY_ALIAS", "ANDROID_KEY_PASSWORD")
        if not all(env.get(key) for key in keys):
            raise ValueError("All four Android signing credential bindings are required.")
        keyfile = Path(env["ANDROID_KEYSTORE_FILE"])
        if not keyfile.is_absolute() or not keyfile.is_file():
            raise ValueError("Android signing keystore binding must reference an existing absolute file.")


def build(project, platform, values, *, no_pub=False):
    file_path = resolve_define_file(project, values.get("DART_DEFINE_FILE", ""))
    number = build_number()
    app_version(project)
    if platform == "android":
        validate_android_signing(values)
    relative = f"build/ci/{values['BUILD_MODE']}/{platform}"
    clean(project, relative)
    output = inside(project, relative)
    output.mkdir(parents=True)
    public_child = os.environ.copy()
    public_child.pop("DART_DEFINES", None)
    for credential in ("IOS_P12_FILE", "IOS_P12_PASSWORD", "IOS_PROFILE_FILE", "ANDROID_KEYSTORE_FILE", "ANDROID_STORE_PASSWORD", "ANDROID_KEY_ALIAS", "ANDROID_KEY_PASSWORD"):
        public_child.pop(credential, None)
    if not no_pub:
        run(["flutter", "pub", "get"], project, env=public_child)
    if platform == "ios":
        run([sys.executable, CENTRAL / "scripts/build-ios.py", "--project", project], project)
        expected = output / ("app.zip" if values["BUILD_MODE"] == "debug" else "app.ipa")
        if not expected.is_file() or not expected.stat().st_size or not (output / "SUCCESS").is_file():
            raise ValueError("iOS runner did not produce a verified artifact.")
        return
    build_args = [f"--build-number={number}", *define_arguments(values["DART_DEFINES"], file_path)]
    verified = None
    if platform == "web":
        clean(project, "build/web")
        run(["flutter", "build", "web", f"--{values['BUILD_MODE']}", "--no-pub", *build_args], project, env=public_child)
        source = inside(project, "build/web")
        if not (source / "main.dart.js").is_file() or not (source / "index.html").is_file():
            raise ValueError("Flutter did not produce a complete web artifact.")
        shutil.make_archive(str(output / "app"), "zip", source)
    else:
        prepare_android(project)
        clean(project, "build/app/outputs")
        mode = values["BUILD_MODE"]
        artifact_type = android_artifact_type(values)
        target = "apk" if artifact_type == "apk" else "appbundle"
        flavor = ["--flavor", values["ANDROID_FLAVOR"]] if values["ANDROID_FLAVOR"] else []
        android_child = os.environ.copy()
        android_child.pop("DART_DEFINES", None)
        run(["flutter", "build", target, f"--{mode}", "--no-pub", *flavor, *build_args], project, env=android_child)
        pattern = "build/app/outputs/flutter-apk/*.apk" if artifact_type == "apk" else "build/app/outputs/bundle/**/*.aab"
        candidates = list(project.glob(pattern))
        if len(candidates) != 1 or not candidates[0].stat().st_size:
            raise ValueError("Expected exactly one newly built Android artifact.")
        artifact = candidates[0]
        if not artifact.resolve().is_relative_to(project):
            raise ValueError("Android artifact escapes disposable checkout.")
        verified = verify_android(artifact, values, project)
        verified["signature"] = verify_signature(artifact, values, project, run)
        shutil.copy2(artifact, output / f"app.{artifact_type}")
    packaged = output / ("app.zip" if platform == "web" else f"app.{artifact_type}")
    write_metadata(output, project, platform, verified=verified, artifact=packaged)
    (output / "SUCCESS").write_text(f"{values['BUILD_MODE']} {platform}\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "quality", "build"))
    parser.add_argument("--project")
    parser.add_argument("--platform", choices=("web", "android", "ios"))
    parser.add_argument("--no-pub", action="store_true",
                        help="Build using dependencies already prepared in this checkout.")
    args = parser.parse_args(argv)
    if args.no_pub and args.action != "build":
        parser.error("--no-pub applies only to build")
    values = settings(platform=args.platform)
    if args.action == "validate":
        if args.project:
            resolve_define_file(project_path(args.project), values["DART_DEFINE_FILE"])
        print("Central build parameters are valid.")
        return
    if not args.project or (args.action == "build" and not args.platform):
        parser.error("--project is required, and build also requires --platform")
    project = project_path(args.project)
    if args.action == "quality":
        quality(project, values["DART_DEFINES"], values["DART_DEFINE_FILE"])
    else:
        build(project, args.platform, values, no_pub=args.no_pub)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        print(f"ERROR: Build tool exited with status {error.returncode}.", file=sys.stderr)
        sys.exit(1)
    except (ValueError, OSError, zipfile.BadZipFile, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
