"""Verify Android artifact signatures without printing signing bindings."""
import hashlib
import os
from pathlib import Path
import re
import subprocess

CENTRAL = Path(__file__).resolve().parents[1]


def verify_signature(artifact, values, project, run):
    env = os.environ.copy()
    public = {key: value for key, value in env.items() if key not in (
        "ANDROID_KEYSTORE_FILE", "ANDROID_STORE_PASSWORD", "ANDROID_KEY_ALIAS", "ANDROID_KEY_PASSWORD",
        "IOS_P12_FILE", "IOS_P12_PASSWORD", "IOS_PROFILE_FILE")}

    def checked(args, child, text=True):
        try:
            return run(args, project, env=child, capture_output=True, text=text).stdout
        except (subprocess.CalledProcessError, OSError):
            raise ValueError("Android signature verification failed; check the artifact and selected signing credentials.") from None

    if artifact.suffix == ".apk":
        sdk = env.get("ANDROID_SDK_ROOT") or env.get("ANDROID_HOME")
        tools = list(Path(sdk).glob("build-tools/*/apksigner")) if sdk else []
        if not tools:
            raise ValueError("Android SDK apksigner is required for APK signature verification.")
        tool = max(tools, key=lambda p: tuple(int(n) for n in re.findall(r"\d+", p.parent.name)))
        output = checked([tool, "verify", "--verbose", "--print-certs", artifact], public)
        fingerprints = re.findall(r"^Signer #[0-9]+ certificate SHA-256 digest: ([a-fA-F0-9]{64})\s*$", output, re.M)
        subjects = re.findall(r"^Signer #[0-9]+ certificate DN: (.+)$", output, re.M)
        if len(fingerprints) != 1 or len(subjects) != 1:
            raise ValueError("Expected one verified Android signing certificate.")
        fingerprint = fingerprints[0].lower()
        debug = bool(re.search(r"(?:^|,)\s*CN\s*=\s*Android Debug\s*(?:,|$)", subjects[0], re.I))
        method = "apksigner"
    elif artifact.suffix == ".aab":
        output = checked(["java", "--class-path", CENTRAL / "scripts/android",
                          CENTRAL / "scripts/android/VerifyBundle.java", artifact], public)
        fingerprints = re.findall(r"^SHA256=([a-f0-9]{64})$", output, re.M)
        debug_flags = re.findall(r"^DEBUG_CERT=(true|false)$", output, re.M)
        if len(fingerprints) != 1 or len(debug_flags) != 1:
            raise ValueError("Android bundle signature verifier returned an invalid result.")
        fingerprint, debug = fingerprints[0], debug_flags[0] == "true"
        method = "jarfile-full-payload"
    else:
        raise ValueError("Android signature verification supports APK and AAB only.")
    if values["BUILD_MODE"] == "release" and debug:
        raise ValueError("Release Android artifacts must not use an Android Debug certificate.")
    matched = False
    if values["BUILD_MODE"] == "release" and env.get("ANDROID_RELEASE_SIGNING") == "jenkins":
        if not all(env.get(key) for key in ("ANDROID_KEYSTORE_FILE", "ANDROID_STORE_PASSWORD", "ANDROID_KEY_ALIAS")):
            raise ValueError("Jenkins release signature verification requires its keystore bindings.")
        key_env = public.copy()
        key_env["ANDROID_STORE_PASSWORD"] = env["ANDROID_STORE_PASSWORD"]
        certificate = checked(["keytool", "-exportcert", "-keystore", env["ANDROID_KEYSTORE_FILE"],
                               "-alias", env["ANDROID_KEY_ALIAS"], "-storepass:env", "ANDROID_STORE_PASSWORD"], key_env, text=False)
        if not certificate or hashlib.sha256(certificate).hexdigest() != fingerprint:
            raise ValueError("Android artifact signer does not match the selected Jenkins keystore certificate.")
        matched = True
    return dict(status="verified", method=method, certificate_sha256=[fingerprint],
                jenkins_certificate_matched=matched)
