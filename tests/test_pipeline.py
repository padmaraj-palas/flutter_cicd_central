"""Exercise the Linux worker entry point using an executable Docker stub."""
import csv
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
BASH = shutil.which("bash")
if not BASH and os.name == "nt":
    candidate = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/bin/bash.exe"
    if candidate.is_file():
        BASH = str(candidate)


def shell_path(path):
    value = path.resolve().as_posix()
    if os.name == "nt":
        value = "/" + value[0].lower() + value[2:]
    return value


@unittest.skipUnless(BASH, "The worker launcher requires Bash")
class WorkerFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="ci worker, fixtures ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.workspace = self.root / "Flutter CI"
        self.workspace.mkdir()
        defines = self.root / "defines.json"
        self.defined = '{\n  "customer": "a $HOME $(echo bad) = & <β>"\n}'
        defines.write_text(self.defined, encoding="utf-8")
        docker = self.root / "docker"
        docker.write_text(
            '#!/bin/sh\n'
            'if [ "${CI_RUNNER:-}" = build ]; then\n'
            '  test "$DART_DEFINES" = "$EXPECTED_DEFINES" || exit 57\n'
            '  test "$DART_DEFINE_FILE" = "config with spaces/settings.env" || exit 58\n'
            'fi\n'
            'printf "%s\\0" "$@"\n'
            'exit "${DOCKER_EXIT_CODE:-0}"\n', encoding="utf-8"
        )
        docker.chmod(0o755)
        self.env = dict(os.environ, PATH=str(self.root) + os.pathsep + os.environ["PATH"],
                        WORKSPACE=shell_path(self.workspace), CI_ROOT=shell_path(self.workspace / "ci-platform"),
                        FLUTTER_IMAGE="flutter-ci:1.0", MSYS_NO_PATHCONV="1",
                        CI_DART_DEFINES_INPUT=shell_path(defines), DART_DEFINES="ambient value",
                        EXPECTED_DEFINES=self.defined, DART_DEFINE_FILE="config with spaces/settings.env")
        for key in ("CI_ACTION", "CI_PLATFORM", "ANDROID_RELEASE_SIGNING", "ANDROID_UPLOAD_DESTINATION"):
            self.env.pop(key, None)

    def launch(self, runner, action=None, platform=None, **overrides):
        env = dict(self.env, CI_RUNNER=runner, **overrides)
        if action is not None:
            env["CI_ACTION"] = action
        if platform is not None:
            env["CI_PLATFORM"] = platform
        result = subprocess.run([BASH, "-x", shell_path(ROOT / "scripts/linux-worker.sh"), runner],
                                env=env, capture_output=True, text=True, timeout=10)
        args = result.stdout.rstrip("\0").split("\0") if result.stdout else []
        return result, args

    @staticmethod
    def mounts(args):
        return [next(csv.reader([args[i + 1]])) for i, arg in enumerate(args[:-1]) if arg == "--mount"]


class LinuxWrapperTests(WorkerFixture):
    def test_build_contract(self):
        for action, platform in (("validate", None), ("quality", ""), ("build", "web"), ("build", "android")):
            with self.subTest(action=action, platform=platform):
                result, args = self.launch("build", action, platform)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("DART_DEFINES", args)
                self.assertIn("DART_DEFINE_FILE", args)
                self.assertIn("ANDROID_ARTIFACT_TYPE", args)
                self.assertIn("PLATFORM", args)
                expected = ["python3", self.env["CI_ROOT"] + "/scripts/build.py",
                            action, "--project", self.env["WORKSPACE"] + "/app"]
                if platform:
                    expected += ["--platform", platform, "--no-pub"]
                self.assertEqual(args[args.index("python3"):], expected)

    def test_missing_or_unknown_action_fails_before_launch(self):
        for runner in ("build", "upload"):
            for action in (None, "unknown"):
                result, args = self.launch(runner, action)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(args, [])

    def test_upload_contract(self):
        for action, platform in (("validate", None), ("verify", "android"), ("upload", "android")):
            result, args = self.launch("upload", action, platform,
                                       UPLOAD_RELEASE_NOTES="Release $(echo DO_NOT_EXECUTE)")
            self.assertEqual(result.returncode, 0, result.stderr)
            expected = ["python3", self.env["CI_ROOT"] + "/scripts/upload.py", action]
            if platform:
                expected += ["--project", self.env["WORKSPACE"] + "/app", "--platform", platform]
            self.assertEqual(args[args.index("python3"):], expected)
            self.assertIn("BUNDLE_GEMFILE=" + self.env["CI_ROOT"] + "/scripts/upload/Gemfile", args)
            for key in ("UPLOAD_RELEASE_NOTES", "PLATFORM", "IOS_EXPORT_METHOD", "ANDROID_ARTIFACT_TYPE",
                        "ANDROID_UPLOAD_DESTINATION", "IOS_UPLOAD_DESTINATION", "WEB_UPLOAD_DESTINATION"):
                self.assertIn(key, args)
            self.assertNotIn("DO_NOT_EXECUTE", result.stdout + result.stderr)
            self.assertNotIn("docker run", result.stderr)


if __name__ == "__main__":
    unittest.main()
