# Installer audit: shekar-saham @ 9210f62 (Windows NSIS, UNSIGNED)

Audit date: 2026-12-16 (Asia/Tehran). Auditor mode: **READ-ONLY on GitHub** (no pushes, comments, reruns, or deletions). The local clone stayed at `9210f62f8ba66e5429d9786e7a03d869aa7880e0`, and `git status` is clean.

**Device installation acceptance is NOT claimed.** Nothing here was installed or run on a Windows machine.

Labels used:
- **IMPLEMENTED**: present in code or workflow.
- **INTEGRATION-VERIFIED (CI)**: proven by the CI job log.
- **TESTED**: independently re-checked by this audit, offline, on the downloaded artifact (Linux sandbox: hashing, 7z extraction, file and content comparison).
- **NOT-VERIFIED**: needs the owner's device or was not checked.

## 0. Build identity

| Item | Value |
|---|---|
| Workflow | "Windows installer artifact (OA-1)", `.github/workflows/windows-installer.yml`, id 408228501 |
| Run / job | 49856711307 (workflow_dispatch, branch `exec/six-agent-2026-12-11`) / job 153630299058: success |
| Source SHA | `9210f62f8ba66e5429d9786e7a03d869aa7880e0` (log L107, L469; artifact meta `workflow_run.head_sha`) |
| Artifact | 17026119806 `windows-installer-unsigned-9210f62f8ba66e5429d9786e7a03d869aa7880e0`, 114,432,075 B, expires 2027-01-15 17:17:41 UTC (20:47 Tehran) |
| Installer | `رادار بورس Setup 3.0.0.exe`, 114,531,408 B, NSIS-3 Unicode, oneClick=true, perMachine=false, x64 (log L452) |
| Toolchain | electron-builder 24.13.3, Electron 28.3.3, NSIS 3.0.4.1 (log L444–454) |

## 1. Findings summary

| # | Check | Result | Label | Evidence |
|---|---|---|---|---|
| 1 | Artifact downloadable, zip SHA-256 = digest | **MATCH** `b560ae09…ad918f` | TESTED | `hashes.txt`; log L522 |
| 2 | Installer SHA-256: log vs provenance vs actual file | **MATCH** `28FCA342…335B2D` (all three) | TESTED + INTEGRATION-VERIFIED (CI) | log L483; `installer_provenance.txt`; `hashes.txt` |
| 3 | Embedded CPython version | **3.12.10** embeddable amd64 | INTEGRATION-VERIFIED (CI) + TESTED | log L159, L472–476 |
| 4 | Runtime MD5 check | **PASS**: `fe8ef205…abd3` enforced fail-closed (wf L70–71). I re-downloaded the zip from python.org: MD5 and SHA-256 `4ACBED6D…A3C3` match the recorded values | INTEGRATION-VERIFIED (CI) + TESTED | log L475–476; re-download |
| 5 | Runtime unmodified except `._pth` | **YES**: every python.org file is byte-identical. Only `python312._pth` differs (one line added: `../site-packages`), and `LICENSE_PYTHON.txt` was added | TESTED | `python_runtime_sha256.txt` |
| 6 | Bundled site-packages | 42 distributions, 4,666 files (list in §3) | INTEGRATION-VERIFIED (CI) + TESTED | log L308–309; `bundled_site_packages_toplevel.txt` |
| 7 | orjson NOT a runtime dependency | **CONFIRMED** (see §4) | TESTED | requirements.txt L12–13; AST scan; bundle; log has 0 "orjson" |
| 8 | Import smoke (bundled python.exe + bundle) | **PASS** `IMPORT-SMOKE-OK` (fastapi, uvicorn, pydantic, numpy, httpx, tzdata) | INTEGRATION-VERIFIED (CI) | log L321, L479 |
| 9 | Backend sources complete | **176/176** git-tracked `backend/app` files present, plus requirements.txt. Content identical after CRLF→LF normalisation. No `__pycache__` | TESTED | `repo_backend_app.txt` vs `pkg_backend_app.txt` |
| 10 | Frontend assets complete | **67/67** tracked files present, no extras, content identical after CRLF normalisation | TESTED + INTEGRATION-VERIFIED (CI) | log L425 (`frontend files bundled: 67`) |
| 11 | Payload presence and absence gates | PASS: required files present; no .env/.key/.pem in first-party payload | INTEGRATION-VERIFIED (CI) | log L424–425 |
| 12 | Release provenance embedded, SHA = 9210f62 | **YES** (`resources/RELEASE_PROVENANCE.json` and the zip's `installer_provenance.txt`) | TESTED | `release_provenance_extracted.json`; log L355–356 |
| 13 | Signing: UNSIGNED, CSC discovery disabled | **UNSIGNED**: Setup exe, app exe and uninstaller all have an empty PE security directory (0,0). `CSC_IDENTITY_AUTO_DISCOVERY: false` (log L431). No "signing" step in the electron-builder output. (`python.exe` keeps PSF's own upstream signature, which is expected) | TESTED + INTEGRATION-VERIFIED (CI) | PE header parse; log L431, L438–457 |
| 14 | Health endpoint / port | Loopback `127.0.0.1:8000`, `GET /api/health` (override: `RADAR_BACKEND_PORT`) | IMPLEMENTED only | electron/backend_service.js L42–43, L131–135, L159–166; routes.py L87 |
| 15 | Install / launch / upgrade / rollback / uninstall on a real device | — | **NOT-VERIFIED** | owner test package |

## 2. Provenance file contents (verbatim)

`installer_provenance.txt` (in the zip, identical to log L469–484):
```
source_sha=9210f62f8ba66e5429d9786e7a03d869aa7880e0
build_run_url=https://github.com/aresmaeily/shekar-saham/actions/runs/49856711307
runner_os=Windows
python_runtime_version=3.12.10
python_runtime_url=https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip
python_runtime_md5_published=fe8ef205f2e9c3ba44d0cf9954e1abd3
python_runtime_md5_verified=PASS
python_runtime_sha256_recorded=4ACBED6DD1C744B0376E3B1CF57CE906F9DC9E95E68824584C8099A63025A3C3
python_runtime_license=PSF LICENSE VERSION 2 (bundled at python-runtime/LICENSE_PYTHON.txt)
site_packages_files_bundled=4666
python_runtime_import_smoke=PASS (fastapi uvicorn pydantic numpy httpx tzdata)
frontend_files_bundled=67
artifact_name=رادار بورس Setup 3.0.0.exe
artifact_size_bytes=114531408
artifact_sha256=28FCA3425662A3F9B8131BDF72D843705139F386FFBC47E5A45118849C335B2D
unsigned=true (no signing certificate; SmartScreen may warn)
```
`resources/RELEASE_PROVENANCE.json` (extracted from inside the installer): `label=INSTALLER_ARTIFACT_READY_UNSIGNED_TARGET_INSTALL_PENDING`, `source_sha=9210f62f8ba66e5429d9786e7a03d869aa7880e0`, `backend_version=3.0.0`, `electron_version=3.0.0`, `signing=UNSIGNED_NO_CERTIFICATE`, `python_runtime.version=3.12.10`. Full copy: `evidence/.../release_provenance_extracted.json`.

## 3. Bundled site-packages (log L308, matches the extracted tree)

aiofiles 24.1.0, annotated-doc 0.0.7, annotated-types 0.8.0, anyio 4.16.0, certifi 2026.11.20, cffi 2.1.1, click 8.5.1, colorama 0.4.6, cryptography 50.0.0, deprecated 3.0.1, fastapi 0.141.1, h11 0.16.0, httpcore 1.0.9, httptools 0.9.0, httpx 0.28.1, idna 3.22, iniconfig 2.3.1, limits 5.8.0, numpy 2.2.1, packaging 26.4, pluggy 1.7.0, pycparser 3.12, pydantic 2.13.4, pydantic-core 2.46.4, pydantic-settings 2.14.2, pyflakes 4.1.0, pygments 2.21.0, pytest 9.2.0, pytest-asyncio 1.5.0, python-dotenv 1.2.4, python-multipart 0.0.32, pyyaml 6.0.5, slowapi 0.1.9, starlette 1.3.1, tenacity 9.0.0, typing-extensions 4.16.0, typing-inspection 0.4.5, tzdata 2026.3, uvicorn 0.34.0, watchfiles 1.3.0, websockets 17.4, wrapt 2.5.2.

Third-party imports in `backend/app`, from an AST scan (`third_party_import_coverage.txt`): cryptography, fastapi, httpx, pydantic, pydantic_settings, starlette and uvicorn are all bundled. `keyring` is not bundled, but it is an optional import guarded by try/except (`research_memory_sqlite.py` L138–141), so the Windows Credential Manager key path is inactive in this build (info only).

## 4. JSON serialization: orjson is not a runtime dependency (TESTED)

- `backend/requirements.txt` L12–13: `# orjson removed 2026-12-11 (EXEC SEC-01)…`. There is no orjson line, and only one requirements file exists (`backend/requirements.txt`).
- The backend uses **stdlib `json`** everywhere. The export path is `app/core/json_export.py` (stdlib `json`, NaN/Inf→null, ISO dates), called from `app/api/strategy_lab.py` L57. Responses go through FastAPI/Starlette's default `JSONResponse` (stdlib json); there is no `default_response_class` or ORJSONResponse.
- An AST scan of all 174 `.py` files in `backend/app` found **zero** imports of orjson, ujson, msgspec or simplejson. The remaining text mentions are comments and docstrings.
- Bundled site-packages: no orjson, ujson, msgspec or simplejson. The CI job log has 0 occurrences of "orjson".
- pydantic-core does its own Rust JSON serialization internally. That is part of pydantic, not an extra dependency.

## 5. Issues and risks found (none blocks the build; owner decision)

| ID | Severity | Finding | Recommendation |
|---|---|---|---|
| A1 | Medium | **Dev/test tools ship in the runtime bundle**: `pytest`, `pytest-asyncio` and `pyflakes` are in the runtime `requirements.txt` (L20–22, log L202–206), which also pulls in iniconfig, pluggy, pygments and packaging, plus `.exe` shims in `site-packages/bin`. | Move them to `requirements-dev.txt`, and bundle runtime requirements only. |
| A2 | Medium | **"Reproducible byte-for-byte from the pinned wheel set" (wf L95–96) does not strictly hold**: those three lines use `>=` and transitive dependencies are not pinned (no lock file or `--require-hashes`). | Add a fully pinned, hashed lock file for the bundle. |
| A3 | Medium | **The CI smoke imports libraries only**: it never imports `app.main`, and CI does not start uvicorn or probe `/api/health` with the bundled runtime. Application import and startup on the embedded runtime is therefore NOT-VERIFIED in this workflow. | Add a CI step that runs bundled `python.exe -m uvicorn app.main:app` on 127.0.0.1 and polls `/api/health`. |
| A4 | Low | No persistent log file: backend stdout/stderr only reach the Electron main-process console, so a degraded start is hard to diagnose on the owner's device. | Write a rotating log under `%APPDATA%\radar-bourse\logs`. |
| A5 | Low | No `requestSingleInstanceLock` in `electron/main.js`. A second launch competes for port 8000 and would likely land on the degraded page. | Add a single-instance lock. |
| A6 | Low | A zero-byte stray file `site-packages/numpy-2.2.1-cp312-cp312-win_amd64.whl` is in the bundle. Harmless; cause not determined. | Delete it in the bundling step. |
| A7 | Info | Electron 28.3.3 is past upstream support. Python 3.12.10 is the last 3.12 release with Windows binaries; later 3.12 security fixes are source-only, as the workflow comment says. | Plan a runtime and Electron upgrade. |
| A8 | Info | The Windows checkout converted LF to CRLF in 235 text files (no `.gitattributes`). Content is identical after normalisation. | Optional: add `.gitattributes`. |
| A9 | Info | Node 20 action deprecation warning (log L543). electron-builder printed "artifacts will be published if draft release exists" (no token, nothing published). | None needed now. |

## 6. Device-side facts the owner test relies on (IMPLEMENTED, NOT-VERIFIED on a device)

- Install location (expected electron-builder default for a per-user oneClick install with a non-ASCII productName): `%LOCALAPPDATA%\Programs\radar-bourse-desktop\`. The owner must confirm the actual path.
- Backend data: `%APPDATA%\radar-bourse` (backend_service.js L117–128). It lives outside the install folder and is designed to survive upgrade and uninstall.
- Electron profile: `%APPDATA%\رادار بورس` (Electron default userData = productName; expected).
- Port: 8000 on 127.0.0.1 only. The window loads `http://127.0.0.1:8000`. If startup takes longer than 90 s or crashes more than 3 times, a degraded Persian status page is shown.
- `/api/health` without a token returns a redacted body (`ok:true, redacted:true, …`).

## 7. Evidence files

All under `/workspace/projects/a34a9155-0fe5-4d83-b0f0-74c195b6f4d2/work/evidence/20261216/installer/`:

| File | Contents |
|---|---|
| `job_153630299058.log` | 543 lines. Timestamps were rendered by the API tool to Tehran local time at minute resolution; the original UTC sub-second stamps were not preserved. |
| `artifact_17026119806.zip` | The artifact. sha256 b560…918f |
| `artifact_meta.json` | Artifact metadata |
| `hashes.txt` | Hashes of the zip and the installer |
| `installer_provenance.txt` | Provenance file from the zip |
| `release_provenance_extracted.json` | Provenance JSON extracted from inside the installer |
| `nsis_outer_listing.txt` | NSIS outer listing |
| `app64_listing.txt` | Inner `app-64.7z` listing, 5,554 entries |
| `bundled_site_packages_toplevel.txt` | Bundled site-packages, top level |
| `site_packages_from_log.txt` | Site-packages list taken from the log |
| `python_runtime_sha256.txt` | Hashes of the embedded runtime files |
| `repo_backend_app.txt`, `pkg_backend_app.txt` | Repo vs packaged backend file lists |
| `third_party_import_coverage.txt` | AST scan of third-party imports |

The extracted trees were deleted after inspection to save space. Re-create them with `7z x` on the exe, then on `$PLUGINSDIR/app-64.7z`.

Download note: `apicall` has no artifact-zip endpoint. The zip was fetched read-only with an authenticated GET to `/repos/aresmaeily/shekar-saham/actions/artifacts/17026119806/zip` (302 to a signed blob URL).
