#!/usr/bin/env python3
"""Portable iOS contracts. Build commands are stubbed; these do not replace Xcode validation."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
spec = importlib.util.spec_from_file_location("ios_build", REPO / "scripts/build-ios.py")
ios = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ios)

class IOSBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        (self.root / "pubspec.yaml").write_text("name: fixture\nversion: 1.2.3+1\n")
        (self.root / "ios/Runner.xcodeproj").mkdir(parents=True)
        self.settings = {"DART_DEFINES": '{"ChosenTitle":"A title defined by the job","other":"a=b, c"}',
                         "IOS_BUNDLE_ID": "com.acme.contract"}
        self.signing = {"team_id": "ABCDE12345", "export_method": "release-testing", "signing_style": "manual",
                        "provisioning_profile": "Contract Profile", "code_sign_identity": "Apple Distribution", "release_signing": "existing-keychain"}
        self.commands = []
        self.export = True
        self.wrong_id = False
        self.wrong_number = False
        self.wrong_version = False
        self.signature_failure = False
        self.signature_details = "TeamIdentifier=ABCDE12345\nAuthority=Apple Distribution: Contract\n"
        self.addCleanup(self.temp.cleanup)

    def app(self, destination, simulator):
        destination.mkdir(parents=True, exist_ok=True)
        info = {"CFBundleIdentifier": "com.wrong.app" if self.wrong_id else self.settings["IOS_BUNDLE_ID"],
                "CFBundleDisplayName": "Native Name", "CFBundleExecutable": "Runner",
                "CFBundleSupportedPlatforms": ["iPhoneSimulator" if simulator else "iPhoneOS"],
                "CFBundleVersion": "126" if self.wrong_number else "127",
                "CFBundleShortVersionString": "1.2.2" if self.wrong_version else "1.2.3"}
        (destination / "Info.plist").write_bytes(plistlib.dumps(info))
        (destination / "Runner").write_bytes(b"fake test executable")

    def fake_run(self, args, **kwargs):
        args = [str(a) for a in args]
        self.commands.append(args)
        if args[0] == "codesign":
            if "--verify" in args and self.signature_failure:
                raise subprocess.CalledProcessError(1, args, stderr="signature tampered")
            return subprocess.CompletedProcess(args, 0, stdout="", stderr=self.signature_details if "-d" in args else "")
        if args[:3] == ["flutter", "build", "ios"]:
            self.app(self.root / "build/ios/iphonesimulator/Runner.app", True)
        if args[:3] == ["flutter", "build", "ipa"] and self.export:
            app = self.root / "fixture/Payload/Runner.app"
            self.app(app, False)
            output = self.root / "build/ios/ipa"
            output.mkdir(parents=True)
            with zipfile.ZipFile(output / "result.ipa", "w") as archive:
                for p in app.iterdir():
                    archive.write(p, "Payload/Runner.app/" + p.name)
        if args[:3] == ["ditto", "-x", "-k"]:
            with zipfile.ZipFile(args[3]) as archive:
                archive.extractall(args[4])
        elif args[:3] == ["ditto", "-c", "-k"]:
            Path(args[-1]).write_bytes(b"simulator zip fixture")

    def build(self, mode):
        env = {**self.settings, "BUILD_MODE": mode, "CI_APP_BUILD_NUMBER": "127",
               "IOS_TEAM_ID": self.signing["team_id"], "IOS_EXPORT_METHOD": self.signing["export_method"],
               "IOS_SIGNING_STYLE": self.signing["signing_style"], "IOS_PROFILE_NAME": self.signing["provisioning_profile"],
               "IOS_CODE_SIGN_IDENTITY": self.signing["code_sign_identity"], "IOS_RELEASE_SIGNING": self.signing["release_signing"]}
        with patch.object(ios.sys, "platform", "darwin"), \
             patch.object(ios, "run", side_effect=self.fake_run), patch.dict(os.environ, env, clear=True):
            ios.build(self.root)

    def test_debug_and_release_use_job_defines_and_preserve_native_name(self):
        file_path = self.root / "public config.env"
        file_path.write_text("other=file value\n")
        self.settings["DART_DEFINE_FILE"] = file_path.name
        for mode in ("debug", "release"):
            with self.subTest(mode=mode):
                self.build(mode)
                ext = "zip" if mode == "debug" else "ipa"
                self.assertTrue((self.root / f"build/ci/{mode}/ios/app.{ext}").is_file())
                marker = self.root / f"build/ci/{mode}/ios/SUCCESS"
                self.assertEqual(marker.read_text(), f"{mode} ios\n")
                command = next(c for c in reversed(self.commands) if c[:2] == ["flutter", "build"])
                self.assertEqual([arg for arg in command if arg.startswith("--dart-define")],
                                 [f"--dart-define-from-file={file_path}", "--dart-define=ChosenTitle=A title defined by the job",
                                  "--dart-define=other=a=b, c"])
                self.assertIn("--build-number=127", command)
                metadata = json.loads((marker.parent / "BUILD.json").read_text())
                self.assertEqual(str(metadata["build_number"]), "127")
                self.assertEqual(metadata["app_version"], "1.2.3")
                self.assertEqual(metadata["verified"]["application_id"], "com.acme.contract")
                self.assertEqual(metadata["verified"]["app_version"], "1.2.3")
                self.assertEqual(metadata["verified"]["build_number"], "127")
                status = "unsigned-simulator" if mode == "debug" else "verified"
                self.assertEqual(metadata["verified"]["signature"]["status"], status)
                if mode == "release":
                    verify_command = next(c for c in reversed(self.commands) if c[0] == "codesign" and "--verify" in c)
                    self.assertIn("-R=anchor apple generic", verify_command)
                    self.assertTrue(metadata["verified"]["signature"]["apple_anchor_required"])
                self.assertEqual(metadata["artifact_sha256"], hashlib.sha256((marker.parent / f"app.{ext}").read_bytes()).hexdigest())
                self.assertNotIn("--flavor", command)

    def test_existing_scheme_passed_to_flutter(self):
        with patch.object(ios.sys, "platform", "darwin"), patch.object(ios, "run", side_effect=self.fake_run), patch.dict(os.environ, {**self.settings, "BUILD_MODE": "debug", "CI_APP_BUILD_NUMBER": "127", "IOS_SCHEME": "preview"}, clear=True):
            ios.build(self.root)
        command = next(c for c in self.commands if c[:2] == ["flutter", "build"])
        self.assertEqual(command[command.index("--flavor") + 1], "preview")

    def test_release_signing_parameters_are_required(self):
        base = {"IOS_BUNDLE_ID": "com.example.123preview", "IOS_RELEASE_SIGNING": "existing-keychain", "IOS_TEAM_ID": "ABCDE12345", "IOS_EXPORT_METHOD": "release-testing", "IOS_SIGNING_STYLE": "manual", "IOS_PROFILE_NAME": "Preview", "IOS_CODE_SIGN_IDENTITY": "Apple Distribution"}
        with patch.dict(os.environ, base, clear=True):
            values, signing = ios.settings(True)
            self.assertEqual(signing["provisioning_profile"], "Preview")
            self.assertEqual(values["IOS_BUNDLE_ID"], "com.example.123preview")
        for key in ("IOS_TEAM_ID", "IOS_EXPORT_METHOD", "IOS_SIGNING_STYLE", "IOS_PROFILE_NAME", "IOS_CODE_SIGN_IDENTITY"):
            with self.subTest(key=key), patch.dict(os.environ, {**base, key: ""}, clear=True):
                with self.assertRaises(ValueError):
                    ios.settings(True)

    def test_stale_ipa_cannot_hide_export_failure(self):
        output = self.root / "build/ios/ipa"
        output.mkdir(parents=True)
        (output / "old.ipa").write_bytes(b"stale")
        self.export = False
        with self.assertRaisesRegex(ValueError, "missing or ambiguous"):
            self.build("release")
        self.assertFalse((self.root / "build/ci/release/ios/app.ipa").exists())

    def test_wrong_identity_fails(self):
        self.wrong_id = True
        with self.assertRaisesRegex(ValueError, "bundle ID"):
            self.build("debug")

    def test_wrong_build_number_fails(self):
        self.wrong_number = True
        for mode in ("debug", "release"):
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, "CFBundleVersion"):
                self.build(mode)
            self.assertFalse((self.root / f"build/ci/{mode}/ios/SUCCESS").exists())

    def test_wrong_source_version_fails(self):
        self.wrong_version = True
        for mode in ("debug", "release"):
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, "CFBundleShortVersionString"):
                self.build(mode)
            self.assertFalse((self.root / f"build/ci/{mode}/ios/SUCCESS").exists())
            self.assertFalse((self.root / f"build/ci/{mode}/ios/BUILD.json").exists())

    def test_release_signature_rejects_wrong_team_missing_team_and_adhoc(self):
        for details in ("TeamIdentifier=WRONG12345\n", "Authority=Apple Distribution\n", "Signature=adhoc\nTeamIdentifier=ABCDE12345\n"):
            self.signature_details = details
            with self.subTest(details=details), self.assertRaisesRegex(ValueError, "configured Apple team"):
                self.build("release")
            output = self.root / "build/ci/release/ios"
            self.assertFalse((output / "SUCCESS").exists())
            self.assertFalse((output / "BUILD.json").exists())
            self.assertFalse((output / "app.ipa").exists())

    def test_release_signature_failure_is_sanitized(self):
        self.signature_failure = True
        with self.assertRaisesRegex(ValueError, "signature verification failed") as caught:
            self.build("release")
        self.assertNotIn("signature tampered", str(caught.exception))
        self.assertFalse((self.root / "build/ci/release/ios/SUCCESS").exists())
        self.assertFalse((self.root / "build/ci/release/ios/BUILD.json").exists())

    def test_missing_reserved_number_fails_before_tool_execution(self):
        with patch.object(ios.sys, "platform", "darwin"), patch.object(ios, "run") as run, patch.dict(os.environ, {"BUILD_MODE": "debug"}, clear=True):
            with self.assertRaisesRegex(ValueError, "CI_APP_BUILD_NUMBER"):
                ios.build(self.root)
            run.assert_not_called()

    def test_non_mac_rejected(self):
        with patch.object(ios.sys, "platform", "linux"):
            with self.assertRaisesRegex(ValueError, "native macOS"):
                with patch.dict(os.environ, {"BUILD_MODE": "debug"}, clear=True):
                    ios.build(self.root)

    def test_missing_jenkins_bindings_fail(self):
        self.signing["release_signing"] = "jenkins"
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "all three credential bindings"):
                with ios.signing_session(self.signing, self.settings["IOS_BUNDLE_ID"]):
                    self.fail("Missing signing credentials accepted")

    def test_security_errors_redacted(self):
        result = subprocess.CompletedProcess([], 1, stdout=b"secret", stderr=b"password")
        with patch.object(ios.subprocess, "run", return_value=result):
            with self.assertRaises(ValueError) as error:
                ios.quiet(["security", "import", "private-secret"])
            self.assertNotIn("private-secret", str(error.exception))
            self.assertNotIn("password", str(error.exception))


    @unittest.skipIf(os.name == "nt", "keychain lock uses POSIX fcntl")
    def test_temporary_signing_cleanup_after_build_failure(self):
        profile = self.root / "input.mobileprovision"
        profile.write_bytes(b"profile fixture")
        keychains = []
        commands = []
        def security(args, **kwargs):
            args = [str(x) for x in args]
            commands.append(args)
            if args[1] == "cms":
                return plistlib.dumps({"TeamIdentifier": ["ABCDE12345"], "Name": "Contract Profile",
                    "UUID": "ABCD-1234", "Entitlements": {"application-identifier": "ABCDE12345.com.acme.contract"}})
            if args[1] == "list-keychains" and "-s" not in args:
                return b'"/old.keychain"'
            if args[1] == "create-keychain":
                Path(args[-1]).touch()
                keychains.append(Path(args[-1]))
            if args[1] == "delete-keychain":
                Path(args[-1]).unlink()
            return b""
        self.signing["release_signing"] = "jenkins"
        bindings = {"IOS_P12_FILE": str(self.root / "certificate.p12"), "IOS_P12_PASSWORD": "test-fixture",
                    "IOS_PROFILE_FILE": str(profile)}
        with patch.object(ios.Path, "home", return_value=self.root), patch.object(ios, "quiet", side_effect=security), patch.dict(os.environ, bindings, clear=True):
            with self.assertRaisesRegex(RuntimeError, "build failed"):
                with ios.signing_session(self.signing, self.settings["IOS_BUNDLE_ID"]):
                    raise RuntimeError("build failed")
        self.assertTrue(keychains)
        self.assertFalse(any(p.exists() for p in keychains))
        self.assertFalse(list((self.root / "Library").rglob("*.mobileprovision")))
        restored = [c for c in commands if c[1] == "list-keychains" and "-s" in c][-1]
        self.assertEqual(restored[-1], "/old.keychain")
        self.assertEqual(len(restored), 6)

    def test_settings_come_only_from_jenkins_environment(self):
        env = {"IOS_BUNDLE_ID": "com.example.preview"}
        with patch.dict(os.environ, env, clear=True):
            values, signing = ios.settings(False)
            self.assertEqual(values, {**env, "DART_DEFINES": {}, "DART_DEFINE_FILE": ""})
            with self.assertRaisesRegex(ValueError, "IOS_RELEASE_SIGNING"):
                ios.settings(True)

    def test_invalid_identity_and_defines_rejected(self):
        base = {"IOS_BUNDLE_ID": "com.example.preview"}
        for key, value in (("DART_DEFINES", "not json"), ("IOS_BUNDLE_ID", "com.*")):
            with self.subTest(key=key), patch.dict(os.environ, {**base, key: value}, clear=True):
                with self.assertRaises(ValueError):
                    ios.settings(False)

    def test_credentials_removed_from_app_commands(self):
        bindings = {"BUILD_MODE": "debug", "CI_APP_BUILD_NUMBER": "127", "IOS_P12_PASSWORD": "secret", "IOS_P12_FILE": "secret.p12", "IOS_PROFILE_FILE": "profile"}
        calls = []
        def run(args, **kwargs):
            calls.append(([str(a) for a in args], kwargs))
            return self.fake_run(args, **kwargs)
        with patch.object(ios.sys, "platform", "darwin"), patch.object(ios, "run", side_effect=run), patch.dict(os.environ, {**self.settings, **bindings}, clear=True):
            ios.build(self.root)
        for args, kwargs in calls:
            if args[0] in ("bundle", "flutter"):
                self.assertFalse(set(bindings).intersection(kwargs["env"]) - {"BUILD_MODE", "CI_APP_BUILD_NUMBER"})
                self.assertNotIn("DART_DEFINES", kwargs["env"])
                self.assertEqual(Path(kwargs["env"]["BUNDLE_GEMFILE"]), REPO / "scripts/ios/Gemfile")
                self.assertTrue(Path(kwargs["env"]["BUNDLE_GEMFILE"]).is_file())
            if args[0] == "bundle":
                self.assertEqual(Path(args[3]), REPO / "scripts/ios/prepare.rb")
                self.assertTrue(Path(args[3]).is_file())

if __name__ == "__main__":
    unittest.main()
