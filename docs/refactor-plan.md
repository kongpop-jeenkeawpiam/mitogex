# MitoGEx Stabilization Refactor Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stabilize MitoGEx before larger rewrites by making the app buildable, reducing security risk, isolating Java process orchestration, and tightening shell/Docker behavior.

**Architecture:** Preserve the existing Swing/JavaFX GUI and shell pipeline entrypoints while extracting path resolution, command execution, upload configuration, and update policy into small Java services. Keep output directories and report names compatible with the existing scripts.

**Tech Stack:** Java 17+, Swing, JavaFX, Maven, Bash, Docker, Conda, JUnit 5.

**Status:** Stabilization pass completed and pushed in commit `998e684` (`refactor: stabilize upload and report workflows`). Remaining unchecked items are deferred follow-up work.

---

## Task Checklist

### Task 1: Add Build And Verification Baseline
- [x] Create `pom.xml` for Java 17, JUnit 5, and JavaFX/Swing compilation.
- [x] Keep current package `com.mitogex` and source layout under `src/main/java`.
- [x] Include `src/main/resources/images/mitogex.png` as an application resource.
- [x] Add Maven commands to README: `mvn test` and `mvn package`.
- [x] Add a minimal test proving `/images/mitogex.png` loads.
- [x] Acceptance: `mvn test` passes and `mvn package` creates a runnable artifact or documented intermediate artifact.

### Task 2: Extract Runtime Path Resolution
- [x] Create a Java utility responsible for resolving app root, scripts, `Software/file_log`, `Results`, and `Logs`.
- [x] Replace repeated `System.getProperty("user.dir").replaceAll("target", "")` usage in GUI classes.
- [x] Preserve Docker path behavior for `/opt/mitogex`.
- [x] Add tests for normal repo root, Maven `target` execution, and Docker-style root.
- [x] Acceptance: GUI code no longer computes paths ad hoc.

### Task 3: Replace Unsafe Command Construction
- [x] Introduce a `CommandRunner` service that accepts argument lists, working directory, timeout, and log writer.
- [x] Replace advanced-mode `/bin/bash -c` command strings in `new_proj.java`.
- [x] Keep quick-mode and select-directory execution as argument-list `ProcessBuilder`.
- [x] Quote nothing manually in Java; every executable and argument must be its own list item.
- [x] Add tests for paths with spaces and shell metacharacters.
- [x] Acceptance: no Java code invokes `new ProcessBuilder("/bin/bash", "-c", ...)`.

### Task 4: Fix Main Window Listener Lifecycle
- [x] Register report navigation mouse listeners once during GUI initialization.
- [x] On click, read the current selected sample and resolve the current report path.
- [x] Remove listener creation from `jComboBox1ActionPerformed`.
- [x] Keep current labels and visibility behavior.
- [ ] Add a focused listener-count test if practical; otherwise document manual GUI verification.
- [x] Acceptance: switching samples repeatedly does not add duplicate listeners or load stale reports.

### Task 5: Isolate Upload Configuration
- [x] Remove the hard-coded upload token from `HTMLUploader.java`.
- [x] Read upload URL and token from environment variables or a local config file ignored by git.
- [x] Fail with a clear GUI message when upload config is missing.
- [x] Keep current upload request shape unless server changes are available.
- [x] Add tests for missing token, missing URL, and request construction using a fake HTTP endpoint.
- [x] Acceptance: no upload secret appears in source code.

### Task 6: Make Auto-Update Explicit And Verifiable
- [x] Disable automatic update execution on app startup by default.
- [x] Add a user-triggered update path or config flag if update behavior must remain available.
- [x] Require checksum or signature verification before replacing JARs or scripts.
- [x] Update Docker behavior so image builds do not depend on mutable runtime updates.
- [x] Acceptance: app startup does not download or replace executable code unless explicitly enabled.

### Task 7: Harden Shell Scripts
- [x] Add `set -euo pipefail` to shell scripts where compatible.
- [x] Quote path variables consistently.
- [x] Replace `chmod 777` with the narrowest required permission.
- [ ] Make missing references, missing tools, and missing input pairs fail clearly unless explicitly optional.
- [x] Run `shellcheck` and fix high-confidence issues first.
- [ ] Acceptance: pipeline scripts handle paths with spaces and fail with actionable messages.

### Task 8: Harden Docker And Installer
- [ ] Make required Docker downloads fail the build instead of using `|| echo`.
- [x] Remove or justify `privileged: true`; prefer least-privilege X11 configuration.
- [x] Avoid `chmod -R 777 /opt/mitogex`.
- [ ] Pin downloadable tool versions and add checksum verification where feasible.
- [x] Align `DOCKER_README.md`, `README.md`, `install.sh`, and `docker-setup.sh`.
- [ ] Acceptance: Docker build either succeeds with all required assets or fails early with a clear error.

### Task 9: Separate Generated Web Report Concerns
- [x] Keep current shell-generated HTML output paths unchanged.
- [x] Extract shared report constants where duplication is low-risk.
- [x] Avoid large rewrites of report templates during stabilization.
- [x] Add sample-output smoke checks for generated report pages.
- [x] Acceptance: existing GUI can still display generated reports.

### Task 10: Documentation And Release Notes
- [x] Document new build, test, Docker, and config workflows.
- [x] Add a migration note for upload token configuration.
- [ ] Document manual verification steps for GUI workflows.
- [x] Record deferred work: Java class renames, splitting NetBeans forms from handwritten logic, and redesigning pipeline orchestration.
- [x] Acceptance: a new contributor can build, run, and test from README instructions.

## Public Interfaces And Compatibility
- Preserve GUI menu labels and main workflows: new project, quick mode, advanced mode, report viewing, and sharing.
- Preserve script entrypoints and output directory names during stabilization.
- New config interface:
  - `MITOGEX_UPLOAD_URL`
  - `MITOGEX_UPLOAD_TOKEN`
  - `MITOGEX_ENABLE_AUTO_UPDATE=false` by default
- Existing checked-in `MitoGEx-1.0.jar` remains until the replacement build is verified.

## Test Plan
- Java: `mvn test`, resource-loading test, path-resolution tests, command-runner argument escaping tests, upload-config tests.
- Shell: `shellcheck scripts/*.sh scripts/Web/*.sh *.sh`, plus a smoke run of `select_dir.sh` against fixture filenames.
- Docker: `docker compose config`, `docker compose build`, and the container health check.
- Manual GUI: launch app, create project from FASTQ fixture, switch samples repeatedly, open each report label, and verify upload failure when upload config is absent.

## Assumptions
- Priority is stabilization first, not a large rewrite.
- `docs/` is the canonical location for this refactor plan.
- No server-side upload API changes are available yet, so client request shape stays compatible.
- WDL workflows are preserved during this pass unless tests reveal direct breakage.
