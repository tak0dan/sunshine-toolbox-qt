# Onboarding, Network and Gaming Tool Improvements Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring the next Garuda Toolbox user workflows into Sunshine Center using existing Sunshine actions and one queue.

**Architecture:** Add a Get Started page that routes users to existing app, recovery and gaming actions; add a read-only Network page using NetworkManager's device/type/state fields only; correct privilege and prerequisite metadata for gaming commands so the queue invokes Sunshine tools through polkit. Existing backends continue to own system changes.

**Tech Stack:** Python 3, PyQt6, TOML catalogue, unittest, Qt offscreen rendering.

**Spec:** `DESIGN.md`, implementation order items 2–4 and the Setup Assistant, Network Assistant, Gamer and hardware rows.

## Global Constraints

- One Qt application and its visible queue; no separate Sunshine maintenance windows.
- No action occurs before the user adds it to the queue and runs the queue.
- Do not display Wi-Fi names, passwords or connection names in the Network page.
- Use existing Sunshine backends; do not copy Garuda source or implement system changes in the GUI.
- Privileged actions use the existing polkit helper and declare executables in the shared catalogue.
- Keep at least 180 GB free; use no VM unless needed, and only through `tools/vm-run.sh`.

## Review Focus

- Empty or malformed `nmcli` output: show an unavailable/empty state, not a misleading connected status (Task 2).
- Unexpected extra fields in `nmcli` output: never leak connection names or SSIDs (Task 2).
- Missing Sunshine commands: disable only affected actions and explain the missing tool (Tasks 1 and 3).
- Live session: navigation must not present installed-system setup as live capability (Task 1).
- An unreviewed onboarding visit: queue remains empty until the user selects an action (Task 1).

---

### Task 1: Get Started page

**Files:** `sunshine_toolbox/gui.py`, `tests/test_toolbox.py`

**Interfaces:** Add navigation key `start` and `Toolbox._get_started_page() -> QWidget`; use existing `show_page` and queue actions only.

- [ ] Write failing tests for the navigation route, the existing health/gaming actions, app/network/recovery links, and an empty queue on page visit.
- [ ] Run `env QT_QPA_PLATFORM=offscreen python3 -m unittest -q tests.test_toolbox.GetStartedTests`; observe failure because the page is absent.
- [ ] Implement a goal-oriented page with “check this computer,” “set up games,” “find apps,” “network,” and “recovery” routes. No install or repair starts automatically.
- [ ] Run the focused tests; expect all Get Started tests to pass.
- [ ] Commit as `feat: add goal-oriented getting started page`.

### Task 2: Network Assistant

**Files:** create `sunshine_toolbox/network.py`; modify `sunshine_toolbox/gui.py`, `catalogue/20-repair.toml`, `tests/test_toolbox.py`.

**Interfaces:** Add `parse_nmcli_devices(return_code: int, output: str) -> list[tuple[str, str, str]]`; add navigation key `network`; query only `nmcli -t -f DEVICE,TYPE,STATE device status`; use existing `fix.network` and DNS action IDs.

- [ ] Write failing parser/UI tests for connected and disconnected devices, command failure, malformed extra fields, and the exact command fields.
- [ ] Run the focused tests; expect missing module/page failures.
- [ ] Implement read-only status display and queued troubleshooting/DNS actions. Ignore malformed rows and never display the connection field.
- [ ] Run focused tests and `tests/run.sh`; expect all tests to pass.
- [ ] Commit as `feat: add a privacy-conscious network page`.

### Task 3: Gaming actions use the safe queue

**Files:** modify `catalogue/20-repair.toml`, `catalogue/30-components.toml`, `catalogue/50-gaming.toml`, `tests/test_toolbox.py`.

**Interfaces:** Add a read-only `drivers.detect` action through `sunshine-drivers detect`; mark gaming status/setup as polkit-root actions with explicit `sunshine-gaming` requirements; explain gaming setup effects before queueing.

- [ ] Write failing catalogue tests for action requirements, root/terminal behavior and setup confirmation.
- [ ] Run focused catalogue tests; expect failures on absent metadata.
- [ ] Implement catalogue entries only; all system logic remains in Sunshine commands.
- [ ] Run `tests/run.sh`; expect all tests to pass.
- [ ] Commit as `fix: route gaming setup through polkit`.
