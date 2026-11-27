"""Verify mounts and bindings passed to the real launcher using fixture files."""
import os
import unittest

if __package__:
    from .test_pipeline import WorkerFixture, shell_path
else:
    from test_pipeline import WorkerFixture, shell_path


class CredentialMountTests(WorkerFixture):
    def setUp(self):
        super().setUp()
        self.credentials = self.root / "Flutter CI@tmp/secretFiles"
        self.credentials.mkdir(parents=True)
        self.files = {}
        for key, name in (("ANDROID_KEYSTORE_FILE", "release, key.jks"),
                          ("FIREBASE_CREDENTIALS_FILE", "firebase, service.json"),
                          ("GOOGLE_PLAY_CREDENTIALS_FILE", "google, service.json")):
            path = self.credentials / name
            path.write_text("DUMMY TEST CREDENTIAL", encoding="utf-8")
            self.files[key] = path
            self.env[key] = shell_path(path)
        self.env.update(BUILD_MODE="release", ANDROID_RELEASE_SIGNING="jenkins",
                        ANDROID_UPLOAD_DESTINATION="firebase")

    def assert_mounts(self, args, runner, action, selected=None):
        tools = self.env["CI_ROOT"]
        app = self.env["WORKSPACE"] + "/app"
        expected = [["type=bind", "source=" + tools, "target=" + tools, "readonly"]]
        if runner == "build":
            app_mount = ["type=bind", "source=" + app, "target=" + app]
            if action == "validate":
                app_mount.append("readonly")
            expected.append(app_mount)
        elif action in ("verify", "upload"):
            expected += [["type=bind", "source=" + app, "target=" + app, "readonly"]]
        if selected:
            expected += [["type=bind", "source=" + selected, "target=" + selected, "readonly"]]
        self.assertEqual(self.mounts(args), expected)
        self.assertNotIn("--volumes-from", args)
        self.assertNotIn(self.env["WORKSPACE"] + ":" + self.env["WORKSPACE"], args)

    def test_mounts_only_selected_file_readonly(self):
        for runner, action, destination, selected in (
            ("build", "build", "none", "ANDROID_KEYSTORE_FILE"),
            ("upload", "upload", "firebase", "FIREBASE_CREDENTIALS_FILE"),
            ("upload", "upload", "google", "GOOGLE_PLAY_CREDENTIALS_FILE"),
        ):
            with self.subTest(selected=selected):
                result, args = self.launch(runner, action, "android", ANDROID_UPLOAD_DESTINATION=destination)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assert_mounts(args, runner, action, self.env[selected])
                self.assertNotIn("secretFiles", result.stderr)
                self.assertNotIn("DUMMY TEST CREDENTIAL", result.stdout + result.stderr)
                for other in self.files:
                    if other != selected:
                        self.assertNotIn(other, args)
                        self.assertNotIn(self.env[other], result.stdout)

    def test_noncredential_steps_have_only_the_mounts_they_use(self):
        for runner, action, platform, overrides in (
                ("build", "validate", None, {}), ("build", "quality", None, {}),
                ("build", "build", "android", {"BUILD_MODE": "debug"}),
                ("build", "build", "web", {}), ("build", "build", "android", {"ANDROID_RELEASE_SIGNING": "project"}),
                ("upload", "validate", None, {}), ("upload", "prepare", None, {}),
                ("upload", "verify", "android", {}),
                ("upload", "upload", "android", {"ANDROID_UPLOAD_DESTINATION": "none"})):
            with self.subTest(runner=runner, action=action, platform=platform):
                result, args = self.launch(runner, action, platform, **overrides)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assert_mounts(args, runner, action)
                for key in (*self.files, "ANDROID_STORE_PASSWORD", "ANDROID_KEY_PASSWORD", "ANDROID_KEY_ALIAS"):
                    self.assertNotIn(key, args)
                if action == "prepare":
                    self.assertEqual(args[args.index("-w") + 1], self.env["CI_ROOT"] + "/scripts/upload")
                    self.assertEqual(args[-1], "bundle check || bundle install")

    def test_invalid_credential_fails_before_launch(self):
        for runner, action, key, destination in (("build", "build", "ANDROID_KEYSTORE_FILE", "none"),
                                                ("upload", "upload", "FIREBASE_CREDENTIALS_FILE", "firebase"),
                                                ("upload", "upload", "GOOGLE_PLAY_CREDENTIALS_FILE", "google")):
            for bad in ("", "relative.json", shell_path(self.root / "missing"), shell_path(self.credentials)):
                with self.subTest(key=key, path=bad):
                    result, args = self.launch(runner, action, "android", ANDROID_UPLOAD_DESTINATION=destination,
                                               **{key: bad})
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(args, [])

    def test_docker_failure_propagates(self):
        for runner, action in (("build", "build"), ("upload", "upload"), ("upload", "prepare")):
            result, _ = self.launch(runner, action, "android", DOCKER_EXIT_CODE="42")
            self.assertEqual(result.returncode, 42)

    @unittest.skipIf(os.name == "nt", "Windows filenames cannot contain double quotes")
    def test_quote_in_credential_filename_uses_valid_mount_csv(self):
        path = self.credentials / 'key,"quoted".jks'
        path.write_text("DUMMY", encoding="utf-8")
        result, args = self.launch("build", "build", "android", ANDROID_KEYSTORE_FILE=shell_path(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_mounts(args, "build", "build", shell_path(path))


if __name__ == "__main__":
    unittest.main()
