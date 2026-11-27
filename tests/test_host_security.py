"""Source security invariants; these checks do not execute a Jenkins controller."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class HostSecurityTests(unittest.TestCase):
    def test_controller_has_no_privileged_host_mount_or_runtime_root_override(self):
        compose = (ROOT / "host/compose.yaml").read_text()
        controller = compose.split("  jenkins:\n", 1)[1].split("\nvolumes:\n", 1)[0]
        self.assertNotRegex(controller, r"(?m)^\s+user:\s*(?:['\"]?0(?::0)?|root)")
        self.assertNotRegex(controller, r"(?m)^\s+(?:privileged|network_mode):")
        self.assertNotIn("docker.sock", controller)
        mounts = re.findall(r"(?m)^      - (.+)$", controller.split("    volumes:\n", 1)[1].split("    logging:\n", 1)[0])
        self.assertEqual(mounts, ["jenkins_home:/var/jenkins_home"])
        self.assertIn('"127.0.0.1:${JENKINS_HTTP_PORT:-8080}:8080"', controller)

    def test_controller_image_has_unprivileged_runtime_and_no_docker_client(self):
        dockerfile = (ROOT / "host/jenkins/Dockerfile").read_text()
        users = re.findall(r"(?m)^USER\s+(\S+)", dockerfile)
        self.assertEqual(users[-1], "jenkins")
        self.assertNotIn("docker-ce-cli", dockerfile)
        self.assertNotIn("download.docker.com", dockerfile)
        self.assertIn("ca-certificates git", dockerfile)

    def test_fresh_bootstrap_grants_admin_only_to_explicit_user(self):
        source = (ROOT / "automation/assets/bootstrap.groovy").read_text()
        grants = re.findall(r"(?m)^authorization\.add\((.+)\)$", source)
        self.assertEqual(grants, ["Jenkins.ADMINISTER, PermissionEntry.user(adminName)"])
        self.assertIn("new GlobalMatrixAuthorizationStrategy()", source)
        self.assertNotIn("FullControlOnceLoggedInAuthorizationStrategy", source)
        self.assertIn("new HudsonPrivateSecurityRealm(false)", source)
        self.assertIn("instance.setNumExecutors(0)", source)
        # Keep safeguards that prevent security bootstrap from touching existing homes.
        self.assertLess(source.index("if (complete.exists() || !fresh.isFile())"), source.index("instance.setSecurityRealm"))
        plugins = (ROOT / "host/jenkins/plugins.txt").read_text().splitlines()
        self.assertEqual([line for line in plugins if line.startswith("matrix-auth:")], ["matrix-auth:3.3"])


if __name__ == "__main__":
    unittest.main()
