#!/usr/bin/env python3
"""Portable contract tests; no Jenkins service or Flutter repository is changed."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
import urllib.error
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "automation/scripts"))
import setup


class FakeClient:
    def __init__(self, existing=None):
        self.existing = existing
        self.requests = []

    def request(self, method, path, data=None, content_type=None):
        self.requests.append((method, path, data, content_type))
        if method == "GET":
            if self.existing is None:
                raise urllib.error.HTTPError("http://localhost/job/test", 404, "Not Found", {}, None)
            return 200, self.existing, {}
        return 201, b"", {"Location": "http://localhost/jenkins/queue/item/42/"}


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((REPO / "automation/answers.example.json").read_text(encoding="utf-8-sig"))
        self.data.update(confirmed=True, project_id="fixture", job_name="Fixture Build")
        self.data["ci"].update(repository_url="https://example.invalid/tooling.git", ref="refs/tags/fixture")
        self.data["parameters"].update(APP_REPOSITORY_URL="https://example.invalid/source.git",
                                       APP_BRANCH="feature/first", ANDROID_APPLICATION_ID="org.example.fixture",
                                       IOS_BUNDLE_ID="org.example.fixture")

    def test_template_leaves_repository_and_app_identity_for_each_job(self):
        template = json.loads((REPO / "automation/answers.example.json").read_text(encoding="utf-8-sig"))
        self.assertFalse(template["confirmed"])
        for key in ("project_id", "job_name"):
            self.assertEqual(template[key], "")
        for key in ("repository_url", "ref"):
            self.assertEqual(template["ci"][key], "")
        for key in ("APP_REPOSITORY_URL", "APP_BRANCH", "ANDROID_APPLICATION_ID", "IOS_BUNDLE_ID"):
            self.assertEqual(template["parameters"][key], "")

    def test_job_separates_central_scm_from_application_and_persists_one_choice(self):
        root = ET.fromstring(setup.job_xml(self.data))
        self.assertEqual(root.findtext(".//hudson.plugins.git.UserRemoteConfig/url"), self.data["ci"]["repository_url"])
        self.assertEqual(root.findtext(".//hudson.plugins.git.BranchSpec/name"), self.data["ci"]["ref"])
        self.assertEqual(root.findtext("definition/scriptPath"), "Jenkinsfile")
        definitions = root.find("properties/hudson.model.ParametersDefinitionProperty/parameterDefinitions")
        params = {node.findtext("name"): node for node in definitions}
        self.assertEqual(set(params), set(setup.PARAMETERS))
        self.assertEqual(params["APP_REPOSITORY_URL"].findtext("defaultValue"),
                         self.data["parameters"]["APP_REPOSITORY_URL"])
        for name in setup.CHOICES:
            self.assertEqual([node.text for node in params[name].findall("choices/a/string")],
                             [self.data["parameters"][name]])
        self.assertEqual(root.findtext(".//hudson.triggers.SCMTrigger/spec"), "H/5 * * * *")
        self.assertNotIn("environment_file", ET.tostring(root, encoding="unicode"))

    def test_build_workers_are_separate_from_the_counter_host(self):
        self.assertEqual(self.data["parameters"]["LINUX_AGENT_LABEL"], "flutter-linux")
        self.assertEqual(self.data["parameters"]["COUNTER_AGENT_LABEL"], "flutter-counter")
        self.assertEqual(len(setup.PARAMETERS), 47)
        for platform in ("android", "web", "all"):
            for label in ("built-in", "master", "counter-host"):
                changed = copy.deepcopy(self.data)
                changed["parameters"].update(PLATFORM=platform,
                    COUNTER_AGENT_LABEL="counter-host", LINUX_AGENT_LABEL=label)
                with self.subTest(platform=platform, linux_label=label), self.assertRaisesRegex(ValueError, "LINUX_AGENT_LABEL"):
                    setup.validate(changed)
        for platform in ("ios", "all"):
            for label in ("built-in", "master", "counter-host"):
                changed = copy.deepcopy(self.data)
                changed["parameters"].update(PLATFORM=platform,
                    COUNTER_AGENT_LABEL="counter-host", MACOS_AGENT_LABEL=label)
                with self.subTest(platform=platform, macos_label=label), self.assertRaisesRegex(ValueError, "MACOS_AGENT_LABEL"):
                    setup.validate(changed)
        for platform in ("android", "web", "ios", "all"):
            changed = copy.deepcopy(self.data)
            changed["parameters"]["PLATFORM"] = platform
            del changed["parameters"]["COUNTER_AGENT_LABEL"]
            setup.validate(changed)
            self.assertEqual(changed["parameters"]["COUNTER_AGENT_LABEL"], "flutter-counter")
        for label in ("built-in", "master"):
            changed = copy.deepcopy(self.data)
            changed["parameters"]["COUNTER_AGENT_LABEL"] = label
            with self.assertRaisesRegex(ValueError, "migrate the existing counter database"):
                setup.validate(changed)

    def test_only_selected_platform_ids_and_build_agents_are_required(self):
        required_by_platform = {
            "android": {"ANDROID_APPLICATION_ID", "LINUX_AGENT_LABEL", "FLUTTER_IMAGE"},
            "ios": {"IOS_BUNDLE_ID", "MACOS_AGENT_LABEL"},
            "web": {"LINUX_AGENT_LABEL", "FLUTTER_IMAGE"},
        }
        all_fields = set.union(*required_by_platform.values())
        for platform, required in {**required_by_platform, "all": all_fields}.items():
            for omit in (True, False):
                changed = copy.deepcopy(self.data)
                params = changed["parameters"]
                params["PLATFORM"] = platform
                for field in all_fields - required:
                    if omit:
                        del params[field]
                    else:
                        params[field] = ""
                root = ET.fromstring(setup.job_xml(changed))
                for field in all_fields - required:
                    parameter = root.find(f".//hudson.model.StringParameterDefinition[name='{field}']")
                    self.assertEqual(parameter.findtext("defaultValue"), "")
                for field in required:
                    invalid = copy.deepcopy(changed)
                    invalid["parameters"].pop(field)
                    with self.subTest(platform=platform, field=field), self.assertRaisesRegex(ValueError, field):
                        setup.validate(invalid)

    def test_android_artifact_parameter_and_legacy_defaults(self):
        for mode, default in (("debug", "apk"), ("release", "aab")):
            for selected in (None, "apk", "aab"):
                with self.subTest(mode=mode, selected=selected):
                    data = copy.deepcopy(self.data)
                    data["parameters"]["BUILD_MODE"] = mode
                    data["parameters"].pop("ANDROID_ARTIFACT_TYPE", None)
                    if selected:
                        data["parameters"]["ANDROID_ARTIFACT_TYPE"] = selected
                    setup.validate(data)
                    root = ET.fromstring(setup.job_xml(data))
                    node = next(n for n in root.findall(".//hudson.model.ChoiceParameterDefinition") if n.findtext("name") == "ANDROID_ARTIFACT_TYPE")
                    self.assertEqual(node.findtext("choices/a/string"), selected or default)
        bad = copy.deepcopy(self.data)
        bad["parameters"]["ANDROID_ARTIFACT_TYPE"] = "ipa"
        with self.assertRaises(ValueError):
            setup.validate(bad)

    def test_ci_commit_is_pinned_and_named_branch_tracks_branch(self):
        for selected in ("a" * 40, "b" * 64, "refs/tags/v1.0.0", "refs/heads/main"):
            changed = copy.deepcopy(self.data)
            changed["ci"]["ref"] = selected
            root = ET.fromstring(setup.job_xml(changed))
            self.assertEqual(root.findtext(".//hudson.plugins.git.BranchSpec/name"), selected)
        changed = copy.deepcopy(self.data)
        changed["ci"]["ref"] = "main"
        self.assertEqual(ET.fromstring(setup.job_xml(changed)).findtext(".//hudson.plugins.git.BranchSpec/name"), "*/main")

    def test_copied_job_can_select_independent_branch_and_identity(self):
        other = copy.deepcopy(self.data)
        other["job_name"] = "Second Fixture Build"
        other["parameters"].update(DART_DEFINES={"display": "Second Fixture"}, PLATFORM="all", APP_BRANCH="main",
                                   ANDROID_APPLICATION_ID="org.example.second",
                                   IOS_BUNDLE_ID="org.example.second")
        one = ET.fromstring(setup.job_xml(self.data))
        two = ET.fromstring(setup.job_xml(other))
        self.assertEqual(one.findtext(".//hudson.plugins.git.UserRemoteConfig/url"),
                         two.findtext(".//hudson.plugins.git.UserRemoteConfig/url"))
        values = {p.findtext("name"): p.findtext("defaultValue") or p.findtext("choices/a/string")
                  for p in two.find("properties/hudson.model.ParametersDefinitionProperty/parameterDefinitions")}
        self.assertEqual(values["APP_BRANCH"], "main")
        self.assertEqual(json.loads(values["DART_DEFINES"]), {"display": "Second Fixture"})

    def test_spaced_job_name_is_preserved_and_encoded_for_create_update_build_and_status(self):
        self.data["job_name"] = "Job With Spaces"
        setup.validate(self.data)
        encoded = "Job%20With%20Spaces"
        path = "job/" + encoded + "/"
        xml = setup.job_xml(self.data)
        self.assertEqual(ET.fromstring(xml).findtext("description"), setup.ownership(self.data))
        with tempfile.TemporaryDirectory() as directory:
            client = FakeClient()
            result = setup.ensure_job(client, self.data, directory)
            self.assertEqual(result, {"action": "created", "job_name": "Job With Spaces"})
            self.assertEqual([(r[0], r[1]) for r in client.requests],
                             [("GET", path + "config.xml"), ("POST", "createItem?name=" + encoded)])
            self.assertEqual(client.requests[-1][2], xml)
            client = FakeClient(xml)
            result = setup.ensure_job(client, self.data, directory)
            self.assertEqual(result["action"], "updated")
            self.assertEqual(Path(result["backup"]).read_bytes(), xml)
            self.assertTrue(Path(result["backup"]).name.startswith("Job With Spaces-before-"))
            self.assertEqual([(r[0], r[1]) for r in client.requests],
                             [("GET", path + "config.xml"), ("POST", path + "config.xml")])
        client = FakeClient(xml)
        self.assertEqual(setup.build_job(client, self.data)["queue_id"], 42)
        self.assertEqual([(r[0], r[1]) for r in client.requests],
                         [("GET", path + "config.xml"), ("POST", path + "buildWithParameters")])
        self.assertEqual(client.requests[-1][2], b"")
        client = FakeClient(b'{"name":"Job With Spaces"}')
        self.assertEqual(setup.status_job(client, self.data)["name"], self.data["job_name"])
        self.assertTrue(client.requests[-1][1].startswith(path + "api/json?"))
        setup.status_job(client, self.data, build_number=7)
        self.assertTrue(client.requests[-1][1].startswith(path + "7/api/json?"))
        setup.status_job(client, self.data, queue_id=42)
        self.assertTrue(client.requests[-1][1].startswith("queue/item/42/api/json?"))
        unrelated = copy.deepcopy(self.data)
        unrelated["project_id"] = "unrelated"
        with tempfile.TemporaryDirectory() as directory:
            for operation in (lambda c: setup.ensure_job(c, self.data, directory),
                              lambda c: setup.build_job(c, self.data)):
                client = FakeClient(setup.job_xml(unrelated))
                with self.assertRaises(ValueError):
                    operation(client)
                self.assertEqual([(r[0], r[1]) for r in client.requests], [("GET", path + "config.xml")])

    def test_job_names_reject_unsafe_paths_controls_and_surrounding_spaces(self):
        for name in ("", " Job With Spaces", "Job With Spaces ", "../job", ".", "..",
                     "folder/job", "folder\\job", "Android%2FRelease", "Android?build=1", "Android#release",
                     "Android\nRelease", "Android\rRelease", "Android\tRelease", "Android\x00Release",
                     "Android\x7fRelease", "Android\u00a0Release", "1Android", "A" * 81):
            with self.subTest(name=name):
                changed = copy.deepcopy(self.data)
                changed["job_name"] = name
                with self.assertRaises(ValueError):
                    setup.validate(changed)
        for name in ("A", "A" * 80, "Job  With_Spaces-1.0"):
            changed = copy.deepcopy(self.data)
            changed["job_name"] = name
            setup.validate(changed)

    def test_project_id_still_disallows_spaces(self):
        for name in ("Job With Spaces", "project ", " project", "folder/project", "A" * 81):
            with self.subTest(name=name):
                changed = copy.deepcopy(self.data)
                changed["project_id"] = name
                with self.assertRaises(ValueError):
                    setup.validate(changed)
        self.data["project_id"] = "Job-With_Spaces.1"
        setup.validate(self.data)

    def test_web_acr_job_settings(self):
        changed = copy.deepcopy(self.data)
        changed["parameters"].update(PLATFORM="web", WEB_UPLOAD_DESTINATION="acr",
            ACR_LOGIN_SERVER="example.azurecr.io", ACR_CREDENTIALS_ID="acr-push",
            WEB_IMAGE_REPOSITORY="team/web", WEB_IMAGE_TAG="")
        setup.validate(changed)
        self.assertIn(b"acr-push", setup.job_xml(changed))
        for key, value in (("ACR_LOGIN_SERVER", "https://example.azurecr.io"),
                           ("ACR_LOGIN_SERVER", ""), ("ACR_CREDENTIALS_ID", ""),
                           ("WEB_IMAGE_REPOSITORY", "Bad/Name"), ("WEB_IMAGE_REPOSITORY", ""),
                           ("WEB_IMAGE_TAG", "bad:tag"), ("WEB_IMAGE_TAG", "x" * 41)):
            invalid = copy.deepcopy(changed)
            invalid["parameters"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                setup.validate(invalid)

    def test_flutter_project_directory(self):
        for value in ("", ".", "apps/mobile", "apps/My App"):
            changed = copy.deepcopy(self.data)
            changed["parameters"]["FLUTTER_PROJECT_DIR"] = value
            setup.validate(changed)
            self.assertIn(b"FLUTTER_PROJECT_DIR", setup.job_xml(changed))
        for value in ("/tmp/app", "../app", "apps/../app", "apps//app", "./app", "app/", " app", "app$VALUE"):
            changed = copy.deepcopy(self.data)
            changed["parameters"]["FLUTTER_PROJECT_DIR"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                setup.validate(changed)
        changed = copy.deepcopy(self.data)
        del changed["parameters"]["FLUTTER_PROJECT_DIR"]
        setup.validate(changed)
        self.assertEqual(changed["parameters"]["FLUTTER_PROJECT_DIR"], "")

    def test_no_implicit_settings_and_no_secret_fields(self):
        for key in set(setup.PARAMETERS) - set(setup.upload_settings.DEFAULTS) - {"ANDROID_ARTIFACT_TYPE", "FLUTTER_PROJECT_DIR", "COUNTER_AGENT_LABEL", "DART_DEFINES", "DART_DEFINE_FILE", "IOS_BUNDLE_ID", "MACOS_AGENT_LABEL"}:
            with self.subTest(missing=key):
                changed = copy.deepcopy(self.data)
                del changed["parameters"][key]
                with self.assertRaises(ValueError):
                    setup.validate(changed)
        for changed in (
            {**self.data, "confirmed": False},
            {**self.data, "api_token": "do-not-store"},
            {**self.data, "parameters": {**self.data["parameters"], "IOS_P12_PASSWORD": "do-not-store"}},
        ):
            with self.assertRaises(ValueError):
                setup.validate(changed)

    def test_legacy_answers_default_to_no_uploads_and_render_all_settings(self):
        for key in setup.upload_settings.DEFAULTS:
            del self.data["parameters"][key]
        root = ET.fromstring(setup.job_xml(self.data))
        definitions = root.find("properties/hudson.model.ParametersDefinitionProperty/parameterDefinitions")
        params = {node.findtext("name"): node for node in definitions}
        for key, value in setup.upload_settings.DEFAULTS.items():
            self.assertEqual(self.data["parameters"][key], value)
            if key in setup.CHOICES:
                self.assertEqual(params[key].findtext("choices/a/string"), value)
            else:
                self.assertEqual(params[key].findtext("defaultValue") or "", value)

    def test_upload_destination_choices_and_credential_values_are_checked(self):
        for key, value in (("ANDROID_UPLOAD_DESTINATION", "appstore"),
                           ("IOS_UPLOAD_DESTINATION", "google"),
                           ("WEB_UPLOAD_DESTINATION", "firebase"),
                           ("GOOGLE_PLAY_TRACK", "other"),
                           ("GOOGLE_PLAY_RELEASE_STATUS", "other"),
                           ("FIREBASE_CREDENTIALS_ID", '{"private_key":"secret"}'),
                           ("APPSTORE_API_KEY_CREDENTIALS_ID", "/tmp/api-key.json"),
                           ("UPLOAD_RELEASE_NOTES", "first\nsecond")):
            with self.subTest(key=key):
                changed = copy.deepcopy(self.data)
                changed["parameters"][key] = value
                with self.assertRaises(ValueError):
                    setup.validate(changed)

    def test_android_google_upload_requires_release_and_credentials(self):
        p = self.data["parameters"]
        p.update(ANDROID_UPLOAD_DESTINATION="google", ANDROID_ARTIFACT_TYPE="aab")
        with self.assertRaises(ValueError):
            setup.validate(self.data)
        p.update(BUILD_MODE="release")
        with self.assertRaises(ValueError):
            setup.validate(self.data)
        p.update(GOOGLE_PLAY_CREDENTIALS_ID="play-service-account")
        setup.validate(self.data)
        root = ET.fromstring(setup.job_xml(self.data))
        definitions = root.find("properties/hudson.model.ParametersDefinitionProperty/parameterDefinitions")
        params = {node.findtext("name"): node for node in definitions}
        self.assertEqual(params["ANDROID_UPLOAD_DESTINATION"].findtext("choices/a/string"), "google")
        self.assertEqual(params["GOOGLE_PLAY_CREDENTIALS_ID"].findtext("defaultValue"), "play-service-account")
        p.update(GOOGLE_PLAY_CREDENTIALS_ID="")
        with self.assertRaises(ValueError):
            setup.validate(self.data)

    def test_firebase_upload_requires_app_id_and_service_account(self):
        p = self.data["parameters"]
        p.update(ANDROID_UPLOAD_DESTINATION="firebase")
        with self.assertRaises(ValueError):
            setup.validate(self.data)
        p.update(FIREBASE_ANDROID_APP_ID="1:123456789:android:abcdef123456",
                 FIREBASE_CREDENTIALS_ID="firebase-service-account")
        setup.validate(self.data)
        p.update(FIREBASE_ANDROID_APP_ID="")
        with self.assertRaises(ValueError):
            setup.validate(self.data)

    def test_appstore_upload_requires_device_release_and_store_export(self):
        p = self.data["parameters"]
        p.update(PLATFORM="ios", IOS_UPLOAD_DESTINATION="appstore",
                 APPSTORE_API_KEY_CREDENTIALS_ID="appstore-key")
        with self.assertRaises(ValueError):
            setup.validate(self.data)
        p.update(BUILD_MODE="release", IOS_TEAM_ID="A1B2C3D4E5",
                 IOS_PROFILE_NAME="Fixture Store Profile")
        with self.assertRaises(ValueError):
            setup.validate(self.data)
        p.update(IOS_EXPORT_METHOD="app-store-connect")
        setup.validate(self.data)

    def test_reject_unsafe_refs_and_urls(self):
        for key, value in (
            ("APP_BRANCH", "*/staging"), ("APP_BRANCH", "refs/tags/v1"),
            ("APP_BRANCH", "../other"), ("APP_BRANCH", "a/.bad/b"),
            ("APP_REPOSITORY_URL", "https://user:secret@example.invalid/app.git"),
            ("APP_REPOSITORY_URL", "https://example.invalid/app.git?token=secret"),
            ("APP_REPOSITORY_URL", "file:///tmp/app"),
            ("APP_REPOSITORY_URL", "ssh://example.invalid/app.git"),
            ("APP_REPOSITORY_URL", "https://example.invalid/my%20app.git"),
            ("FLUTTER_IMAGE", "flutter --privileged"),
        ):
            with self.subTest(key=key, value=value):
                changed = copy.deepcopy(self.data)
                changed["parameters"][key] = value
                with self.assertRaises(ValueError):
                    setup.validate(changed)
        for script in ("../Jenkinsfile", "/Jenkinsfile", "a/../Jenkinsfile"):
            changed = copy.deepcopy(self.data)
            changed["ci"]["script_path"] = script
            with self.assertRaises(ValueError):
                setup.validate(changed)

    def test_defines_object_and_json_text_render_as_a_text_parameter(self):
        pairs = {"banner": "  Special $PATH = & < > å  ", "optional": ""}
        for value in (pairs, json.dumps(pairs, indent=2)):
            self.data["parameters"]["DART_DEFINES"] = value
            root = ET.fromstring(setup.job_xml(self.data))
            text = root.find(".//hudson.model.TextParameterDefinition")
            self.assertEqual(text.findtext("name"), "DART_DEFINES")
            self.assertEqual(json.loads(text.findtext("defaultValue")), pairs)

    def test_empty_or_omitted_defines_render_an_empty_object(self):
        for value in ({}, "", None):
            if value is None:
                self.data["parameters"].pop("DART_DEFINES")
            else:
                self.data["parameters"]["DART_DEFINES"] = value
            xml = ET.fromstring(setup.job_xml(self.data))
            self.assertEqual(xml.findtext(".//hudson.model.TextParameterDefinition/defaultValue"), "{}")

    def test_invalid_inline_defines_rejected(self):
        for value in ('{"one":"a","one":"b"}', {"nested": {"item": "value"}}, {"flag": True}, []):
            self.data["parameters"]["DART_DEFINES"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                setup.validate(self.data)

    def test_defines_and_file_render_independently(self):
        pairs = {"message": "run $HOME"}
        for file in ("config with spaces/app.env", "", None):
            for defines in (pairs, None):
                data = copy.deepcopy(self.data)
                for name, value in (("DART_DEFINE_FILE", file), ("DART_DEFINES", defines)):
                    if value is None:
                        del data["parameters"][name]
                    else:
                        data["parameters"][name] = value
                root = ET.fromstring(setup.job_xml(data))
                path = root.find(".//hudson.model.StringParameterDefinition[name='DART_DEFINE_FILE']")
                inline = root.find(".//hudson.model.TextParameterDefinition[name='DART_DEFINES']")
                with self.subTest(file=file, defines=defines):
                    self.assertEqual(path.findtext("defaultValue"), file or "")
                    self.assertEqual(json.loads(inline.findtext("defaultValue")), defines or {})

    def test_define_file_must_be_relative_to_flutter_project(self):
        for value in ("../public.env", "/tmp/public.env", "config/$BUILD_NUMBER.env", None):
            self.data["parameters"]["DART_DEFINE_FILE"] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "DART_DEFINE_FILE"):
                setup.validate(self.data)

    def test_explicit_polling_or_disabled_and_invalid_cron(self):
        for schedule in ("", "H/2 * * * *", "H(0-29)/5 * * * *", "@daily", "0 9 * * 1-5"):
            changed = copy.deepcopy(self.data)
            changed["jenkins"]["poll_schedule"] = schedule
            root = ET.fromstring(setup.job_xml(changed))
            self.assertEqual(root.findtext(".//hudson.triggers.SCMTrigger/spec"), schedule or None)
        for schedule in ("every minute", "60 * * * *", "*/0 * * * *", "* * * * *\n* * * * *", "0 9 * 13 *"):
            with self.assertRaises(ValueError):
                setup.cron(schedule)

    def test_android_release_requires_all_signing_credential_ids(self):
        p = self.data["parameters"]
        p.update(BUILD_MODE="release", ANDROID_RELEASE_SIGNING="jenkins")
        with self.assertRaises(ValueError):
            setup.validate(self.data)
        p.update(ANDROID_KEYSTORE_CREDENTIAL_ID="android-keystore",
                 ANDROID_STORE_PASSWORD_CREDENTIAL_ID="android-store-password",
                 ANDROID_KEY_ALIAS_CREDENTIAL_ID="android-key-alias",
                 ANDROID_KEY_PASSWORD_CREDENTIAL_ID="android-key-password")
        setup.validate(self.data)
        p["ANDROID_RELEASE_SIGNING"] = "project"
        with self.assertRaises(ValueError):
            setup.validate(self.data)

    def test_ios_release_requires_matching_signing_configuration(self):
        p = self.data["parameters"]
        p.update(PLATFORM="ios", BUILD_MODE="release")
        with self.assertRaises(ValueError):
            setup.validate(self.data)
        p.update(IOS_TEAM_ID="A1B2C3D4E5", IOS_PROFILE_NAME="Fixture Test Profile")
        setup.validate(self.data)
        p["IOS_RELEASE_SIGNING"] = "jenkins"
        with self.assertRaises(ValueError):
            setup.validate(self.data)
        p.update(IOS_P12_CREDENTIAL_ID="ios-p12", IOS_PASSWORD_CREDENTIAL_ID="ios-password",
                 IOS_PROFILE_CREDENTIAL_ID="ios-staging-profile")
        setup.validate(self.data)
        p["IOS_SIGNING_STYLE"] = "automatic"
        with self.assertRaises(ValueError):
            setup.validate(self.data)

    def test_ensure_creates_owned_updates_backup_every_revision_and_refuses_others(self):
        with tempfile.TemporaryDirectory() as directory:
            client = FakeClient()
            self.assertEqual(setup.ensure_job(client, self.data, directory)["action"], "created")
            self.assertTrue(client.requests[-1][1].startswith("createItem?name="))
            client = FakeClient(setup.job_xml(self.data))
            one = setup.ensure_job(client, self.data, directory)
            two = setup.ensure_job(client, self.data, directory)
            self.assertNotEqual(one["backup"], two["backup"])
            self.assertEqual(Path(one["backup"]).read_bytes(), setup.job_xml(self.data))
            unrelated = copy.deepcopy(self.data)
            unrelated["project_id"] = "unrelated"
            client = FakeClient(setup.job_xml(unrelated))
            with self.assertRaises(ValueError):
                setup.ensure_job(client, self.data, directory)
            self.assertEqual([r[0] for r in client.requests], ["GET"])

    def test_build_uses_current_saved_job_values_without_answers_overrides(self):
        current = copy.deepcopy(self.data)
        current["parameters"]["DART_DEFINES"] = {"message": "custom"}
        client = FakeClient(setup.job_xml(current))
        result = setup.build_job(client, self.data)
        self.assertEqual(result["queue_id"], 42)
        self.assertEqual(client.requests[-1][2], b"")
        self.assertTrue(client.requests[-1][1].endswith("/buildWithParameters"))
        other = copy.deepcopy(self.data)
        other["project_id"] = "another-project"
        client = FakeClient(setup.job_xml(other))
        with self.assertRaises(ValueError):
            setup.build_job(client, self.data)
        self.assertEqual(len(client.requests), 1)

    def test_render_does_not_overwrite_and_duplicate_json_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "job.xml"
            setup.write_new(file, b"original")
            with self.assertRaises(FileExistsError):
                setup.write_new(file, b"replacement")
            self.assertEqual(file.read_bytes(), b"original")
            config = Path(directory) / "answers.json"
            config.write_text('{"confirmed":true,"confirmed":false}', encoding="utf-8")
            with self.assertRaises(ValueError):
                setup.read_config(config)


if __name__ == "__main__":
    unittest.main()
