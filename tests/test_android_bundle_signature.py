"""Real JDK signing/verification fixtures; no Android SDK, network or real keys."""
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'scripts/android/VerifyBundle.java'
TOOLS = {name: shutil.which(name) for name in ('java', 'keytool', 'jar', 'jarsigner')}


def usable_jdk():
    if not all(TOOLS.values()):
        return False
    try:
        result = subprocess.run([TOOLS['java'], '-version'], capture_output=True, text=True, timeout=15)
        version = re.search(r'version "([0-9]+)', result.stdout + result.stderr)
        return result.returncode == 0 and version is not None and int(version[1]) >= 17
    except (OSError, subprocess.TimeoutExpired):
        return False


@unittest.skipUnless(usable_jdk(), 'A usable JDK 17+ with java/keytool/jar/jarsigner is required')
class BundleSignatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='android-jar-signature-')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.env = dict(os.environ, CI_TEST_STORE_PASSWORD='fixture-password-only')
        cls.keystore = cls.root / 'fixture.p12'
        cls.run_tool('keytool', '-genkeypair', '-keystore', str(cls.keystore),
                     '-storetype', 'PKCS12', '-storepass:env', 'CI_TEST_STORE_PASSWORD',
                     '-keypass:env', 'CI_TEST_STORE_PASSWORD', '-alias', 'release',
                     '-keyalg', 'RSA', '-keysize', '2048', '-validity', '2',
                     '-dname', 'CN=CI Signature Test', '-noprompt')
        site = cls.root / 'payload'
        (site / 'base').mkdir(parents=True)
        (site / 'base/classes.dex').write_bytes(b'fixture payload')
        cls.signed = cls.root / 'signed.aab'
        cls.run_tool('jar', '--create', '--file', str(cls.signed), '-C', str(site), '.')
        cls.run_tool('jarsigner', '-keystore', str(cls.keystore),
                     '-storepass:env', 'CI_TEST_STORE_PASSWORD',
                     '-keypass:env', 'CI_TEST_STORE_PASSWORD', str(cls.signed), 'release')

    @classmethod
    def run_tool(cls, name, *args):
        result = subprocess.run([TOOLS[name], *args], env=cls.env, capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise AssertionError(f'JDK fixture tool {name} failed (exit {result.returncode})')
        return result

    def verify(self, path):
        return subprocess.run([TOOLS['java'], str(HELPER), str(path)], env=self.env,
                              capture_output=True, text=True, timeout=60)

    def assert_rejected(self, path):
        result = self.verify(path)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assertEqual(result.stderr.strip(), 'ERROR: Android bundle signature verification failed.')
        self.assertNotIn(str(self.root), result.stderr)

    def test_signed_payload_has_one_fingerprint_and_non_debug_status(self):
        result = self.verify(self.signed)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r'^SHA256=[a-f0-9]{64}\nDEBUG_CERT=false\n$')
        self.assertEqual(result.stderr, '')

    def test_debug_common_name_is_reported(self):
        debug_store = self.root / 'debug.p12'
        self.run_tool('keytool', '-genkeypair', '-keystore', str(debug_store),
                      '-storetype', 'PKCS12', '-storepass:env', 'CI_TEST_STORE_PASSWORD',
                      '-keypass:env', 'CI_TEST_STORE_PASSWORD', '-alias', 'debug',
                      '-keyalg', 'RSA', '-keysize', '2048', '-validity', '2',
                      '-dname', 'CN=Android Debug+OU=CI Fixture', '-noprompt')
        target = self.root / 'debug.aab'
        with zipfile.ZipFile(target, 'w') as archive:
            archive.writestr('base/classes.dex', b'debug payload')
        self.run_tool('jarsigner', '-keystore', str(debug_store),
                      '-storepass:env', 'CI_TEST_STORE_PASSWORD',
                      '-keypass:env', 'CI_TEST_STORE_PASSWORD', str(target), 'debug')
        result = self.verify(target)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r'^SHA256=[a-f0-9]{64}\nDEBUG_CERT=true\n$')

    def test_multiple_payload_signers_are_rejected(self):
        self.run_tool('keytool', '-genkeypair', '-keystore', str(self.keystore),
                      '-storetype', 'PKCS12', '-storepass:env', 'CI_TEST_STORE_PASSWORD',
                      '-keypass:env', 'CI_TEST_STORE_PASSWORD', '-alias', 'second',
                      '-keyalg', 'RSA', '-keysize', '2048', '-validity', '2',
                      '-dname', 'CN=Second CI Signer', '-noprompt')
        target = self.root / 'multiple-signers.aab'
        shutil.copyfile(self.signed, target)
        self.run_tool('jarsigner', '-keystore', str(self.keystore),
                      '-storepass:env', 'CI_TEST_STORE_PASSWORD',
                      '-keypass:env', 'CI_TEST_STORE_PASSWORD', str(target), 'second')
        self.assert_rejected(target)

    def test_unsigned_appended_payload_is_rejected(self):
        target = self.root / 'unsigned-appended.aab'
        shutil.copyfile(self.signed, target)
        with zipfile.ZipFile(target, 'a') as archive:
            archive.writestr('base/new-payload.bin', b'unsigned')
        self.assert_rejected(target)

    def test_tampered_signed_payload_is_rejected(self):
        target = self.root / 'tampered.aab'
        with zipfile.ZipFile(self.signed) as original, zipfile.ZipFile(target, 'w') as output:
            for entry in original.infolist():
                data = original.read(entry)
                output.writestr(entry, b'tampered bytes' if entry.filename == 'base/classes.dex' else data)
        self.assert_rejected(target)

    def test_unsigned_archive_is_rejected(self):
        target = self.root / 'unsigned.aab'
        with zipfile.ZipFile(target, 'w') as archive:
            archive.writestr('base/classes.dex', b'unsigned payload')
        self.assert_rejected(target)

    def test_signature_looking_nested_and_other_meta_inf_payloads_are_not_skipped(self):
        for index, name in enumerate(('META-INF/nested/FAKE.SF', 'META-INF/nested/SIG-PAYLOAD', 'META-INF/app-data.txt')):
            target = self.root / f'unsigned-meta-{index}.aab'
            shutil.copyfile(self.signed, target)
            with zipfile.ZipFile(target, 'a') as archive:
                archive.writestr(name, b'unsigned payload')
            with self.subTest(name=name):
                self.assert_rejected(target)


if __name__ == '__main__':
    unittest.main()
