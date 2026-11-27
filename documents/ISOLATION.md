# Controller and worker isolation

## Roles

| Role | Dedicated location and access |
| --- | --- |
| Jenkins controller | Zero built-in executors. Stores jobs, Jenkins credentials and archived artifacts. |
| Counter agent | One trusted Linux VM or host, one exclusive executor, label `flutter-counter`. Stores the SQLite database on persistent local disk. |
| Android/Web worker | Separate host or VM with its own Docker daemon, Python 3.10+, Git and Java. One exclusive executor, label `flutter-linux`. |
| iOS worker | Separate Mac, dedicated CI account, Xcode, Flutter and Ruby. One exclusive executor, label `flutter-macos`. |

Use the same counter agent and database for **all** jobs on this controller, including
iOS-only jobs. The counter agent checks out reviewed central tooling and allocates
numbers or records publication outcomes. App builds execute only on their designated
workers. Restrict job creation, pipeline/agent configuration and central SCM writes
to trusted administrators. A label selects a node, and job permissions control who
can schedule work there. [Jenkins controller isolation](https://www.jenkins.io/doc/book/security/controller-isolation/)

Keep Jenkins home, controller backups, counter state and administrator credentials
off app workers. Give a Docker worker access only to its own daemon. Run untrusted
repositories and release signing under separate accounts on separate workers.
Signing credentials are available to native build tools, so restrict signed builds
to reviewed app branches.

<a id="counter-agent"></a>
## Provision the trusted counter agent

For a local installation where the app and counter share one macOS login, see the [single-Mac counter setup](SETUP_MACOS.md#local-counter). App code running under that login can access the counter and controller files. The production topology below separates those permissions.

The same Linux counter VM works with Linux, Windows/WSL and Mac controllers. Install
Git, Java compatible with the controller (the packaged controller uses Java 21),
Python 3.10+ with SQLite, and a service account such as `flutter-counter`. Give the
agent a trusted HTTPS route to Jenkins that supports WebSocket, or an authenticated
SSH tunnel to the loopback listener. The counter uses no Docker daemon, app signing
keys or provider credentials.

1. In **Manage Jenkins > Nodes**, create a permanent node named `flutter-counter-01`
   with remote root `/srv/flutter-counter/agent`, one executor, label `flutter-counter`,
   usage **Only build jobs with label expressions matching this node**, and launch
   method **Launch agent by connecting it to the controller**. Reserve this label
   for exactly one node. Configure the built-in node with **0** executors.
2. Create directories on persistent local storage. This example assumes the service
   user and group already exist and shows paths for a new agent.

   ```bash
   sudo install -d -m 0700 -o flutter-counter -g flutter-counter \
     /srv/flutter-counter/agent /srv/flutter-counter/state /srv/flutter-counter/connection
   ```

3. Download `agent.jar` from the node page over the trusted route to
   `/srv/flutter-counter/connection/agent.jar`. Store only this node's inbound secret
   in `/srv/flutter-counter/connection/agent.secret`, owned by the service user and
   mode `0600`. Use a protected local editor or your secret provisioning service.
4. Start the inbound agent as its service user. For persistent operation, this
   example systemd service uses the same identity, remote root and absolute database
   path after reboots. Substitute your reachable controller URL and Java path,
   then install the unit as `/etc/systemd/system/flutter-counter-agent.service`.

   ```ini
   [Unit]
   Description=Jenkins Flutter counter agent
   After=network-online.target
   Wants=network-online.target

   [Service]
   User=flutter-counter
   Group=flutter-counter
   WorkingDirectory=/srv/flutter-counter/agent
   UMask=0077
   Environment=CI_BUILD_COUNTER_DB=/srv/flutter-counter/state/build-numbers.sqlite3
   ExecStart=/usr/bin/java -jar /srv/flutter-counter/connection/agent.jar -url https://jenkins.example.org/ -name flutter-counter-01 -secret @/srv/flutter-counter/connection/agent.secret -webSocket -workDir /srv/flutter-counter/agent
   Restart=always
   RestartSec=10

   [Install]
   WantedBy=multi-user.target
   ```

   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now flutter-counter-agent
   ```

5. Confirm the node is online and its service account can run Git and Python.
   Keep `CI_BUILD_COUNTER_DB` in the trusted counter service environment; use the
   same absolute path in administrative commands. The database and its journal
   belong outside Jenkins workspaces. On a new installation, initialize each
   counter from its highest distributed number, and initialize publication state
   for any native destination in use. For an existing database, transfer its
   complete state before scheduling. [Versioning and initialization](CONFIGURATION.md#versioning) · [Migration](#counter-migration)

<a id="android-web-worker"></a>
## Provision an Android/Web worker

1. Use a separate Linux VM/host, or a separate Mac with Docker Desktop. Install Java
   compatible with the controller, Git, Python 3.10+, Docker CLI and Docker. Use a
   dedicated CI account and keep the daemon local to that host.
2. Run the Flutter image and cache preparation steps from the applicable host guide
   on this worker. Verify the job's `FLUTTER_IMAGE` exists on its daemon. Grant
   Docker access only to its trusted CI account.
3. Create a **Permanent Agent** labeled `flutter-linux`, with one exclusive executor,
   inbound launch and a remote directory such as `/srv/flutter-ci/agent`. Use the
   connection command and jar download shown on its node page. Keep this node's
   secret in a mode-0600 file outside workspaces and launch with
   `-secret @/protected/path/agent.secret` over WebSocket. Install an OS service
   using the same account and tool paths.
4. Confirm a disposable directory under its remote root can be bound at the same
   absolute path into a container. The worker and daemon must resolve the same
   workspace and credential paths. Set `LINUX_AGENT_LABEL=flutter-linux`.

Linux app-build containers mount the app checkout for build output and the central
tooling read-only. Only the selected credential file and required caches receive
additional mounts. For iOS, follow the [native Mac agent instructions](SETUP_MACOS.md#mac-agent)
on its separate host.

<a id="counter-migration"></a>
## Migrate an existing controller and counter database

1. Quiet Jenkins, drain scheduled and running jobs (including uploaders), and
   prevent other writers. Identify the **actual** database from the old trusted
   settings. The previous default was `$JENKINS_HOME/flutter-ci/build-numbers.sqlite3`.
   Take a verified, protected full Jenkins-home backup. Include any external counter
   state in the same maintenance window. Retain that backup through cutover.
   [Jenkins maintenance](OPERATIONS.md#maintenance)
2. Provision the new counter agent and required app workers. Leave jobs paused.
   To migrate from a container volume, restore a copy of the stopped volume backup
   on a protected administration host. Keep the SQLite database and any
   `-wal`, `-shm` and `-journal` sidecars together. For an external database, use
   that actual source instead. Run the snapshot command below against the complete
   quiescent source with Python 3.10+. It uses SQLite's backup API so committed
   data in a write-ahead log is included. [SQLite backup API](https://www.sqlite.org/backup.html)
3. Transfer the verified snapshot over a protected route into a fresh private
   directory on the counter agent. Compare SHA-256 on both hosts. Install it at
   an **unused** `CI_BUILD_COUNTER_DB` path (including no existing sidecars) with
   mode `0600` and ownership by the counter service user. Keep the old database
   offline. Run the status commands in the configuration guide for the same app
   keys on both copies. Compare last-used numbers, publication floors and pending
   attempts. Migrate a pending attempt as pending and use the documented provider
   reconciliation process before attempting another upload.
4. On an existing Compose controller, preserve the actual home volume and Compose
   project identity. Verify ownership before changing runtime UID/GID to match the
   reviewed controller image. Remove root-user overrides, Docker sockets and worker
   mounts from local overrides. Retain required read-only bootstrap inputs. Review
   and install the pinned plugins before switching the job revision.
5. Back up the controller's security configuration. In **Manage Jenkins > Security**
   select Matrix-based security and explicitly grant the named administrator
   Overall/Administer before removing broad grants. Keep an admin session open
   and verify access. Fresh bootstrap grants administration only to its named
   administrator and applies exclusively to a new empty home.
6. Set built-in executors to **0**, update every affected job and its saved answers
   to `COUNTER_AGENT_LABEL=flutter-counter`, select the reviewed tooling revision,
   and use the appropriate app worker labels. Keep production jobs disabled while
   taking Jenkins out of quiet mode for one non-production build. Verify it uses the new node and advances the expected counter. Verify its archived
   artifact and confirm the counter persists after restarting the counter agent.
   Resume production scheduling after those checks.

### Back up and restore counter state

Use this snapshot procedure during cutover and for recurring backups, with the
writer drained when pairing a snapshot with a Jenkins-home backup. Set the two
paths to the existing source file and an existing private backup directory.

```bash
(
  set -eu
  umask 077
  counter_source=/absolute/path/to/existing/build-numbers.sqlite3
  counter_backup_dir=/absolute/path/to/private/backups
  snapshot_dir=$(mktemp -d "$counter_backup_dir/counter.XXXXXXXX")
  python3 - "$counter_source" "$snapshot_dir/build-numbers.sqlite3" <<'PY'
from contextlib import closing
import hashlib
from itertools import zip_longest
from pathlib import Path
import sqlite3
import sys

source, snapshot = (Path(p).resolve() for p in sys.argv[1:])
with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
    if src.execute("PRAGMA user_version").fetchone() != (1,):
        raise SystemExit("Unexpected counter schema. Check the selected source.")
    for table in ("counters", "reservations"):
        src.execute(f"SELECT 1 FROM {table} LIMIT 1")
    with snapshot.open("xb"):
        pass
    with closing(sqlite3.connect(snapshot)) as dst:
        src.backup(dst)
        dst.execute("PRAGMA journal_mode=DELETE").fetchone()
        if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise SystemExit("Snapshot failed its integrity check.")
        if dst.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise SystemExit("Snapshot has a broken foreign key.")
        if any(old != new for old, new in zip_longest(src.iterdump(), dst.iterdump())):
            raise SystemExit("Snapshot differs from the source. Keep jobs paused.")
with snapshot.open("rb") as data:
    digest = hashlib.sha256()
    for chunk in iter(lambda: data.read(1024 * 1024), b""):
        digest.update(chunk)
print(digest.hexdigest(), snapshot)
PY
)
```

Use only snapshots for which the command succeeded and the transferred digest
matches. For recovery, stop both scheduling and old writers, restore the snapshot
to a new private path, point the counter service to that path, and reconcile
the last-used and last-published numbers against distributions since the backup.
Check the providers for uncertain uploads, including attempts started after the
snapshot. Resume only after resolving their outcomes. If you roll back after new
reservations or uploads, transfer the latest verified state back during another
drained maintenance window. Reusing the pre-cutover database would reuse numbers
or lose publication history.
