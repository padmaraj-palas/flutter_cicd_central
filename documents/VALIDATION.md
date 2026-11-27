# Validation record

Historical results below describe their dated revisions, not current host health.
Original commands are updated where files moved; counts still describe the original
runs. No current setup/integration result should be inferred from these records.

## Pipeline build number handoff, 2026-11-27

The local web job reserved 4 in SQLite before Jenkins rejected the indexed environment write. A local check using the installed Groovy sandbox transformer exercised the revised reservation loop and worker helper. It observed property writes for all three platform numbers, property reads for web and Android, and an empty number for the quality step. Seven reservation tests and three Linux worker tests passed. The Groovy upload suite stopped at its ACR credential assertion on both the original and revised Jenkinsfiles. The revised Jenkinsfile has not run on the controller.

## Same-login Mac counter, 2026-11-27

The local Jenkins counter node connected over WebSocket with one exclusive executor. A disposable SQLite stream exercised from the live agent returned 41, 41 and 42 across a reservation, its retry and a new run. After the two agent launchers were renamed, both reconnected over WebSocket and macOS Background Task Management reported each requested node name enabled. Real app initialization requires the app’s historical floor. [Setup journal](MACOS_SETUP_JOURNAL.md#local-counter)

## Local macOS controller and iOS agent, 2026-11-27

Jenkins 2.568.3 loaded all 60 pinned plugins. The local controller reported zero executors and an online exclusive Mac agent with one executor. The agent passed the host prerequisite check for Flutter 3.47.0 after Xcode first-launch setup. A disposable unsigned iOS debug app compiled on the host. The [setup journal](MACOS_SETUP_JOURNAL.md) records the conditions and remaining production checks. The [HTTP ledger](MACOS_SETUP_HTTP.md) records the observed network scope.

## Combined file and inline Dart defines, 2026-11-27

Four job configurations were rendered to Jenkins XML, then exercised through the Python validation, quality and web build commands in a disposable nested Flutter project. Stand-in executables recorded the exact arguments for inline defines alone, a file alone, both together and both empty. The combined run preserved a file path with spaces and an inline value containing a dollar sign, comma and equals sign. All four produced the expected web archive and success marker.

The Python suite ran 147 tests on macOS. 140 passed and seven JDK-dependent fixtures skipped. The tests covered forwarding both arguments to Android APK and AAB builds, iOS simulator and IPA builds, and rejection of missing or out-of-project files. These checks used stand-in tools. Live Jenkins and Flutter builds remain unverified for this change.

## Application repository references, 2026-11-27

The distributed template leaves the central SCM, target app SCM, job identity and native IDs for the operator to fill in. Two jobs rendered successfully with different synthetic app URLs and branches. A working-tree audit included the source PDF and the historical handover. Project-identifying details were removed from the handover and dated records. The requirements manifest retains the original checksums. All 46 documented job fields and local documentation links were verified. The Python suite ran 143 tests: 136 passed and seven JDK fixtures skipped.

## Worker mounts, archive verification and counter migration, 2026-11-27

- On macOS, native Python 3.9.6 ran 142 tests. 135 passed and seven JDK-dependent AAB signature fixtures skipped. Provisioned workers require Python 3.10+.
- Two separate web job definitions were rendered from answers without Android or iOS IDs. Each ran quality checks and the build runner against a temporary nested app using stand-in Flutter and Dart executables. Each checkout invoked `flutter pub get` once, passed its own Dart define and produced an archive that passed SHA-256 verification. Replacing the ZIP failed verification. Automated checks also rejected missing artifacts, metadata, incorrect success markers and symlinked metadata.
- Linux launcher tests exercised build and upload modes with Docker stubbed, including the read-only tooling mount and action-specific credential bindings. The worker script and host-guide shell examples passed Bash syntax checking.
- The documented SQLite snapshot procedure was exercised with a disposable database containing committed write-ahead-log data. The restored database retained reserved build 101 and a pending publication. Its integrity check and data comparison passed.
- The 46 job parameters, documentation links and deliverable manifests were checked. Docker, Flutter, Groovy and a working JDK were unavailable here. A real Jenkins build, image build, signing run, provider upload and live counter-agent cutover remain to be verified on provisioned hosts.

## Earlier validation

Local checks on 2026-09-07:
- 11 build-runner contract tests passed.
- 16 automation tests passed: settings, separate CI/app repositories, saved job values, ownership/backups, pinned refs and Mac secret handling.
- 12 native tests passed on Linux. Windows passed 11 with one POSIX-only skip. Native tests use tool stubs; they are not real signed builds.
- Ruby syntax and a real xcodeproj operation on a disposable project copy passed, changing the iOS name/ID without touching the original.
- The central Jenkinsfile compiled with Groovy 3.0.25 without executing it. This checks language syntax, not Jenkins Declarative/runtime behavior.
- A fresh Flutter 3.47 app without CI files passed formatting, analysis, widget tests and a real Web debug build with the parameterized name.
- Package manifests, unchanged original requirements and automatic.zip are verified during assembly.

### Outstanding integration checks

Docker Desktop's engine returned HTTP 500 during concurrent Android/Gradle checks. The Android APK build and flavored-Gradle check have no confirmed result. This central version has not completed Android release compilation or real Mac/Xcode compilation/signing.

The planned isolated Jenkins app-commit/polling and fresh-bootstrap integration tests could not run while Docker was unavailable. App checkout has polling enabled, but actual automatic-trigger execution remains to be verified. Historical per-project tests do not validate this new pipeline.

The failed engine left the cleanup status of the temporary validation containers unverified. No shared Docker or Jenkins restart was attempted.

### Target acceptance

Publish only the central repository and configure a fresh central job. Verify real selected-platform artifacts, exact native names/IDs and intended release signing. Run Jenkins once and verify archived artifacts and saved parameters. Then verify an authorized app update triggers the selected branch/job with those settings. Do not push a test change into an app without authorization.

For fresh hosts verify secured bootstrap and restart persistence; for iOS verify the native worker, compilation and signing cleanup. Confirm the app Git tree receives no CI/configuration commits.

The centralization check preserved the application checkout. The tooling was local at the end of the 2026-09-07 session, before live job integration.

### Repository move reported 2026-09-08

The user reported publishing the central tooling as a standalone repository. Live platform and trigger verification remained outstanding. [Repository history](OPERATIONS.md#repository-history)

### Optional Linux platform variable fix: 2026-09-08

A Jenkins console log showed successful checkouts of central tag `refs/tags/v1.0.0` and the configured app branch, followed by `CI_PLATFORM: parameter not set` in Validate
App Configuration, before Docker or Flutter execution. The log reports an SCM
trigger, but does not establish which repository change triggered it.

Jenkins withEnv removes variables assigned an empty value. The Linux wrapper
now uses `${CI_PLATFORM:-}` for the optional platform check under `set -eu`.
No public parameters, platform routing or native runners changed.

Local Windows verification with Git for Windows Bash:
- The new shell regression test reproduced failures for validate and quality
  with CI_PLATFORM absent before the fix.
- After the fix, 2 shell tests passed, covering absent/empty platform values,
  explicit web/Android arguments, workspace paths containing spaces and failure
  when required CI_ACTION is missing. The actual Jenkinsfile shell body runs;
  Docker is stubbed. Run with
  `python3 -B -m unittest discover -s tests -p 'test_pipeline.py'`.
- 11 build-runner and 16 setup automation tests passed.

These checks do not execute Jenkins or real platform builds. The correction
must be published and the job's central SCM ref updated from v1.0.0 to a fixed
revision before rerunning Jenkins. No live job, release tag or app was changed.

### Configurable artifact uploads: 2026-09-08

Implemented the user's per-job destination choices: Android none/firebase/google,
iOS none/firebase/appstore, Web none. Missing new settings preserve build-only
jobs. The setup renderer and runtime share upload validation. Upload stages run
after platform archival and bind only the selected publishing credential. The
appstore destination uploads to App Store Connect/TestFlight without App Review
submission. Google Play track/status are configurable, defaulting to internal/draft.

The native iOS runner previously wrote a generic SUCCESS marker that did not
match Jenkins archive checks. It now writes the same environment/mode/platform
marker as the other runners; the six native environment/mode cases assert it.

Verification on Windows and disposable Linux containers:
- Full central Python suite: 39 tests, 38 passed and one POSIX-only native signing
  test skipped on Windows. Includes 11 upload tests and 5 pipeline shell tests.
- Setup automation: 21 tests passed, including existing-answer migration,
  rendered upload settings and conditional upload requirements.
- Shell tests execute the actual Jenkinsfile wrapper with Docker stubbed, testing
  unset/empty optional values, workspace spaces, credential-name forwarding and
  nonzero Docker exit propagation.
- An isolated container parsed the complete Jenkinsfile using Groovy and passed
  six upload-helper stub cases: disabled uploads, provider credential selection,
  installation before credential binding and binding scope cleanup. This is not
  execution of a live Jenkins Pipeline or its Declarative engine.
- A disposable Linux container installed the separate locked upload bundle:
  Fastlane 2.239.0, Bundler 4.0.20, 101 gems. Ruby syntax and actual Fastlane
  Supply/Pilot configuration checks passed, including absent release notes.
  Service upload methods were stubbed, with no publishing operation.
- All 41 setup parameters are covered in the configuration reference; edited documentation
  relative links and repository manifests were checked. Original requirement
  files and their hashes remain unchanged.

Commands: `python3 -B -m unittest discover -s tests -p 'test_*.py'` and
`python3 -B -m unittest discover -s tests -p 'test_*.py'` (automation tests were moved into `tests/` on 2026-09-09).

No real Firebase App Distribution, Google Play or App Store Connect upload has
been performed. No Jenkins jobs, credentials, app repositories or release tags
were changed. Publishing this central revision, configuring the destination and
credentials, and verifying actual signed artifact acceptance remain required
for live deployment. Linux dependency checks do not prove native Mac/Xcode,
Apple Silicon bundle installation or Apple Transporter upload success.

### Host credential mounts and targeted cache recovery: 2026-09-08

Scope: fix host-run Jenkins credential visibility and the troubleshooting cache
cleanup procedure. No public parameter, upload destination, native iOS execution,
LaunchAgent or scheme behavior was changed.

The host branch of the Linux build/upload wrappers now bind-mounts only the
selected credential file, read-only at its existing absolute path. Android
Jenkins release signing selects the keystore; Firebase/Google Play upload selects
that provider's JSON. Validation, quality, debug/project signing and dependency
preparation add no credential mounts. The containerized branch retains its
existing --volumes-from jenkins behavior. Missing or non-file host bindings fail
before Docker starts. CSV escaping preserves spaces, commas and quotes in paths;
shell tracing is disabled before reading bindings. No credential copies are made.

The cache recovery guide now pauses new work, waits for active consumers, lists
references, and permits only individual removal of identified stopped stale
containers without --force. Cache removal/recreation/population/verification is
chained with && so a failure prevents later steps. No actual shared-cache cleanup
was performed.

Verification:
- Windows: 45 central tests, 43 passed and 2 skipped (POSIX signing and a filename
  containing double quotes); all 21 setup automation tests passed.
- Linux container: all 6 new credential-mount tests passed, including the quoted
  filename case. Tests execute the actual Jenkinsfile shell wrappers with Docker
  stubbed and cover both topologies, provider selection, no-credential steps,
  missing/relative/directory bindings and nonzero Docker exit propagation.
- Three isolated Docker runs used generated mount arguments and dummy keystore,
  Firebase and Google Play files. Each selected file was readable, writes failed,
  sibling credentials were inaccessible, and the original fixture stayed intact.
  Windows source spelling was adapted for Docker Desktop; target/readonly options
  came from the shell wrapper. No real credential or publishing API was used.
- The complete Jenkinsfile parsed with the Jenkins image's Groovy libraries.
  This is not execution of a live Jenkins Pipeline/Declarative engine.
- The three cache-recovery Bash blocks parsed; stubbed success/failure checks
  confirmed that the four-step reset sequence stops at each failing command.
- git diff --check and deliverable/requirements manifest verification passed.

These checks establish shell argument handling and Docker mount behavior, not a
signed Android build or service upload from a real Mac. Existing Jenkins services,
jobs, credentials, app repositories and shared caches were not changed. Publish
this central revision and verify an actual Mac signing/upload run to complete
host integration validation.

### Documentation and file organization: 2026-09-09

Consolidated the 18 maintained documents into a root README and three guides. The
separate agent instructions and immutable original requirements remain. Reviewed
source guides against setup/configuration/operations coverage, retaining all unique
workflows and historical evidence. Corrected conflicting Mac/Python/scheme guidance
and unsafe/unparseable recovery examples. A migration table records old locations.

Grouped native adapters/bundles under `scripts/android`, `scripts/ios` and
`scripts/upload`; moved setup/node tests into `tests/` and host/requirements manifests
into `manifests/`. Updated all runner/pipeline/bundle references. Public Python, Jenkins
and deployed Mac launcher entrypoints remain stable. The unconfirmed public answers
example now requires a reviewed fixed release placeholder instead of the historical
`v1.0.0` revision with its known validation failure. No live job is updated by this.

Verification:
- Unified Windows suite: 66 tests, 64 passed, 2 platform skips (POSIX native signing
  and a credential filename containing double quotes). Existing tests now assert
  relocated native/upload bundle paths and preparation directories.
- All 41 parameters occur exactly once in the configuration reference tables and
  match setup validation; public example rendering and CLI help remain valid.
- 113 relative document links/anchors, 71 Bash examples, 5 embedded Python examples,
  all repository Python files and the four host shell scripts passed structural
  checks. The new-host cache initializer refuses an existing volume.
- Prior staged Jenkins credential-mount fixes were preserved apart from bundle path
  substitutions; the targeted package-cache recovery steps were retained.
- Whitespace checks, deliverable/host manifests and original requirement hashes
  passed. Requirements files retain their original bytes and SHA-256 values.

The Docker Linux engine named pipe was unavailable during this pass. No container
checks, Groovy parsing, real Flutter builds, Mac/Xcode signing or provider uploads
were run for this reorganization. Earlier dated results remain historical evidence.
No Jenkins services/jobs/credentials, app repositories or shared caches were changed.

### Separate host setup guides: 2026-09-09

At the user's request, replaced the combined setup guide with Windows/WSL, Linux
and macOS guides. Each contains its applicable prerequisites and complete host setup
sequence; Windows/Linux each retain the guarded fresh-bootstrap alternative, and
Mac includes its own Docker image settings and cache provisioning. Configuration and
operations remain shared. All 47 original setup command blocks were preserved across
the split. Navigation, migration references and the preflight documentation pointer
were updated.

Verification: 182 relative links/anchors, 96 Bash examples, 5 embedded Python
blocks and all 41 parameter definitions passed checks. Repository/host manifests
were refreshed and original requirement hashes were preserved. This was a
documentation change; no platform builds or live Jenkins operations were performed.

### Jenkins parameter CSV: 2026-09-09

Added `documents/PARAMETERS.csv` with all 41 public Jenkins job parameters, categories,
types, expected values, defaults, examples, descriptions and conditional requirements.
Verified CSV round-trip parsing, unique parameter coverage, exact choices/defaults
against the setup/upload validators, credential-ID example syntax and documentation
links. Refreshed the deliverable manifest; original requirement hashes are unchanged.
No runtime configuration, Jenkins job or credential was changed.

### Job names containing spaces and Android release job setup, 2026-09-09

Setup and guarded bootstrap accepted internal spaces in flat job names while preserving the strict
project ownership ID format. Leading/trailing whitespace, path separators, control
characters and invalid lengths remain rejected. Job creation/update/build/status
URLs retain percent encoding; existing ownership and backup checks remain in place.

Verification: 69 Windows tests ran, 67 passed and two platform-specific tests were
skipped. New tests cover spaced-name URLs, backups, ownership and invalid names.
The complete Jenkinsfile parsed in a disposable Jenkins-image container. Bootstrap
parsing initially lacked workflow plugin classes; it passed after including the
image's installed plugin libraries. Parsing does not execute bootstrap or Jenkins
Declarative stages. Parameter CSV coverage and deliverable hashes remain checked.

On an existing controller, the helper created an Android release job with spaces in its name and read back all 41 saved parameters. The job inherited source and public app settings from a configured job, referenced a Jenkins signing credential and had uploads disabled. No build was queued during this setup check.

### Android release artifact configuration audit, 2026-09-09

A separate successful release build was audited against its saved run parameters, workspace success marker and archived Android App Bundle. The bundle's package, launcher label, version and build number matched the recorded settings. It contained AOT Dart libraries for three ABIs and had no debug kernel or debuggable flag. Publishing was disabled.

Jarsigner verified the signature and reported self-signed-chain, timestamp and entry-order warnings. A separate Java JarFile check read every payload entry and found one consistent signer, with no unsigned payload or integrity errors. The central adapter had selected Jenkins release signing. An independent comparison against the configured keystore certificate was outside this audit.

The app used hardcoded screen titles and did not read the supplied Dart defines. The compiled binary retained those titles. This verified the distinction between native launcher metadata and compile-time values that application code must consume. Device installation, store acceptance, backend behavior and iOS integration remained unverified.

### Firebase App Distribution through Fastlane: 2026-09-09

Replaced the Firebase CLI upload command with the central Fastlane Firebase App
Distribution action. The upload bundle pins `fastlane-plugin-firebase_app_distribution`
1.0.0 alongside the existing Fastlane 2.239.0, with locked API dependencies and
checksums. Android Firebase and iOS Firebase now prepare that bundle before Jenkins
binds the selected service-account file. Existing per-job app IDs, group aliases,
release notes, upload destinations and archive-before-upload behavior remain.

The runner passes the verified debug APK, release AAB or signed release IPA explicitly
to the plugin. It runs outside the app checkout with an isolated environment and
only the selected publishing credential. App repositories need no Fastfile, Pluginfile,
Firebase SDK or configuration files. Firebase CLI is no longer needed for uploads;
the existing Docker image may still include it.

Verification on 2026-09-09:
- Full Windows Python suite: 71 tests ran, 69 passed and two platform-specific
  cases skipped. Coverage includes setup rendering, upload validation, credential
  isolation, APK/AAB/IPA selection, optional values and sanitized provider failures.
- The full Jenkinsfile parsed and its real upload helper passed 12 isolated Groovy
  cases in a disposable Jenkins-image container. Firebase and store destinations
  prepare dependencies before binding credentials, failed installation prevents
  binding/upload, and disabled destinations skip both. Jenkins steps were stubbed.
- The frozen upload bundle installed in a disposable `flutter-ci:1.0` Linux container.
  Ruby syntax passed. Six tests loaded the real Firebase plugin and validated
  APK/AAB/IPA options, with and without groups/release notes. Publishing was stubbed.
- Parameter/example coverage, local documentation links, whitespace and all three
  manifests passed checks. Original requirements and host files retain their hashes.

No real Firebase upload or native Mac bundle installation was performed. These
checks do not establish Firebase authentication, service acceptance, tester
installation or Jenkins Declarative integration. No live Jenkins jobs, credentials,
app repositories or shared dependency caches were changed.

### Configurable Android APK/AAB output: 2026-09-09

Added the per-job `ANDROID_ARTIFACT_TYPE` choice (`apk` or `aab`) at the user's
request. Build, identity verification, archive and upload use the selected format.
The existing build mode and signing configuration apply to that single artifact.
Missing settings preserve APK for debug and AAB for release. Google Play validation
requires release mode plus AAB. No automatic second artifact or diagnostic-output
change is included.

A Jenkins log recorded a successful Android release AAB build, archive and Fastlane installation, followed by a Firebase upload failure. Google Play linkage was absent in that setup. The log did not establish the exact service error.

Verification:
- Full Windows Python suite: 77 tests ran, 75 passed and two platform-specific cases
  skipped. Covers selection, old-job defaults, setup rendering, invalid values,
  correct upload file selection and Google Play restrictions.
- Complete Jenkinsfile parsing and 17 isolated Groovy cases passed: 12 existing
  upload-helper cases and five single-artifact archive cases. Jenkins steps stubbed.
- A release APK build ran in a disposable checkout with a generated test keystore and the Jenkins signing adapter. The runner verified the package and launcher name. Android apksigner verified the APK signature, and its certificate fingerprint matched the generated keystore. The build produced the requested APK and success marker. Shared caches were mounted read-only and copied into the disposable container.

No live Jenkins settings, Firebase upload or app repository changes were made by
this validation. To use the parameter in an existing job, publish the central change
and save `ANDROID_ARTIFACT_TYPE=apk` on that job while retaining release mode and its
existing signing/upload settings.

Parameter reference completion: after the user closed the locked CSV, added
ANDROID_ARTIFACT_TYPE to documents/PARAMETERS.csv and verified all 42 parameters,
choice values, example and Markdown coverage. Refreshed FILES.csv and verified
repository, host and unchanged original-requirement hashes. No runtime changes
or repeated platform builds were needed for this documentation completion.

### Dart defines file per job: 2026-10-30

Replaced the API_BASE_URL parameter with required DART_DEFINE_FILE. Jobs select
an existing JSON/.env file relative to the app checkout. Linux Docker forwarding,
setup rendering/validation, Android/Web and native iOS simulator/IPA runners now
pass its resolved path with --dart-define-from-file. ENVIRONMENT and APP_NAME
remain explicit defines. App source and configuration files are never rewritten.
Existing answers/jobs must replace the old parameter before using this revision.

Verification on macOS: all 78 Python tests passed. Stubbed build-command checks
cover Web, Android and both iOS modes; path checks cover spaces, missing files,
absolute/parent paths and symlinks escaping the checkout. Parameter coverage,
local documentation links, whitespace and deliverable/original requirement
hashes were checked. No live Jenkins run, real Flutter compilation, signing or
provider upload was performed; file format parsing remains Flutter's responsibility.
No Jenkins jobs, credentials or app repositories were changed.

### Nested Flutter directory selection: 2026-10-30

Added optional FLUTTER_PROJECT_DIR, relative to the app Git checkout. Empty,
omitted and `.` select the repository root; paths such as apps/mobile select a
nested Flutter project. Shared setup/runtime validation rejects absolute paths
and parent traversal; runtime resolution rejects missing pubspec.yaml and
symlinks escaping the checkout. The full repository is still checked out/polled
at the same pinned revision. Builds and quality checks select the nested root,
including the existing native iOS delegation; archive and upload paths follow it.
DART_DEFINE_FILE is relative to the selected Flutter project.

Verification: all 81 Python tests passed on macOS, including nested paths with
spaces, empty/root selection, setup omission defaults, checkout boundary checks
and upload artifact lookup. Example rendering, all 43 parameter definitions,
local link targets, whitespace and manifests were checked. No real Flutter build,
live Jenkins execution, signing or publishing was performed. Existing Jenkins
jobs, app repositories and unrelated local files were left unchanged.

### Web Docker image push to Azure Container Registry: 2026-10-30

Added WEB_UPLOAD_DESTINATION=acr and four optional registry/image parameters,
including an ACR_CREDENTIALS_ID referencing Jenkins Username with password. The
post-archive Web stage uses the verified Web ZIP, a central nginx Dockerfile and
SPA configuration, and builds linux/amd64 on the Docker-capable Jenkins node.
Docker login uses password stdin and an isolated temporary configuration. The
build receives no publishing secrets and executes no app Dockerfile. Empty tags
derive sha-<app commit12>-<build number>. Existing jobs retain none destinations.
The central Jenkins image now installs Python 3 for this node-side runner.

Verification on macOS: all 88 Python tests passed, including six Web publishing
cases with Docker stubbed, build/login/push failure propagation, temporary-auth
cleanup, context selection, unsafe archives and credential isolation. Setup tests
cover ACR requirements and invalid registry/repository/tag values. All 47 parameter
definitions, example rendering, local links, whitespace and manifests were checked.
Added two Groovy Web binding cases; Groovy was unavailable on this host and those
cases were not executed. No real container build, HTTP smoke test, registry login,
Azure push, deployment or live Jenkins execution was performed. No live Jenkins
jobs, credentials, app repositories or unrelated local files were changed.

ENVIRONMENT remains an explicit Dart define and artifact namespace; it does not
select the defines file. Its possible overlap with environment file contents is a
configuration simplification candidate, not a change made by this implementation.

### Persistent app build numbers and Finder ignore: 2026-10-30

Added a controller-side SQLite allocator with explicit per-platform/app-identity
initialization, atomic increments, durable reservations, and idempotence by Jenkins
run URL. A dedicated controller stage reserves selected platform numbers before
platform workers, avoiding nested executor deadlocks or shared Mac/Linux storage.
COUNTER_AGENT_LABEL defaults to built-in; all jobs must use the same persistent
counter host. State defaults to JENKINS_HOME/flutter-ci/build-numbers.sqlite3,
with a protected host CI_BUILD_COUNTER_DB override. Existing apps must be seeded
above previously distributed numbers before live use. Missing or corrupt state
fails closed. Web keys use repository URL plus normalized Flutter subdirectory.

Flutter builds receive --build-number without changing the source app version.
The Android native adapter sets versionCode; the iOS runner verifies the built
CFBundleVersion. BUILD.json records version, reserved number, revisions and run
identity beside the verified artifact and is archived by Jenkins. Different jobs
sharing an app identity share a counter; publication order remains an operational
requirement. Failed/aborted runs consume their reservations.

Verification on macOS: all 100 Python tests passed. Includes concurrent allocator
processes, simultaneous same-run retries, durable restart behavior, missing/corrupt
state, monotonic seed floors, exhaustion, platform routing and source-version
preservation. Stubbed native build commands cover number forwarding and iOS
CFBundleVersion mismatch rejection. All 48 parameter definitions, example rendering,
local links, whitespace and manifests were verified. git check-ignore confirmed
.DS_Store at root and nested paths is ignored. Original requirements are unchanged.
No live Jenkins counter/job/service change, real Flutter build, Xcode/Gradle
integration or provider upload was performed. Groovy/Jenkins execution remains
unverified on this host. See configuration versioning instructions for counter
initialization, backups, restore reconciliation and single-controller limits.

### Hardening step 1: controller/worker isolation and permissions: 2026-10-30

Removed all inherited controller-volume mounts and container-name topology
detection from build, upload and dependency-install wrappers. Containers bind only
the current worker workspace, explicit caches and selected credential files. App
checkout refuses built-in/master and the actual recorded counter node; configuration
rejects controller/counter labels for selected app workers. Example Linux label is
now flutter-linux. Separate worker hosts/VMs and independent Docker daemons are
required; labels alone cannot prove a physical security boundary.

The packaged controller runs as jenkins without a root override or Docker socket.
Its image provides Git/Python, not Docker. Fresh bootstrap pins matrix-auth 3.3,
grants Overall/Administer only to its named admin user, and makes the single
trusted-counter executor exclusive. Existing controllers are never automatically
rebootstrapped or reconfigured. ISOLATION.md documents backup, volume ownership,
existing-user authorization migration and separate worker provisioning. Fresh
bootstrap instructions retain empty-volume guards, fix new-volume ownership and
make public input files readable to the container user without exposing secrets.

Verification: all 104 Python tests passed on macOS, including selected-credential
binds, hostile container-name independence, mount failure propagation, worker-label
validation and host/security source invariants. All 68 Bash blocks in host setup
and isolation guides parsed; host/check-host.sh parsed. Parameter/example coverage,
local links, whitespace, repository/host hashes and unchanged original requirements
were checked. Docker and Groovy are unavailable on this host: no controller-image
build, Compose runtime check, bootstrap/authorization login test, worker isolation
probe or live Jenkins run was performed. Source changes are ready for review; live
migration and integration verification remain required. No services, Jenkins jobs,
credentials or app repositories were changed. Remaining audit issues (image tags,
reservation identity, publication ordering and artifact verification) are separate
subsequent hardening steps and are not resolved by this change.

### Hardening step 2: unique Web image references and receipts: 2026-10-30

Web publications now use environment, repository/Flutter-directory scope, the
persistent Web reservation, app revision and a 96-bit per-publication token in
their canonical tags. WEB_IMAGE_TAG is an optional readable prefix limited to
40 characters, never an exact shared tag. Identical Jenkins build numbers across
jobs no longer define image identity, and each build/push invocation owns its
local tag. Existing deployment consumers must read generated references rather
than construct old tags. No mutable latest/staging/production aliases are updated.

The runner checks Web BUILD.json provenance before building, records Docker's
image ID, and privately captures the successful push result. It requires exactly
one correctly formatted digest line for the exact pushed tag, then atomically
writes IMAGE.json with tagged/digest references, source/run metadata and ZIP
SHA-256. Stale receipts are cleared safely before validation; symlink parents
cannot redirect cleanup outside the checkout. Jenkins archives the receipt after
publishing credentials leave scope. A remote push can succeed before a later
receipt/archive failure; no rollback is claimed.

Verification: all 107 Python tests passed on macOS, including nine Web publishing
tests for collision scope, prefix/length limits, missing or mismatched provenance,
exact digest matching, missing/ambiguous digest failure, credential isolation,
temporary-auth cleanup and outside-path preservation. Setup validation and the
existing shell credential wrappers pass. Parameter/example coverage, local links,
whitespace and manifests were checked. Groovy Web-helper cases were updated for
receipt archival but were not executed: Docker and Groovy remain unavailable.
No real image build, ACR login/push/pull or live Jenkins run was performed. No live
jobs, credentials, deployment or registry tags were changed. Counter run identity,
publication ordering and final native artifact validation remain separate steps.

### Hardening step 3: run-scoped reservation identity: 2026-10-30

Replaced URL-based allocation identity with namespaced UUID4 tokens persisted on
the Jenkins run before reservation. The pipeline guards token ownership using
run start time, Jenkins run number and job name, so copied/replayed environment
values cannot normally carry an old run's identity into a new execution. A same-run
resume reuses its saved token; malformed same-owner state fails closed. Token
is persisted before its owner marker and before allocator invocation. Workspace
files are not used for identity. Internal token/owner values are not job settings.

The controller wrapper requires a canonical UUID4 and uses
jenkins-run-v1:<UUID> as its allocator run ID. Historical URL rows and counter
floors are untouched; no database reset/schema migration is required. BUILD.json
and IMAGE.json carry the reservation token, and Web publication compares a present
runtime token to the artifact provenance. BUILD_URL remains descriptive metadata.
Drain pinned old executions before updating pipeline/tooling together.

Verification: all 110 Python tests passed on macOS. New regression coverage seeds
a historical URL reservation, recreates a run with that same URL and proves fresh
allocation, then changes the URL with the same token and proves idempotent reuse.
Missing, malformed, non-v4 and noncanonical tokens fail without consuming numbers.
Existing concurrent allocator tests still pass; metadata token propagation and
Web provenance mismatch checks pass. The Web counter wrapper now rejects a
missing repository scope before allocation, with a regression proving an empty
scope counter is not consumed. Five Groovy helper scenarios cover fresh,
same-run, copied-new-run, corrupt and ambient-token cases, but Groovy is unavailable
and these scenarios were not executed. Reviewed Jenkins workflow-cps EnvActionImpl
source confirms run-env writes call owner.save; this is not live restart evidence.
Parameter/example coverage, local links, whitespace and manifests were checked.
No live Jenkins restart/replay, counter migration, platform build or publishing
operation was performed. Cross-job publication ordering remains the next step.

### Hardening step 4: cross-job native publication ordering: 2026-10-30

Pinned lockable-resources 1579.vf54f8418ffb_2 and added a shared lock per native
platform/app identity, independent of environment, job or provider destination.
Dependencies and artifact BUILD.json provenance are checked before entering the
gate. Under the lock, a short trusted counter-node transition verifies the exact
reservation and records a durable pending publication before binding upload
credentials. Successful provider command completion advances last_published after
credential cleanup. The controller executor is never held during lock wait or
remote upload; worker storage never receives the database. Unique Web image
publication continues separately.

Explicit publication initialization adds streams/audit tables to the existing
initialized counter database without changing its schema version or resetting
numbers. Missing state, numbers at/below the accepted floor, wrong reservations
and pending outcomes fail closed. Any upload/binding/finish failure after begin
retains pending state. Operator resolution requires first stopping/finishing the
original uploader and checking provider acceptance, including unsettled remote
operations. published raises the floor; not-published retains it and permits a
controlled retry. No automatic pending expiry, rollback or blind reupload exists.

Verification on macOS: all 120 Python tests passed. Six real SQLite state tests
cover concurrent begin exclusion, stale-order rejection, exact reservations,
pending failures, explicit reconciliation and idempotent completion. Two controller
guard routing/recovery tests and native uploader provenance/gate/verify-CLI tests
pass. Existing token, Web and credential wrapper tests still pass. The 36 Groovy
upload-helper fixtures cover dependency/preflight/begin/upload/finish outcomes,
but Groovy is unavailable and those fixtures were not executed. Parameter/example
coverage, local links, configuration Bash syntax, whitespace and manifests were
checked; original requirements remain unchanged. No Docker/Jenkins lock runtime,
real store upload, live state initialization or services/jobs/credentials were
changed. Live cross-job ordering/restart and provider recovery tests remain
required. Final native artifact version/signature verification is the next step.

### Hardening step 5: final artifact versions, signatures and hashes: 2026-10-30

Android verification now reads final APK/AAB versionName/versionCode and compares
them to the source app version and reserved number. AAB parsing handles compiled
integer values. APK signature integrity uses apksigner; AAB full-payload integrity
uses the central Java17 JarFile verifier, rejecting unsigned entries, changed
payloads, inconsistent/multiple signers and expired AAB signer certificates.
Jenkins Android release signing compares the actual SHA-256 signer fingerprint
with the selected keystore/alias certificate. Debug certificates are accepted
only for debug builds; project release signing no longer permits Android Debug
certificates. Passwords/diagnostics are not printed by verification helpers.

iOS checks actual CFBundleShortVersionString as well as CFBundleVersion before
packaging success. IPA signatures require strict/deep codesign verification with
an Apple trust anchor, the configured team and no ad-hoc signature. Simulator
artifacts explicitly record unsigned-simulator status. BUILD.json requires actual
verified native values, records signature results and the exact output SHA-256.
Native uploader/preflight and Web image packaging reject artifact bytes that no
longer match provenance; native uploads require verified signature status.

Verification on macOS: 139 tests ran, 132 passed and seven JDK-dependent fixture
tests skipped. Passing contracts include final Android compiled/raw version
mismatches, signature failure before output/SUCCESS, selected-keystore match,
wrong/debug/unsigned signer rejection, sanitized tool errors, iOS version/build/
team/ad-hoc/signature mismatches, artifact hashing and tamper-before-upload checks.
The seven Java tests create real signed/unsigned/tampered fixture JARs when a JDK
is present, but this host has only macOS launcher stubs and no Java runtime; the
Java helper was not compiled or executed here. No real apksigner, codesign,
Flutter build, Xcode signing, store upload or live Jenkins integration was run.
Parameter/example coverage, links, whitespace, manifests and unchanged requirement
hashes were verified. Older artifacts without verified/hash fields need a rebuild
under the matched pipeline/tooling revision before upload. No services, live jobs,
credentials, app source or counters were changed. Working-JDK signature fixtures
and real signed APK/AAB/IPA worker validation remain required before production.

### Job-owned Dart defines, 2026-11-27

Each job now owns its public compile-time key-value pairs in `DART_DEFINES`.
Both Flutter tests and builds receive the configured arguments. Native and web
display names come from the app. Archives use `build/ci/<mode>/<platform>`, and
upload verification checks the build mode along with the artifact identity and
reservation. Existing jobs need the parameter migration described in the
[configuration guide](CONFIGURATION.md#identity).

On macOS, 141 Python tests ran, 134 passed and seven JDK-dependent AAB signature
fixtures skipped. Two setup configs, one with an empty map and one with custom
keys, were rendered into Jenkins job XML and passed through the web runner in a
temporary nested project with a stand-in Flutter executable. The received
arguments, web output path, success marker and source title matched the
configuration. The iOS adapter passed Ruby syntax checking. These checks did
not execute a live Jenkins job, a real Flutter build or a provider upload.

## Mac web worker Docker PATH, 2026-11-27

Live web build #5 reserved web number 5 and completed source checkout on the Mac. App configuration validation exited 127 while locating the Docker CLI. After the service PATH update, launchd showed the Docker directory and Jenkins reported the build agent online. The updated environment reached Docker Desktop 29.9.3 and resolved the configured worker image. End-to-end build verification remains pending.
