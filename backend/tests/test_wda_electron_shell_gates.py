"""WDA-1 — Electron shell gates (static contract tests).

Static assertions on ``electron/main.js`` following the established
read-only pattern (see ``test_gov24_desktop_shell.py`` and
``test_p3_79_local_hardening.py`` — the shell is never executed in pytest).

Scope notes (honest labeling):
- Renderer security: ``contextIsolation: true`` / ``nodeIntegration: false`` /
  ``enableRemoteModule: false`` are explicit in source. A ``sandbox`` key is
  NOT explicitly set — Electron >= 20 sandboxes renderers by default, so this
  suite pins the ABSENCE of ``sandbox: false`` (regression guard) instead of
  fabricating a literal that is not in the source. Same for ``webSecurity``
  (default true; absence of ``webSecurity: false`` is pinned) and ``preload``
  (not used; absence pinned so its introduction must be a conscious change).
- IPC: the shell registers no ``ipcMain``/``ipcRenderer`` handlers at all, so
  an IPC allowlist is not applicable today; the empty surface is pinned so
  any future IPC must be added deliberately (with an allowlist).
- WDA-1 additive hardening pinned here: app-level ``render-process-gone`` /
  ``child-process-gone`` / ``uncaughtException`` / ``unhandledRejection``
  handlers with a rate-limited single renderer reload.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAIN_JS = (ROOT / "electron" / "main.js").read_text(encoding="utf-8")
INDEX_HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
WORKFLOW_INSTALLER = (ROOT / ".github" / "workflows" / "windows-installer.yml").read_text(encoding="utf-8")
LICENSE_PYTHON = (ROOT / "electron" / "resources" / "python-runtime" / "LICENSE_PYTHON.txt").read_text(encoding="utf-8")


def test_chartpro_menu_item_and_route_present():
    """WS-10 menu item routes to the chartpro deep-link."""
    assert "📈 چارت حرفه‌ای" in MAIN_JS
    assert "loadURL(startUrl + '/#/chartpro')" in MAIN_JS


def test_chartpro_route_targets_a_real_frontend_tab():
    """The shell route must resolve to an existing tab + panel (index.html)."""
    assert 'data-tab="chartpro"' in INDEX_HTML
    assert 'id="tab-chartpro"' in INDEX_HTML


def test_renderer_security_posture_pinned():
    """Isolation settings that ARE true in source are pinned verbatim;
    dangerous opt-outs are pinned as absent."""
    assert "nodeIntegration: false" in MAIN_JS
    assert "contextIsolation: true" in MAIN_JS
    assert "enableRemoteModule: false" in MAIN_JS
    assert "sandbox: false" not in MAIN_JS
    assert "webSecurity: false" not in MAIN_JS
    assert "preload" not in MAIN_JS  # no preload script today — must stay a conscious change


def test_navigation_origin_guards_present():
    """Origin allowlist: will-navigate/will-redirect preventDefault on foreign
    origins; setWindowOpenHandler denies foreign popups."""
    assert "will-navigate" in MAIN_JS
    assert "will-redirect" in MAIN_JS
    assert "isAllowedNavigation" in MAIN_JS
    assert "setWindowOpenHandler" in MAIN_JS
    assert "event.preventDefault()" in MAIN_JS
    assert "action: 'deny'" in MAIN_JS


def test_no_ipc_surface_so_allowlist_not_applicable():
    """Empty IPC surface today — pinned so any future handler addition is a
    conscious, allowlisted change (docstring rationale)."""
    assert "ipcMain" not in MAIN_JS
    assert "ipcRenderer" not in MAIN_JS


def test_default_origin_is_local_loopback():
    """The shell loads the local backend by default; no remote default origin."""
    assert "http://127.0.0.1:8000" in MAIN_JS
    # COUNTER-PIN BUMP (recorded, MASTER-RADAR WAVE-S2W 2026-11-07): the two
    # hardcoded literals became the loopbackDefault composition so the window
    # origin stays CONSISTENT with the supervised backend's RADAR_BACKEND_PORT;
    # intent preserved — default origin is still loopback, now enforced:
    assert "'http://127.0.0.1:' + backendPort" in MAIN_JS  # composed loopback default
    assert MAIN_JS.count("loopbackDefault") >= 4  # startUrl + refusal fallback + allowedOrigin x2
    assert "startUrl = loopbackDefault;" in MAIN_JS  # non-loopback override now BLOCKED


def test_window_lifecycle_handlers_present():
    assert "window-all-closed" in MAIN_JS
    assert "app.quit()" in MAIN_JS
    assert "app.on('activate'" in MAIN_JS
    assert "BrowserWindow.getAllWindows()" in MAIN_JS


def test_app_level_error_handlers_present_wda1():
    """WDA-1 (2026-11-03) additive hardening: renderer/child-process crash
    events and main-process uncaught errors are handled, not dropped."""
    assert "render-process-gone" in MAIN_JS
    assert "child-process-gone" in MAIN_JS
    assert "process.on('uncaughtException'" in MAIN_JS
    assert "process.on('unhandledRejection'" in MAIN_JS


def test_renderer_reload_is_rate_limited_and_guarded():
    """The reload-on-crash path is guarded: no reload on clean exit, destroyed
    windows skipped, and at most one reload per 5 seconds (no loop)."""
    assert "details.reason !== 'clean-exit'" in MAIN_JS
    assert "!mainWindow.isDestroyed()" in MAIN_JS
    assert "_lastRendererReloadAt" in MAIN_JS
    assert "5000" in MAIN_JS


def test_external_targets_open_in_os_browser():
    """Foreign origins are handed to the OS browser (never rendered in-shell)."""
    assert MAIN_JS.count("shell.openExternal") >= 2


# ---------------------------------------------------------------------------
# WAVE-N remainder (OA-1, 2026-11-06): supervised local backend lifecycle.
# Resolves the recorded "shell-does-not-spawn-backend" limitation: the shell
# now STARTS and SUPERVISES the bundled backend as a loopback-only child
# process with a bounded startup window + health check, graceful shutdown,
# bounded crash recovery, and an honest degraded-state surface. These are
# static contract pins (the shell is never executed in pytest).
# ---------------------------------------------------------------------------

BACKEND_SERVICE_JS = (ROOT / "electron" / "backend_service.js").read_text(encoding="utf-8")


def test_supervised_backend_module_exists_and_is_wired():
    """The shell wires the supervised backend service — the recorded
    residual is resolved, not silently inherited."""
    assert "require('./backend_service')" in MAIN_JS
    assert "backendService.start(" in MAIN_JS


def test_supervised_backend_binds_loopback_only():
    """Structural local-only binding: the child is spawned with
    --host 127.0.0.1 and HOST=127.0.0.1 env — never a wildcard interface."""
    assert "LOCAL_HOST = '127.0.0.1'" in BACKEND_SERVICE_JS
    assert "'--host', LOCAL_HOST" in BACKEND_SERVICE_JS
    assert "'--port', DEFAULT_PORT" in BACKEND_SERVICE_JS
    assert "HOST: LOCAL_HOST" in BACKEND_SERVICE_JS
    # no wildcard binding anywhere in the supervised spawn
    assert "--host 0.0.0.0" not in BACKEND_SERVICE_JS


def test_supervised_backend_health_check_is_loopback_bounded():
    """The startup window is bounded and the health poll targets the
    loopback /api/health endpoint only."""
    assert "BACKEND_STARTUP_TIMEOUT_MS" in BACKEND_SERVICE_JS
    assert "90000" in BACKEND_SERVICE_JS  # bounded startup window value
    assert "'/api/health'" in BACKEND_SERVICE_JS
    assert "host: LOCAL_HOST" in BACKEND_SERVICE_JS  # probe → loopback only


def test_supervised_backend_graceful_shutdown_bounded():
    """Quit path: graceful kill first, bounded grace window, then a forced
    kill — the backend is never left running silently."""
    assert "GRACEFUL_SHUTDOWN_MS" in BACKEND_SERVICE_JS
    assert "intentionalStop" in BACKEND_SERVICE_JS
    assert "taskkill" in BACKEND_SERVICE_JS  # forced kill on Windows
    assert "app.on('will-quit'" in MAIN_JS
    assert "backendService.stop()" in MAIN_JS


def test_supervised_backend_bounded_crash_recovery():
    """Unexpected backend exits restart a BOUNDED number of times with
    backoff — beyond the budget the state is honestly degraded."""
    assert "MAX_RESTARTS" in BACKEND_SERVICE_JS
    assert "RESTART_BACKOFF_MS" in BACKEND_SERVICE_JS
    assert "restart-budget-exhausted" in BACKEND_SERVICE_JS
    assert "restarts < MAX_RESTARTS" in BACKEND_SERVICE_JS


def test_supervised_backend_degraded_state_is_honest_never_silent():
    """Degraded states are machine-labeled and surfaced to the user via a
    LOCAL data:-URL status page (no remote content, no egress)."""
    assert "'degraded'" in BACKEND_SERVICE_JS
    assert "python-not-found" in BACKEND_SERVICE_JS
    assert "startup-timeout" in BACKEND_SERVICE_JS
    assert "loadDegradedStatusPage" in MAIN_JS
    assert "data:text/html" in MAIN_JS
    assert "127.0.0.1" in MAIN_JS  # the status page names the loopback fact


def test_supervised_backend_has_no_remote_paths():
    """The supervised service contains NO remote URL literal, NO updater, NO
    fetch path — its only egress is the loopback health probe."""
    for banned in ("https://", "http://", "autoUpdate", "update-electron-app", "download"):
        assert banned not in BACKEND_SERVICE_JS, banned


def test_supervised_backend_respects_fail_closed_gates():
    """The spawned backend inherits the repo's fail-closed defaults: the
    supervised spawn passes AI2_ENABLED=0 and SCHEDULER_ENABLED=0 unless the
    operator explicitly overrode them in the environment."""
    assert "AI2_ENABLED: process.env.AI2_ENABLED || '0'" in BACKEND_SERVICE_JS
    assert "SCHEDULER_ENABLED: process.env.SCHEDULER_ENABLED || '0'" in BACKEND_SERVICE_JS


def test_supervised_backend_data_dir_outside_install_dir():
    """OA-1 data contract: the packaged shell relocates the backend's data
    directory OUTSIDE the install directory (%APPDATA%/radar-bourse) via
    RADAR_DATA_DIR, honored by backend/app/core/config.py — stores survive
    upgrade/uninstall instead of living in the (deletable) install dir."""
    assert "resolveDataDir" in BACKEND_SERVICE_JS
    assert "RADAR_DATA_DIR" in BACKEND_SERVICE_JS
    assert "radar-bourse" in BACKEND_SERVICE_JS
    assert "APPDATA" in BACKEND_SERVICE_JS
    config_text = (ROOT / "backend" / "app" / "core" / "config.py").read_text(encoding="utf-8")
    assert "RADAR_DATA_DIR" in config_text
    # the in-repo default stays ROOT/data (development/CI byte-compat)
    assert 'ROOT / "data"' in config_text


def test_supervised_backend_payload_is_unpacked_not_asar():
    """A Python child cannot execute from inside app.asar — the bundled
    payload must ship via extraResources (REAL filesystem path exposed by
    Electron's process.resourcesPath), and the resolver must use it."""
    pkg = (ROOT / "electron" / "package.json").read_text(encoding="utf-8")
    assert "extraResources" in pkg
    assert '"from": "resources/"' in pkg
    assert "process.resourcesPath" in BACKEND_SERVICE_JS
    # the payload must NOT ride inside app.asar
    assert "resources/**/*" not in pkg


# ---------------------------------------------------------------------------
# WAVE-T3 (MR-I-02, 2026-11-07) — embedded Python runtime bundling (static
# contract pins). The installer ships a PINNED embedded CPython 3.12.10
# (python.org embeddable amd64, MD5-verified against the official published
# value) plus a LOCAL dependency bundle; the shell prefers the bundled
# python.exe; the PSF license notice is bundled in-repo. The shell is never
# executed in pytest; nothing here runs or downloads the runtime.
# ---------------------------------------------------------------------------


def test_embedded_runtime_pinned_url_and_published_checksum():
    """The installer workflow pins the EXACT runtime artifact and the MD5
    published on the official python.org release page (fe8ef205f2e9c3ba44d0
    cf9954e1abd3 for python-3.12.10-embed-amd64.zip) — and FAILS the build
    on mismatch instead of bundling an unverified runtime."""
    assert "python-3.12.10-embed-amd64.zip" in WORKFLOW_INSTALLER
    assert "fe8ef205f2e9c3ba44d0cf9954e1abd3" in WORKFLOW_INSTALLER
    assert "MD5 mismatch" in WORKFLOW_INSTALLER
    assert "refusing to bundle an unverified runtime" in WORKFLOW_INSTALLER


def test_embedded_runtime_version_pin_is_the_last_windows_binary():
    """3.12.16+ is security-source-only (no embeddable package exists) — the
    workflow must DISCLOSE that 3.12.10 is the last 3.12.x shipping Windows
    binaries, so the pin is documented as deliberate, not accidental."""
    assert "3.12.16" in WORKFLOW_INSTALLER
    assert "security-source-only" in WORKFLOW_INSTALLER
    assert "no embeddable package exists after 3.12.10" in WORKFLOW_INSTALLER


def test_embedded_runtime_local_dependency_bundle_offline_first_launch():
    """Dependencies resolve from the pinned requirements into a LOCAL
    site-packages tree (--only-binary=:all:, cp312/win_amd64) — first launch
    needs NO pip, NO venv, NO network; the bundle completeness is verified
    (core packages) and the file count recorded."""
    assert "--only-binary=:all:" in WORKFLOW_INSTALLER
    assert "--target electron/resources/site-packages" in WORKFLOW_INSTALLER
    assert "--python-version 3.12" in WORKFLOW_INSTALLER
    # COUNTER-PIN BUMP (recorded, EXEC-2026-12-11 SEC-01): orjson left the pinned
    # requirements (unfixed PYSEC-2026-4403/4405/4406) — it is no longer bundled,
    # so the completeness list drops it; strengthened: it must also be ABSENT.
    for pkg in ("fastapi", "uvicorn", "pydantic", "numpy", "httpx", "tzdata"):
        assert f"'{pkg}'" in WORKFLOW_INSTALLER, pkg
    assert "orjson" not in WORKFLOW_INSTALLER
    assert "site_packages_files_bundled=" in WORKFLOW_INSTALLER


def test_embedded_runtime_pth_wiring_is_the_only_correct_mechanism():
    """The embeddable distribution runs in ISOLATED mode and ignores
    PYTHONPATH — the wiring must go through the runtime's own python312._pth
    (append-only '../site-packages'), with a build-stop if the file is
    missing or the wiring fails."""
    assert "python312._pth missing" in WORKFLOW_INSTALLER
    assert "Add-Content -Path $pth" in WORKFLOW_INSTALLER
    assert "'../site-packages'" in WORKFLOW_INSTALLER
    assert "._pth wiring failed" in WORKFLOW_INSTALLER
    assert "isolated mode" in WORKFLOW_INSTALLER  # rationale disclosed


def test_embedded_runtime_import_smoke_proves_the_wiring_in_ci():
    """The strongest CI verification: the EXTRACTED python.exe must run
    against the EXTRACTED bundle and import the core stack; the build fails
    otherwise. This is the recorded evidence that interpreter+deps wiring
    works BEFORE an installer exists."""
    assert "IMPORT-SMOKE-OK" in WORKFLOW_INSTALLER
    assert "import smoke FAILED" in WORKFLOW_INSTALLER
    assert "python_runtime_import_smoke" in WORKFLOW_INSTALLER


def test_embedded_runtime_provenance_recorded_fail_closed():
    """Runtime provenance is recorded per build: pinned version, source URL,
    published MD5 + verification verdict, recorded SHA-256, license label —
    and the payload verification REQUIRES the runtime files + license +
    dependency bundle before electron-builder runs."""
    for token in (
        "python_runtime_version=3.12.10",
        "python_runtime_url=$pyUrl",
        "python_runtime_md5_published=$pyMd5",
        "python_runtime_md5_verified=PASS",
        "python_runtime_sha256_recorded=$sha",
        "python_runtime_license=PSF LICENSE VERSION 2",
    ):
        assert token in WORKFLOW_INSTALLER, token
    for required in (
        "electron/resources/python-runtime/python.exe",
        "electron/resources/python-runtime/python312._pth",
        "electron/resources/python-runtime/LICENSE_PYTHON.txt",
        "electron/resources/site-packages/numpy",
    ):
        assert f"'{required}'" in WORKFLOW_INSTALLER, required


def test_backend_service_prefers_bundled_python_with_honest_fallback():
    """The supervised backend resolves the BUNDLED python.exe first (real
    filesystem path under process.resourcesPath); the system py launcher is
    the explicit FALLBACK for development checkouts. Nothing is fetched at
    runtime — no unverified download is ever claimed."""
    assert "path.join(resPath, 'python-runtime', 'python.exe')" in BACKEND_SERVICE_JS
    assert "bundled: true" in BACKEND_SERVICE_JS
    assert "FALLBACK (development only)" in BACKEND_SERVICE_JS
    assert "an unverified runtime is never fetched" in BACKEND_SERVICE_JS
    # the pre-WAVE-T3 fallback behavior is preserved byte-identically
    assert "cmd: 'py', args: ['-3']" in BACKEND_SERVICE_JS


def test_embedded_runtime_license_notice_bundled_in_repo():
    """The PSF LICENSE VERSION 2 notice ships INSIDE the runtime payload
    directory (shipped via extraResources) with the authoritative full-text
    pointer — redistribution complies with the retained-notice condition."""
    assert "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2" in LICENSE_PYTHON
    assert "docs.python.org/3/license.html" in LICENSE_PYTHON
    assert "python-3.12.10-embed-amd64.zip" in LICENSE_PYTHON
    assert "fe8ef205f2e9c3ba44d0cf9954e1abd3" in LICENSE_PYTHON
    assert "3.12.10" in LICENSE_PYTHON
