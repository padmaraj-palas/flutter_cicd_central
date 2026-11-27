# Central Flutter CI/CD

One central repository builds Flutter apps for Web, Android and iOS. Each regular
Jenkins Pipeline job owns its app repository/branch, build mode,
platform, Dart defines (inline and from a file), native IDs, signing and upload settings. Copy a job to
create another configuration. Each job supplies its own `APP_REPOSITORY_URL` and `APP_BRANCH`.

Set `FLUTTER_PROJECT_DIR` to a nested directory such as `apps/mobile`, or leave it
empty for a Flutter project at the Git repository root.

App repositories receive no CI files. Jenkins checks out tooling and app source
separately, adapts only the disposable native checkout, and never commits app changes.

## Start here

| Guide | What it covers |
| --- | --- |
| [Windows/WSL setup](documents/SETUP_WINDOWS_WSL.md) | WSL2, Docker Desktop, Jenkins, build images/caches and optional Mac agent |
| [Linux setup](documents/SETUP_LINUX.md) | Ubuntu, Docker Engine, Jenkins, build images/caches and optional Mac agent |
| [macOS setup](documents/SETUP_MACOS.md) | Apple Silicon/Intel, native Jenkins and iOS agent, Docker for Android/Web |
| [Configuration](documents/CONFIGURATION.md) | Create/copy jobs, all 47 parameters, setup helpers, credentials, signing and automatic uploads |
| [Operations](documents/OPERATIONS.md) | Architecture, troubleshooting, backups, upgrades, file map and developer checks |

Start with the host guide and [controller/worker isolation](documents/ISOLATION.md).
The controller schedules jobs with zero built-in executors. A dedicated counter agent stores build numbers and publication state. Android/web and iOS run on separate workers. Existing controllers need the documented migration before
using this hardened revision. The controller no longer mounts Docker sockets or
runs app builds.

Download the [Jenkins parameter CSV](documents/PARAMETERS.csv) for all 47 parameters, expected values and descriptions.

## Build output and uploads

| Platform | Debug | Release | Optional automatic upload |
| --- | --- | --- | --- |
| Android | APK or AAB (default APK) | APK or AAB (default AAB) | `none`, `firebase`, `google` |
| iOS | Unsigned simulator ZIP | Signed IPA | `none`, `firebase`, `appstore` |
| Web | Web ZIP | Web ZIP | `none`, `acr` (Docker image to Azure Container Registry) |

Select Android format with `ANDROID_ARTIFACT_TYPE=apk` or `aab`. Uploads default to `none`. `appstore` uploads to App Store Connect/TestFlight; it does
not submit to App Review or release publicly. Credentials stay in Jenkins/protected
host bindings. Job settings contain credential IDs, never secrets.
Web image tags are unique per publication; archived `IMAGE.json` records the exact
registry digest for deployment. `WEB_IMAGE_TAG` is an optional readable prefix.

Each job can supply public Dart defines in two ways. Set `DART_DEFINES` to a JSON
object of key-value pairs, set `DART_DEFINE_FILE` to a Flutter-project-relative
`.env` or JSON file, or use both together. Tests and builds receive both inputs.
An inline value overrides the same key in the file. Leave the file path empty
and the object empty (`{}`) for a build with no custom defines. The app chooses
which keys it reads and supplies its native launcher names and web titles.
Standard Android app modules and iOS Runner projects are supported; unusual native
layouts need a reviewed central adapter.

App versions remain in `pubspec.yaml`. CI reserves persistent build numbers per
platform/app identity and passes `--build-number`; initialize the persistent
counters on the counter agent before the first run using the [versioning guide](documents/CONFIGURATION.md#versioning).
Each artifact has an archived `BUILD.json` recording its version, number and revisions.
Native uploads also require initialized publication state; a shared app lock and
persistent acceptance floor block stale uploads. Uncertain attempts require
operator reconciliation before further uploads.

## Repository layout

- `Jenkinsfile`: stable Pipeline SCM entrypoint.
- `scripts/`: build/upload runners; Android, iOS and upload support grouped by purpose.
- `automation/`: public answers example, Jenkins helpers and fresh-bootstrap asset.
- `host/`: Docker images/Compose and stable Mac service scripts.
- `tests/`: all runner, pipeline and setup tests.
- `documents/`: three host setup guides plus shared configuration and operations guides.
- `requirements/`: unchanged original [PDF](requirements/Flutter%20CI-CD.pdf) and
  [historical handover](requirements/FLUTTER_CICD_AGENT_HANDOVER.md) with application identifiers removed.
- `manifests/` and `FILES.csv`: deliverable hashes and original requirement checksums.

Contributors: read [AGENTS.md](AGENTS.md) and the
[development checks](documents/OPERATIONS.md#development). See the
[migration map](documents/OPERATIONS.md#repository-history) for former document/script
locations. The [validation record](documents/VALIDATION.md) distinguishes
local checks from pending live Jenkins, Android, Mac signing and upload verification.
