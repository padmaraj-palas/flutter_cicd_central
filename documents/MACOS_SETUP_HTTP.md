# HTTP requests observed during local macOS CI setup

**Infrastructure handoff · 27 November 2026 · macOS arm64 · Asia/Dubai (UTC+04:00).** The new Jenkins controller and its iOS agent share this Mac. Every successful external transfer in the audited download ledger used HTTPS on TCP 443. The Mac initiated these connections. The controller listened on loopback TCP 8080.

## Destinations for firewall review

These hostnames served metadata, redirects or file content during this installation. Permit DNS resolution using the organization’s resolver and outbound HTTPS to the reviewed names. Mirror/CDN selection can change with region and time. Paths and signed redirects below identify requests made here. Signed URLs expire.

| Observed external hostname | Protocol / port | Setup use |
| --- | --- | --- |
| `api.adoptium.net` | HTTPS / 443 | Temurin JDK version, download URL and checksum |
| `api.github.com` | HTTPS / 443 | Python and portable Ruby release metadata and digests |
| `get.jenkins.io` | HTTPS / 443 | Jenkins WAR, checksum and plugin mirror selection |
| `github.com` | HTTPS / 443 | Redirect versioned JDK, Python and Ruby release downloads |
| `mirrors.in2.sahilister.net` | HTTPS / 443 | Serve the pinned Jenkins WAR, checksum and plugin payloads |
| `mirrors.updates.jenkins.io` | HTTPS / 443 | Select a mirror for Jenkins update metadata |
| `release-assets.githubusercontent.com` | HTTPS / 443 | Serve JDK, Python and Ruby archives |
| `rubygems.org` | HTTPS / 443 | Bundler and frozen Ruby dependencies for the iOS project adapter |
| `storage.googleapis.com` | HTTPS / 443 | Flutter macOS catalog and pinned arm64 SDK archive |
| `updates.jenkins.io` | HTTPS / 443 | Jenkins plugin catalog, update catalog and versioned plugin redirects |
| `westeurope.cloudflare.jenkins.io` | HTTPS / 443 | Serve Jenkins plugin and update metadata |

The controller and agent exchanged local HTTP requests, including an HTTP 101 WebSocket upgrade. A same-host deployment needs no inbound internet rule for these. A production worker on another host needs an internal route to its actual controller and support for WebSocket upgrades.

## Capture scope and limitations

The ledger contains **213 external HTTP responses**, **55 loopback TCP requests**, **4 local Docker Unix-socket requests**, **3 attempts without an HTTP response**, and **1 controller request stopped before connection**. Times are local to Dubai. For downloads, time marks the start of a hop. A 3xx and its subsequent destination appear separately. HTTP 000 is not a server response.

Explicit downloads used a one-hop HTTPS client with curl configuration and automatic retries disabled. Jenkins’ server-side access log captured local requests. A temporary JVM proxy selector recorded and deferred standard Java external HTTP intents during controller provisioning. This is an application-level capture. It does not measure unrelated macOS/MDM traffic, OS certificate validation, DNS packets, or clients that bypass those observation points. Offline Flutter verification and Xcode first-launch installation ran with outbound IP denied for the command and its child processes. The capture cannot attribute independent Apple system-daemon activity. Headers, credentials, response bodies, query values and signed release-asset identifiers are excluded.

Package managers or SDK data already cached in an archive can change which calls appear on another Mac. The setup account supplied no target app, signing identity or upload destination. Runtime traffic to Git repositories, app dependencies and store/distribution providers needs separate validation. [Conditional egress by role](MACOS_EGRESS_REFERENCE.md) · [Setup steps and issues](MACOS_SETUP_JOURNAL.md)

## Request ledger

| # | Time (UTC+4) | Scope | Method | Destination | Path | Outcome | Purpose |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | 11:16:40 | Attempt | GET | `get.jenkins.io` | `/war-stable/2.568.3/jenkins.war.sha256` | No HTTP response (curl 6) | Verify the pinned Jenkins controller download |
| 2 | 11:16:40 | Attempt | GET | `storage.googleapis.com` | `/flutter_infra_release/releases/releases_macos.json` | No HTTP response (curl 6) | Find pinned arm64 Flutter SDK archive and SHA-256 |
| 3 | 11:16:40 | Attempt | GET | `api.adoptium.net` | `/v3/assets/latest/21/hotspot?[omitted]` | No HTTP response (curl 6) | Find Java 21 arm64 JDK and published checksum |
| 4 | 11:17:02 | External | GET | `get.jenkins.io` | `/war-stable/2.568.3/jenkins.war.sha256` | 302 | Verify the pinned Jenkins controller download |
| 5 | 11:17:03 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/war-stable/2.568.3/jenkins.war.sha256` | 200 | Verify the pinned Jenkins controller download |
| 6 | 11:17:03 | External | GET | `storage.googleapis.com` | `/flutter_infra_release/releases/releases_macos.json` | 200 | Find pinned arm64 Flutter SDK archive and SHA-256 |
| 7 | 11:17:04 | External | GET | `api.adoptium.net` | `/v3/assets/latest/21/hotspot?[omitted]` | 200 | Find Java 21 arm64 JDK and published checksum |
| 8 | 11:18:35 | External | GET | `github.com` | `/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jdk_aarch64_mac_hotspot_21.0.13.1_2.tar.gz` | 302 | Download the Java 21 runtime for controller and agent |
| 9 | 11:18:35 | External | GET | `get.jenkins.io` | `/war-stable/2.568.3/jenkins.war` | 302 | Download the pinned Jenkins LTS controller |
| 10 | 11:18:36 | External | GET | `release-assets.githubusercontent.com` | `/[release asset]?[omitted]` | 200 | Download the Java 21 runtime for controller and agent |
| 11 | 11:18:36 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/war-stable/2.568.3/jenkins.war` | 200 | Download the pinned Jenkins LTS controller |
| 12 | 11:18:38 | External | GET | `updates.jenkins.io` | `/current/plugin-versions.json` | 307 | Look up exact version requirements and SHA-256 for the pinned Jenkins plugins |
| 13 | 11:18:39 | External | GET | `mirrors.updates.jenkins.io` | `/current/plugin-versions.json` | 302 | Look up exact version requirements and SHA-256 for the pinned Jenkins plugins |
| 14 | 11:18:40 | External | GET | `westeurope.cloudflare.jenkins.io` | `/current/plugin-versions.json` | 200 | Look up exact version requirements and SHA-256 for the pinned Jenkins plugins |
| 15 | 11:20:34 | External | GET | `updates.jenkins.io` | `/download/plugins/antisamy-markup-formatter/173.v680e3a_b_69ff3/antisamy-markup-formatter.hpi` | 302 | Download Jenkins plugin antisamy-markup-formatter 173.v680e3a_b_69ff3 |
| 16 | 11:20:34 | External | GET | `updates.jenkins.io` | `/download/plugins/bouncycastle-api/2.30.1.85.2-304.v4b_5b_62e59a_a_7/bouncycastle-api.hpi` | 302 | Download Jenkins plugin bouncycastle-api 2.30.1.85.2-304.v4b_5b_62e59a_a_7 |
| 17 | 11:20:34 | External | GET | `updates.jenkins.io` | `/download/plugins/asm-api/9.10.1-216.va_9256d3b_844b_/asm-api.hpi` | 302 | Download Jenkins plugin asm-api 9.10.1-216.va_9256d3b_844b_ |
| 18 | 11:20:34 | External | GET | `updates.jenkins.io` | `/download/plugins/apache-httpcomponents-client-4-api/4.5.14-269.vfa_2321039a_83/apache-httpcomponents-client-4-api.hpi` | 302 | Download Jenkins plugin apache-httpcomponents-client-4-api 4.5.14-269.vfa_2321039a_83 |
| 19 | 11:20:34 | External | GET | `updates.jenkins.io` | `/download/plugins/caffeine-api/3.2.4-208.v7e2da_a_7db_82b_/caffeine-api.hpi` | 302 | Download Jenkins plugin caffeine-api 3.2.4-208.v7e2da_a_7db_82b_ |
| 20 | 11:20:34 | External | GET | `updates.jenkins.io` | `/download/plugins/branch-api/2.1280.v0d4e5b_b_460ef/branch-api.hpi` | 302 | Download Jenkins plugin branch-api 2.1280.v0d4e5b_b_460ef |
| 21 | 11:20:35 | External | GET | `get.jenkins.io` | `/plugins/antisamy-markup-formatter/173.v680e3a_b_69ff3/antisamy-markup-formatter.hpi` | 302 | Download Jenkins plugin antisamy-markup-formatter 173.v680e3a_b_69ff3 |
| 22 | 11:20:35 | External | GET | `get.jenkins.io` | `/plugins/bouncycastle-api/2.30.1.85.2-304.v4b_5b_62e59a_a_7/bouncycastle-api.hpi` | 302 | Download Jenkins plugin bouncycastle-api 2.30.1.85.2-304.v4b_5b_62e59a_a_7 |
| 23 | 11:20:35 | External | GET | `get.jenkins.io` | `/plugins/apache-httpcomponents-client-4-api/4.5.14-269.vfa_2321039a_83/apache-httpcomponents-client-4-api.hpi` | 302 | Download Jenkins plugin apache-httpcomponents-client-4-api 4.5.14-269.vfa_2321039a_83 |
| 24 | 11:20:35 | External | GET | `get.jenkins.io` | `/plugins/asm-api/9.10.1-216.va_9256d3b_844b_/asm-api.hpi` | 302 | Download Jenkins plugin asm-api 9.10.1-216.va_9256d3b_844b_ |
| 25 | 11:20:35 | External | GET | `get.jenkins.io` | `/plugins/caffeine-api/3.2.4-208.v7e2da_a_7db_82b_/caffeine-api.hpi` | 302 | Download Jenkins plugin caffeine-api 3.2.4-208.v7e2da_a_7db_82b_ |
| 26 | 11:20:35 | External | GET | `get.jenkins.io` | `/plugins/branch-api/2.1280.v0d4e5b_b_460ef/branch-api.hpi` | 302 | Download Jenkins plugin branch-api 2.1280.v0d4e5b_b_460ef |
| 27 | 11:20:35 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/antisamy-markup-formatter/173.v680e3a_b_69ff3/antisamy-markup-formatter.hpi` | 200 | Download Jenkins plugin antisamy-markup-formatter 173.v680e3a_b_69ff3 |
| 28 | 11:20:35 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/asm-api/9.10.1-216.va_9256d3b_844b_/asm-api.hpi` | 200 | Download Jenkins plugin asm-api 9.10.1-216.va_9256d3b_844b_ |
| 29 | 11:20:35 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/caffeine-api/3.2.4-208.v7e2da_a_7db_82b_/caffeine-api.hpi` | 200 | Download Jenkins plugin caffeine-api 3.2.4-208.v7e2da_a_7db_82b_ |
| 30 | 11:20:35 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/branch-api/2.1280.v0d4e5b_b_460ef/branch-api.hpi` | 200 | Download Jenkins plugin branch-api 2.1280.v0d4e5b_b_460ef |
| 31 | 11:20:35 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/apache-httpcomponents-client-4-api/4.5.14-269.vfa_2321039a_83/apache-httpcomponents-client-4-api.hpi` | 200 | Download Jenkins plugin apache-httpcomponents-client-4-api 4.5.14-269.vfa_2321039a_83 |
| 32 | 11:20:35 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/bouncycastle-api/2.30.1.85.2-304.v4b_5b_62e59a_a_7/bouncycastle-api.hpi` | 200 | Download Jenkins plugin bouncycastle-api 2.30.1.85.2-304.v4b_5b_62e59a_a_7 |
| 33 | 11:20:36 | External | GET | `updates.jenkins.io` | `/download/plugins/cloudbees-folder/6.1106.v3a_d9a_6d2465e/cloudbees-folder.hpi` | 302 | Download Jenkins plugin cloudbees-folder 6.1106.v3a_d9a_6d2465e |
| 34 | 11:20:37 | External | GET | `updates.jenkins.io` | `/download/plugins/commons-lang3-api/3.20.0-109.ve43756e2d2b_4/commons-lang3-api.hpi` | 302 | Download Jenkins plugin commons-lang3-api 3.20.0-109.ve43756e2d2b_4 |
| 35 | 11:20:37 | External | GET | `get.jenkins.io` | `/plugins/cloudbees-folder/6.1106.v3a_d9a_6d2465e/cloudbees-folder.hpi` | 302 | Download Jenkins plugin cloudbees-folder 6.1106.v3a_d9a_6d2465e |
| 36 | 11:20:37 | External | GET | `updates.jenkins.io` | `/download/plugins/commons-text-api/1.15.0-218.va_61573470393/commons-text-api.hpi` | 302 | Download Jenkins plugin commons-text-api 1.15.0-218.va_61573470393 |
| 37 | 11:20:37 | External | GET | `get.jenkins.io` | `/plugins/commons-lang3-api/3.20.0-109.ve43756e2d2b_4/commons-lang3-api.hpi` | 302 | Download Jenkins plugin commons-lang3-api 3.20.0-109.ve43756e2d2b_4 |
| 38 | 11:20:37 | External | GET | `updates.jenkins.io` | `/download/plugins/credentials/1511.v2e3cb_0008ef0/credentials.hpi` | 302 | Download Jenkins plugin credentials 1511.v2e3cb_0008ef0 |
| 39 | 11:20:37 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/cloudbees-folder/6.1106.v3a_d9a_6d2465e/cloudbees-folder.hpi` | 200 | Download Jenkins plugin cloudbees-folder 6.1106.v3a_d9a_6d2465e |
| 40 | 11:20:38 | External | GET | `get.jenkins.io` | `/plugins/commons-text-api/1.15.0-218.va_61573470393/commons-text-api.hpi` | 302 | Download Jenkins plugin commons-text-api 1.15.0-218.va_61573470393 |
| 41 | 11:20:38 | External | GET | `get.jenkins.io` | `/plugins/credentials/1511.v2e3cb_0008ef0/credentials.hpi` | 302 | Download Jenkins plugin credentials 1511.v2e3cb_0008ef0 |
| 42 | 11:20:38 | External | GET | `updates.jenkins.io` | `/download/plugins/credentials-binding/728.v902a_273b_8947/credentials-binding.hpi` | 302 | Download Jenkins plugin credentials-binding 728.v902a_273b_8947 |
| 43 | 11:20:38 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/commons-lang3-api/3.20.0-109.ve43756e2d2b_4/commons-lang3-api.hpi` | 200 | Download Jenkins plugin commons-lang3-api 3.20.0-109.ve43756e2d2b_4 |
| 44 | 11:20:38 | External | GET | `updates.jenkins.io` | `/download/plugins/display-url-api/2.217.va_6b_de84cc74b_/display-url-api.hpi` | 302 | Download Jenkins plugin display-url-api 2.217.va_6b_de84cc74b_ |
| 45 | 11:20:38 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/commons-text-api/1.15.0-218.va_61573470393/commons-text-api.hpi` | 200 | Download Jenkins plugin commons-text-api 1.15.0-218.va_61573470393 |
| 46 | 11:20:39 | External | GET | `get.jenkins.io` | `/plugins/credentials-binding/728.v902a_273b_8947/credentials-binding.hpi` | 302 | Download Jenkins plugin credentials-binding 728.v902a_273b_8947 |
| 47 | 11:20:39 | External | GET | `updates.jenkins.io` | `/download/plugins/durable-task/686.v80ff80875b_82/durable-task.hpi` | 302 | Download Jenkins plugin durable-task 686.v80ff80875b_82 |
| 48 | 11:20:39 | External | GET | `get.jenkins.io` | `/plugins/display-url-api/2.217.va_6b_de84cc74b_/display-url-api.hpi` | 302 | Download Jenkins plugin display-url-api 2.217.va_6b_de84cc74b_ |
| 49 | 11:20:39 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/credentials/1511.v2e3cb_0008ef0/credentials.hpi` | 200 | Download Jenkins plugin credentials 1511.v2e3cb_0008ef0 |
| 50 | 11:20:39 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/display-url-api/2.217.va_6b_de84cc74b_/display-url-api.hpi` | 200 | Download Jenkins plugin display-url-api 2.217.va_6b_de84cc74b_ |
| 51 | 11:20:39 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/credentials-binding/728.v902a_273b_8947/credentials-binding.hpi` | 200 | Download Jenkins plugin credentials-binding 728.v902a_273b_8947 |
| 52 | 11:20:39 | External | GET | `updates.jenkins.io` | `/download/plugins/git/5.10.1/git.hpi` | 302 | Download Jenkins plugin git 5.10.1 |
| 53 | 11:20:39 | External | GET | `get.jenkins.io` | `/plugins/durable-task/686.v80ff80875b_82/durable-task.hpi` | 302 | Download Jenkins plugin durable-task 686.v80ff80875b_82 |
| 54 | 11:20:39 | External | GET | `updates.jenkins.io` | `/download/plugins/git-client/6.6.1/git-client.hpi` | 302 | Download Jenkins plugin git-client 6.6.1 |
| 55 | 11:20:40 | External | GET | `updates.jenkins.io` | `/download/plugins/gson-api/2.14.0-201.v8eefe5515533/gson-api.hpi` | 302 | Download Jenkins plugin gson-api 2.14.0-201.v8eefe5515533 |
| 56 | 11:20:40 | External | GET | `get.jenkins.io` | `/plugins/git/5.10.1/git.hpi` | 302 | Download Jenkins plugin git 5.10.1 |
| 57 | 11:20:40 | External | GET | `updates.jenkins.io` | `/download/plugins/instance-identity/203.v15e81a_1b_7a_38/instance-identity.hpi` | 302 | Download Jenkins plugin instance-identity 203.v15e81a_1b_7a_38 |
| 58 | 11:20:40 | External | GET | `get.jenkins.io` | `/plugins/git-client/6.6.1/git-client.hpi` | 302 | Download Jenkins plugin git-client 6.6.1 |
| 59 | 11:20:40 | External | GET | `get.jenkins.io` | `/plugins/gson-api/2.14.0-201.v8eefe5515533/gson-api.hpi` | 302 | Download Jenkins plugin gson-api 2.14.0-201.v8eefe5515533 |
| 60 | 11:20:40 | External | GET | `get.jenkins.io` | `/plugins/instance-identity/203.v15e81a_1b_7a_38/instance-identity.hpi` | 302 | Download Jenkins plugin instance-identity 203.v15e81a_1b_7a_38 |
| 61 | 11:20:40 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/git/5.10.1/git.hpi` | 200 | Download Jenkins plugin git 5.10.1 |
| 62 | 11:20:40 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/durable-task/686.v80ff80875b_82/durable-task.hpi` | 200 | Download Jenkins plugin durable-task 686.v80ff80875b_82 |
| 63 | 11:20:41 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/instance-identity/203.v15e81a_1b_7a_38/instance-identity.hpi` | 200 | Download Jenkins plugin instance-identity 203.v15e81a_1b_7a_38 |
| 64 | 11:20:41 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/gson-api/2.14.0-201.v8eefe5515533/gson-api.hpi` | 200 | Download Jenkins plugin gson-api 2.14.0-201.v8eefe5515533 |
| 65 | 11:20:41 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/git-client/6.6.1/git-client.hpi` | 200 | Download Jenkins plugin git-client 6.6.1 |
| 66 | 11:20:41 | External | GET | `updates.jenkins.io` | `/download/plugins/ionicons-api/94.vcc3065403257/ionicons-api.hpi` | 302 | Download Jenkins plugin ionicons-api 94.vcc3065403257 |
| 67 | 11:20:41 | External | GET | `updates.jenkins.io` | `/download/plugins/jackson2-api/2.22.2-445.vdc613f1d8012/jackson2-api.hpi` | 302 | Download Jenkins plugin jackson2-api 2.22.2-445.vdc613f1d8012 |
| 68 | 11:20:41 | External | GET | `updates.jenkins.io` | `/download/plugins/jackson-annotations2-api/2.22-19.v10a_a_582ea_26e/jackson-annotations2-api.hpi` | 302 | Download Jenkins plugin jackson-annotations2-api 2.22-19.v10a_a_582ea_26e |
| 69 | 11:20:42 | External | GET | `updates.jenkins.io` | `/download/plugins/jakarta-activation-api/2.1.4-1/jakarta-activation-api.hpi` | 302 | Download Jenkins plugin jakarta-activation-api 2.1.4-1 |
| 70 | 11:20:42 | External | GET | `get.jenkins.io` | `/plugins/ionicons-api/94.vcc3065403257/ionicons-api.hpi` | 302 | Download Jenkins plugin ionicons-api 94.vcc3065403257 |
| 71 | 11:20:42 | External | GET | `get.jenkins.io` | `/plugins/jackson2-api/2.22.2-445.vdc613f1d8012/jackson2-api.hpi` | 302 | Download Jenkins plugin jackson2-api 2.22.2-445.vdc613f1d8012 |
| 72 | 11:20:42 | External | GET | `get.jenkins.io` | `/plugins/jackson-annotations2-api/2.22-19.v10a_a_582ea_26e/jackson-annotations2-api.hpi` | 302 | Download Jenkins plugin jackson-annotations2-api 2.22-19.v10a_a_582ea_26e |
| 73 | 11:20:42 | External | GET | `get.jenkins.io` | `/plugins/jakarta-activation-api/2.1.4-1/jakarta-activation-api.hpi` | 302 | Download Jenkins plugin jakarta-activation-api 2.1.4-1 |
| 74 | 11:20:42 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/jackson-annotations2-api/2.22-19.v10a_a_582ea_26e/jackson-annotations2-api.hpi` | 200 | Download Jenkins plugin jackson-annotations2-api 2.22-19.v10a_a_582ea_26e |
| 75 | 11:20:42 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/ionicons-api/94.vcc3065403257/ionicons-api.hpi` | 200 | Download Jenkins plugin ionicons-api 94.vcc3065403257 |
| 76 | 11:20:42 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/jackson2-api/2.22.2-445.vdc613f1d8012/jackson2-api.hpi` | 200 | Download Jenkins plugin jackson2-api 2.22.2-445.vdc613f1d8012 |
| 77 | 11:20:43 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/jakarta-activation-api/2.1.4-1/jakarta-activation-api.hpi` | 200 | Download Jenkins plugin jakarta-activation-api 2.1.4-1 |
| 78 | 11:20:43 | External | GET | `updates.jenkins.io` | `/download/plugins/jakarta-mail-api/2.1.5-1/jakarta-mail-api.hpi` | 302 | Download Jenkins plugin jakarta-mail-api 2.1.5-1 |
| 79 | 11:20:43 | External | GET | `updates.jenkins.io` | `/download/plugins/jakarta-xml-bind-api/4.0.9-19.v2b_a_5b_44d9a_1c/jakarta-xml-bind-api.hpi` | 302 | Download Jenkins plugin jakarta-xml-bind-api 4.0.9-19.v2b_a_5b_44d9a_1c |
| 80 | 11:20:43 | External | GET | `updates.jenkins.io` | `/download/plugins/javax-activation-api/1.2.0-8/javax-activation-api.hpi` | 302 | Download Jenkins plugin javax-activation-api 1.2.0-8 |
| 81 | 11:20:43 | External | GET | `updates.jenkins.io` | `/download/plugins/jaxb/2.3.9-143.v5979df3304e6/jaxb.hpi` | 302 | Download Jenkins plugin jaxb 2.3.9-143.v5979df3304e6 |
| 82 | 11:20:44 | External | GET | `get.jenkins.io` | `/plugins/jakarta-mail-api/2.1.5-1/jakarta-mail-api.hpi` | 302 | Download Jenkins plugin jakarta-mail-api 2.1.5-1 |
| 83 | 11:20:44 | External | GET | `get.jenkins.io` | `/plugins/jakarta-xml-bind-api/4.0.9-19.v2b_a_5b_44d9a_1c/jakarta-xml-bind-api.hpi` | 302 | Download Jenkins plugin jakarta-xml-bind-api 4.0.9-19.v2b_a_5b_44d9a_1c |
| 84 | 11:20:44 | External | GET | `get.jenkins.io` | `/plugins/javax-activation-api/1.2.0-8/javax-activation-api.hpi` | 302 | Download Jenkins plugin javax-activation-api 1.2.0-8 |
| 85 | 11:20:44 | External | GET | `get.jenkins.io` | `/plugins/jaxb/2.3.9-143.v5979df3304e6/jaxb.hpi` | 302 | Download Jenkins plugin jaxb 2.3.9-143.v5979df3304e6 |
| 86 | 11:20:44 | External | GET | `updates.jenkins.io` | `/download/plugins/joda-time-api/2.14.3-200.v65623733c99f/joda-time-api.hpi` | 302 | Download Jenkins plugin joda-time-api 2.14.3-200.v65623733c99f |
| 87 | 11:20:44 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/javax-activation-api/1.2.0-8/javax-activation-api.hpi` | 200 | Download Jenkins plugin javax-activation-api 1.2.0-8 |
| 88 | 11:20:44 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/jakarta-mail-api/2.1.5-1/jakarta-mail-api.hpi` | 200 | Download Jenkins plugin jakarta-mail-api 2.1.5-1 |
| 89 | 11:20:44 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/jakarta-xml-bind-api/4.0.9-19.v2b_a_5b_44d9a_1c/jakarta-xml-bind-api.hpi` | 200 | Download Jenkins plugin jakarta-xml-bind-api 4.0.9-19.v2b_a_5b_44d9a_1c |
| 90 | 11:20:44 | External | GET | `updates.jenkins.io` | `/download/plugins/json-api/20260814-226.v20f9685d642c/json-api.hpi` | 302 | Download Jenkins plugin json-api 20260814-226.v20f9685d642c |
| 91 | 11:20:44 | External | GET | `get.jenkins.io` | `/plugins/joda-time-api/2.14.3-200.v65623733c99f/joda-time-api.hpi` | 302 | Download Jenkins plugin joda-time-api 2.14.3-200.v65623733c99f |
| 92 | 11:20:44 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/jaxb/2.3.9-143.v5979df3304e6/jaxb.hpi` | 200 | Download Jenkins plugin jaxb 2.3.9-143.v5979df3304e6 |
| 93 | 11:20:45 | External | GET | `updates.jenkins.io` | `/download/plugins/mailer/534.v1b_36f5864073/mailer.hpi` | 302 | Download Jenkins plugin mailer 534.v1b_36f5864073 |
| 94 | 11:20:45 | External | GET | `updates.jenkins.io` | `/download/plugins/matrix-auth/3.3/matrix-auth.hpi` | 302 | Download Jenkins plugin matrix-auth 3.3 |
| 95 | 11:20:45 | External | GET | `get.jenkins.io` | `/plugins/json-api/20260814-226.v20f9685d642c/json-api.hpi` | 302 | Download Jenkins plugin json-api 20260814-226.v20f9685d642c |
| 96 | 11:20:45 | External | GET | `updates.jenkins.io` | `/download/plugins/lockable-resources/1579.vf54f8418ffb_2/lockable-resources.hpi` | 302 | Download Jenkins plugin lockable-resources 1579.vf54f8418ffb_2 |
| 97 | 11:20:45 | External | GET | `get.jenkins.io` | `/plugins/mailer/534.v1b_36f5864073/mailer.hpi` | 302 | Download Jenkins plugin mailer 534.v1b_36f5864073 |
| 98 | 11:20:45 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/joda-time-api/2.14.3-200.v65623733c99f/joda-time-api.hpi` | 200 | Download Jenkins plugin joda-time-api 2.14.3-200.v65623733c99f |
| 99 | 11:20:46 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/json-api/20260814-226.v20f9685d642c/json-api.hpi` | 200 | Download Jenkins plugin json-api 20260814-226.v20f9685d642c |
| 100 | 11:20:46 | External | GET | `get.jenkins.io` | `/plugins/matrix-auth/3.3/matrix-auth.hpi` | 302 | Download Jenkins plugin matrix-auth 3.3 |
| 101 | 11:20:46 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/mailer/534.v1b_36f5864073/mailer.hpi` | 200 | Download Jenkins plugin mailer 534.v1b_36f5864073 |
| 102 | 11:20:46 | External | GET | `get.jenkins.io` | `/plugins/lockable-resources/1579.vf54f8418ffb_2/lockable-resources.hpi` | 302 | Download Jenkins plugin lockable-resources 1579.vf54f8418ffb_2 |
| 103 | 11:20:46 | External | GET | `updates.jenkins.io` | `/download/plugins/mina-sshd-api-common/2.19.0-192.v2b_a_7b_2c1dc71/mina-sshd-api-common.hpi` | 302 | Download Jenkins plugin mina-sshd-api-common 2.19.0-192.v2b_a_7b_2c1dc71 |
| 104 | 11:20:46 | External | GET | `updates.jenkins.io` | `/download/plugins/mina-sshd-api-core/2.19.0-192.v2b_a_7b_2c1dc71/mina-sshd-api-core.hpi` | 302 | Download Jenkins plugin mina-sshd-api-core 2.19.0-192.v2b_a_7b_2c1dc71 |
| 105 | 11:20:46 | External | GET | `updates.jenkins.io` | `/download/plugins/pipeline-build-step/601.v6d4c6d1a_9dc7/pipeline-build-step.hpi` | 302 | Download Jenkins plugin pipeline-build-step 601.v6d4c6d1a_9dc7 |
| 106 | 11:20:46 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/matrix-auth/3.3/matrix-auth.hpi` | 200 | Download Jenkins plugin matrix-auth 3.3 |
| 107 | 11:20:46 | External | GET | `updates.jenkins.io` | `/download/plugins/pipeline-groovy-lib/805.va_fc79344957d/pipeline-groovy-lib.hpi` | 302 | Download Jenkins plugin pipeline-groovy-lib 805.va_fc79344957d |
| 108 | 11:20:46 | External | GET | `get.jenkins.io` | `/plugins/mina-sshd-api-common/2.19.0-192.v2b_a_7b_2c1dc71/mina-sshd-api-common.hpi` | 302 | Download Jenkins plugin mina-sshd-api-common 2.19.0-192.v2b_a_7b_2c1dc71 |
| 109 | 11:20:46 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/lockable-resources/1579.vf54f8418ffb_2/lockable-resources.hpi` | 200 | Download Jenkins plugin lockable-resources 1579.vf54f8418ffb_2 |
| 110 | 11:20:47 | External | GET | `get.jenkins.io` | `/plugins/mina-sshd-api-core/2.19.0-192.v2b_a_7b_2c1dc71/mina-sshd-api-core.hpi` | 302 | Download Jenkins plugin mina-sshd-api-core 2.19.0-192.v2b_a_7b_2c1dc71 |
| 111 | 11:20:47 | External | GET | `get.jenkins.io` | `/plugins/pipeline-build-step/601.v6d4c6d1a_9dc7/pipeline-build-step.hpi` | 302 | Download Jenkins plugin pipeline-build-step 601.v6d4c6d1a_9dc7 |
| 112 | 11:20:47 | External | GET | `updates.jenkins.io` | `/download/plugins/pipeline-input-step/560.v56198a_642157/pipeline-input-step.hpi` | 302 | Download Jenkins plugin pipeline-input-step 560.v56198a_642157 |
| 113 | 11:20:47 | External | GET | `get.jenkins.io` | `/plugins/pipeline-groovy-lib/805.va_fc79344957d/pipeline-groovy-lib.hpi` | 302 | Download Jenkins plugin pipeline-groovy-lib 805.va_fc79344957d |
| 114 | 11:20:47 | External | GET | `updates.jenkins.io` | `/download/plugins/pipeline-milestone-step/152.v6e22b_8cfc66c/pipeline-milestone-step.hpi` | 302 | Download Jenkins plugin pipeline-milestone-step 152.v6e22b_8cfc66c |
| 115 | 11:20:47 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/pipeline-build-step/601.v6d4c6d1a_9dc7/pipeline-build-step.hpi` | 200 | Download Jenkins plugin pipeline-build-step 601.v6d4c6d1a_9dc7 |
| 116 | 11:20:47 | External | GET | `get.jenkins.io` | `/plugins/pipeline-input-step/560.v56198a_642157/pipeline-input-step.hpi` | 302 | Download Jenkins plugin pipeline-input-step 560.v56198a_642157 |
| 117 | 11:20:47 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/mina-sshd-api-core/2.19.0-192.v2b_a_7b_2c1dc71/mina-sshd-api-core.hpi` | 200 | Download Jenkins plugin mina-sshd-api-core 2.19.0-192.v2b_a_7b_2c1dc71 |
| 118 | 11:20:47 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/mina-sshd-api-common/2.19.0-192.v2b_a_7b_2c1dc71/mina-sshd-api-common.hpi` | 200 | Download Jenkins plugin mina-sshd-api-common 2.19.0-192.v2b_a_7b_2c1dc71 |
| 119 | 11:20:48 | External | GET | `get.jenkins.io` | `/plugins/pipeline-milestone-step/152.v6e22b_8cfc66c/pipeline-milestone-step.hpi` | 302 | Download Jenkins plugin pipeline-milestone-step 152.v6e22b_8cfc66c |
| 120 | 11:20:48 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/pipeline-groovy-lib/805.va_fc79344957d/pipeline-groovy-lib.hpi` | 200 | Download Jenkins plugin pipeline-groovy-lib 805.va_fc79344957d |
| 121 | 11:20:48 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/pipeline-input-step/560.v56198a_642157/pipeline-input-step.hpi` | 200 | Download Jenkins plugin pipeline-input-step 560.v56198a_642157 |
| 122 | 11:20:48 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/pipeline-milestone-step/152.v6e22b_8cfc66c/pipeline-milestone-step.hpi` | 200 | Download Jenkins plugin pipeline-milestone-step 152.v6e22b_8cfc66c |
| 123 | 11:20:48 | External | GET | `updates.jenkins.io` | `/download/plugins/pipeline-model-api/2.2293.v6e7193cec599/pipeline-model-api.hpi` | 302 | Download Jenkins plugin pipeline-model-api 2.2293.v6e7193cec599 |
| 124 | 11:20:48 | External | GET | `updates.jenkins.io` | `/download/plugins/pipeline-model-definition/2.2293.v6e7193cec599/pipeline-model-definition.hpi` | 302 | Download Jenkins plugin pipeline-model-definition 2.2293.v6e7193cec599 |
| 125 | 11:20:48 | External | GET | `updates.jenkins.io` | `/download/plugins/pipeline-model-extensions/2.2293.v6e7193cec599/pipeline-model-extensions.hpi` | 302 | Download Jenkins plugin pipeline-model-extensions 2.2293.v6e7193cec599 |
| 126 | 11:20:48 | External | GET | `updates.jenkins.io` | `/download/plugins/pipeline-stage-step/345.va_96187909426/pipeline-stage-step.hpi` | 302 | Download Jenkins plugin pipeline-stage-step 345.va_96187909426 |
| 127 | 11:20:48 | External | GET | `updates.jenkins.io` | `/download/plugins/pipeline-stage-tags-metadata/2.2293.v6e7193cec599/pipeline-stage-tags-metadata.hpi` | 302 | Download Jenkins plugin pipeline-stage-tags-metadata 2.2293.v6e7193cec599 |
| 128 | 11:20:48 | External | GET | `updates.jenkins.io` | `/download/plugins/plain-credentials/199.v9f8e1f741799/plain-credentials.hpi` | 302 | Download Jenkins plugin plain-credentials 199.v9f8e1f741799 |
| 129 | 11:20:48 | External | GET | `get.jenkins.io` | `/plugins/pipeline-model-api/2.2293.v6e7193cec599/pipeline-model-api.hpi` | 302 | Download Jenkins plugin pipeline-model-api 2.2293.v6e7193cec599 |
| 130 | 11:20:49 | External | GET | `get.jenkins.io` | `/plugins/pipeline-model-definition/2.2293.v6e7193cec599/pipeline-model-definition.hpi` | 302 | Download Jenkins plugin pipeline-model-definition 2.2293.v6e7193cec599 |
| 131 | 11:20:49 | External | GET | `get.jenkins.io` | `/plugins/pipeline-model-extensions/2.2293.v6e7193cec599/pipeline-model-extensions.hpi` | 302 | Download Jenkins plugin pipeline-model-extensions 2.2293.v6e7193cec599 |
| 132 | 11:20:49 | External | GET | `get.jenkins.io` | `/plugins/pipeline-stage-step/345.va_96187909426/pipeline-stage-step.hpi` | 302 | Download Jenkins plugin pipeline-stage-step 345.va_96187909426 |
| 133 | 11:20:49 | External | GET | `get.jenkins.io` | `/plugins/plain-credentials/199.v9f8e1f741799/plain-credentials.hpi` | 302 | Download Jenkins plugin plain-credentials 199.v9f8e1f741799 |
| 134 | 11:20:49 | External | GET | `get.jenkins.io` | `/plugins/pipeline-stage-tags-metadata/2.2293.v6e7193cec599/pipeline-stage-tags-metadata.hpi` | 302 | Download Jenkins plugin pipeline-stage-tags-metadata 2.2293.v6e7193cec599 |
| 135 | 11:20:49 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/pipeline-model-extensions/2.2293.v6e7193cec599/pipeline-model-extensions.hpi` | 200 | Download Jenkins plugin pipeline-model-extensions 2.2293.v6e7193cec599 |
| 136 | 11:20:49 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/pipeline-model-api/2.2293.v6e7193cec599/pipeline-model-api.hpi` | 200 | Download Jenkins plugin pipeline-model-api 2.2293.v6e7193cec599 |
| 137 | 11:20:49 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/pipeline-stage-step/345.va_96187909426/pipeline-stage-step.hpi` | 200 | Download Jenkins plugin pipeline-stage-step 345.va_96187909426 |
| 138 | 11:20:49 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/pipeline-model-definition/2.2293.v6e7193cec599/pipeline-model-definition.hpi` | 200 | Download Jenkins plugin pipeline-model-definition 2.2293.v6e7193cec599 |
| 139 | 11:20:50 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/plain-credentials/199.v9f8e1f741799/plain-credentials.hpi` | 200 | Download Jenkins plugin plain-credentials 199.v9f8e1f741799 |
| 140 | 11:20:50 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/pipeline-stage-tags-metadata/2.2293.v6e7193cec599/pipeline-stage-tags-metadata.hpi` | 200 | Download Jenkins plugin pipeline-stage-tags-metadata 2.2293.v6e7193cec599 |
| 141 | 11:20:50 | External | GET | `updates.jenkins.io` | `/download/plugins/scm-api/728.vc30dcf7a_0df5/scm-api.hpi` | 302 | Download Jenkins plugin scm-api 728.vc30dcf7a_0df5 |
| 142 | 11:20:50 | External | GET | `updates.jenkins.io` | `/download/plugins/script-security/1415.v9a_f9b_3a_c253d/script-security.hpi` | 302 | Download Jenkins plugin script-security 1415.v9a_f9b_3a_c253d |
| 143 | 11:20:50 | External | GET | `updates.jenkins.io` | `/download/plugins/snakeyaml-api/2.5-149.v72471e9c6371/snakeyaml-api.hpi` | 302 | Download Jenkins plugin snakeyaml-api 2.5-149.v72471e9c6371 |
| 144 | 11:20:50 | External | GET | `updates.jenkins.io` | `/download/plugins/ssh-credentials/372.va_250881b_08cd/ssh-credentials.hpi` | 302 | Download Jenkins plugin ssh-credentials 372.va_250881b_08cd |
| 145 | 11:20:50 | External | GET | `updates.jenkins.io` | `/download/plugins/structs/362.va_b_695ef4fdf9/structs.hpi` | 302 | Download Jenkins plugin structs 362.va_b_695ef4fdf9 |
| 146 | 11:20:50 | External | GET | `get.jenkins.io` | `/plugins/scm-api/728.vc30dcf7a_0df5/scm-api.hpi` | 302 | Download Jenkins plugin scm-api 728.vc30dcf7a_0df5 |
| 147 | 11:20:50 | External | GET | `get.jenkins.io` | `/plugins/snakeyaml-api/2.5-149.v72471e9c6371/snakeyaml-api.hpi` | 302 | Download Jenkins plugin snakeyaml-api 2.5-149.v72471e9c6371 |
| 148 | 11:20:50 | External | GET | `get.jenkins.io` | `/plugins/script-security/1415.v9a_f9b_3a_c253d/script-security.hpi` | 302 | Download Jenkins plugin script-security 1415.v9a_f9b_3a_c253d |
| 149 | 11:20:50 | External | GET | `get.jenkins.io` | `/plugins/ssh-credentials/372.va_250881b_08cd/ssh-credentials.hpi` | 302 | Download Jenkins plugin ssh-credentials 372.va_250881b_08cd |
| 150 | 11:20:51 | External | GET | `get.jenkins.io` | `/plugins/structs/362.va_b_695ef4fdf9/structs.hpi` | 302 | Download Jenkins plugin structs 362.va_b_695ef4fdf9 |
| 151 | 11:20:51 | External | GET | `updates.jenkins.io` | `/download/plugins/timestamper/1.30/timestamper.hpi` | 302 | Download Jenkins plugin timestamper 1.30 |
| 152 | 11:20:51 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/ssh-credentials/372.va_250881b_08cd/ssh-credentials.hpi` | 200 | Download Jenkins plugin ssh-credentials 372.va_250881b_08cd |
| 153 | 11:20:51 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/scm-api/728.vc30dcf7a_0df5/scm-api.hpi` | 200 | Download Jenkins plugin scm-api 728.vc30dcf7a_0df5 |
| 154 | 11:20:51 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/script-security/1415.v9a_f9b_3a_c253d/script-security.hpi` | 200 | Download Jenkins plugin script-security 1415.v9a_f9b_3a_c253d |
| 155 | 11:20:51 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/structs/362.va_b_695ef4fdf9/structs.hpi` | 200 | Download Jenkins plugin structs 362.va_b_695ef4fdf9 |
| 156 | 11:20:51 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/snakeyaml-api/2.5-149.v72471e9c6371/snakeyaml-api.hpi` | 200 | Download Jenkins plugin snakeyaml-api 2.5-149.v72471e9c6371 |
| 157 | 11:20:51 | External | GET | `get.jenkins.io` | `/plugins/timestamper/1.30/timestamper.hpi` | 302 | Download Jenkins plugin timestamper 1.30 |
| 158 | 11:20:52 | External | GET | `updates.jenkins.io` | `/download/plugins/variant/70.va_d9f17f859e0/variant.hpi` | 302 | Download Jenkins plugin variant 70.va_d9f17f859e0 |
| 159 | 11:20:52 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/timestamper/1.30/timestamper.hpi` | 200 | Download Jenkins plugin timestamper 1.30 |
| 160 | 11:20:52 | External | GET | `updates.jenkins.io` | `/download/plugins/workflow-aggregator/608.v67378e9d3db_1/workflow-aggregator.hpi` | 302 | Download Jenkins plugin workflow-aggregator 608.v67378e9d3db_1 |
| 161 | 11:20:52 | External | GET | `updates.jenkins.io` | `/download/plugins/workflow-api/1413.v2ff1a_5e720fa_/workflow-api.hpi` | 302 | Download Jenkins plugin workflow-api 1413.v2ff1a_5e720fa_ |
| 162 | 11:20:52 | External | GET | `updates.jenkins.io` | `/download/plugins/woodstox-core-api/7.2.2-10.vcb_629759b_2c2/woodstox-core-api.hpi` | 302 | Download Jenkins plugin woodstox-core-api 7.2.2-10.vcb_629759b_2c2 |
| 163 | 11:20:52 | External | GET | `updates.jenkins.io` | `/download/plugins/workflow-basic-steps/1098.v808b_fd7f8cf4/workflow-basic-steps.hpi` | 302 | Download Jenkins plugin workflow-basic-steps 1098.v808b_fd7f8cf4 |
| 164 | 11:20:52 | External | GET | `get.jenkins.io` | `/plugins/variant/70.va_d9f17f859e0/variant.hpi` | 302 | Download Jenkins plugin variant 70.va_d9f17f859e0 |
| 165 | 11:20:52 | External | GET | `get.jenkins.io` | `/plugins/workflow-aggregator/608.v67378e9d3db_1/workflow-aggregator.hpi` | 302 | Download Jenkins plugin workflow-aggregator 608.v67378e9d3db_1 |
| 166 | 11:20:52 | External | GET | `updates.jenkins.io` | `/download/plugins/workflow-cps/4376.v30c8c00684a_3/workflow-cps.hpi` | 302 | Download Jenkins plugin workflow-cps 4376.v30c8c00684a_3 |
| 167 | 11:20:52 | External | GET | `get.jenkins.io` | `/plugins/workflow-api/1413.v2ff1a_5e720fa_/workflow-api.hpi` | 302 | Download Jenkins plugin workflow-api 1413.v2ff1a_5e720fa_ |
| 168 | 11:20:52 | External | GET | `get.jenkins.io` | `/plugins/woodstox-core-api/7.2.2-10.vcb_629759b_2c2/woodstox-core-api.hpi` | 302 | Download Jenkins plugin woodstox-core-api 7.2.2-10.vcb_629759b_2c2 |
| 169 | 11:20:52 | External | GET | `get.jenkins.io` | `/plugins/workflow-basic-steps/1098.v808b_fd7f8cf4/workflow-basic-steps.hpi` | 302 | Download Jenkins plugin workflow-basic-steps 1098.v808b_fd7f8cf4 |
| 170 | 11:20:53 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/variant/70.va_d9f17f859e0/variant.hpi` | 200 | Download Jenkins plugin variant 70.va_d9f17f859e0 |
| 171 | 11:20:53 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/workflow-aggregator/608.v67378e9d3db_1/workflow-aggregator.hpi` | 200 | Download Jenkins plugin workflow-aggregator 608.v67378e9d3db_1 |
| 172 | 11:20:53 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/workflow-api/1413.v2ff1a_5e720fa_/workflow-api.hpi` | 200 | Download Jenkins plugin workflow-api 1413.v2ff1a_5e720fa_ |
| 173 | 11:20:53 | External | GET | `get.jenkins.io` | `/plugins/workflow-cps/4376.v30c8c00684a_3/workflow-cps.hpi` | 302 | Download Jenkins plugin workflow-cps 4376.v30c8c00684a_3 |
| 174 | 11:20:53 | External | GET | `updates.jenkins.io` | `/download/plugins/workflow-durable-task-step/1479.v56e587f413a_7/workflow-durable-task-step.hpi` | 302 | Download Jenkins plugin workflow-durable-task-step 1479.v56e587f413a_7 |
| 175 | 11:20:53 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/workflow-basic-steps/1098.v808b_fd7f8cf4/workflow-basic-steps.hpi` | 200 | Download Jenkins plugin workflow-basic-steps 1098.v808b_fd7f8cf4 |
| 176 | 11:20:53 | External | GET | `updates.jenkins.io` | `/download/plugins/workflow-job/1600.v6f36ed83529d/workflow-job.hpi` | 302 | Download Jenkins plugin workflow-job 1600.v6f36ed83529d |
| 177 | 11:20:53 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/woodstox-core-api/7.2.2-10.vcb_629759b_2c2/woodstox-core-api.hpi` | 200 | Download Jenkins plugin woodstox-core-api 7.2.2-10.vcb_629759b_2c2 |
| 178 | 11:20:53 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/workflow-cps/4376.v30c8c00684a_3/workflow-cps.hpi` | 200 | Download Jenkins plugin workflow-cps 4376.v30c8c00684a_3 |
| 179 | 11:20:53 | External | GET | `updates.jenkins.io` | `/download/plugins/workflow-multibranch/841.vec5b_9e1806ec/workflow-multibranch.hpi` | 302 | Download Jenkins plugin workflow-multibranch 841.vec5b_9e1806ec |
| 180 | 11:20:54 | External | GET | `get.jenkins.io` | `/plugins/workflow-durable-task-step/1479.v56e587f413a_7/workflow-durable-task-step.hpi` | 302 | Download Jenkins plugin workflow-durable-task-step 1479.v56e587f413a_7 |
| 181 | 11:20:54 | External | GET | `updates.jenkins.io` | `/download/plugins/workflow-step-api/724.v538c2362b_dfb_/workflow-step-api.hpi` | 302 | Download Jenkins plugin workflow-step-api 724.v538c2362b_dfb_ |
| 182 | 11:20:54 | External | GET | `updates.jenkins.io` | `/download/plugins/workflow-scm-step/487.v41313a_96b_65d/workflow-scm-step.hpi` | 302 | Download Jenkins plugin workflow-scm-step 487.v41313a_96b_65d |
| 183 | 11:20:54 | External | GET | `get.jenkins.io` | `/plugins/workflow-job/1600.v6f36ed83529d/workflow-job.hpi` | 302 | Download Jenkins plugin workflow-job 1600.v6f36ed83529d |
| 184 | 11:20:54 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/workflow-durable-task-step/1479.v56e587f413a_7/workflow-durable-task-step.hpi` | 200 | Download Jenkins plugin workflow-durable-task-step 1479.v56e587f413a_7 |
| 185 | 11:20:54 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/workflow-job/1600.v6f36ed83529d/workflow-job.hpi` | 200 | Download Jenkins plugin workflow-job 1600.v6f36ed83529d |
| 186 | 11:20:54 | External | GET | `updates.jenkins.io` | `/download/plugins/workflow-support/1015.v785e5a_b_b_8b_22/workflow-support.hpi` | 302 | Download Jenkins plugin workflow-support 1015.v785e5a_b_b_8b_22 |
| 187 | 11:20:54 | External | GET | `get.jenkins.io` | `/plugins/workflow-multibranch/841.vec5b_9e1806ec/workflow-multibranch.hpi` | 302 | Download Jenkins plugin workflow-multibranch 841.vec5b_9e1806ec |
| 188 | 11:20:54 | External | GET | `get.jenkins.io` | `/plugins/workflow-step-api/724.v538c2362b_dfb_/workflow-step-api.hpi` | 302 | Download Jenkins plugin workflow-step-api 724.v538c2362b_dfb_ |
| 189 | 11:20:54 | External | GET | `get.jenkins.io` | `/plugins/workflow-scm-step/487.v41313a_96b_65d/workflow-scm-step.hpi` | 302 | Download Jenkins plugin workflow-scm-step 487.v41313a_96b_65d |
| 190 | 11:20:55 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/workflow-multibranch/841.vec5b_9e1806ec/workflow-multibranch.hpi` | 200 | Download Jenkins plugin workflow-multibranch 841.vec5b_9e1806ec |
| 191 | 11:20:55 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/workflow-scm-step/487.v41313a_96b_65d/workflow-scm-step.hpi` | 200 | Download Jenkins plugin workflow-scm-step 487.v41313a_96b_65d |
| 192 | 11:20:55 | External | GET | `get.jenkins.io` | `/plugins/workflow-support/1015.v785e5a_b_b_8b_22/workflow-support.hpi` | 302 | Download Jenkins plugin workflow-support 1015.v785e5a_b_b_8b_22 |
| 193 | 11:20:55 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/workflow-step-api/724.v538c2362b_dfb_/workflow-step-api.hpi` | 200 | Download Jenkins plugin workflow-step-api 724.v538c2362b_dfb_ |
| 194 | 11:20:55 | External | GET | `mirrors.in2.sahilister.net` | `/jenkins/plugins/workflow-support/1015.v785e5a_b_b_8b_22/workflow-support.hpi` | 200 | Download Jenkins plugin workflow-support 1015.v785e5a_b_b_8b_22 |
| 195 | 11:26:08 | Deferred | — | `updates.jenkins.io` | `/update-center.json` | Before connection | Controller automatic update-center check; external Java request deferred during provisioning |
| 196 | 11:28:04 | Loopback | GET | `127.0.0.1:8080` | `/computer/flutter-mac-01/config.xml` | 404 | Read or verify the Mac node configuration |
| 197 | 11:28:04 | Loopback | GET | `127.0.0.1:8080` | `/crumbIssuer/api/json` | 200 | Obtain CSRF protection for an authenticated change |
| 198 | 11:28:04 | Loopback | POST | `127.0.0.1:8080` | `/computer/doCreateItem` | 302 | Register the Mac node |
| 199 | 11:28:04 | Loopback | GET | `127.0.0.1:8080` | `/computer/flutter-mac-01/config.xml` | 200 | Read or verify the Mac node configuration |
| 200 | 11:28:04 | Loopback | GET | `127.0.0.1:8080` | `/computer/flutter-mac-01/jenkins-agent.jnlp` | 200 | Retrieve the node credential into a protected local file |
| 201 | 11:29:07 | Loopback | GET | `127.0.0.1:8080` | `/jnlpJars/agent.jar` | 200 | Download the matching Jenkins Remoting runtime |
| 202 | 11:29:07 | Loopback | GET | `127.0.0.1:8080` | `/login` | 200 | Check the controller endpoint during connection |
| 203 | 11:29:07 | Loopback | GET | `127.0.0.1:8080` | `/wsagents/` | 101 | Upgrade the Mac agent connection to WebSocket |
| 204 | 11:29:12 | External | GET | `api.github.com` | `/repos/astral-sh/python-build-standalone/releases/latest` | 200 | Find a native arm64 CPython release and its published asset SHA-256 |
| 205 | 11:29:31 | Loopback | GET | `127.0.0.1:8080` | `/pluginManager/api/json` | 200 | Verify exact plugin versions and activation |
| 206 | 11:29:31 | Loopback | GET | `127.0.0.1:8080` | `/computer/api/json` | 200 | Verify controller executors and agent status |
| 207 | 11:29:31 | Loopback | GET | `127.0.0.1:8080` | `/api/json` | 403 | Verify anonymous access is denied |
| 208 | 11:29:52 | External | GET | `github.com` | `/astral-sh/python-build-standalone/releases/download/20261124/cpython-3.13.18%2B20261124-aarch64-apple-darwin-install_only.tar.gz` | 302 | Download CPython 3.13.18 ARM64 for the iOS worker |
| 209 | 11:29:52 | External | GET | `release-assets.githubusercontent.com` | `/[release asset]?[omitted]` | 200 | Download CPython 3.13.18 ARM64 for the iOS worker |
| 210 | 11:31:07 | External | GET | `storage.googleapis.com` | `/flutter_infra_release/releases/stable/macos/flutter_macos_arm64_3.47.0-stable.zip` | 200 | Download the repository-pinned Flutter 3.47.0 SDK for macOS arm64 iOS builds |
| 211 | 11:47:46 | External | GET | `updates.jenkins.io` | `/update-center.json?[omitted]` | 302 | Fetch signed update catalog for the installed Jenkins controller |
| 212 | 11:47:47 | External | GET | `updates.jenkins.io` | `/dynamic-stable-2.568.3/update-center.json` | 307 | Fetch signed update catalog for the installed Jenkins controller |
| 213 | 11:47:47 | External | GET | `mirrors.updates.jenkins.io` | `/dynamic-stable-2.568.3/update-center.json` | 302 | Fetch signed update catalog for the installed Jenkins controller |
| 214 | 11:47:48 | External | GET | `westeurope.cloudflare.jenkins.io` | `/dynamic-stable-2.568.3/update-center.json` | 200 | Fetch signed update catalog for the installed Jenkins controller |
| 215 | 11:49:48 | External | GET | `api.github.com` | `/repos/Homebrew/homebrew-portable-ruby/releases/latest` | 200 | Locate a relocatable arm64 Ruby and its published digest |
| 216 | 11:51:22 | External | GET | `rubygems.org` | `/api/v2/rubygems/bundler/versions/4.0.20.json` | 200 | Look up the digest for Bundler 4.0.20 |
| 217 | 11:51:25 | External | GET | `rubygems.org` | `/downloads/CFPropertyList-3.0.8.gem` | 200 | Install locked iOS adapter dependency CFPropertyList 3.0.8 |
| 218 | 11:51:25 | External | GET | `rubygems.org` | `/downloads/base64-0.3.0.gem` | 200 | Install locked iOS adapter dependency base64 0.3.0 |
| 219 | 11:51:25 | External | GET | `rubygems.org` | `/downloads/atomos-0.1.3.gem` | 200 | Install locked iOS adapter dependency atomos 0.1.3 |
| 220 | 11:51:25 | External | GET | `rubygems.org` | `/downloads/claide-1.1.0.gem` | 200 | Install locked iOS adapter dependency claide 1.1.0 |
| 221 | 11:51:25 | External | GET | `rubygems.org` | `/downloads/colored2-3.1.2.gem` | 200 | Install locked iOS adapter dependency colored2 3.1.2 |
| 222 | 11:51:25 | External | GET | `rubygems.org` | `/downloads/nanaimo-0.4.0.gem` | 200 | Install locked iOS adapter dependency nanaimo 0.4.0 |
| 223 | 11:51:25 | External | GET | `github.com` | `/Homebrew/homebrew-portable-ruby/releases/download/3.4.5/portable-ruby-3.4.5.arm64_big_sur.bottle.tar.gz` | 302 | Download relocatable arm64 Ruby 3.4.5 |
| 224 | 11:51:26 | External | GET | `rubygems.org` | `/downloads/rexml-3.4.4.gem` | 200 | Install locked iOS adapter dependency rexml 3.4.4 |
| 225 | 11:51:26 | External | GET | `rubygems.org` | `/downloads/xcodeproj-1.28.1.gem` | 200 | Install locked iOS adapter dependency xcodeproj 1.28.1 |
| 226 | 11:51:26 | External | GET | `rubygems.org` | `/downloads/nkf-0.3.0.gem` | 200 | Install locked iOS adapter dependency nkf 0.3.0 |
| 227 | 11:51:26 | External | GET | `rubygems.org` | `/gems/bundler-4.0.20.gem` | 200 | Install the Bundler version pinned by the iOS Gemfile.lock |
| 228 | 11:51:26 | External | GET | `release-assets.githubusercontent.com` | `/[release asset]?[omitted]` | 200 | Download relocatable arm64 Ruby 3.4.5 |
| 229 | 11:52:00 | Loopback | GET | `127.0.0.1:8080` | `/crumbIssuer/api/json` | 200 | Obtain CSRF protection for an authenticated change |
| 230 | 11:52:01 | Loopback | POST | `127.0.0.1:8080` | `/scriptText` | 200 | Verify the signed update-center metadata and cache it locally |
| 231 | 11:55:20 | Loopback | GET | `127.0.0.1:8080` | `/crumbIssuer/api/json` | 200 | Obtain CSRF protection for an authenticated change |
| 232 | 11:55:21 | Loopback | POST | `127.0.0.1:8080` | `/scriptText` | 200 | Run the agent prerequisite check (Xcode first-launch status failed) |
| 233 | 11:58:07 | Loopback | GET | `127.0.0.1:8080` | `/crumbIssuer/api/json` | 200 | Obtain CSRF protection for an authenticated change |
| 234 | 11:58:10 | Loopback | POST | `127.0.0.1:8080` | `/scriptText` | 200 | Repeat the agent prerequisite check after local Xcode installation (passed) |
| 235 | 12:00:10 | Loopback | GET | `127.0.0.1:8080` | `/crumbIssuer/api/json` | 200 | Obtain CSRF protection for an authenticated change |
| 236 | 12:00:10 | Loopback | POST | `127.0.0.1:8080` | `/scriptText` | 200 | Finish provisioning and close setup access logging |

### Counter setup under the existing login

All 14 requests contacted the existing loopback controller. The provisioning client logged its API calls, and a temporary server-side observer recorded the agent jar download and WebSocket connection sequence.

| # | Time (UTC+4) | Scope | Method | Destination | Path | Outcome | Purpose |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 237 | 12:49:03 | Loopback | GET | `127.0.0.1:8080` | `/queue/api/json` | 200 | Check for queued work before enabling the counter |
| 238 | 12:49:03 | Loopback | GET | `127.0.0.1:8080` | `/computer/api/json` | 200 | Check existing nodes and labels |
| 239 | 12:49:03 | Loopback | GET | `127.0.0.1:8080` | `/crumbIssuer/api/json` | 200 | Obtain CSRF crumb for a local setup request |
| 240 | 12:49:03 | Loopback | POST | `127.0.0.1:8080` | `/scriptText` | 200 | Start time-limited observation of agent connection requests |
| 241 | 12:49:04 | Loopback | GET | `127.0.0.1:8080` | `/computer/flutter-counter-01/config.xml` | 404 | Check for or verify the counter node definition |
| 242 | 12:49:04 | Loopback | GET | `127.0.0.1:8080` | `/crumbIssuer/api/json` | 200 | Obtain CSRF crumb for a local setup request |
| 243 | 12:49:04 | Loopback | POST | `127.0.0.1:8080` | `/computer/doCreateItem` | 302 | Create the exclusive counter node |
| 244 | 12:49:04 | Loopback | GET | `127.0.0.1:8080` | `/computer/flutter-counter-01/config.xml` | 200 | Check for or verify the counter node definition |
| 245 | 12:49:04 | Loopback | GET | `127.0.0.1:8080` | `/computer/flutter-counter-01/jenkins-agent.jnlp` | 200 | Retrieve the inbound node credential into its protected file |
| 246 | 12:49:04 | Loopback | GET | `127.0.0.1:8080` | `/jnlpJars/agent.jar` | 200 | Download matching Jenkins Remoting runtime |
| 247 | 12:49:05 | Loopback | GET | `127.0.0.1:8080` | `/login` | 200 | Check controller availability during agent connection |
| 248 | 12:49:05 | Loopback | GET | `127.0.0.1:8080` | `/wsagents/` | 101 | Upgrade the counter agent connection to WebSocket |
| 249 | 12:49:37 | Loopback | GET | `127.0.0.1:8080` | `/crumbIssuer/api/json` | 200 | Obtain CSRF crumb for a local setup request |
| 250 | 12:49:37 | Loopback | POST | `127.0.0.1:8080` | `/scriptText` | 200 | Verify reservations and retries on the live counter agent |

### Agent launcher naming and local job checks

The agent migration and subsequent branch correction used the existing loopback Jenkins controller. A separate Docker Desktop readiness check used four HTTP GETs over its local Unix socket. The daemon and build-image inspection returned 200. The two cache-volume inspections returned 404. These Docker API calls require no TCP firewall rule. The Git branch correction used only saved job settings.

| # | Time (UTC+4) | Scope | Method | Destination | Path | Outcome | Purpose |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 251 | 12:54:38 | Loopback | GET | `127.0.0.1:8080` | `/queue/api/json` | 200 | Check for queued work before reloading agents |
| 252 | 12:54:38 | Loopback | GET | `127.0.0.1:8080` | `/computer/api/json` | 200 | Check agent availability and executors |
| 253 | 12:54:38 | Loopback | GET | `127.0.0.1:8080` | `/crumbIssuer/api/json` | 200 | Obtain a CSRF crumb for a local maintenance request |
| 254 | 12:54:38 | Loopback | POST | `127.0.0.1:8080` | `/scriptText` | 200 | Set up or check the temporary observer for agent HTTP requests |
| 255 | 12:54:39 | Loopback | GET | `127.0.0.1:8080` | `/computer/api/json` | 200 | Check agent availability and executors |
| 256 | 12:55:52 | Loopback | GET | `127.0.0.1:8080` | `/queue/api/json` | 200 | Check for queued work before reloading agents |
| 257 | 12:55:52 | Loopback | GET | `127.0.0.1:8080` | `/computer/api/json` | 200 | Check agent availability and executors |
| 258 | 12:55:52 | Loopback | GET | `127.0.0.1:8080` | `/crumbIssuer/api/json` | 200 | Obtain a CSRF crumb for a local maintenance request |
| 259 | 12:55:52 | Loopback | POST | `127.0.0.1:8080` | `/scriptText` | 200 | Set up or check the temporary observer for agent HTTP requests |
| 260 | 12:55:52 | Loopback | GET | `127.0.0.1:8080` | `/computer/api/json` | 200 | Check agent availability and executors |
| 261 | 12:55:52 | Loopback | GET | `127.0.0.1:8080` | `/jnlpJars/agent.jar` | 200 | Download the matching agent runtime after reload |
| 262 | 12:55:53 | Loopback | GET | `127.0.0.1:8080` | `/login` | 200 | Check controller availability during reconnection |
| 263 | 12:55:53 | Loopback | GET | `127.0.0.1:8080` | `/wsagents/` | 101 | Upgrade the reconnected agent to WebSocket |
| 264 | 12:55:54 | Loopback | GET | `127.0.0.1:8080` | `/computer/api/json` | 200 | Check agent availability and executors |
| 265 | 12:55:55 | Loopback | GET | `127.0.0.1:8080` | `/computer/api/json` | 200 | Check agent availability and executors |
| 266 | 12:55:58 | Loopback | GET | `127.0.0.1:8080` | `/jnlpJars/agent.jar` | 200 | Download the matching agent runtime after reload |
| 267 | 12:55:58 | Loopback | GET | `127.0.0.1:8080` | `/login` | 200 | Check controller availability during reconnection |
| 268 | 12:55:58 | Loopback | GET | `127.0.0.1:8080` | `/wsagents/` | 101 | Upgrade the reconnected agent to WebSocket |
| 269 | 12:56:00 | Loopback | GET | `127.0.0.1:8080` | `/computer/api/json` | 200 | Check agent availability and executors |
| 270 | 13:03:30 | Loopback | GET | `127.0.0.1:8080` | `/crumbIssuer/api/json` | 200 | Obtain a CSRF crumb for a local maintenance request |
| 271 | 13:03:30 | Loopback | POST | `127.0.0.1:8080` | `/scriptText` | 200 | Save the confirmed central Git branch on the existing job |
| 272 | 13:03:30 | Loopback | GET | `127.0.0.1:8080` | `/job/test/config.xml` | 200 | Read back the corrected job branches |
| 273 | — | Unix socket | GET | Docker Desktop | `/_ping` | 200 | Check that Docker Desktop is running |
| 274 | — | Unix socket | GET | Docker Desktop | `/images/flutter-ci:1.0/json` | 200 | Check that the web build image exists |
| 275 | — | Unix socket | GET | Docker Desktop | `/volumes/flutter-pub-cache` | 404 | Check whether the worker Pub cache exists |
| 276 | — | Unix socket | GET | Docker Desktop | `/volumes/flutter-ndk-cache` | 404 | Check whether the worker NDK cache exists |

## Docker PATH repair on 27 November 2026 at 13:16 UTC+4

The repair queried `GET /computer/flutter-mac-01/api/json` twice on `127.0.0.1:8080`. Both calls returned 200, first to confirm the executor was idle and then to confirm reconnection. The restarted launcher fetched `/jnlpJars/agent.jar` from the controller, and the agent log confirmed the Remoting WebSocket connection. Docker version and image inspection used the local Docker Desktop daemon. These checks used the installed CLI and local image. A per-request trace of Docker and Remoting internals was unavailable for this repair.
