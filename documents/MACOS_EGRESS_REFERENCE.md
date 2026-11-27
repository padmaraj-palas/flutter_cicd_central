# Network planning for a Jenkins controller and iOS worker

Use the [Mac setup HTTP ledger](MACOS_SETUP_HTTP.md) for the dated requests, redirects and outcomes of the setup run. This appendix describes **possible traffic** derived from the central repository and its tools. A hostname here is a candidate for review. The ledger determines whether this Mac actually contacted it. A cached installation can succeed without exercising the downloads a fresh worker needs.

## Installation and updates

The table gives the initiating role and the typical destination for each operation. HTTPS uses outbound TCP 443. Treat every redirect to another hostname as a separate destination. Prefer the organization's approved package mirror when one is configured.

| Initiator and condition | Candidate destination | Request and purpose |
| --- | --- | --- |
| Controller, installing Jenkins from the native guide | `get.jenkins.io` and its selected mirror | HTTPS GET of `/war-stable/2.568.3/jenkins.war` for the version pinned in the guide. Record the mirror serving the bytes and any separately requested checksum. |
| Controller, installing or updating plugins | `updates.jenkins.io` and the mirror selected by the update center | HTTPS GET for update-center metadata, plugin archives and transitive dependencies. A plugin suggestion page alone does not exercise the downloads. The repository contains the [reviewed plugin list](../host/jenkins/plugins.txt). |
| Controller and iOS worker, if a Java runtime is needed | Approved JDK distribution server. For a Temurin installation through the Adoptium API, candidates include `api.adoptium.net`, `github.com` and the release-asset CDN named by the redirect | HTTPS GET for Java 21+ metadata, the macOS architecture-specific archive and its published checksum. Both services need access to a local Java executable. |
| iOS worker, if Python is provisioned using the guide's uv option | `astral.sh`, the uv release host and the host serving the selected Python build | HTTPS GET for the installer, uv binary and Python distribution. Record the final release-asset destinations for the selected versions. |
| iOS worker, provisioning Ruby and Bundler | Approved Ruby distribution server, then `rubygems.org` or the configured gem mirror | HTTPS GET for Ruby if needed and for the Bundler gem. A package-manager installation can add its own metadata, bottles or source archives. The central bundles pin Bundler 4.0.20. |
| iOS worker, installing Xcode or missing simulators | Apple Developer Downloads or the Mac App Store, depending on the installation route, plus the Apple content servers selected for the Xcode version and runtime | Apple sign-in when required and HTTPS downloads of Xcode, platforms and simulator runtimes. Use Apple’s service-specific host and port listing with the organization's macOS deployment policy. [Apple enterprise network requirements](https://support.apple.com/en-us/101555) |
| iOS worker, installing Flutter or filling its engine cache | `storage.googleapis.com` by default, or the configured Flutter artifact mirror. A Git-based SDK install can also use `github.com`. | HTTPS GET for release metadata, the pinned macOS SDK and engine artifacts. SDK bootstrap and the first iOS build can populate different cache entries. |

The [Mac setup guide](SETUP_MACOS.md#mac-prerequisites) gives the host requirements and installation options. A package manager, private mirror or MDM deployment can change which machine makes these calls.

## Jenkins connections and the first build

| Initiator and condition | Candidate destination and port | Request and purpose |
| --- | --- | --- |
| Administrator or provisioning helper, creating a job or adding a node | Configured Jenkins origin. The local guide uses loopback HTTP on TCP 8080. A remote administrative client uses the approved internal route, typically HTTPS on 443. | The helpers GET the crumb or current configuration, POST the node or job configuration, and GET the node connection descriptor when provisioning an agent. The descriptor may contain the agent secret. [Node helper](../automation/scripts/macos_agent.py) · [Job helper](../automation/scripts/setup.py) |
| Mac agent and dedicated counter agent, starting or reconnecting | Same Jenkins origin | GET `/jnlpJars/agent.jar` to provision the agent runtime, then an HTTP upgrade to a long-lived WebSocket for Jenkins Remoting. Allow the WebSocket handshake and established connection through any internal reverse proxy. Same-Mac loopback traffic stays on the host. [Mac agent launcher](../host/macos/start-agent.sh) · [Counter agent](ISOLATION.md#counter-agent) |
| Controller loading the pipeline, counter checking out the tooling, Mac checking out tooling and app, or SCM polling | The configured central Git host and the job's app Git host, according to which checkout the role performs | Git over HTTPS normally uses GET for ref discovery and POST to `git-upload-pack` for reads. Git over SSH uses a separate TCP route, normally port 22. Use the actual repository URL, scheme and port for each role. The counter fetches central tooling and keeps its SQLite state on local disk. [Pipeline](../Jenkinsfile) |
| iOS worker, preparing the central Xcode project adapter | `rubygems.org`, its gem index or artifact delivery hosts, or the configured gem mirror on 443 | Bundler reads its index and downloads the locked gems with HTTPS GET when absent locally. [iOS dependency lockfile](../scripts/ios/Gemfile.lock) |
| iOS worker, resolving Dart dependencies | `pub.dev` by default, the artifact host returned for each package, and any private hosted or Git sources declared by the app | `flutter pub get` uses HTTPS GET for hosted-package metadata and archives. Git dependencies use the transport declared in the app. Check `pubspec.lock` and package mirror settings for the staged app. |
| iOS worker, resolving native dependencies declared by the app | CocoaPods' default specs source `cdn.cocoapods.org` if used, the actual pod source hosts, or the Swift package repository and binary-asset hosts | HTTPS GET for specs and archives, or Git fetch for source packages. Read the app's `Podfile.lock` and `Package.resolved` when present. An app can specify different domains even when the same Flutter SDK is used. |

The job's Dart define file is read from the app checkout. Inline defines are passed as Flutter command arguments. Neither setting requires an HTTP fetch by Jenkins. If app tests or build hooks call a service, record that as an app-specific dependency.

## Optional iOS distribution

| When enabled | Candidate destination and port | Request and purpose |
| --- | --- | --- |
| First upload with its own empty Ruby cache | `rubygems.org` or the approved gem mirror, HTTPS 443 | GET for the separate locked Fastlane upload bundle. [Upload dependency lockfile](../scripts/upload/Gemfile.lock) |
| `IOS_UPLOAD_DESTINATION=firebase` | Google OAuth token endpoint from the service-account configuration (commonly `oauth2.googleapis.com`), `firebaseappdistribution.googleapis.com`, and any separate upload host returned by the service, HTTPS 443 | Exchange the service-account assertion, upload the signed IPA, check processing and distribute to the configured groups. Capture upload and polling requests on a staging release to confirm the exact paths and hosts. |
| `IOS_UPLOAD_DESTINATION=appstore` | App Store Connect API (commonly `api.appstoreconnect.apple.com`) and the Apple delivery endpoints selected by the installed upload tool | Fastlane Pilot authenticates with the job's API key and transfers the signed IPA. Validate the provider-assigned transfer hosts and ports during a staging upload. A successful API request alone does not exercise binary transfer. [Provider selection](../scripts/upload/run.rb) |

## Completing the infrastructure request

Capture a first build with cold dependency caches for the chosen app and a staging upload for each enabled destination. Record the initiating machine, time, protocol, hostname, port, method if visible, sanitized path, status and purpose, including redirect hops and failed attempts. If an HTTPS proxy sees only a CONNECT tunnel, record the destination and port and mark the method inside TLS as unknown. Exclude authorization headers, URL queries carrying signatures, Jenkins connection descriptors, tokens and request bodies from the infrastructure handoff.

Android/Web image pulls, Android SDK/Gradle downloads and Azure Container Registry pushes belong to the [separate Linux worker](ISOLATION.md). Size those rules from that worker’s own build capture.
