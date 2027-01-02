# Phase 18 — Android batch 01 (v0.1.0+1)

This Android client reuses the existing AQL AI REST/SSE backend. No
backend, database, API key, web interface or model changes are required.

## Features

- Original AQL interface: Arabic/English, dark/light, chat, library,
  agents and settings.
- Local chat streaming; cancellation and history recovery; memory or RAG
  (mutually exclusive). Provisional RAG deltas remain hidden until validated
  citations and matching completion. Conversation history is server-owned.
- First-page read-only conversation catalog, memory and knowledge lists.
- Approved calculator and offline CIDR analysis; two steps; no private
  agent context. System readiness and authenticated system status.
- Explicit key verification; key exists in session memory only, no logs,
  hardcoded tokens, local database, or automatic retry.
- HTTPS with normal certificate verification or exactly HTTP 127.0.0.1
  for USB forwarding. No arbitrary HTTP host or redirect accepted.
- Android Internet permission, no backup, cleartext disabled except loopback.
  No native on-device inference or cloud routing in this batch.

## Build through GitHub Actions

Package ID: com.aql.ai. The workflow uses Flutter 3.35.7 and Java 17.
The tracked mobile folder is an overlay, not a full generated Flutter
Android tree. The runner generates Flutter platform files into a temporary
workspace; no platform tooling needs to be downloaded on your PC.

After staging and committing this update, open the repository Actions
tab, select "AQL AI Android test APK", then Run workflow (main). Check
the Analyze and test step; only a successful build uploads the ARM64
artifact containing AQL-AI-v0.1.0-test-arm64.apk and SHA256SUMS.txt.
The APK is debug-signed for initial device testing, not production.
Debug signing keys on separate runners can differ; updating over a
previous test install is not guaranteed. Do not uninstall an existing
app without backing up any data. App server conversations are not removed
by uninstalling the client. A private persistent release signing key,
release workflow and long-term in-app update support remain next steps.
Do not put signing keys or backend API keys in this public repository.

## Real-device connection (USB-only first)

No full Android SDK is needed on Windows; Android Platform-Tools alone
provides adb. On the Samsung phone, enable Developer options and USB
debugging, accept your own computer's fingerprint. With the WSL backend
running, test Windows access to the public health endpoint first:

    curl.exe --noproxy "*" http://127.0.0.1:8000/health

From the extracted platform-tools folder on Windows:

    .\adb.exe devices
    .\adb.exe reverse tcp:8000 tcp:8000

If Windows cannot reach WSL localhost, diagnose local forwarding before
proceeding. Do not change backend to 0.0.0.0 or open public firewall ports.
Install the downloaded APK and open Settings on phone. Use
http://127.0.0.1:8000 and manually enter the backend API key from your
trusted local computer. Keep it secret; don't post it in chat or GitHub.
Use local connection only. Disconnect USB forwarding when finished:

    .\adb.exe reverse --remove tcp:8000

Or use an existing trusted HTTPS backend origin when one has been
configured. No remote hosting, tunnel or TLS endpoint is created here.
No APK exists until GitHub Actions succeeds.

## Verification

Locally (Python only):
    python3 -m unittest discover -s mobile -p 'test_*.py' -v

GitHub runs Dart analysis, unit/transport tests, widget tests and Android
build. The execution environment used to prepare this batch has no
Flutter or Android SDK; none of these Dart or APK checks were run here.
The actual Android device, SSE inference, RAG, and USB connectivity
still need verification. Existing six frontend lint warnings are unchanged.

References:
- https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts
- https://developer.android.com/tools/adb
- https://developer.android.com/privacy-and-security/security-config
- https://docs.flutter.dev/deployment/android
