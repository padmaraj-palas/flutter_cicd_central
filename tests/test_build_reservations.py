"""Counter agent routing and build provenance contracts."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_numbers import initialize, status
from reserve_builds import reserve_selected
from build_metadata import build_number, app_version, write_metadata


class ReservationTests(unittest.TestCase):
    def test_platform_routing_and_retry_use_persistent_identity_streams(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / 'state.sqlite3')
            keys = ['android:com.example.app', 'ios:com.example.app', 'web:https://example.invalid/app.git#apps/mobile']
            for key in keys:
                initialize(db, key, 100)
            env = dict(CI_BUILD_COUNTER_DB=db, CI_SELECTED_PLATFORM='all', CI_RESERVATION_TOKEN=str(uuid.uuid4()), BUILD_URL='https://ci/job/all/1/',
                       CI_APP_REPOSITORY='https://example.invalid/app.git', FLUTTER_PROJECT_DIR='apps/mobile',
                       ANDROID_APPLICATION_ID='com.example.app', IOS_BUNDLE_ID='com.example.app')
            self.assertEqual(reserve_selected(env), ['WEB_BUILD_NUMBER=101', 'ANDROID_BUILD_NUMBER=101', 'IOS_BUILD_NUMBER=101'])
            self.assertEqual(reserve_selected(env), ['WEB_BUILD_NUMBER=101', 'ANDROID_BUILD_NUMBER=101', 'IOS_BUILD_NUMBER=101'])
            env.update(CI_SELECTED_PLATFORM='android', CI_RESERVATION_TOKEN=str(uuid.uuid4()), BUILD_URL='https://ci/job/another-env/1/')
            self.assertEqual(reserve_selected(env), ['ANDROID_BUILD_NUMBER=102'])
            self.assertEqual(status(db, keys[1])['last_used'], 101)

    def test_counter_agent_requires_explicit_state_outside_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(ANDROID_APPLICATION_ID='com.example.app', CI_RESERVATION_TOKEN=str(uuid.uuid4()), JENKINS_HOME=tmp, CI_SELECTED_PLATFORM='ios', IOS_BUNDLE_ID='com.example.app', BUILD_URL='https://ci/job/ios/1/')
            with self.assertRaises(ValueError):
                reserve_selected(env)
            db = Path(tmp) / 'flutter-ci/build-numbers.sqlite3'
            self.assertFalse(db.exists())
            initialize(str(db), 'ios:com.example.app', 3)
            with self.assertRaisesRegex(ValueError, 'CI_BUILD_COUNTER_DB'):
                reserve_selected(env)
            env.update(CI_BUILD_COUNTER_DB=str(db), WORKSPACE=tmp)
            with self.assertRaisesRegex(ValueError, 'outside the build workspace'):
                reserve_selected(env)
            env['WORKSPACE'] = str(Path(tmp) / 'worker')
            self.assertEqual(reserve_selected(env), ['IOS_BUILD_NUMBER=4'])

    def test_archive_cli_checks_exact_payload_marker_metadata_and_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = Path('app/build/ci/release/web')
            output = root / folder
            output.mkdir(parents=True)
            (root / 'pubspec.yaml').write_text('version: 1.0.0\n')
            artifact = output / 'app.zip'
            metadata = output / 'BUILD.json'
            marker = output / 'SUCCESS'
            marker.write_bytes(b'release web\n')
            artifact.write_bytes(b'original')
            write_metadata(output, root, 'web', {'BUILD_MODE': 'release', 'CI_APP_BUILD_NUMBER': '3'},
                           artifact=artifact)
            script = Path(__file__).resolve().parents[1] / 'scripts/build_metadata.py'

            def verify():
                return subprocess.run([sys.executable, '-B', str(script), 'verify-archive',
                                       '--output', str(folder), '--artifact', 'app.zip'],
                                      cwd=root, capture_output=True, text=True).returncode

            self.assertEqual(verify(), 0)
            artifact.unlink()
            self.assertNotEqual(verify(), 0)
            artifact.write_bytes(b'replaced')
            self.assertNotEqual(verify(), 0)
            artifact.write_bytes(b'original')
            marker.write_bytes(b'wrong\n')
            self.assertNotEqual(verify(), 0)
            marker.write_bytes(b'release web\n')
            saved_metadata = metadata.read_bytes()
            data = json.loads(saved_metadata)
            data['build_mode'] = 'debug'
            metadata.write_text(json.dumps(data))
            self.assertNotEqual(verify(), 0)
            metadata.unlink()
            self.assertNotEqual(verify(), 0)
            if os.name != 'nt':
                (root / 'copy.json').write_bytes(saved_metadata)
                metadata.symlink_to(root / 'copy.json')
                self.assertNotEqual(verify(), 0)

    def test_recreated_job_url_does_not_reuse_old_reservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / 'state.sqlite3')
            key = 'android:com.example.app'
            initialize(db, key, 100)
            url = 'https://ci/job/app/1/'
            from build_numbers import reserve
            # Historical URL entries remain intact, but are no longer consulted.
            self.assertEqual(reserve(db, key, url), 101)
            env = dict(CI_BUILD_COUNTER_DB=db, CI_SELECTED_PLATFORM='android',
                       ANDROID_APPLICATION_ID='com.example.app', BUILD_URL=url,
                       CI_RESERVATION_TOKEN=str(uuid.uuid4()))
            self.assertEqual(reserve_selected(env), ['ANDROID_BUILD_NUMBER=102'])
            # A controller restart or a URL change retains this run's reservation.
            env['BUILD_URL'] = 'https://new-ci/job/renamed/1/'
            self.assertEqual(reserve_selected(env), ['ANDROID_BUILD_NUMBER=102'])
            # A recreated job can have exactly the same URL/build number.
            env.update(BUILD_URL=url, CI_RESERVATION_TOKEN=str(uuid.uuid4()))
            self.assertEqual(reserve_selected(env), ['ANDROID_BUILD_NUMBER=103'])
            self.assertEqual(status(db, key)['last_used'], 103)

    def test_missing_invalid_or_non_v4_token_fails_before_allocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / 'state.sqlite3')
            key = 'ios:com.example.app'
            initialize(db, key, 20)
            env = dict(CI_BUILD_COUNTER_DB=db, CI_SELECTED_PLATFORM='ios',
                       IOS_BUNDLE_ID='com.example.app', BUILD_URL='https://ci/job/ios/1/')
            for token in ('', 'https://ci/job/ios/1/', str(uuid.uuid1()), str(uuid.uuid4()).upper()):
                with self.subTest(token=token), self.assertRaises(ValueError):
                    reserve_selected({**env, 'CI_RESERVATION_TOKEN': token})
            self.assertEqual(status(db, key)['last_used'], 20)

    def test_missing_web_repository_cannot_consume_an_empty_scope_counter(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / 'state.sqlite3')
            key = 'web:#.'
            initialize(db, key, 20)
            env = dict(CI_BUILD_COUNTER_DB=db, CI_SELECTED_PLATFORM='web',
                       CI_RESERVATION_TOKEN=str(uuid.uuid4()))
            with self.assertRaisesRegex(ValueError, 'CI_APP_REPOSITORY'):
                reserve_selected(env)
            self.assertEqual(status(db, key)['last_used'], 20)

    def test_metadata_preserves_source_version_and_rejects_missing_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = 'name: fixture\nversion: "1.2.3+7" # release\n'
            (root / 'pubspec.yaml').write_text(source)
            self.assertEqual(app_version(root), '1.2.3')
            env = dict(ANDROID_APPLICATION_ID='com.example.app', BUILD_MODE='release', CI_RESERVATION_TOKEN=str(uuid.uuid4()), CI_APP_BUILD_NUMBER='128', APP_COMMIT='a' * 40, BUILD_NUMBER='9')
            artifact = root / 'app.apk'
            artifact.write_bytes(b'verified fixture')
            write_metadata(root, root, 'android', env, artifact=artifact, verified=dict(
                app_version='1.2.3', build_number='128', application_id='com.example.app',
                signature=dict(status='verified')))
            with self.assertRaisesRegex(ValueError, 'matching verified'):
                write_metadata(root, root, 'android', env, artifact=artifact)
            data = json.loads((root / 'BUILD.json').read_text())
            self.assertEqual((data['app_version'], data['build_number']), ('1.2.3', '128'))
            self.assertEqual(data['build_mode'], 'release')
            self.assertEqual(data['reservation_token'], env['CI_RESERVATION_TOKEN'])
            self.assertEqual((root / 'pubspec.yaml').read_text(), source)
            for number in ('', '0', '-1', '1.2', '2100000001'):
                with self.subTest(number=number), self.assertRaises(ValueError):
                    build_number({'CI_APP_BUILD_NUMBER': number})


if __name__ == '__main__':
    unittest.main()
