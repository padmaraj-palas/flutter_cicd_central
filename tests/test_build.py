"""Portable contract tests; Flutter/native tool execution is stubbed explicitly."""
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
spec = importlib.util.spec_from_file_location("central_build", Path(__file__).resolve().parents[1] / "scripts/build.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
JOB_DEFINES = {"my.app-channel": "blue", "DisplayTitle": "Café 组合, $(whoami); a=b & c's", "Empty": ""}
EXPECTED_DEFINES = [f"--dart-define={key}={value}" for key, value in JOB_DEFINES.items()]
PARAMS = dict(CI_APP_BUILD_NUMBER="127", BUILD_MODE="debug", DART_DEFINES=json.dumps(JOB_DEFINES), ANDROID_APPLICATION_ID="com.example.central.staging", IOS_BUNDLE_ID="com.example.central.staging")


def encode_varint(value):
    result = bytearray()
    while value > 127:
        result.append((value & 127) | 128)
        value >>= 7
    result.append(value)
    return bytes(result)


def field(number, value):
    value = value.encode() if isinstance(value, str) else value
    return encode_varint(number * 8 + 2) + encode_varint(len(value)) + value


def xml_node(name, attributes=(), children=()):
    element = field(3, name)
    for namespace, key, value in attributes:
        attribute = field(1, namespace) + field(2, key)
        if isinstance(value, int):
            attribute += field(6, field(7, encode_varint(6 * 8) + encode_varint(value)))
        elif isinstance(value, tuple):
            kind, compiled = value
            item = field(2, field(1, compiled)) if kind == "string" else field(7, encode_varint(7 * 8) + encode_varint(compiled))
            attribute += field(6, item)
        else:
            attribute += field(3, value)
        element += field(4, attribute)
    for child in children:
        element += field(5, child)
    return field(1, element)


def bundle(path, package, label, version_code=127, version_name="1.2.3"):
    application = xml_node("application", [(runner.ANDROID_NS, "label", label)])
    attrs = [("", "package", package)]
    if version_code is not None:
        attrs.append((runner.ANDROID_NS, "versionCode", version_code))
    if version_name is not None:
        attrs.append((runner.ANDROID_NS, "versionName", version_name))
    manifest = xml_node("manifest", attrs, [application])
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("base/manifest/AndroidManifest.xml", manifest)


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.project = (Path(self.temporary.name) / "app").resolve()
        self.project.mkdir()
        (self.project / "pubspec.yaml").write_text("name: untouched_app\nversion: 1.2.3+1\n")
        (self.project / "lib").mkdir()
        (self.project / "lib/main.dart").write_text("void main() {}\n")
        self.env = patch.dict(os.environ, PARAMS)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.values = runner.settings(PARAMS)
        signature = patch.object(runner, "verify_signature", return_value={"status": "verified", "certificate_sha256": ["a" * 64], "method": "fixture"})
        self.signature = signature.start()
        self.addCleanup(signature.stop)

    def web(self):
        web = self.project / "web"
        web.mkdir()
        (web / "index.html").write_text('<html><head><title>Original</title><meta name="apple-mobile-web-app-title" content="Original"></head></html>')
        (web / "manifest.json").write_text(json.dumps(dict(name="Original", short_name="Original", icons=[{"src": "icon.png"}])))

    def android(self, kotlin=False):
        directory = self.project / "android/app"
        directory.mkdir(parents=True)
        script = directory / ("build.gradle.kts" if kotlin else "build.gradle")
        script.write_text("// existing project configuration\n")
        for source in ("main", "staging"):
            manifest = directory / f"src/{source}/AndroidManifest.xml"
            manifest.parent.mkdir(parents=True)
            manifest.write_text('<manifest xmlns:android="http://schemas.android.com/apk/res/android"><application android:label="Old" android:name="${applicationName}"><activity android:name=".MainActivity" android:label="Old launcher"><intent-filter><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity></application></manifest>')
        return script

    def test_requires_public_parameters_and_rejects_expressions(self):
        for key in runner.PUBLIC:
            with self.subTest(key=key), self.assertRaises(ValueError):
                runner.settings({k: v for k, v in PARAMS.items() if k != key})
        for key, value in [("ANDROID_APPLICATION_ID", "bad-id"), ("IOS_BUNDLE_ID", "com.bad_id"), ("ANDROID_FLAVOR", "../../escape"), ("IOS_SCHEME", "")]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                runner.settings(dict(PARAMS, **{key: value}))

    def test_native_ids_are_required_only_for_selected_platforms(self):
        for platform, ids in (("web", []), ("android", ["ANDROID_APPLICATION_ID"]),
                              ("ios", ["IOS_BUNDLE_ID"]), ("all", ["ANDROID_APPLICATION_ID", "IOS_BUNDLE_ID"])):
            env = {"BUILD_MODE": "debug", "PLATFORM": platform, **{key: PARAMS[key] for key in ids}}
            runner.settings(env)
            for key in ids:
                with self.subTest(platform=platform, missing=key), self.assertRaisesRegex(ValueError, key):
                    runner.settings({k: v for k, v in env.items() if k != key})

    def test_select_flutter_directory(self):
        from project_layout import flutter_directory
        for value in ("", "."):
            self.assertEqual(flutter_directory(self.project, value), self.project)
        nested = self.project / "apps/My App"
        nested.mkdir(parents=True)
        (nested / "pubspec.yaml").write_text("name: nested\n")
        with patch.dict(os.environ, FLUTTER_PROJECT_DIR="apps/My App"):
            selected = runner.project_path(str(self.project))
            self.assertEqual(selected, nested)
        outside = self.project.parent / "outside"
        outside.mkdir()
        (outside / "pubspec.yaml").write_text("name: outside\n")
        (self.project / "escape").symlink_to(outside, target_is_directory=True)
        for value in ("missing", "escape", "../outside", "/tmp/app"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                flutter_directory(self.project, value)

    def test_only_configured_string_defines_become_arguments(self):
        for data in ({}, {"DART_DEFINES": ""}, {"DART_DEFINES": "  "}, {"DART_DEFINES": "{}"}):
            params = {k: v for k, v in PARAMS.items() if k != "DART_DEFINES"}
            parsed = runner.settings({**params, **data})["DART_DEFINES"]
            self.assertEqual(runner.define_arguments(parsed), [])
        self.assertEqual(runner.define_arguments(self.values["DART_DEFINES"]), EXPECTED_DEFINES)
        for invalid in ('[]', '{"X":null}', '{"X":true}', '{"X":1}', '{"X":["v"]}',
                        '{"X":{"y":"v"}}', '{"X":"a","X":"b"}', '{"":"v"}',
                        '{"X=Y":"v"}', r'{"bad\nkey":"v"}', '{"broken":}', r'{"X":"\u0000"}', r'{"X":"\udfff"}'):
            with self.subTest(data=invalid), self.assertRaises(ValueError):
                runner.settings({**PARAMS, "DART_DEFINES": invalid})

    def test_nested_project_tests_receive_file_and_inline_defines_independently(self):
        project = self.project / "apps/mobile"
        (project / "test").mkdir(parents=True)
        (project / "pubspec.yaml").write_text("name: nested\n")
        file_path = project / "public config.env"
        file_path.write_text("Empty=from file\n")
        file_arg = f"--dart-define-from-file={file_path}"
        for name, defines, expected in (("", {}, []), ("", JOB_DEFINES, EXPECTED_DEFINES),
                                       (file_path.name, {}, [file_arg]),
                                       (file_path.name, JOB_DEFINES, [file_arg, *EXPECTED_DEFINES])):
            env = {"FLUTTER_PROJECT_DIR": "apps/mobile", "DART_DEFINE_FILE": name, "DART_DEFINES": json.dumps(defines)}
            with self.subTest(file=name, defines=defines), patch.dict(os.environ, env), patch.object(runner, "run") as command:
                runner.main(["quality", "--project", str(self.project)])
                self.assertEqual(command.call_args.args, (["flutter", "test", "--no-pub", *expected], project))

    def test_define_file_validation_confines_regular_files_to_selected_project(self):
        project = self.project / "mobile"
        project.mkdir()
        (project / "pubspec.yaml").write_text("name: nested\n")
        (self.project / ".env").write_text("Outer=value\n")
        (project / ".env").write_text("Inner=value\n")
        (project / "linked.env").symlink_to(project / ".env")
        (project / "outside.env").symlink_to(self.project / ".env")
        (project / "loop.env").symlink_to("loop.env")
        (project / "folder").mkdir()
        with patch.dict(os.environ, FLUTTER_PROJECT_DIR="mobile", DART_DEFINE_FILE="linked.env"):
            runner.main(["validate", "--project", str(self.project)])
            self.assertEqual(runner.resolve_define_file(project, "linked.env"), project / ".env")
            for value in ("../.env", str(project / ".env"), "folder", "missing", "outside.env", "loop.env"):
                with self.subTest(value=value), patch.dict(os.environ, DART_DEFINE_FILE=value), self.assertRaisesRegex(ValueError, "DART_DEFINE_FILE"):
                    runner.main(["validate", "--project", str(self.project)])

    def test_native_patch_preserves_placeholders_and_supports_both_gradle_formats(self):
        for kotlin in (False, True):
            with self.subTest(kotlin=kotlin):
                if (self.project / "android").exists():
                    import shutil
                    shutil.rmtree(self.project / "android")
                script = self.android(kotlin)
                manifests = {p: p.read_bytes() for p in (self.project / "android/app/src").glob("*/AndroidManifest.xml")}
                runner.prepare_android(self.project)
                self.assertIn("scripts/android/override.gradle", script.read_text())
                self.assertIn("apply(from" if kotlin else "apply from:", script.read_text())
                for manifest, original in manifests.items():
                    self.assertEqual(manifest.read_bytes(), original)
                with self.assertRaises(ValueError):
                    runner.prepare_android(self.project)

    def test_web_build_preserves_source_names_and_passes_literal_defines_without_ci_files(self):
        self.web()
        file_path = self.project / ".env"
        file_path.write_text("Empty=from file\n")
        calls = []
        def fake_run(args, project, **kwargs):
            calls.append(args)
            if args[:3] == ["flutter", "build", "web"]:
                import shutil
                target = project / "build/web"
                shutil.copytree(project / "web", target)
                (target / "main.dart.js").write_text("compiled fixture")
            return subprocess.CompletedProcess(args, 0)
        with patch.object(runner, "run", side_effect=fake_run):
            runner.build(self.project, "web", dict(self.values, DART_DEFINE_FILE=file_path.name))
        artifact = self.project / "build/ci/debug/web/app.zip"
        with zipfile.ZipFile(artifact) as archive:
            self.assertEqual(archive.read("manifest.json"), (self.project / "web/manifest.json").read_bytes())
            self.assertEqual(json.loads(archive.read("manifest.json"))["name"], "Original")
            self.assertIn("<title>Original</title>", archive.read("index.html").decode())
        self.assertEqual([arg for arg in calls[-1] if arg.startswith("--dart-define")],
                         [f"--dart-define-from-file={file_path}", *EXPECTED_DEFINES])
        self.assertIn("--build-number=127", calls[-1])
        metadata = json.loads((artifact.parent / "BUILD.json").read_text())
        self.assertEqual((metadata["app_version"], metadata["build_number"]), ("1.2.3", "127"))
        self.assertEqual((artifact.parent / "SUCCESS").read_text(), "debug web\n")
        self.assertFalse((self.project / "ci").exists())
        self.assertFalse((self.project / "Jenkinsfile").exists())
        self.assertEqual((self.project / "lib/main.dart").read_text(), "void main() {}\n")

    def test_stale_web_artifact_cannot_satisfy_noop_build(self):
        self.web()
        output = self.project / "build/ci/debug/web"
        output.mkdir(parents=True)
        (output / "SUCCESS").write_text("old")
        stale = self.project / "build/web"
        stale.mkdir()
        (stale / "main.dart.js").write_text("old")
        with patch.object(runner, "run"), self.assertRaises(ValueError):
            runner.build(self.project, "web", self.values)
        self.assertFalse((output / "SUCCESS").exists())
        self.assertFalse(stale.exists())

    def test_aab_manifest_checks_id_and_preserves_native_label(self):
        artifact = self.project / "bundle.aab"
        for label in ("Native App", "@string/application_label"):
            bundle(artifact, PARAMS["ANDROID_APPLICATION_ID"], label)
            runner.verify_android(artifact, self.values, self.project)
        bundle(artifact, PARAMS["ANDROID_APPLICATION_ID"] + ".suffix", "Native App")
        with self.assertRaises(ValueError):
            runner.verify_android(artifact, self.values, self.project)
        with self.assertRaises(ValueError):
            runner.proto_fields(b"\x0a\xff")

    def test_aab_versions_include_compiled_decimal_and_hexadecimal_values(self):
        artifact = self.project / "bundle.aab"
        for code in (127, ("hex", 127), "127"):
            bundle(artifact, PARAMS["ANDROID_APPLICATION_ID"], "Native App", code, ("string", "1.2.3"))
            actual = runner.verify_android(artifact, self.values, self.project)
            self.assertEqual(actual, dict(app_version="1.2.3", build_number="127", application_id=PARAMS["ANDROID_APPLICATION_ID"]))
        for code, name in ((126, "1.2.3"), (127, "1.2.2"), (None, "1.2.3"), (127, None), ("@integer/build", "1.2.3")):
            bundle(artifact, PARAMS["ANDROID_APPLICATION_ID"], "Native App", code, name)
            with self.subTest(code=code, name=name), self.assertRaises(ValueError):
                runner.verify_android(artifact, self.values, self.project)

    def test_apk_verifier_checks_application_id_and_version(self):
        sdk = self.project / "sdk"
        aapt = sdk / "build-tools/36.0.0/aapt"
        aapt.parent.mkdir(parents=True)
        aapt.write_text("tool fixture")
        artifact = self.project / "app.apk"
        artifact.write_bytes(b"fixture")
        good = f"package: name='{PARAMS['ANDROID_APPLICATION_ID']}' versionCode='127' versionName='1.2.3'\napplication-label:'Native App'\nlaunchable-activity: name='com.original.MainActivity' label='Activity label' icon=''\n"
        with patch.dict(os.environ, {"ANDROID_SDK_ROOT": str(sdk)}):
            with patch.object(runner, "run", return_value=subprocess.CompletedProcess([], 0, stdout=good)):
                actual = runner.verify_android(artifact, self.values, self.project)
                self.assertEqual((actual["app_version"], actual["build_number"]), ("1.2.3", "127"))
            for bad in (good.replace(PARAMS["ANDROID_APPLICATION_ID"], "com.wrong.app"),
                        good.replace("versionCode='127'", "versionCode='126'"),
                        good.replace("versionName='1.2.3'", "versionName='1.2.2'"),
                        good.replace("versionCode='127' ", ""),
                        good.replace(" versionName='1.2.3'", "")):
                with patch.object(runner, "run", return_value=subprocess.CompletedProcess([], 0, stdout=bad)), self.assertRaises(ValueError):
                    runner.verify_android(artifact, self.values, self.project)

    def test_android_release_uses_existing_flavor_and_verifies_new_bundle(self):
        self.android()
        values = dict(self.values, BUILD_MODE="release", ANDROID_FLAVOR="staging", ANDROID_ARTIFACT_TYPE="aab")
        calls = []
        def fake_run(args, project, **kwargs):
            calls.append(args)
            if args[:3] == ["flutter", "build", "appbundle"]:
                bundle(project / "build/app/outputs/bundle/stagingRelease/app-staging-release.aab", values["ANDROID_APPLICATION_ID"], "Native App")
            return subprocess.CompletedProcess(args, 0)
        with patch.dict(os.environ, {"ANDROID_RELEASE_SIGNING": "project"}), patch.object(runner, "run", side_effect=fake_run):
            runner.build(self.project, "android", values)
        self.assertIn("--release", calls[-1])
        self.assertIn("--build-number=127", calls[-1])
        self.assertEqual(calls[-1][calls[-1].index("--flavor") + 1], "staging")
        artifact = self.project / "build/ci/release/android/app.aab"
        self.assertTrue(artifact.is_file())
        metadata = json.loads(artifact.with_name("BUILD.json").read_text())
        self.assertEqual(metadata["verified"]["build_number"], "127")
        self.assertEqual(metadata["verified"]["app_version"], "1.2.3")
        self.assertEqual(metadata["verified"]["signature"]["status"], "verified")
        self.assertEqual(metadata["artifact_sha256"], hashlib.sha256(artifact.read_bytes()).hexdigest())
        self.assertFalse((self.project / "ci").exists())

    def check_selected_android_artifact(self, mode, artifact_type):
        self.android()
        file_path = self.project / "public config.json"
        file_path.write_text('{"Empty": "from file"}')
        values = dict(self.values, BUILD_MODE=mode, ANDROID_ARTIFACT_TYPE=artifact_type, ANDROID_FLAVOR="staging",
                      DART_DEFINE_FILE=file_path.name)
        calls = []
        def fake_run(args, project, **kwargs):
            calls.append(args)
            if args[:2] == ["flutter", "build"]:
                target = project / ("build/app/outputs/flutter-apk/app-staging-release.apk" if artifact_type == "apk" else "build/app/outputs/bundle/stagingDebug/app-staging-debug.aab")
                target.parent.mkdir(parents=True)
                target.write_bytes(b"fixture")
            return subprocess.CompletedProcess(args, 0)
        with patch.dict(os.environ, {"ANDROID_RELEASE_SIGNING": "project"}), patch.object(runner, "run", side_effect=fake_run), patch.object(runner, "verify_android", return_value={"app_version": "1.2.3", "build_number": "127", "application_id": values["ANDROID_APPLICATION_ID"]}) as verify:
            runner.build(self.project, "android", values)
        builds = [c for c in calls if c[:2] == ["flutter", "build"]]
        self.assertEqual(len(builds), 1)
        self.assertEqual(builds[0][2], "apk" if artifact_type == "apk" else "appbundle")
        self.assertIn("--" + mode, builds[0])
        self.assertEqual([arg for arg in builds[0] if arg.startswith("--dart-define")],
                         [f"--dart-define-from-file={file_path}", *EXPECTED_DEFINES])
        self.assertEqual(builds[0][builds[0].index("--flavor") + 1], "staging")
        verify.assert_called_once()
        self.assertEqual(verify.call_args.args[0].suffix, "." + artifact_type)
        output = self.project / f"build/ci/{mode}/android"
        self.assertEqual({p.name for p in output.iterdir()}, {"app." + artifact_type, "SUCCESS", "BUILD.json"})

    def test_release_apk_selection(self):
        self.check_selected_android_artifact("release", "apk")

    def test_debug_aab_selection(self):
        self.check_selected_android_artifact("debug", "aab")

    def test_final_version_mismatch_prevents_signature_copy_and_success(self):
        self.android()
        values = dict(self.values, BUILD_MODE="release", ANDROID_ARTIFACT_TYPE="aab")
        def fake_run(args, project, **kwargs):
            if args[:3] == ["flutter", "build", "appbundle"]:
                bundle(project / "build/app/outputs/bundle/release/app-release.aab", values["ANDROID_APPLICATION_ID"], "Native App", 126)
            return subprocess.CompletedProcess(args, 0)
        with patch.dict(os.environ, ANDROID_RELEASE_SIGNING="project"), patch.object(runner, "run", side_effect=fake_run):
            with self.assertRaisesRegex(ValueError, "versionCode/versionName"):
                runner.build(self.project, "android", values)
        self.signature.assert_not_called()
        output = self.project / "build/ci/release/android"
        self.assertFalse((output / "SUCCESS").exists())
        self.assertFalse((output / "BUILD.json").exists())
        self.assertFalse((output / "app.aab").exists())

    def test_failed_android_signature_never_copies_or_marks_success(self):
        self.android()
        values = dict(self.values, BUILD_MODE="release", ANDROID_ARTIFACT_TYPE="aab")
        def fake_run(args, project, **kwargs):
            if args[:3] == ["flutter", "build", "appbundle"]:
                bundle(project / "build/app/outputs/bundle/release/app-release.aab", values["ANDROID_APPLICATION_ID"], "Native App")
            return subprocess.CompletedProcess(args, 0)
        with patch.dict(os.environ, ANDROID_RELEASE_SIGNING="project"), patch.object(runner, "run", side_effect=fake_run):
            self.signature.side_effect = ValueError("Artifact is unsigned or signer does not match selected keystore")
            with self.assertRaisesRegex(ValueError, "unsigned"):
                runner.build(self.project, "android", values)
        output = self.project / "build/ci/release/android"
        self.assertFalse((output / "SUCCESS").exists())
        self.assertFalse((output / "BUILD.json").exists())
        self.assertFalse((output / "app.aab").exists())

    def test_artifact_type_defaults_and_invalid_values(self):
        self.assertEqual(runner.settings(PARAMS)["ANDROID_ARTIFACT_TYPE"], "apk")
        self.assertEqual(runner.settings({**PARAMS, "BUILD_MODE": "release"})["ANDROID_ARTIFACT_TYPE"], "aab")
        for value in ("", "APK", "ipa", "apk,aab", "../apk"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                runner.settings({**PARAMS, "ANDROID_ARTIFACT_TYPE": value})

    def test_release_requires_explicit_signing_and_all_bindings_before_edits(self):
        values = dict(self.values, BUILD_MODE="release")
        with self.assertRaises(ValueError):
            runner.validate_android_signing(values, {})
        runner.validate_android_signing(values, {"ANDROID_RELEASE_SIGNING": "project"})
        for values_env in ({"ANDROID_RELEASE_SIGNING": "jenkins"}, {"ANDROID_RELEASE_SIGNING": "unsupported"}):
            with self.assertRaises(ValueError):
                runner.validate_android_signing(values, values_env)
        keystore = self.project / "signing.jks"
        keystore.write_bytes(b"fixture")
        bindings = dict(ANDROID_RELEASE_SIGNING="jenkins", ANDROID_KEYSTORE_FILE=str(keystore), ANDROID_STORE_PASSWORD="secret", ANDROID_KEY_ALIAS="upload", ANDROID_KEY_PASSWORD="secret")
        runner.validate_android_signing(values, bindings)
        for key in ("ANDROID_KEYSTORE_FILE", "ANDROID_STORE_PASSWORD", "ANDROID_KEY_ALIAS", "ANDROID_KEY_PASSWORD"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                runner.validate_android_signing(values, {k: v for k, v in bindings.items() if k != key})

    def test_quality_runs_from_unmodified_app_and_failure_propagates(self):
        (self.project / "test").mkdir()
        with patch.object(runner, "run") as command:
            runner.quality(self.project, self.values["DART_DEFINES"])
        self.assertEqual([call.args[0][:2] for call in command.call_args_list], [["flutter", "pub"], ["dart", "format"], ["flutter", "analyze"], ["flutter", "test"]])
        self.assertEqual(command.call_args.args[0][3:], EXPECTED_DEFINES)
        with patch.object(runner, "run", side_effect=subprocess.CalledProcessError(1, ["flutter", "analyze"])), self.assertRaises(subprocess.CalledProcessError):
            runner.quality(self.project, self.values["DART_DEFINES"])

    def test_pubget_does_not_receive_signing_credentials(self):
        self.web()
        captured = []
        def stop_after_pubget(args, project, **kwargs):
            captured.append(kwargs["env"])
            raise ValueError("stop before build")
        secret_env = dict(IOS_P12_PASSWORD="private-ios", ANDROID_STORE_PASSWORD="private-android", ANDROID_KEYSTORE_FILE="private-file")
        with patch.dict(os.environ, secret_env), patch.object(runner, "run", side_effect=stop_after_pubget), self.assertRaises(ValueError):
            runner.build(self.project, "web", self.values)
        self.assertNotIn("DART_DEFINES", captured[0])
        for key in secret_env:
            self.assertNotIn(key, captured[0])

    def test_cli_build_prepares_dependencies_unless_checkout_is_prepared(self):
        args = ["build", "--project", str(self.project), "--platform", "web"]
        # The standalone platform flag is enough even with no PLATFORM or native IDs.
        env = {"BUILD_MODE": "debug", "CI_APP_BUILD_NUMBER": "127"}
        for option, first_command in (([], ["flutter", "pub", "get"]),
                                      (["--no-pub"], ["flutter", "build", "web"])):
            with patch.dict(os.environ, env, clear=True), patch.object(runner, "run", side_effect=RuntimeError) as command:
                with self.assertRaises(RuntimeError):
                    runner.main(args + option)
                self.assertEqual(command.call_args.args[0][:3], first_command)

    def test_paths_cannot_target_central_or_escape_project(self):
        with self.assertRaises(ValueError):
            runner.project_path(str(runner.CENTRAL))
        with self.assertRaises(ValueError):
            runner.project_path("relative/app")
        with self.assertRaises(ValueError):
            runner.inside(self.project, "../outside")
        self.assertEqual(runner.project_path(str(self.project)), self.project.resolve())


if __name__ == "__main__":
    unittest.main()
