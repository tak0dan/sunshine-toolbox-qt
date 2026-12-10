# Recovery First Toolbox Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make Sunshine recovery and restore-point actions easy to find in the existing Qt toolbox without duplicating backend logic or triggering privileged operations automatically.

**Architecture:** Add one Recover navigation page to `Toolbox`; it summarizes only the unprivileged snapshot backend identifier and links to already-catalogued actions for status, restore, health checks, repair and live rescue. Keep the existing queue, confirmation flow, catalogue and narrow helper as the only way to perform changes.

**Tech Stack:** Python 3, PyQt6, unittest, Qt offscreen rendering.

**Spec:** `DESIGN.md`, especially Product shape, the Recovery/Boot Repair/Snapper rows, and Implementation order item 1.

## Global Constraints

- One application; do not add another maintenance window.
- Self-repair and recovery are first priority.
- Keep Sunshine backend packages as owners of operations; do not duplicate their logic.
- No Garuda code, text, icons or assets are reused.
- No privileged status probe runs automatically; user-triggered actions use the existing queue.
- Distinguish installed system from live USB and never claim snapshots are backups or protect unsnapshotted files.
- Keep the existing GPL-3.0 `LICENSE` and notices.
- Verify the UI offscreen and inspect the screenshot; do not mutate the host.

## Review Focus

- Snapshot backend is absent, `none`, or malformed: show a useful unavailable/setup state without crashing (test in Task 1).
- Read-only snapshot backend query fails or times out: show unknown/unavailable and do not request credentials (test in Task 1).
- Live USB lacks installed-system context: show only installed-system rescue and health routes that are valid live actions (test in Task 2).
- A catalogue action is absent in an older package: hide/disable that route safely (test in Task 2).
- Small/offscreen viewport: page remains usable and does not overlap the queue (test in Task 3 via rendered screenshot and widget geometry).

---

### Task 1: Snapshot backend summary

**Files:**
- Create: `sunshine_toolbox/recovery.py`
- Modify: `tests/test_toolbox.py`

**Interfaces:**
- Produces `snapshot_backend_summary(return_code: int, output: str) -> str`.
- Accept only the known backend identifiers `snapper`, `timeshift`, `none`, and empty/unconfigured output; never parse the privileged `status` or `list` commands as an automatic probe.

- [ ] **Step 1: Write failing tests**

Add tests for `snapper`, `timeshift`, `none`, unknown output and non-zero status; assert readable text and safe unavailable behavior.

- [ ] **Step 2: Run the focused tests**

Run: `cd sunshine-tools-gui && QT_QPA_PLATFORM=offscreen python3 -m unittest -q tests.test_toolbox.RecoverySummaryTests`
Expected: FAIL because `sunshine_toolbox.recovery` does not exist.

- [ ] **Step 3: Implement the formatter**

Implement the exact function signature above. Return plain text only; do not use shell, sudo, or I/O in this module.

- [ ] **Step 4: Run focused tests**

Run the same command. Expected: all `RecoverySummaryTests` pass.

- [ ] **Step 5: Commit**

`git add sunshine_toolbox/recovery.py tests/test_toolbox.py && git commit -m "feat: summarize snapshot backend safely"`

### Task 2: Recovery page and navigation

**Files:**
- Modify: `sunshine_toolbox/gui.py`
- Modify: `tests/test_toolbox.py`

**Interfaces:**
- Add navigation key `recovery` and `Toolbox._recovery_page() -> QWidget`.
- Add `Toolbox.refresh_recovery()` that runs only `sunshine-snapshot backend` via the existing worker helper and formats its result with `snapshot_backend_summary`.
- Recovery routes queue existing IDs if present: `snapshot.status`, `snapshot.create`, `snapshot.browse`, `doctor.check`, `doctor.fix`, `rescue.installed`, `boot.repair`.

- [ ] **Step 1: Write failing offscreen UI tests**

Assert the Recover navigation key exists, snapshot disclaimer is visible, a backend refresh can be triggered without launching `sunshine-doctor`/`sunshine-snapshot status`, and live mode exposes live rescue while installed mode exposes boot repair. Inject a probe callable into the view test seam and verify the only automatic command is `sunshine-snapshot backend`.

- [ ] **Step 2: Run focused tests**

Run: `cd sunshine-tools-gui && QT_QPA_PLATFORM=offscreen python3 -m unittest -q tests.test_toolbox.RecoveryPageTests`
Expected: FAIL because the recovery page/navigation is absent.

- [ ] **Step 3: Implement Recovery page**

Add the page in the existing toolbox. Use readable labels for backend availability, a visible reminder that snapshots are not backups and may not include home data, and queue buttons for the existing action IDs. Do not execute check/fix/rescue commands from page construction or page navigation.

- [ ] **Step 4: Run focused tests**

Run the same command. Expected: all `RecoveryPageTests` pass.

- [ ] **Step 5: Commit**

`git add sunshine_toolbox/gui.py tests/test_toolbox.py && git commit -m "feat: add guided recovery page"`

### Task 3: Recovery-first Home entry and UI verification

**Files:**
- Modify: `sunshine_toolbox/gui.py`
- Modify: `tests/test_toolbox.py`
- Artifact: `/tmp/sunshine-tools-gui-recovery.png` (not committed)

**Interfaces:**
- Home adds a clear Recover entry that selects page key `recovery`.
- Replace Home's `sunshine-snapshot check` probe with the unprivileged `sunshine-snapshot backend` probe; display configuration only and point users to Recover for a full check.

- [ ] **Step 1: Write failing Home tests**

Assert Home contains a Recover route and its snapshot status probe is `sunshine-snapshot backend`, not `check` or `status`.

- [ ] **Step 2: Run focused tests**

Run: `cd sunshine-tools-gui && QT_QPA_PLATFORM=offscreen python3 -m unittest -q tests.test_toolbox.RecoveryPageTests`
Expected: new Home assertion FAILS before implementation.

- [ ] **Step 3: Implement Home entry**

Place the recovery route and truthful snapshot configuration text before routine maintenance actions; preserve all existing action IDs and queue behavior.

- [ ] **Step 4: Run project tests and capture UI**

Run: `cd sunshine-tools-gui && tests/run.sh` (expected exit 0). Capture a 1280x800 offscreen Recover page to `/tmp/sunshine-tools-gui-recovery.png`; inspect the image and fix any clipping/overlap before proceeding.

- [ ] **Step 5: Commit**

`git add sunshine_toolbox/gui.py tests/test_toolbox.py && git commit -m "feat: surface recovery from toolbox home"`
