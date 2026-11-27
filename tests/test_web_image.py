"""Web packaging contracts; Docker and registry traffic are stubbed."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import web_image
from upload_settings import DEFAULTS

IMAGE_ID = 'sha256:' + 'b' * 64
DIGEST = 'sha256:' + 'c' * 64


class WebImageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.project = self.root / "apps/My App"
        self.project.mkdir(parents=True)
        (self.project / "pubspec.yaml").write_text("name: fixture\n")
        folder = self.project / "build/ci/release/web"
        folder.mkdir(parents=True)
        (folder / "SUCCESS").write_text("release web\n")
        self.artifact = folder / "app.zip"
        self.receipt = folder / 'IMAGE.json'
        self.metadata = dict(reservation_token="11111111-1111-4111-8111-111111111111", platform='web', build_mode='release', app_commit='a' * 40, build_number='127')
        with zipfile.ZipFile(self.artifact, "w") as archive:
            archive.writestr("index.html", "<html>fixture</html>")
            archive.writestr("assets/asset.txt", "fixture asset")
        self.metadata.update(artifact_name="app.zip", artifact_sha256=hashlib.sha256(self.artifact.read_bytes()).hexdigest())
        self.artifact.with_name('BUILD.json').write_text(json.dumps(self.metadata))
        self.env = dict(DEFAULTS, CI_RESERVATION_TOKEN="11111111-1111-4111-8111-111111111111", PLATFORM="web", BUILD_MODE="release",
                        WEB_UPLOAD_DESTINATION="acr", ACR_LOGIN_SERVER="example.azurecr.io",
                        ACR_CREDENTIALS_ID="acr-push", WEB_IMAGE_REPOSITORY="team/web-app", WEB_IMAGE_TAG="",
                        APP_COMMIT="a" * 40, WEB_BUILD_NUMBER='127', BUILD_NUMBER="17",
                        CI_APP_REPOSITORY='https://example.test/app.git', FLUTTER_PROJECT_DIR="apps/My App",
                        JOB_NAME='web-staging', BUILD_URL='https://ci/job/web-staging/17/',
                        ACR_USERNAME="service-principal", ACR_PASSWORD="PRIVATE PASSWORD",
                        ANDROID_STORE_PASSWORD="SIGN SECRET", PATH=os.environ["PATH"], HOME=str(self.root / "home"))

    def docker_result(self, command):
        if command[1] == 'build':
            Path(command[command.index('--iidfile') + 1]).write_text(IMAGE_ID + '\n')
        stdout = command[-1].rsplit(':', 1)[-1] + ': digest: ' + DIGEST + ' size: 1234\n' if command[1] == 'push' else ''
        return subprocess.CompletedProcess(command, 0, stdout=stdout, stderr='')

    def test_build_login_push_context_and_exact_receipt(self):
        commands, config_paths = [], []
        def run(command, **kwargs):
            commands.append(command)
            child = kwargs["env"]
            config_paths.append(Path(child["DOCKER_CONFIG"]))
            for key in ("ACR_USERNAME", "ACR_PASSWORD", "ANDROID_STORE_PASSWORD"):
                self.assertNotIn(key, child)
            self.assertNotIn("PRIVATE PASSWORD", command)
            if command[1] == "build":
                context = Path(command[-1])
                self.assertEqual(sorted(str(p.relative_to(context)) for p in context.rglob("*") if p.is_file()),
                                 ["Dockerfile", "nginx.conf", "site/assets/asset.txt", "site/index.html"])
                self.assertEqual((context / "Dockerfile").read_bytes(),
                                 (web_image.CENTRAL / "scripts/web/Dockerfile").read_bytes())
                self.assertIn("linux/amd64", command)
                self.assertIsNone(kwargs["input"])
            elif command[1] == "login":
                self.assertIn("--password-stdin", command)
                self.assertEqual(kwargs["input"], "PRIVATE PASSWORD")
            else:
                self.assertIsNone(kwargs["input"])
                self.assertEqual(kwargs['stdout'], subprocess.PIPE)
            return self.docker_result(command)
        with patch.object(web_image.subprocess, "run", side_effect=run):
            image = web_image.publish(str(self.root), self.env)
        self.assertRegex(image, r'^example\.azurecr\.io/team/web-app:[0-9a-f]{12}-b127-aaaaaaaaaaaa-[0-9a-f]{24}$')
        self.assertEqual(commands[0][commands[0].index('--tag') + 1], image)
        self.assertEqual(commands[-1], ['docker', 'push', image])
        receipt = json.loads(self.receipt.read_text())
        self.assertEqual(receipt['image_reference'], image)
        self.assertEqual(receipt['image_id'], IMAGE_ID)
        self.assertEqual(receipt['reservation_token'], self.env['CI_RESERVATION_TOKEN'])
        self.assertEqual(receipt['digest'], DIGEST)
        self.assertEqual(receipt['digest_reference'], 'example.azurecr.io/team/web-app@' + DIGEST)
        self.assertEqual(receipt['artifact_sha256'], hashlib.sha256(self.artifact.read_bytes()).hexdigest())
        self.assertEqual((receipt['build_mode'], receipt['build_number'], receipt['app_commit']), ('release', '127', 'a' * 40))
        self.assertEqual(receipt['jenkins_url'], self.env['BUILD_URL'])
        self.assertEqual([c[1] for c in commands], ["build", "login", "push"])
        self.assertTrue(all(not path.exists() for path in config_paths))

    def test_failures_stop_sequence_and_remove_login_state_and_stale_receipt(self):
        for failure in ("build", "login", "push"):
            commands, paths = [], []
            self.receipt.write_text('stale success')
            def run(command, **kwargs):
                commands.append(command[1])
                paths.append(Path(kwargs["env"]["DOCKER_CONFIG"]))
                if command[1] == failure:
                    raise subprocess.CalledProcessError(7, ["PRIVATE PASSWORD"], stderr="PRIVATE PASSWORD")
                return self.docker_result(command)
            with self.subTest(failure=failure), patch.object(web_image.subprocess, "run", side_effect=run):
                with self.assertRaises(ValueError) as caught:
                    web_image.publish(str(self.root), self.env)
                self.assertNotIn("PRIVATE PASSWORD", str(caught.exception))
                self.assertEqual(commands, ["build", "login", "push"][:["build", "login", "push"].index(failure) + 1])
                self.assertTrue(all(not path.exists() for path in paths))
                self.assertFalse(self.receipt.exists())

    def test_unsafe_archives_and_missing_marker_do_not_build(self):
        for name, link in (("../escape", False), ("/absolute", False), ("assets\\escape", False), ("link", True)):
            with zipfile.ZipFile(self.artifact, "w") as archive:
                member = zipfile.ZipInfo(name)
                if link:
                    member.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(member, "outside")
            self.metadata.update(artifact_name="app.zip", artifact_sha256=hashlib.sha256(self.artifact.read_bytes()).hexdigest())
            self.artifact.with_name('BUILD.json').write_text(json.dumps(self.metadata))
            with self.subTest(name=name), patch.object(web_image.subprocess, "run") as run:
                with self.assertRaises(ValueError):
                    web_image.publish(str(self.root), self.env)
                run.assert_not_called()
        self.receipt.write_text("stale success")
        self.artifact.with_name("SUCCESS").unlink()
        with patch.object(web_image.subprocess, "run") as run, self.assertRaises(ValueError):
            web_image.publish(str(self.root), self.env)
        run.assert_not_called()
        self.assertFalse(self.receipt.exists())

    def test_context_selection_copies_no_registry_auth(self):
        original = self.root / "docker"
        (original / "contexts/meta/context").mkdir(parents=True)
        (original / "contexts/meta/context/meta.json").write_text("{}")
        (original / "config.json").write_text(json.dumps({"currentContext": "desktop-linux", "auths": {"PRIVATE": "SECRET"}, "credsStore": "desktop"}))
        def run(command, **kwargs):
            config = Path(kwargs["env"]["DOCKER_CONFIG"])
            settings = json.loads((config / "config.json").read_text())
            self.assertEqual(settings, {"currentContext": "desktop-linux"})
            self.assertTrue((config / "contexts/meta/context/meta.json").is_file())
            return self.docker_result(command)
        with patch.object(web_image.subprocess, "run", side_effect=run):
            web_image.publish(str(self.root), {**self.env, "DOCKER_CONFIG": str(original)})

    def test_unique_references_cover_repository_reservation_and_prefix(self):
        with patch.object(web_image.uuid, 'uuid4') as unique:
            unique.return_value.hex = '1' * 32
            base = web_image.image_reference(self.env)
            for changes in ({'WEB_BUILD_NUMBER': '128'},
                            {'CI_APP_REPOSITORY': 'https://example.test/other.git'},
                            {'FLUTTER_PROJECT_DIR': 'apps/Other App'}, {'WEB_IMAGE_TAG': 'release-1.2'}):
                with self.subTest(changes=changes):
                    self.assertNotEqual(base, web_image.image_reference({**self.env, **changes}))
            scoped = web_image.image_reference({**self.env, 'WEB_IMAGE_TAG': 'R' * 40,
                                               'WEB_BUILD_NUMBER': '2100000000'})
            self.assertLessEqual(len(scoped.rsplit(':', 1)[1]), 128)
            self.assertIn(':release-1.2-', web_image.image_reference({**self.env, 'WEB_IMAGE_TAG': 'release-1.2'}))
            # Display/job names do not define scope. A per-attempt UUID protects even identical job metadata.
        self.assertNotEqual(web_image.image_reference(self.env), web_image.image_reference(self.env))
        for changes in ({'APP_COMMIT': ''}, {'WEB_BUILD_NUMBER': ''}, {'WEB_BUILD_NUMBER': '0'},
                        {'WEB_IMAGE_TAG': 'x' * 41}, {'WEB_IMAGE_TAG': '--bad'}, {'CI_APP_REPOSITORY': ''}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                web_image.image_reference({**self.env, **changes})
        with self.assertRaises(ValueError):
            web_image.image_reference({**self.env, 'WEB_IMAGE_TAG': 'release', 'APP_COMMIT': ''})

    def test_missing_or_mismatched_build_provenance_never_builds(self):
        for changes in ({'platform': 'android'}, {'build_mode': 'debug'}, {'app_commit': 'd' * 40}, {'build_number': '126'}, {'reservation_token': 'other-run'}):
            self.artifact.with_name('BUILD.json').write_text(json.dumps({**self.metadata, **changes}))
            self.receipt.write_text('stale success')
            with self.subTest(changes=changes), patch.object(web_image.subprocess, 'run') as run:
                with self.assertRaises(ValueError):
                    web_image.publish(str(self.root), self.env)
                run.assert_not_called()
                self.assertFalse(self.receipt.exists())
        self.artifact.with_name('BUILD.json').unlink()
        with patch.object(web_image.subprocess, 'run') as run, self.assertRaises(ValueError):
            web_image.publish(str(self.root), self.env)
        run.assert_not_called()

    def test_malformed_or_ambiguous_digest_never_records_success_or_leaks_output(self):
        for output in ('PRIVATE PASSWORD', 'tag: digest: sha256:wrong size: 1', 'duplicate'):
            self.receipt.write_text('stale success')
            paths = []
            def run(command, **kwargs):
                paths.append(Path(kwargs['env']['DOCKER_CONFIG']))
                result = self.docker_result(command)
                if command[1] == 'push':
                    result.stdout = result.stdout * 2 if output == 'duplicate' else output
                return result
            with self.subTest(output=output), patch.object(web_image.subprocess, 'run', side_effect=run):
                with self.assertRaises(ValueError) as caught:
                    web_image.publish(str(self.root), self.env)
                self.assertNotIn('PRIVATE PASSWORD', str(caught.exception))
                self.assertFalse(self.receipt.exists())
                self.assertTrue(all(not path.exists() for path in paths))

    def test_receipt_cleanup_rejects_symlink_parent_without_touching_outside_file(self):
        outside = self.root / 'outside'
        outside.mkdir()
        protected = outside / 'IMAGE.json'
        protected.write_text('outside receipt')
        original = self.artifact.parent
        original.rename(original.with_name('original-web'))
        original.symlink_to(outside, target_is_directory=True)
        with patch.object(web_image.subprocess, 'run') as run, self.assertRaises(ValueError):
            web_image.publish(str(self.root), self.env)
        run.assert_not_called()
        self.assertEqual(protected.read_text(), 'outside receipt')

    def test_changed_web_zip_is_rejected_before_docker(self):
        self.artifact.write_bytes(self.artifact.read_bytes() + b'changed')
        with patch.object(web_image.subprocess, 'run') as run, self.assertRaisesRegex(ValueError, 'Artifact bytes'):
            web_image.publish(str(self.root), self.env)
        run.assert_not_called()

    def test_disabled_does_not_touch_checkout_or_docker(self):
        with patch.object(web_image.subprocess, "run") as run:
            web_image.publish("missing", {**self.env, "WEB_UPLOAD_DESTINATION": "none"})
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
