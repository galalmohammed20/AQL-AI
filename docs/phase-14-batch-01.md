# Phase 14.1–14.6 — Local deployment and lifecycle foundation

## Architecture

Browser → Vite development server (127.0.0.1:5173) →
FastAPI (127.0.0.1:8000) → llama.cpp (127.0.0.1:8081).
The existing authenticated application and persistent SQLite repositories
are unchanged. The new launcher intentionally overrides the provider to
llama_cpp, sets the known local URL/model, disables cloud for managed
launches, and keeps all services bound to loopback. The existing separate
launch scripts remain available for other workflows.

## Usage
Close any manually launched copies of the three services using Ctrl+C in
their original terminals. The manager refuses occupied unmanaged ports.
No sudo, downloads, dependency changes, or secret regeneration required.

    bash aql doctor
    bash aql start
    bash aql status
    bash aql logs backend --lines 40
    bash aql stop
    bash aql restart

Startup order: llama /health → backend /ready → Vite proxy /ready.
Stop order is reversed. Requests/streams should finish before stopping.
start is idempotent when all managed services are healthy. It refuses
partial running states; use stop before retry. If a startup fails, already
started services are stopped with SIGTERM. No automatic SIGKILL is used.
A stop timeout reports an error and preserves the remaining process state.
Process ownership uses PID, /proc start time, boot ID and Linux pidfd.
An exclusive file lock prevents concurrent operations for the same project.
After a WSL restart old PID records cannot authorize stopping new processes.
Logs and process metadata live in a private Linux HOME directory:
~/.local/state/aql-ai/<project hash>/, outside Git and the Windows drive.
Logs are replaced on each start and are potentially sensitive local files.
Do not distribute them without inspection.

## Optional systemd integration
The included deployment/aql-ai.service.example is deliberately not installed.
It targets the current /mnt/e/AQL-AI location. If systemd is already running
inside WSL and the user wants service management, review the paths then copy
the file to ~/.config/systemd/user/aql-ai.service and use user systemctl.
Do not enable startup until the manual lifecycle verification passes.
The example is a oneshot lifecycle unit, not a continuous watchdog;
systemctl active alone does not establish component health. Use aql status.
No systemd configuration or Windows auto-start setting is changed here.

## One verification command

    bash scripts/verify_phase14_batch1.sh --live

Requires the already installed venv and frontend dependencies and a
running managed stack. Runs the Python regression, frontend unit tests,
lint/build, readiness and real model integration with temporary databases.
Cloud integration uses mocks, not a real cloud request.
Without --live, only local automated regressions run.

## Limits
- The launcher targets Linux/WSL2, current fixed model/runtime paths and
  existing ports. No remote deployment or production reverse proxy yet.
- Vite development mode remains in use; production serving is future work.
- Startup checks are a snapshot, not continuous health monitoring.
- No automatic restart or retained log rotation yet; live logs can grow.
- pidfd verifies a process identity, not executable integrity against the
  same Linux user. In an abrupt launcher crash before recording a PID,
  the port may remain unmanaged and must be stopped from its own origin.
- Signals go only to verified service leaders, not arbitrary process groups.
  If a service leaves descendants, inspect those separately.
- Systemd sample, real WSL launch, production build and Playwright were not
  executed in the packaging environment. Playwright remains deferred.

## Test results in packaging environment
- Python regression: 1036 tests passed (12 new lifecycle tests).
- Frontend Node: 82 passed.
- Actual synthetic loopback subprocesses: start/status/idempotency,
  occupied port refusal, startup rollback, readiness timeout, no redirect,
  stale PID/boot rejection, invalid state, private directory, lock conflict,
  bounded log tail and no automatic SIGKILL.
- Shell syntax and Python compilation checked.
- Target WSL / real-model verification pending.
