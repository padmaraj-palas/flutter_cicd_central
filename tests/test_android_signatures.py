"""Android signature tool contracts; no signing credential or SDK is required."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from android_signatures import verify_signature

CERT = b'fixture DER certificate bytes'
FINGERPRINT = hashlib.sha256(CERT).hexdigest()


class AndroidSignatureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        tool = self.root / 'sdk/build-tools/36.0.0/apksigner'
        tool.parent.mkdir(parents=True)
        tool.write_text('fixture')
        self.env = dict(ANDROID_SDK_ROOT=str(self.root / 'sdk'), ANDROID_RELEASE_SIGNING='jenkins',
                        ANDROID_KEYSTORE_FILE=str(self.root / 'private.jks'), ANDROID_STORE_PASSWORD='PRIVATE PASSWORD',
                        ANDROID_KEY_ALIAS='release', ANDROID_KEY_PASSWORD='PRIVATE KEY PASSWORD')

    def test_apk_integrity_and_jenkins_certificate_match_without_password_arguments(self):
        calls = []
        def run(args, project, **kwargs):
            calls.append((args, kwargs))
            self.assertNotIn('PRIVATE PASSWORD', args)
            if str(args[0]).endswith('apksigner'):
                self.assertNotIn('ANDROID_STORE_PASSWORD', kwargs['env'])
                return subprocess.CompletedProcess(args, 0, stdout=f'Signer #1 certificate DN: CN=Release\nSigner #1 certificate SHA-256 digest: {FINGERPRINT}\n')
            self.assertEqual(args[0], 'keytool')
            self.assertIn('-storepass:env', args)
            self.assertNotIn('ANDROID_KEY_PASSWORD', kwargs['env'])
            return subprocess.CompletedProcess(args, 0, stdout=CERT)
        with patch.dict(os.environ, self.env, clear=True):
            result = verify_signature(self.root / 'app.apk', {'BUILD_MODE': 'release'}, self.root, run)
        self.assertTrue(result['jenkins_certificate_matched'])
        self.assertEqual(result['certificate_sha256'], [FINGERPRINT])
        self.assertEqual(len(calls), 2)

    def test_mismatch_debug_and_failed_tool_rejected_without_secret_diagnostics(self):
        for fault in ('mismatch', 'debug', 'tool-error', 'unsigned'):
            def run(args, project, **kwargs):
                if fault == 'tool-error':
                    raise subprocess.CalledProcessError(1, args, stderr='PRIVATE PASSWORD')
                if str(args[0]).endswith('apksigner'):
                    subject = 'Android Debug' if fault == 'debug' else 'Release'
                    output = '' if fault == 'unsigned' else f'Signer #1 certificate DN: CN={subject},O=Android\nSigner #1 certificate SHA-256 digest: {FINGERPRINT}\n'
                    return subprocess.CompletedProcess(args, 0, stdout=output)
                return subprocess.CompletedProcess(args, 0, stdout=b'wrong certificate')
            with self.subTest(fault=fault), patch.dict(os.environ, self.env, clear=True), self.assertRaises(ValueError) as caught:
                verify_signature(self.root / 'app.apk', {'BUILD_MODE': 'release'}, self.root, run)
            self.assertNotIn('PRIVATE PASSWORD', str(caught.exception))

    def test_aab_uses_full_payload_java_verifier_and_project_signature(self):
        def run(args, project, **kwargs):
            self.assertEqual(args[0], 'java')
            self.assertTrue(str(args[-2]).endswith('scripts/android/VerifyBundle.java'))
            self.assertNotIn('ANDROID_STORE_PASSWORD', kwargs['env'])
            return subprocess.CompletedProcess(args, 0, stdout=f'SHA256={FINGERPRINT}\nDEBUG_CERT=false\n')
        with patch.dict(os.environ, {**self.env, 'ANDROID_RELEASE_SIGNING': 'project'}, clear=True):
            result = verify_signature(self.root / 'app.aab', {'BUILD_MODE': 'release'}, self.root, run)
        self.assertEqual(result['method'], 'jarfile-full-payload')
        self.assertFalse(result['jenkins_certificate_matched'])

    def test_debug_signature_allowed_only_for_debug_build(self):
        def run(args, project, **kwargs):
            return subprocess.CompletedProcess(args, 0, stdout=f'SHA256={FINGERPRINT}\nDEBUG_CERT=true\n')
        with patch.dict(os.environ, self.env, clear=True):
            self.assertEqual(verify_signature(self.root / 'app.aab', {'BUILD_MODE': 'debug'}, self.root, run)['status'], 'verified')
            with self.assertRaises(ValueError):
                verify_signature(self.root / 'app.aab', {'BUILD_MODE': 'release'}, self.root, run)


if __name__ == '__main__':
    unittest.main()
