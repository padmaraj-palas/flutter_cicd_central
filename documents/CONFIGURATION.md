# Job configuration, signing and uploads

Use this guide after host setup for [Windows/WSL](SETUP_WINDOWS_WSL.md), [Linux](SETUP_LINUX.md) or [macOS](SETUP_MACOS.md). It is the single reference for regular Jenkins Pipeline jobs, their 46 public parameters, automated job management, signing and automatic uploads. [Operations](OPERATIONS.md) covers troubleshooting. The [validation record](VALIDATION.md) tracks test results.

- [Create or copy a job](#create-job)
- [Configure a job with answers and helpers](#automation)
- [Create credentials](#credentials)
- [Parameter rules and defaults](#parameters)
- [App source and build selection](#source)
- [App identity and public configuration](#identity)
- [Build infrastructure](#infrastructure)
- [Persistent app build numbers](#versioning)
- [Android release signing](#android-signing)
- [iOS release signing](#ios-signing)
- [Upload parameters](#uploads)
- [Firebase App Distribution](#firebase)
- [Web Docker image / Azure Container Registry](#web-acr)
- [Google Play](#google-play)
- [App Store Connect / TestFlight](#appstore)
- [Setup-only fields](#setup-fields)
- [Host inputs and runtime bindings](#host-inputs)
- [Example jobs and artifacts](#examples)

<a id="create-job"></a>
## Create or copy a job

Publish the contents of this central repository, including hidden files, to the root of a reachable GitHub, GitLab or other Git repository. Keep `Jenkinsfile` at its root and pin jobs to a reviewed central tag or commit. All CI scripts, Ruby bundles, signing helpers and setup files stay here. There is no app-repository CI installation, commit or push step.

1. In Jenkins choose **New Item > Pipeline** and a unique name. Use a regular Pipeline job, with one saved configuration per job.
2. Open **General > This project is parameterized**. Add the fields in the parameter tables below. For a Choice Parameter, save **one chosen value** in Choices. For a String Parameter, save the job's value in Default Value. Add `DART_DEFINES` as a **Multi-line String Parameter** (Text) and enter the JSON object for this job. Add `DART_DEFINE_FILE` as a **String Parameter** to select a file. A job can use both fields together. The pipeline does not overwrite these settings with its own parameter defaults.
3. Under **Pipeline > Pipeline script from SCM > Git**, enter the **central repository URL**, its credential and reviewed version, such as `refs/tags/your-reviewed-fixed-release` (replace this placeholder with a published fixed revision). Set **Script Path** to `Jenkinsfile`.
4. Set the separate **app** checkout through `APP_REPOSITORY_URL`, `APP_BRANCH` and `APP_CREDENTIALS_ID`.
5. Enable **Build Triggers > Poll SCM**, for example `H/5 * * * *`, or configure the provider's Jenkins webhook integration for the **app repository** and a reachable Jenkins endpoint. Entering a repository URL does not install a webhook. Polling works without provider-specific webhook setup.
6. Save and run once. The first successful app checkout establishes polling of its configured branch. If a build fails before checkout, fix it and run again. Inspect the artifacts and actual app identity.

Use **New Item > Copy from** for another environment/platform/app. Change its saved repository, branch, mode, Dart defines, IDs, signing and upload settings as applicable, then run the copy once to establish its own checkout. When migrating from the older per-project CI package, create a fresh central job because its SCM and parameter contract differ.

SCM-triggered builds use saved job values, including upload destinations. Each run uses the same app commit and central tooling revision across Linux and Mac. Disposable checkouts are recreated; archived artifacts remain available. Choose `none` for uploads while verifying build-only infrastructure.

Official references: [Pipeline SCM polling](https://plugins.jenkins.io/workflow-scm-step/), [Jenkins parameters](https://www.jenkins.io/doc/book/pipeline/syntax/#parameters), [copying jobs](https://www.jenkins.io/doc/book/using/working-with-projects/).

<a id="automation"></a>
## Configure a job with answers and helpers

The authoritative complete template is [automation/answers.example.json](../automation/answers.example.json). Keep one confirmed answers file per job in a protected directory outside the central and app repositories. Commands below run from this repository root in Bash on Linux, WSL or Mac; Windows Python can run the same helpers with the equivalent local paths.

```bash
mkdir -p ~/ci/setup
chmod 700 ~/ci/setup
cp -n automation/answers.example.json ~/ci/setup/answers.json
chmod 600 ~/ci/setup/answers.json
```

Copy only when creating a new answers file; preserve an existing job's answers. Enter the central repository URL and ref, the app repository URL and branch, `project_id`, `job_name`, and the required native IDs. These fields start blank. Set the Jenkins URL for your controller and review the other job values. Confirm the actual public settings and set `confirmed` to `true`; the template deliberately starts `false`. Credential fields hold IDs only. For a first debug job, adjust app URL/branch, platform, Dart defines and the selected native platform’s ID, then review worker labels, image and all remaining template choices against your host. Debug Android uses its normal debug signing; debug iOS is an unsigned simulator build.

The historical `refs/tags/v1.0.0` failed validation with `CI_PLATFORM: parameter not set`; do not use it for a new setup. Replace any older template ref with a reviewed published revision containing the fixes. See [validation history](VALIDATION.md).

Use the current template for the required build and signing fields. DART_DEFINES, DART_DEFINE_FILE, FLUTTER_PROJECT_DIR, COUNTER_AGENT_LABEL, upload fields and ANDROID_ARTIFACT_TYPE have omission defaults. All supplied choices must be valid. Unknown or duplicate JSON keys are rejected. See [setup-only fields](#setup-fields) and the parameter tables for validation rules.

Validate and render an inspectable job definition without contacting Jenkins:

```bash
python3 automation/scripts/setup.py validate --config ~/ci/setup/answers.json
python3 automation/scripts/setup.py render-job --config ~/ci/setup/answers.json --output ~/ci/setup/job.xml
```

`render-job` creates a new XML file with restrictive permissions and refuses to overwrite an existing file. Choose a new output filename when rendering again. Inspect its central SCM, 46 saved parameters and polling configuration; rendered jobs retain the latest 20 builds and their artifacts.

For an existing controller, create an API token at **your username > Security > API Token**. Supply it through the protected process environment; do not store the token in answers or command history. This Bash example reads it without echoing:

```bash
export JENKINS_USER=admin  # replace with the actual Jenkins user
read -r -s JENKINS_API_TOKEN
export JENKINS_API_TOKEN
python3 automation/scripts/setup.py ensure-job --config ~/ci/setup/answers.json
python3 automation/scripts/setup.py build --config ~/ci/setup/answers.json
```

`ensure-job` creates a missing job or updates a Pipeline bearing the exact ownership description `Managed by flutter-cicd-central; project_id=<project_id>`. It refuses unrelated jobs. Before an update it saves the previous XML beside answers; use `--backup-directory /protected/existing-directory` to select another existing backup directory. Reconcile Jenkins UI edits into answers first: `ensure-job` reapplies the confirmed answers. `build` also verifies ownership, supplies no parameter overrides, and queues the currently saved job settings.

Track the returned queue ID and then its assigned build number. Replace `123` and `7` with the returned identifiers:

```bash
python3 automation/scripts/setup.py status --config ~/ci/setup/answers.json --queue-id 123
python3 automation/scripts/setup.py status --config ~/ci/setup/answers.json --build-number 7
python3 automation/scripts/setup.py status --config ~/ci/setup/answers.json
unset JENKINS_API_TOKEN
```

Queue status includes cancellation, waiting reason and assigned executable; build status includes result, running state, URL and artifacts. Plain `status` reports the job's latest build; use the exact identifiers to follow your own request when others can queue builds. Download and verify the outputs after success.

For a **new empty Jenkins home**, use the fresh-bootstrap procedure for [Windows/WSL](SETUP_WINDOWS_WSL.md#fresh-bootstrap) or [Linux](SETUP_LINUX.md#fresh-bootstrap), after host prerequisites and image preparation. Do not first start the manual wizard for that bootstrap path. An existing home always uses existing-controller management; never add the fresh marker/init hook to it.

For an iOS job, the optional Mac-node helper takes the same answers and separate host inputs. Run on the Mac with protected `JENKINS_USER`/`JENKINS_API_TOKEN` bindings:

```bash
python3 automation/scripts/macos_agent.py --config ~/ci/setup/answers.json \
  --agent-name flutter-mac-01 --remote-fs /Users/ci/jenkins-agent \
  --secret-file /Users/ci/.config/flutter-ci/agent.secret
```

Use your actual CI user's paths and an unused secret-file path outside repositories and the agent workspace. The helper creates or verifies an owned, exclusive, one-executor inbound WebSocket node with the saved Mac label; it refuses mismatching existing nodes and does not print the inbound secret. It refuses to overwrite an existing secret file. Start the agent with the stable `host/macos` launch scripts using the [Mac setup instructions](SETUP_MACOS.md#mac-agent). Record host access, node name and filesystem paths in the local setup report; they are not app parameters.

### Add uploads to an existing job

Update Pipeline SCM to a reviewed central revision containing upload support. Add the upload fields manually, or update the protected answers file, reconcile UI changes, validate/render, and run `ensure-job` against the existing controller. Older answers normalize missing destinations to `none`, Play track to `internal`, status to `draft`, and upload strings to empty. No bootstrap or app changes are needed. Create the selected service credentials through protected administration and enter only their IDs in answers.

### Mac alternative: install rendered XML while Jenkins is stopped

This local option preserves the former Mac setup route without an API token. Use it only for a **new job** under the actual native controller's `JENKINS_HOME`; use `ensure-job` for existing jobs. Finish running builds and back up Jenkins first. The following assumes the controller LaunchAgent installed by [Mac setup](SETUP_MACOS.md), `~/ci/setup/answers.json` and freshly rendered `~/ci/setup/job.xml`. It refuses an existing destination and restarts the controller even if copying fails:

```bash
export JENKINS_HOME="$HOME/ci/jenkins/jenkins_home"  # actual controller home
python3 - <<'PY'
import json, os, re, shutil, subprocess
from pathlib import Path
answers = Path.home() / "ci/setup/answers.json"
rendered = answers.with_name("job.xml")
name = json.loads(answers.read_text())["job_name"]
assert re.fullmatch(r"[A-Za-z][A-Za-z0-9 ._-]{0,79}", name) and name == name.strip(), "Invalid job name"
home = Path(os.environ["JENKINS_HOME"]).resolve()
assert (home / "config.xml").is_file(), "Check the actual Jenkins home"
jobs = home / "jobs"
assert jobs.is_dir() and not jobs.is_symlink(), "Check the Jenkins jobs directory"
target = jobs / name
assert not target.exists() and not target.is_symlink(), "Job exists: use ensure-job"
assert rendered.is_file(), "Render job.xml first"
service = f"gui/{os.getuid()}"
plist = Path.home() / "Library/LaunchAgents/local.flutter-ci.jenkins.plist"
subprocess.run(["launchctl", "bootout", service + "/local.flutter-ci.jenkins"], check=True)
try:
    target.mkdir()  # exclusive creation; never overwrite an existing job
    shutil.copyfile(rendered, target / "config.xml")
finally:
    subprocess.run(["launchctl", "bootstrap", service, str(plist)], check=True)
PY
```

Open Jenkins after restart, verify the saved job configuration and run it once to establish app polling. A partial directory from a failed copy needs inspection before retrying; do not overwrite it blindly.

<a id="credentials"></a>
## Create credentials

Open **Manage Jenkins > Credentials > System > Global credentials > Add Credentials** (or the credential store scoped to the job). Assign a stable ID and select the kind below. Enter the secret/file only through protected administration; put only its ID in job parameters or answers.

| Purpose | Jenkins kind |
| --- | --- |
| Central/app HTTPS Git access | Username with password; use the Git provider token as password when required |
| Central/app SSH Git access | SSH Username with private key |
| Android keystore | Secret file |
| Android store password, key alias, key password | Three separate Secret text credentials |
| iOS signing certificate/private key `.p12` | Secret file |
| iOS P12 password | Secret text; bound signing requires a nonempty password |
| iOS `.mobileprovision` | Secret file |
| Firebase, Google Play or App Store Connect JSON | Separate Secret file credentials as selected |
| Azure Container Registry push | Username with password (service principal client ID and client secret, or registry token username/password) |

Signing credentials prove the build's identity; upload credentials authorize a service operation. They are separate bindings. Public app names, IDs, Dart defines and release notes can be compiled into/downloaded with the artifact; they must not contain secrets.

<a id="parameters"></a>
## Parameter rules and defaults

Download [PARAMETERS.csv](PARAMETERS.csv) for all 46 Jenkins job parameters, expected values, defaults, examples, descriptions and conditional requirements. Blank CSV defaults mean an empty string; original build/signing parameters have no implicit pipeline default; omitted ANDROID_ARTIFACT_TYPE uses apk for debug and aab for release. Examples illustrate individual fields and must be adapted together for the selected job; they are not a ready-to-import configuration. The CSV contains credential IDs only and excludes setup-only fields and runtime secret bindings.

The 47 uppercase names are keys inside the parameters object in [answers.example.json](../automation/answers.example.json). In setup answers, `DART_DEFINES` defaults to an empty object and `DART_DEFINE_FILE` defaults to an empty string. The template includes all fields used to render a job. FLUTTER_PROJECT_DIR may be empty or omitted to use the repository root. ANDROID_ARTIFACT_TYPE may be omitted; it defaults to apk for debug and aab for release. Upload fields may be omitted for compatibility: destinations default to none, Google Play track to internal, release status to draft, and upload strings to empty. Every supplied Choice key needs a valid choice even when unused. Examples below are illustrative, not values to copy without confirmation.

All values are case-sensitive. String parameters must be single-line without leading/trailing whitespace. Credential IDs accept letters, digits, underscores, dots and hyphens; they are references to credentials, not secrets.

The original build/signing values in the example are starting choices, not Jenkinsfile defaults. For the packaged topology they include `LINUX_AGENT_LABEL=flutter-linux`, `MACOS_AGENT_LABEL=flutter-macos` and `FLUTTER_IMAGE=flutter-ci:1.0`; saving a job does not provision those resources.

<a id="source"></a>
## App source and build selection

| Parameter | Type | Possible values / example | Short description |
| --- | --- | --- | --- |
| APP_REPOSITORY_URL | String | HTTPS, ssh://user@host/path, or user@host:path Git URL supplied for this job | Flutter repository to check out. No embedded passwords/tokens, query, fragment or whitespace. Current URL validation supports simple host/path characters, not arbitrary encoded URLs. |
| APP_BRANCH | String | Literal branch such as main, staging, feature/login or refs/heads/staging | App branch to build and poll. No wildcard, tag ref, pull-request ref or commit-selector mode. Must be a valid supported Git branch name. |
| APP_CREDENTIALS_ID | String | Credential ID such as app-git; empty for access needing no Jenkins credential | Git credentials for the app, separate from central-repository credentials. HTTPS normally uses Username with password/token; SSH uses SSH Username with private key. |
| FLUTTER_PROJECT_DIR | String | Empty or . for repository root; e.g. apps/mobile for a nested project | Directory containing pubspec.yaml, relative to APP_REPOSITORY_URL checkout. Omitted settings use root. Absolute paths, traversal and symlinks escaping the checkout are rejected. |
| BUILD_MODE | Choice | debug, release | Flutter build mode. No profile mode is exposed. |
| ANDROID_ARTIFACT_TYPE | Choice | apk, aab; omitted: apk for debug, aab for release | Android format to build, verify, archive and upload. Independent of BUILD_MODE; existing release signing applies to either format. Google Play requires release + aab. |
| PLATFORM | Choice | android, web, ios, all | all runs Web, Android and iOS; a native Mac worker is required for ios/all. No comma-separated platform subsets. |

<a id="identity"></a>
## App identity and public configuration

| Parameter | Type | Possible values / example | Short description |
| --- | --- | --- | --- |
| DART_DEFINES | Text | JSON object of user-defined keys and string values, or `{}` | Public compile-time settings for this job. Each entry becomes one Flutter argument. |
| DART_DEFINE_FILE | String | Empty or a relative file path such as `config/app.env` | Existing public defines file under the selected Flutter project, passed with `--dart-define-from-file`. |
| ANDROID_APPLICATION_ID | String | Dotted ID with each segment starting with a letter; remaining characters letters/digits/underscore | Exact Android install ID. Central adapter clears application-ID suffixes; namespace/source packages stay unchanged. |
| IOS_BUNDLE_ID | String | Dotted ID with alphanumeric segment starts and remaining letters/digits/hyphens | Exact iOS bundle ID; must match signing profile for device releases. |
| ANDROID_FLAVOR | String | Empty for unflavored apps, otherwise an existing name such as qa or staging; starts with a letter, then letters/digits/underscore/hyphen | Selects an existing native Android flavor. It does not create flavors. The project's actual flavor/AGP rules must also accept the name. |
| IOS_SCHEME | String | Runner, an existing shared scheme such as staging, or empty to use Runner; same simple name characters as above | Selects an existing shared Runner scheme. It does not create schemes. |

**Dart defines belong to the job.** Enter a JSON object in the Jenkins text field, or put the object under `parameters.DART_DEFINES` in setup answers. Use the keys your app reads. Each pair becomes one `--dart-define=key=value` argument for Flutter. A blank field or `{}` supplies zero inline defines. Keys must be unique, nonempty printable strings without an equals sign. String values may be empty and can include spaces, Unicode, commas and equals signs. Use a different saved object in each job that needs different settings.

`DART_DEFINE_FILE` can point to a public `.env` or JSON file in the selected app revision. Use a path relative to the directory containing `pubspec.yaml`, such as `config/app.env`. Paths may contain letters, digits, dots, underscores, hyphens, internal spaces and forward slashes. The runner checks that the path resolves to a file inside the selected Flutter project. Jenkins passes it to Flutter as one `--dart-define-from-file` argument alongside any inline arguments for tests and builds on all three platforms. A blank path skips the file. If the file and the inline object supply the same key, Flutter uses the inline value. [Flutter CLI option definitions](https://github.com/flutter/flutter/blob/3.47.0/packages/flutter_tools/lib/src/runner/flutter_command.dart#L750-L760)

Jenkins uses the job name to identify a configuration. An environment name or app title is optional and has meaning only if your app consumes a corresponding define. Android launcher labels, iOS display names and web titles come from the app source or selected native flavor or scheme. Android builds require the Android application ID, and iOS builds require the iOS bundle ID. A web-only job can omit both.

<a id="infrastructure"></a>
## Build infrastructure

| Parameter | Type | Possible values / example | Short description |
| --- | --- | --- | --- |
| LINUX_AGENT_LABEL | String | One literal label, 1-80 characters, alphanumeric first, then letters/digits/underscore/dot/hyphen; e.g. flutter-linux | Isolated Android/Web worker on a separate host/VM with its own Docker daemon and matching workspace paths. built-in/master and the counter label are rejected for selected Linux builds. |
| MACOS_AGENT_LABEL | String | Same label format; e.g. flutter-macos. built-in and master are rejected for ios/all | Native Mac worker on a separate host/account from the controller. Must be online with Xcode/Flutter; the counter label is rejected. |
| COUNTER_AGENT_LABEL | String | One dedicated agent label, default `flutter-counter` | Node owning the persistent counter database; all jobs must use the same persistent agent. Set up Git, Python 3.10+ and its database before enabling jobs. |
| FLUTTER_IMAGE | String | Docker image reference, optionally registry/port, tag or sha256 digest; e.g. flutter-ci:1.0 or registry.company.com/mobile/flutter:3.47.0 | Linux build image. No whitespace, command flags or embedded credentials. Use an image already built/pulled on the correct daemon. |

| Selected platform | Required native IDs | Required build worker settings |
| --- | --- | --- |
| web | None | `LINUX_AGENT_LABEL`, `FLUTTER_IMAGE` |
| android | `ANDROID_APPLICATION_ID` | `LINUX_AGENT_LABEL`, `FLUTTER_IMAGE` |
| ios | `IOS_BUNDLE_ID` | `MACOS_AGENT_LABEL` |
| all | Both native IDs | Both worker labels and `FLUTTER_IMAGE` |

Unused fields in this table can be omitted or left empty. Every job uses the dedicated counter agent. Existing jobs targeting `built-in` or `master` need the [counter migration](ISOLATION.md#counter-migration) before selecting the new tooling revision.

<a id="android-signing"></a>
## Android release signing

| Parameter | Type | Possible values / example | Short description |
| --- | --- | --- | --- |
| ANDROID_RELEASE_SIGNING | Choice | jenkins, project | jenkins uses bound credentials; project preserves the app's existing signing configuration; final release artifacts must be signed with a non-debug certificate. Used for Android release builds. |
| ANDROID_KEYSTORE_CREDENTIAL_ID | String | Secret file credential ID, e.g. android-release-keystore; empty when unused | Keystore file for central release signing. |
| ANDROID_STORE_PASSWORD_CREDENTIAL_ID | String | Secret text credential ID, e.g. android-store-password; empty when unused | Keystore password reference. |
| ANDROID_KEY_ALIAS_CREDENTIAL_ID | String | Secret text credential ID, e.g. android-key-alias; empty when unused | Signing key alias reference. |
| ANDROID_KEY_PASSWORD_CREDENTIAL_ID | String | Secret text credential ID, e.g. android-key-password; empty when unused | Signing key password reference. |

For android/all + release + jenkins, all four IDs must be nonempty and resolve to the stated credential types. In project mode all four central IDs must be empty in setup answers. Project signing may still use a debug key; this mode is not proof of store-ready signing. Debug builds do not bind these release credentials.

<a id="ios-signing"></a>
## iOS release signing

| Parameter | Type | Possible values / example | Short description |
| --- | --- | --- | --- |
| IOS_RELEASE_SIGNING | Choice | jenkins, existing-keychain | jenkins imports bound signing material into an ephemeral keychain; existing-keychain uses already usable Mac credentials. |
| IOS_TEAM_ID | String | Exactly 10 uppercase letters/digits, e.g. ABCDE12345; empty when no iOS release is selected | Apple developer team used to build/export. Use the actual team, not the example. |
| IOS_EXPORT_METHOD | Choice | app-store-connect, release-testing, debugging, enterprise | Xcode export method: App Store Connect artifact, release testing, development/debugging, or enterprise distribution. Does not upload the IPA. Must match the available Apple signing assets. |
| IOS_SIGNING_STYLE | Choice | manual, automatic | Xcode signing style. Bound Jenkins P12/profile mode requires manual; automatic is supported only through existing-keychain mode. |
| IOS_PROFILE_NAME | String | Exact Name from the selected provisioning profile, empty when optional | Required for manual iOS release signing. This is the profile Name, not its filename/UUID/credential ID. No quotes, backslash, dollar sign or backtick. |
| IOS_CODE_SIGN_IDENTITY | Choice | Apple Distribution, Apple Development | Certificate identity category; choose one matching the export/profile. |
| IOS_P12_CREDENTIAL_ID | String | Secret file credential ID, e.g. ios-distribution-p12; empty when unused | P12 containing signing certificate and private key. |
| IOS_PASSWORD_CREDENTIAL_ID | String | Secret text credential ID, e.g. ios-p12-password; empty when unused | P12 password reference. Current bound-signing runner requires a nonempty password. |
| IOS_PROFILE_CREDENTIAL_ID | String | Secret file credential ID, e.g. ios-staging-profile; empty when unused | Provisioning-profile file reference. |

For ios/all + release: Team ID is required; manual style also requires profile Name. With jenkins, all three credential IDs are required and style must be manual. The profile must explicitly match the configured team, bundle ID and Name; wildcard profiles are not accepted by the bound-signing adapter.

With existing-keychain, all three Jenkins signing IDs must be empty, including in setup for non-iOS/debug jobs. The Mac must already have a usable identity/profile. Debug builds create an unsigned simulator ZIP and need no Apple signing assets.

Bound signing creates an ephemeral keychain, validates profile team/app/name, exports and verifies the IPA, and cleans up temporary signing material. Existing shared Runner schemes are supported; custom app targets/extensions need a central adapter. iOS dependencies live in [scripts/ios/Gemfile](../scripts/ios/Gemfile), never in an app Gemfile. Actual Xcode simulator/release builds are required to establish host compilation and signing success.

<a id="uploads"></a>
## Upload parameters

Uploads run after the platform artifact is successfully built, verified and archived. Destinations are independent saved job settings; `PLATFORM=all` uses each platform's setting. Existing jobs with no upload parameters continue to build/archive only. Service preparation is described in the destination sections below.

| Parameter | Type | Possible values / default | Short description |
| --- | --- | --- | --- |
| ANDROID_UPLOAD_DESTINATION | Choice | none, firebase, google; default none | Archive only, Firebase App Distribution, or Google Play. |
| IOS_UPLOAD_DESTINATION | Choice | none, firebase, appstore; default none | Archive only, Firebase App Distribution, or App Store Connect/TestFlight upload. |
| WEB_UPLOAD_DESTINATION | Choice | none, acr | none archives only; acr creates a Web serving Docker image and pushes to Azure Container Registry. |
| ACR_LOGIN_SERVER | String | e.g. myregistry.azurecr.io | Registry login DNS hostname, without scheme, port or path. Required for acr. |
| ACR_CREDENTIALS_ID | String | e.g. acr-web-push | Jenkins Username with password credential ID. Required for acr. |
| WEB_IMAGE_REPOSITORY | String | e.g. team/my-web-app | Lowercase Docker repository path in the registry. Required for acr. |
| WEB_IMAGE_TAG | String | Empty or a readable tag prefix of up to 40 characters, e.g. release-1.2 | CI always appends source scope, reserved Web number, app commit and a random publication token. This is not an exact reusable tag. |
| FIREBASE_ANDROID_APP_ID | String | Empty or 1:1234567890:android:abc123 | Required for selected Android Firebase upload; Firebase app ID, not Android package name. |
| FIREBASE_IOS_APP_ID | String | Empty or 1:1234567890:ios:abc123 | Required for selected iOS Firebase upload; Firebase app ID, not bundle ID. |
| FIREBASE_GROUPS | String | Empty or qa-team,internal-testers | Comma-separated group aliases without spaces; letters, digits, underscores and hyphens. Empty uploads without selecting tester groups. |
| FIREBASE_CREDENTIALS_ID | String | Empty or firebase-distribution | Jenkins Secret file ID holding a Google service-account JSON with Firebase App Distribution access. Required for either selected Firebase destination. |
| GOOGLE_PLAY_CREDENTIALS_ID | String | Empty or google-play-upload | Jenkins Secret file ID holding Google Play service-account JSON. Required for selected google destination. |
| GOOGLE_PLAY_TRACK | Choice | internal, alpha, beta, production; default internal | Google Play track for the uploaded release. |
| GOOGLE_PLAY_RELEASE_STATUS | Choice | draft, completed; default draft | draft retains a draft release; completed requests release on the selected track, subject to Play requirements/review. |
| APPSTORE_API_KEY_CREDENTIALS_ID | String | Empty or appstore-upload | Jenkins Secret file ID holding Fastlane App Store Connect API-key JSON. Required for selected appstore destination. |
| UPLOAD_RELEASE_NOTES | String | Empty by default; up to 500 characters | Optional trimmed single-line release notes; no secrets. |

Android builds, archives and uploads the format selected by ANDROID_ARTIFACT_TYPE. For Firebase without Google Play linkage, select apk; use BUILD_MODE=release for a signed release APK. Firebase AAB distribution requires Google Play linkage and its prerequisites. Google Play requires BUILD_MODE=release, ANDROID_ARTIFACT_TYPE=aab and correct signing. iOS uploads require BUILD_MODE=release and a signed IPA: Firebase accepts IOS_EXPORT_METHOD=release-testing, debugging or enterprise; appstore requires app-store-connect. Simulator archives cannot be uploaded. The appstore destination uploads the binary to App Store Connect for TestFlight; it does not submit an App Review request or automatically release the app publicly.

Signing credentials and upload credentials serve separate purposes. Upload credentials are bound only in the upload stage, after artifact archival. An upload failure fails the build while preserving its archived artifact. Selecting an upload destination enables uploads on automatic SCM builds too.

Only selected platforms run their upload stage. All supplied upload values still undergo syntax/choice validation, even for an unused platform. `none` archives without uploading. All Fastlane dependencies stay in the separate central [scripts/upload/Gemfile](../scripts/upload/Gemfile); Firebase, Google Play and App Store Connect all use central Fastlane. Firebase uses the locked `fastlane-plugin-firebase_app_distribution` plugin. No Fastfile, store metadata or Firebase SDK/config files are installed in an app repository. The pipeline prepares dependencies before binding upload credentials.

Service-tool output is suppressed to avoid credential leakage; failures identify the destination and exit code. Check the destination console for permissions, app registration, signing and version uniqueness. Tests of validation or stubs are not proof of a real upload; see [recorded validation](OPERATIONS.md).

<a id="firebase"></a>
## Firebase App Distribution

Set `ANDROID_UPLOAD_DESTINATION=firebase` and/or `IOS_UPLOAD_DESTINATION=firebase` on the selected job. Existing Firebase job settings continue to work after selecting a central revision with this Fastlane implementation.

Register the Android package name/iOS bundle ID in the intended Firebase project and enable App Distribution. Copy the Firebase **App ID** into FIREBASE_ANDROID_APP_ID or FIREBASE_IOS_APP_ID; it is different from the native package/bundle ID. Create tester groups and put their aliases in FIREBASE_GROUPS, for example `qa-team,internal-testers`, or leave it empty to upload without selecting groups. Registering an app is sufficient when only App Distribution is used; no Firebase SDK installation is needed. See the official [Android Fastlane guide](https://firebase.google.com/docs/app-distribution/android/distribute-fastlane) and [iOS Fastlane guide](https://firebase.google.com/docs/app-distribution/ios/distribute-fastlane).

Provide a service-account JSON with Firebase App Distribution permissions as a Jenkins Secret file and set FIREBASE_CREDENTIALS_ID to its credential ID. The central runner passes that bound file to the Fastlane action as `service_credentials_file`. Configure access according to [Firebase service-account authentication](https://firebase.google.com/docs/app-distribution/authenticate-service-account).

Set ANDROID_ARTIFACT_TYPE=apk to distribute an APK, or aab to distribute an Android App Bundle. BUILD_MODE still selects debug or release and the existing signing configuration still applies. For AABs, complete [Firebase's Google Play linkage and AAB prerequisites](https://firebase.google.com/docs/app-distribution/android/distribute-fastlane?apptype=aab) first. An APK does not need that linkage.

For iOS, set BUILD_MODE=release and IOS_EXPORT_METHOD to release-testing, debugging or enterprise, with matching signing material. Simulator ZIPs and app-store-connect exports are rejected for this destination. Device registration/provisioning must permit installation by the intended testers. The Mac agent must have Ruby/Bundler in its service PATH; the pipeline installs the locked upload bundle before binding credentials. Firebase CLI is not required. See [Mac setup](SETUP_MACOS.md).

UPLOAD_RELEASE_NOTES optionally supplies one line of notes, up to 500 characters. This is public release text, not a place for credentials.

<a id="google-play"></a>
## Google Play

Set ANDROID_UPLOAD_DESTINATION=google and BUILD_MODE=release. The pipeline uploads the verified AAB using central Fastlane. The app must already exist in Play Console, with initial setup completed and a suitable previously uploaded build as required by [Fastlane's Play setup](https://docs.fastlane.tools/actions/upload_to_play_store/). Configure an Android Publisher service account with access to the specific app; save its JSON as a Jenkins Secret file and reference it with GOOGLE_PLAY_CREDENTIALS_ID. Follow [Google Play API access setup](https://developers.google.com/android-publisher/getting_started).

Choose GOOGLE_PLAY_TRACK from internal, alpha, beta or production. The default is internal. GOOGLE_PLAY_RELEASE_STATUS defaults to draft; completed requests release on the selected track, subject to Play review and account/app requirements. A draft upload is not automatically available to testers. In particular, choosing production/completed can lead to a public release after Google's requirements are satisfied.

Use the correct upload signing key and an unused, increasing Android version code. The pipeline uses the app's existing version; it does not automatically increment it. UPLOAD_RELEASE_NOTES is optional and supplies the en-US changelog. Listing metadata and screenshots are not uploaded.

<a id="appstore"></a>
## App Store Connect / TestFlight

Set IOS_UPLOAD_DESTINATION=appstore, BUILD_MODE=release and IOS_EXPORT_METHOD=app-store-connect. Configure iOS distribution signing separately as described in [iOS release signing](#ios-signing).

Create the app record in App Store Connect with the matching bundle ID and prepare an API key with access to upload builds. The Jenkins Secret file must contain the Fastlane API-key JSON fields `key_id`, `issuer_id` and `key` (the private P8 contents as a JSON string with escaped newlines). A raw P8 file alone is not this JSON. Create/store the file through protected local administration; do not paste it in chat or commit it. Set APPSTORE_API_KEY_CREDENTIALS_ID to the Jenkins credential ID. See [Fastlane's API-key JSON format](https://docs.fastlane.tools/app-store-connect-api/) and [upload_to_testflight](https://docs.fastlane.tools/actions/upload_to_testflight/).

UPLOAD_RELEASE_NOTES optionally supplies TestFlight changelog text. This destination uploads the binary to App Store Connect for TestFlight. It does not submit to App Review, select external tester groups, or automatically release publicly. Apple processing, compliance questions and tester availability still need completion in App Store Connect. Use a new acceptable build number for subsequent uploads; this pipeline does not change app versioning automatically.

<a id="setup-fields"></a>
## Setup-only fields

These are not additional uppercase Jenkins job parameters. They live in answers.json or the Pipeline SCM configuration.

| Field | Possible values / example | Short description |
| --- | --- | --- |
| schema_version | Integer 1 | Current answers schema. |
| confirmed | Boolean true to execute; example starts false | Records that actual public settings were confirmed. |
| project_id | 1-80 characters; letter first, then letters/digits/dot/underscore/hyphen | Ownership marker for managed jobs/nodes; not an application ID. |
| job_name | 1-80 characters; letter first, then letters/digits/spaces/dot/underscore/hyphen; no leading/trailing spaces | Flat Jenkins job name; folder paths are not supported by the helper. |
| jenkins.url | HTTP(S) Jenkins base URL, optionally a context path; no embedded credentials/query/fragment | Target Jenkins instance. |
| jenkins.poll_schedule | Empty to disable, supported five-field Jenkins cron such as H/5 * * * *, or @hourly/@daily/@midnight/@weekly/@monthly/@yearly/@annually | Poll SCM schedule. Five-field syntax supports H/ranges/lists/positive steps within field ranges. No multiline TZ directive. |
| ci.repository_url | Same supported Git URL forms as APP_REPOSITORY_URL | This central CI repository, not the app. |
| ci.ref | Branch name, refs/heads/name, refs/tags/name, or full 40/64-character hexadecimal commit | Tooling revision. A bare name selects a branch; use refs/tags/ for a tag. Pin a reviewed version. |
| ci.script_path | Repository-relative path, normally Jenkinsfile; no traversal | Pipeline script inside central SCM. |
| ci.credentials_id | Git credential ID or empty when unnecessary | Access to central SCM; independent of APP_CREDENTIALS_ID. |

<a id="host-inputs"></a>
## Host inputs and runtime bindings

The counter node also requires Python 3.10+ and a persistent local database path.
Host OS/access, Docker context/storage/port, Xcode installation and Mac node name/root are provisioning inputs, not app configuration. The node helper takes --agent-name, --remote-fs and --secret-file; see [helper workflow](#automation) and host setup for [Windows/WSL](SETUP_WINDOWS_WSL.md), [Linux](SETUP_LINUX.md) or [macOS](SETUP_MACOS.md).

| Name | Value / purpose |
| --- | --- |
| CI_BUILD_COUNTER_DB | Required protected environment setting on the counter agent. Use the absolute path of its persistent local SQLite database outside all workspaces and caches. |
| CI_RESERVATION_TOKEN / CI_RESERVATION_OWNER | Internal non-secret UUID4 allocator identity and owning-run marker, persisted on the Jenkins run before reservation; never configure them as job/global environment values |
| CI_APP_BUILD_NUMBER | Internal reserved app number passed to Flutter; never a job parameter. Distinct from Jenkins BUILD_NUMBER. |
| FLUTTER_VERSION | Host image/Mac preflight version; packaged example 3.47.0 |
| ANDROID_CMDLINE_TOOLS_VERSION | Numeric Android tools archive version; packaged example 15859902 |
| JENKINS_BASE_IMAGE | Host build base; packaged example jenkins/jenkins:2.568.3-jdk21 |
| JENKINS_HTTP_PORT | Available host TCP port; packaged default 8080 |
| DEVELOPER_DIR | Mac Xcode developer path, e.g. /Applications/Xcode.app/Contents/Developer |
| JENKINS_USER / JENKINS_API_TOKEN | Protected setup-helper authentication; never put secrets in public parameters or answers |
| ANDROID_KEYSTORE_FILE / ANDROID_STORE_PASSWORD / ANDROID_KEY_ALIAS / ANDROID_KEY_PASSWORD | Runtime bindings created by Jenkins from the four Android credential IDs; do not add them as public job parameters |
| IOS_P12_FILE / IOS_P12_PASSWORD / IOS_PROFILE_FILE | Runtime bindings created by Jenkins from the three iOS credential IDs; do not add them as public job parameters |
| ACR_USERNAME / ACR_PASSWORD | Runtime Username with password binding for ACR only; not public parameters |
| FIREBASE_CREDENTIALS_FILE / GOOGLE_PLAY_CREDENTIALS_FILE / APPSTORE_API_KEY_FILE | Runtime secret-file bindings created only for the selected upload stage; not public parameters |

CI_ROOT, CI_COMMIT, APP_COMMIT, WORKSPACE, CI_ACTION and CI_PLATFORM are internal build context, not user configuration.

<a id="examples"></a>
## Example jobs and artifacts

For example, create `App_dev`, then copy it as `App_uat`. Set each job's app Git URL, branch, build mode, platform and Dart defines. The names are labels for your team. Both jobs may follow the same branch or use separate branches. Run each job once to establish its polling baseline.

| Upload example | Saved settings in addition to required build/signing values |
| --- | --- |
| Android QA APK | `PLATFORM=android`, `BUILD_MODE=release`, `ANDROID_ARTIFACT_TYPE=apk`, `ANDROID_UPLOAD_DESTINATION=firebase`; Firebase Android app ID, credential ID and optional groups |
| Android Play draft | `PLATFORM=android`, `BUILD_MODE=release`, `ANDROID_ARTIFACT_TYPE=aab`, `ANDROID_UPLOAD_DESTINATION=google`, `GOOGLE_PLAY_TRACK=internal`, `GOOGLE_PLAY_RELEASE_STATUS=draft`; Play credential ID |
| iOS Firebase testers | `PLATFORM=ios`, `BUILD_MODE=release`, `IOS_EXPORT_METHOD=release-testing`, `IOS_UPLOAD_DESTINATION=firebase`; Firebase iOS app ID, credential ID and optional groups |
| iOS TestFlight | `PLATFORM=ios`, `BUILD_MODE=release`, `IOS_EXPORT_METHOD=app-store-connect`, `IOS_UPLOAD_DESTINATION=appstore`; API-key credential ID |
| Web archive | `PLATFORM=web`, `WEB_UPLOAD_DESTINATION=none` |

For `PLATFORM=all`, choose Android and iOS destinations independently; Web may independently use `none` or `acr`. A shared Firebase credential must have access to both apps if both destinations are Firebase.

Outputs are under `app/<FLUTTER_PROJECT_DIR>/build/ci/<BUILD_MODE>/<platform>/` (omit the directory segment for root projects) in the Jenkins workspace and downloadable from the build's **Artifacts** page:

| Platform | Mode | Artifact | Signing |
| --- | --- | --- | --- |
| Android | debug | `app.apk` or `app.aab`, selected by ANDROID_ARTIFACT_TYPE; default APK | Normal debug signing |
| Android | release | `app.apk` or `app.aab`, selected by ANDROID_ARTIFACT_TYPE; default AAB | Configured Android signing |
| Web | debug or release | `app.zip` | None |
| iOS | debug | `app.zip` | Unsigned simulator archive |
| iOS | release | `app.ipa` | Apple device-release signing |

Native outputs are checked against the requested native IDs. Each successful output also has a `SUCCESS` marker containing exactly `<mode> <platform>` followed by a newline. Jenkins checks the exact file, marker, platform, build mode and recorded SHA-256 before archiving. Upload validation also requires a nonempty artifact and matching marker; a file merely existing does not establish a successful build. Archives remain downloadable if the later upload fails.

### Update an existing job’s Dart defines

1. Jobs that already use `DART_DEFINES` can keep their current settings. To use an existing file as well, add `DART_DEFINE_FILE` and enter its project-relative path. Jobs migrating from an older file-based configuration can keep that path and add the `DART_DEFINES` text field with `{}` or any inline overrides.
2. If the job used the old `APP_NAME` or `ENVIRONMENT` fields, remove them and supply the keys your app consumes in either define source. Supply any legacy `API_BASE_URL` value only if your app expects that key. Review app-owned launcher labels, display names and web titles when migrating a job that used Jenkins to override them.
3. Update the job to the matching central revision and save or re-render its configuration. Rebuild to produce artifacts under the new path and provenance format. Existing Jenkins archives remain available by build number.

Use public values only. Dart defines are compiled into distributed apps. Keep signing and publishing secrets in Jenkins credentials.

### Nested Flutter project example

For a Git repository containing `apps/mobile/pubspec.yaml`, set `FLUTTER_PROJECT_DIR=apps/mobile`. For a file at `apps/mobile/config/app.env`, enter `config/app.env` in `DART_DEFINE_FILE`. You can also set `DART_DEFINES` on this job.

Leave FLUTTER_PROJECT_DIR empty for pubspec.yaml at the repository root. A literal
`.` is also accepted. Checkout and polling still use the whole Git repository;
validation, analysis, tests, builds and upload artifact lookup use the selected
Flutter directory on both Linux and Mac.

<a id="web-acr"></a>
## Web Docker image and Azure Container Registry

Set these saved job values to build and push a Web image after Web ZIP archival:

```text
PLATFORM=web
WEB_UPLOAD_DESTINATION=acr
ACR_LOGIN_SERVER=myregistry.azurecr.io
ACR_CREDENTIALS_ID=acr-web-push
WEB_IMAGE_REPOSITORY=team/my-web-app
WEB_IMAGE_TAG=
```

Create `acr-web-push` as a Jenkins **Username with password** credential. For an
Azure service principal, username is its application/client ID and password is
its client secret. Grant push/pull access to the target repository using the
registry's configured permission model. Use the actual login server reported by
Azure, including any regional/DNL suffix; no Azure subscription, tenant or secret
belongs in public job settings. See [Microsoft's service-principal authentication
guide](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-auth-service-principal).

The separate Linux-build worker needs Python 3.10+, Docker CLI and a working Docker
daemon/context. The controller has no Docker socket or image build role. Worker Macs use their own Python and Docker Desktop. Azure CLI is not required.

The central runner verifies the Web ZIP and SUCCESS marker, extracts only its
static contents into a disposable build context, and uses the central Dockerfile
and nginx configuration. App Dockerfiles and app scripts are not executed by
this packaging step. The resulting image targets linux/amd64, serves HTTP on
port 8080 and falls back to index.html for SPA routes at the site root. TLS and
subpath hosting require configuration in the consuming hosting service.

The image is built before registry login. Docker authentication uses password
stdin and a temporary Docker configuration; credentials are excluded from build
arguments, build context and image layers. The runner records the exact pushed digest in IMAGE.json and prints a digest
reference. Jenkins archives IMAGE.json after credentials leave scope. Failed pushes
or missing/ambiguous digest results fail the job while retaining the Web ZIP.
This pushes an image only; it does not provision ACR or deploy/restart Azure apps.
Uploads default to none, so older jobs remain build/archive only.

<a id="versioning"></a>
## Persistent app versions and build numbers

Keep the user-visible version in the selected Flutter project's `pubspec.yaml`,
for example `version: 1.4.0+1`. CI leaves that file unchanged and overrides only
the numeric build component with Flutter's `--build-number`. A literal conventional
`major.minor.patch[+build]` version is required for provenance recording.

All jobs use the same dedicated counter agent (default label `flutter-counter`).
Set `CI_BUILD_COUNTER_DB` on that agent to an absolute local path. It must be a
persistent database outside the agent’s workspace. The stage sends reserved
numbers to the build workers. See [agent setup](ISOLATION.md#counter-agent).
The stage runs before quality checks, so validation/build failures can leave gaps.

Counter keys are independent of job name, source branch and app version:

| Platform | Counter key |
| --- | --- |
| Android | android:<ANDROID_APPLICATION_ID> |
| iOS | ios:<IOS_BUNDLE_ID> |
| Web | web:<APP_REPOSITORY_URL>#<FLUTTER_PROJECT_DIR> (root directory normalized to .) |

Jobs using the same app ID share a counter even if their environments differ.
Changing an app ID creates a new stream that must be initialized. For Web, keep
the repository URL spelling consistent across jobs. Reservations are transactional
and durable. Failed runs never return numbers. A resumed execution of the same
Jenkins run retains its persisted reservation token and number. A new run, replay
or Restart from Stage receives a new token and number, even if a job URL/build
number is reused. Do not resume an old execution to publish changed source.

### Initialize before the first build

On the counter agent, run the central helper as the agent service user. Set `CI_BUILD_COUNTER_DB` in this shell to the same protected path used by its service. Seed each selected key with the highest number already distributed
(or 0 for a genuinely new app). Example: last-used 126 makes the next build 127.
Never infer the floor solely from pubspec.yaml.

```bash
python3 scripts/build_numbers.py init \
  --db "${CI_BUILD_COUNTER_DB:?Set the counter agent database path}" \
  --key "android:${ANDROID_APPLICATION_ID:?Set the job Android ID}" --last-used 126
python3 scripts/build_numbers.py init \
  --db "$CI_BUILD_COUNTER_DB" \
  --key "ios:${IOS_BUNDLE_ID:?Set the job iOS ID}" --last-used 126
python3 scripts/build_numbers.py status \
  --db "$CI_BUILD_COUNTER_DB" \
  --key "android:${ANDROID_APPLICATION_ID:?Set the job Android ID}"
```

For existing builds, [migrate the database](ISOLATION.md#counter-migration)
before switching jobs. Initializing an empty database would lose historical
reservations and pending uploads.

For a web project at the repository root, use `--key "web:${APP_REPOSITORY_URL:?Set the job repository URL}#."`. Use the exact URL spelling saved in the job.
Initialization can raise an existing floor but never lower it. Normal builds
refuse missing, corrupt or uninitialized state; they never silently restart at 1.
Counter values are limited to 1 through 2100000000.

Each archived `BUILD.json` records the source version, reserved app number,
platform, build mode, app/tooling commits and Jenkins run. Android's central native
adapter sets versionCode to the reservation; iOS verifies CFBundleVersion in the
built app. No --build-name override is added. Web Docker tags include their own persistent Web reservation plus source
scope and a publication token; the Web app build receives the same reserved number.

Back up the counter agent database and Jenkins home in the same idle window. Use the [backup and migration procedure](ISOLATION.md#counter-migration). After restoring an old backup, reconcile each
floor against already distributed builds before resuming. Do not share SQLite
over a network filesystem; multiple controllers require a shared allocation service.
Native uploads use the shared publication lock and persistent acceptance floor
described below. Initialize publication state before enabling uploads; artifacts
remain archived when publishing is blocked.

## Hardened controller and worker setup

Follow [Isolation](ISOLATION.md) for required separate hosts, exclusive worker
nodes, permission setup and existing-controller migration. The controller has zero built-in executors. New bootstrap grants only the explicit
admin account administrator rights; existing security settings need a deliberate
backed-up migration and are not silently replaced.

### Unique Web image tags and publication receipts

Each publish gets a unique tag with the structure:

```text
[optional-prefix-]<scope12>-b<reserved-web-number>-<commit12>-<publication-token24>
```

The source scope is a hash of the app Git repository URL and normalized Flutter
project directory. The persistent number is shared by jobs building that source;
the publication token keeps independent publish attempts distinct even when
retrying one reservation. Jenkins per-job BUILD_NUMBER is recorded for provenance
but is not used to guarantee tag uniqueness. Linux/Android/iOS app versions are
not changed by this tagging scheme.

WEB_IMAGE_TAG is now an optional prefix, not an exact mutable tag or alias.
Existing values longer than 40 characters must be shortened. No shared staging,
production or latest alias is updated automatically. Read the generated reference
from the archived receipt instead of constructing an old tag in a deployment.

Before packaging, the runner checks BUILD.json matches the selected Web number,
app commit, build mode and platform. It builds using the invocation's unique tag
and records Docker's image ID separately from the pushed manifest digest. After
a successful push, it validates that push's final digest line and atomically
writes IMAGE.json beside the Web ZIP. The receipt includes image_reference,
digest_reference, digest, image_id, artifact_sha256 and Jenkins/source provenance.

Deploy using `digest_reference`, for example
`myregistry.azurecr.io/team/web@sha256:<64 hex characters>`. That reference selects
the exact pushed content even if a registry tag is changed later. Registry-side
retention must preserve deployed digests. A failed receipt step can follow a
successful remote push; the job reports failure and does not claim rollback.
Old receipts are removed before a new selected publish attempt. This step does
not provision Azure deployment, scan image contents, or establish live registry
acceptance; staged push/pull and HTTP tests remain required.

The digest parser follows Docker's [documented push result format](https://docs.docker.com/reference/cli/docker/image/push/).
An incompatible Docker output format fails the job rather than producing a
success receipt with an unverified digest.

### Run-scoped reservation identity

Build-number allocation uses `jenkins-run-v1:<UUID4>` rather than BUILD_URL.
The pipeline persists a random CI_RESERVATION_TOKEN and a marker derived from
Jenkins run start time, run number and job name before calling the allocator.
A resumed run reuses its saved token. Values copied from an older run are
discarded when the owner marker differs; corrupt same-owner state fails closed.
This avoids reusing an old reservation when a job is deleted/recreated, its
Jenkins number is reset, or a new run copies an earlier execution's environment.
The marker is only a guard; the random UUID is the database identity.

These are internal provenance values, not authentication credentials or public
parameters. BUILD.json and IMAGE.json record reservation_token so the archived
artifact can be traced to its database reservation. Web publishing compares a
present runtime token with BUILD.json before creating an image. BUILD_URL remains
a descriptive link and does not control number allocation.

Existing counter databases and historical URL-based audit rows are preserved;
there is no schema migration or counter reset. Stop scheduling and let in-flight
runs finish at their pinned old revision before updating to this pipeline/tooling
revision together. New token-based reservations continue above the current floor.
An old pipeline invoking the new allocator without its token fails before
allocation. Do not manually copy or edit token/owner values between runs.

Run identity and counter state depend on Jenkins storage durability. Back up both
Jenkins home and the counter database consistently, reconcile restored floors
against published builds, and do not clone an active controller against the same
database. Live controller restart/replay testing is still required; this change
is separate from the native publication ordering gate described below.

### Ordered native publishing across jobs

Android/iOS uploads use a shared Jenkins lock keyed by platform and native app
ID. Job name, destination and Play track do not split the lock or
last-published floor. Jobs sharing an identity therefore cannot independently
upload an older build after a newer build has been accepted by any destination.
Different app identities can publish independently. Web's unique image tags do
not use this native store gate. No new public job parameter is required.

Install the pinned [Lockable Resources plugin](https://plugins.jenkins.io/lockable-resources/)
`1579.vf54f8418ffb_2` on existing controllers before using this revision; the
packaged controller image includes it. Follow the backed-up plugin upgrade
procedure. Lock names are `flutter-publish-<platform>-<appID>` and are created by
the pipeline. Do not rename/bypass those locks across jobs sharing an identity.

Dependency installation and local BUILD.json provenance verification occur before
the gate. Under the lock, the trusted counter host verifies the run's reservation
and persists a pending attempt before upload credentials are bound. Only numbers
strictly greater than last_published are eligible. Successful provider command
completion advances the floor after credential cleanup; this means accepted
upload, not App Review approval or public release. The counter executor is
released during the remote upload and while a job waits for a lock.

#### Initialize native publication state

Pause affected jobs and finish existing uploads before updating pipeline/tooling
together. Preserve and back up the counter database. On its trusted agent, as the
agent service user, initialize each native identity that will upload:

```bash
python3 scripts/publication_state.py init \
  --db "${CI_BUILD_COUNTER_DB:?Set the counter agent database path}" \
  --key "android:${ANDROID_APPLICATION_ID:?Set the job Android ID}" --last-published 126
python3 scripts/publication_state.py status \
  --db "$CI_BUILD_COUNTER_DB" \
  --key "android:${ANDROID_APPLICATION_ID:?Set the job Android ID}"
```

Use the highest previously accepted build number across all configured destinations,
or 0 for a genuinely new app. The counter must already exist with last_used at
least that high. Repeat for each selected iOS bundle ID on the same counter agent.

Initialization explicitly adds publication tables to the existing database without
resetting counters, reservations or schema version. It never lowers an accepted
floor or clears a pending attempt. Missing/uninitialized publication state blocks
selected native uploads. Build-only jobs with destinations none are unaffected.

#### Recover an uncertain upload

If an upload, credential binding, controller transition or Jenkins execution fails
after begin, the pending record remains. Retrying the same run does not blindly
upload again. No automatic expiry/release is used because the provider may have
accepted the upload before Jenkins lost its response. Archived artifacts remain.

Before resolving anything, pause affected jobs and ensure the original uploader
has stopped or finished. Inspect the exact artifact/build number in the provider
and wait for unsettled upload/processing operations to become clear. Never mark
an attempt not-published while its uploader can still complete: that could let an
older upload finish after a newer one. If acceptance is uncertain, leave it pending.

Read `status` and copy its exact pending run_id/number into the resolution command:

```bash
python3 scripts/publication_state.py resolve \
  --db "${CI_BUILD_COUNTER_DB:?Set the counter agent database path}" \
  --key "android:${ANDROID_APPLICATION_ID:?Set the job Android ID}" \
  --run-id 'jenkins-run-v1:replace-with-pending-uuid' \
  --number 127 --outcome published
```

Use `published` only after confirming acceptance; it advances the floor and
prevents another upload of that number. Use `not-published` only after confirming
no acceptance and no uploader in flight; it leaves the floor unchanged and permits
a controlled retry. Both outcomes remain in the audit table. Admin resolution
is deliberately manual; never erase pending rows or reset the database.

This strict gate does not promote the same build number from Firebase to Play or
between destinations after acceptance; that needs a separate reviewed promotion
workflow. Service acceptance from uploads outside this pipeline is not discovered
automatically: reconcile the floor before resuming CI. All jobs must use the same
controller, lock convention and counter database. Multiple independent controllers
require a shared publication coordinator. CI_PUBLICATION_ALLOWED is an internal
flow marker, not an authentication credential or security boundary; provider
credentials and trusted central pipeline administration remain the authority.

### Final native artifact verification

The pipeline verifies the artifact produced by the native toolchain before copying
it to CI output, writing BUILD.json or marking SUCCESS:

| Artifact | Required final checks |
| --- | --- |
| Android APK | Package ID; versionName equals the source version; versionCode equals the reserved number; apksigner verification and one signer certificate |
| Android AAB | Package ID and final versions from raw/compiled manifest values; all JAR payload entries read and signature-verified; exactly one consistent valid signer |
| iOS IPA | Bundle ID; CFBundleShortVersionString equals source version; CFBundleVersion equals reserved number; strict/deep codesign verification with an Apple trust anchor and the configured team |
| iOS simulator ZIP | Bundle ID and final version/build number; explicitly recorded as unsigned-simulator |

For Android Jenkins release signing, the actual signer SHA-256 must match the
certificate exported from the selected keystore/alias. Passwords are passed to
keytool through the environment, not command arguments, and tool diagnostics are
suppressed/sanitized. APK checks use the Android SDK apksigner; AAB full-payload
checks use the central Java helper and require a working JDK 17+. Both debug and
release Android artifacts must have valid signatures. Release artifacts signed
with an Android Debug certificate now fail, including project-signing mode.
Project-signing certificates are integrity-checked but have no external expected
fingerprint unless Jenkins signing is selected. Multi-signer/rotated-signature
layouts require a reviewed adapter rather than silently accepting an unknown signer.

Android app-signing certificates may be self-signed: verification checks payload
integrity and, for Jenkins signing, the configured keystore match. It does not
establish Google Play enrollment or installation compatibility. iOS verification
rejects ad-hoc signatures and wrong/missing Apple team identifiers. Simulator
artifacts remain intentionally unsigned and cannot pass native upload verification.
See the official [Android signing verifier](https://developer.android.com/tools/apksigner)
and [Apple signature requirements](https://developer.apple.com/library/archive/technotes/tn2318/).

BUILD.json now records the actual verified native version, number, identity and
signature result under verified, plus artifact_name and artifact_sha256 for the
exact output bytes. Native metadata creation refuses missing/mismatched verification.
Native upload preflight and the uploader both recheck the artifact hash and require
verified signature provenance; Web image packaging also rechecks its ZIP hash.
A replaced/modified artifact fails before provider upload. This is build provenance
inside the trusted CI boundary, not a separately signed supply-chain attestation.

Update tooling and pipeline together and rebuild artifacts under this revision.
Older archived artifacts without these hashes/verified fields are not automatically
eligible for upload. No source app version or pubspec file is rewritten, and no new
public parameter is introduced. Real APK/AAB/IPA signature, installation and store
acceptance checks are still required on provisioned workers before production use.
