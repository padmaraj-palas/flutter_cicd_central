"""Controller routing and recovery tests for ordered native publication."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import build_numbers
import publication_state
from publication_guard import transition
from reserve_builds import reservation_run_id


class PublicationGuardTests(unittest.TestCase):
    def test_publish_newer_then_reject_slower_older_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / 'state.sqlite3')
            key = 'android:com.example.app'
            build_numbers.initialize(db, key, 126)
            publication_state.initialize(db, key, 126)
            base = dict(CI_BUILD_COUNTER_DB=db, CI_PUBLISH_PLATFORM='android',
                        ANDROID_APPLICATION_ID='com.example.app')
            older = {**base, 'CI_RESERVATION_TOKEN': str(uuid.uuid4())}
            newer = {**base, 'CI_RESERVATION_TOKEN': str(uuid.uuid4())}
            older['ANDROID_BUILD_NUMBER'] = str(build_numbers.reserve(db, key, reservation_run_id(older)))
            newer['ANDROID_BUILD_NUMBER'] = str(build_numbers.reserve(db, key, reservation_run_id(newer)))
            transition({**newer, 'CI_PUBLISH_ACTION': 'begin'})
            # Interrupted worker: all later provider calls must be stopped pending inspection.
            with self.assertRaises(ValueError):
                transition({**older, 'CI_PUBLISH_ACTION': 'begin'})
            transition({**newer, 'CI_PUBLISH_ACTION': 'finish'})
            with self.assertRaisesRegex(ValueError, 'greater than'):
                transition({**older, 'CI_PUBLISH_ACTION': 'begin'})
            self.assertEqual(publication_state.status(db, key)['last_published'], 128)

    def test_bad_action_platform_or_missing_run_identity_never_creates_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / 'missing.sqlite3')
            for env in ({}, {'CI_PUBLISH_PLATFORM': 'web', 'CI_PUBLISH_ACTION': 'begin'},
                        {'CI_PUBLISH_PLATFORM': 'ios', 'CI_PUBLISH_ACTION': 'finish', 'IOS_BUNDLE_ID': 'com.example.app', 'IOS_BUILD_NUMBER': '1'}):
                with self.subTest(env=env), self.assertRaises(ValueError):
                    transition({**env, 'CI_BUILD_COUNTER_DB': db})
            self.assertFalse(Path(db).exists())


if __name__ == '__main__':
    unittest.main()
