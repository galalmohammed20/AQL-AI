# Phase 14.7–14.12 — Release and recovery foundation

## Delivered

- 14.7: optional Docker backend image and Compose template.
- 14.8: manual-dispatch GitHub Actions regression workflow (Echo, no cloud key).
- 14.9: local operational JSON report: readiness latency, disk space and
  authenticated aggregate runtime usage. No key, model content, messages,
  or raw response body printed. This is a snapshot, not an alerting system.
- 14.10: private cold snapshots of both SQLite databases and uploaded
  document tree, with SQLite backup API, schema version verification,
  integrity and foreign-key checks, SHA-256 manifest, and non-destructive
  recovery into a new directory.
- 14.11: local dependency and tracked-path preflight; optional no-index
  dry-run of wheel resolution from an existing wheelhouse.
- 14.12: Git revision and dependency-lock manifest report, dirty status,
  forbidden tracked-path detection and documented release gates.

## Phase 14 batch 1 target verification

User log on 2027-01-01: all three managed services READY; 1036 Python tests,
82 frontend tests, six existing lint warnings and zero errors, successful
production build, 21 real local-model integration groups passed.

## Phase 14 batch 2 target verification

After waiting for in-flight conversations and agent tasks to finish:

    bash scripts/verify_phase14_batch2.sh --live

This explicitly stops the managed stack for a cold snapshot. It creates
and verifies a private backup, restores to a temporary separate directory,
removes only that temporary recovery directory, and keeps the snapshot.
Then it restarts the stack and reruns local real inference. On a backup
failure, it attempts to restart the already-stopped managed stack.
The script does not install dependencies, pull Docker images or upload
anything. Without --live it runs only regression and release preflight.

## Backup and recovery operations

Existing memory schema 4 and knowledge schema 1 are required. Stop all
other writers (including CLI) before backup; the port guard is only a
check for the standard services, not a global SQLite lock. Do not start
another writer concurrently. SQLite snapshots include committed WAL rows.
The document tree is hashed before/after copying; symlinks are refused.

    bash aql stop
    .venv/bin/python -m scripts.deployment_backup create
    bash aql start

Snapshot path is printed under ~/.local/share/aql-ai/backups/<project-hash>/.
Never publish snapshots: they contain private user data, are not encrypted,
and are not a substitute for copies stored on independent physical media.
Keys, .env, model binaries and dependencies are intentionally excluded.
Keep API keys and configuration separately using secure private backup.

Verify an actual snapshot path:

    .venv/bin/python -m scripts.deployment_backup verify /actual/snapshot/path

Restore to a previously nonexistent directory outside live data:

    .venv/bin/python -m scripts.deployment_backup restore /actual/snapshot/path "$HOME/aql-recovery-test"

Restore never overwrites the live project. To intentionally promote a
recovery, stop all services, take a separate backup of the current data,
inspect the recovered copy and arrange a controlled offline swap only
after confirmation. Do not copy individual SQLite files over an active DB.
Checksums detect changes but do not prove authenticity against an attacker
who can modify the manifest. Backup retention, encryption, and off-device
replication are not automated.

## Local telemetry and release preflight

    .venv/bin/python -m scripts.deployment_report
    .venv/bin/python -m scripts.deployment_release

The release report checks tracked paths and lock SHA-256 values, runs
pip check, and reports Git dirty status. It is not a comprehensive secret
scanner or signed release artifact. A dirty tree is acceptable during
development, but not for a final versioned release. Optional existing
wheelhouse (no network or installation):

    .venv/bin/python -m scripts.deployment_release --wheelhouse /actual/wheelhouse

This resolves Python packages only; a fresh offline npm/llama.cpp install
and reproducible build still need separate verification. No cache downloads
are attempted by default.

## Optional Docker and CI (not required now)

The Dockerfile/Compose files are a backend-only template for a Linux
Docker engine with host networking in the same namespace as the existing
llama.cpp runtime. Keep the current frontend and llama.cpp outside Docker.
Docker Desktop/WSL host networking is not assumed to work; verify later.
The template requires a separate existing data directory (prefer a
verified recovery copy), UID/GID and the two existing key files mounted
read-only. No cloud mode. The image requires base image and package
content to be present or downloaded. The .dockerignore uses an allowlist.
Do not launch it now or run it concurrently with the existing Backend.
The manually triggered CI workflow uses GitHub-hosted Linux, locked npm
and Python packages, Echo integration, and no real model or cloud calls.
It uses version-tagged actions; pin reviewed commit SHAs for a hardened
release. It is not automatically triggered by push. Neither the container
nor GitHub CI has been built/executed in the packaging environment.

## Packaging tests

- 1052 Python tests passed (16 new tests in this batch).
- 82 Node tests passed.
- Python compilation and shell syntax checked.
- WAL recovery, checksum tampering, invalid paths, symlinks, schema
  rejection, existing directory refusal and preservation of live data
  verified using temporary synthetic databases.
- Production build/lint, real user backup, real model, Docker and
  GitHub Actions are not tested here. Real target verification is pending.
- Playwright remains deferred.

## References

- https://www.sqlite.org/backup.html
- https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup
- https://docs.docker.com/compose/
- https://docs.github.com/en/actions
- https://pip.pypa.io/en/stable/cli/pip_install/

## Target WSL verification — 2027-01-01

- Backend tests: 1052 passed.
- Frontend tests: 82 passed.
- Real local integration: 21 groups passed.
- Production build: PASSED.
- Lint: 6 warnings, 0 errors.
- Dependency integrity: PASSED.
- Forbidden tracked paths: 0.
- Real cold backup: PASSED.
- Recovery drill: PASSED.
- Live data preserved: PASSED.
- Managed restart: PASSED.
- Docker and hosted CI execution: DEFERRED.
- Fresh offline installation: NOT VERIFIED.
- Playwright: DEFERRED.
