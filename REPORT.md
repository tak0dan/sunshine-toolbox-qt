# Sunshine Center / Garuda tools report

Date: 2026-12-10

Working directory: `sunshine-tools-gui/`

Branch: `goldfish/garuda-tools-gui`

Origin: `https://github.com/tak0dan/sunshine-toolbox-qt.git`

## Work completed

- Read `docs/ELEPHANT.md` and the required Sunshine comparisons: `research/codex-tools-design.md`, `research/ux-compare.md`, and `research/self-repair.md`.
- Wrote `DESIGN.md` before implementation. It compares current Garuda Toolbox and its former standalone user tools against Sunshine sources, identifies gaps and follow-on work, and records the no-code-reuse/licence policy.
- Inspected the official Garuda Toolbox GitLab source at commit `51501ad8528f7937142434256c9c3d5214b9d623` and the official Toolbox, Setup Assistant, post-install and update documentation. The Toolbox source declares GPL-3.0. No Garuda code, text, or assets were copied.
- Used `sunshine-toolbox-qt` as the base because no `tak0dan/sunshine-tools-gui` GitHub repository exists. Cloned the local source into this separate folder, set `origin` to the Qt repository URL, and ran `git pull --ff-only` (already up to date).
- Added a recovery-focused page to the existing single Qt application. Home links to Recover; installed-system and live-USB routes are distinct; existing Sunshine commands remain responsible for repairs.
- Added a Get started page with routes to apps, gaming, network and recovery. Visiting it is inert; buttons navigate or queue existing catalogue actions for review.
- Added a Network Assistant page that requests only NetworkManager device, type and state fields (not connection names/SSIDs), shows clear unavailable/empty states, and routes through existing network repair and DNS actions.
- Routed gaming status/setup and graphics-driver detection through the existing polkit helper; gaming setup now asks for confirmation before installing drivers/packages and applying settings.
- Home reads only the unprivileged snapshot backend identifier. It no longer runs a snapshot readiness check that can call `sudo`, and it does not present a live USB's configuration as the installed system's state.
- Recovery buttons show the catalogue's action explanations. Missing commands disable their actions. Doctor health checks and snapshot status use the existing polkit helper; live USB includes the read-only live health check and installed-system rescue.
- Fixed clipped navigation and queue labels and the Home horizontal overflow exposed by screenshot review.
- New application code remains under the existing GPL-3.0 project licence. No Sunshine image assets were copied into the change, so no additional asset notice was needed.

## Added after the interruption

- Fixed: `sunshine-preflight` exits 1 for warnings, and the queue treated that as failure, so "usual maintenance" stopped at its first step on any warning. Actions can now declare `warn_codes`; blockers (2) still stop.
- Recover: "List restore points" and "Preview what changed between two points" (Snapper only), through the existing polkit helper; output appears in the run log.
- New Keep healthy page: "Queue safe update" orders check, update, health check and switches "Continue on failure" off.
- Get started: button that starts `sunshine-visuals-gui` (on SunshineOS main, 6780856); disabled when it is not installed.
- Fixed at 960x600: wrapped text was cut off on Recover, and a long button pushed Get started sideways.
- Fixed: the tests ran real `pacman`/`checkupdates` probes on the host and aborted intermittently (SIGABRT, 5 of 6 runs under load).

## Verified by running

- `tests/run.sh`: 37 tests passed. It still prints `ResourceWarning`s from unclosed pipes in `runner.py`.
- Offscreen screenshots at 1280x800 and 960x600 (installed and live modes) of Home, Get started, Keep healthy and Recover were inspected. The Sunshine tools are not installed here, so their buttons show as unavailable.

## Not verified

- No installed system, live USB or VM: polkit, snapshot list/changes, the real update sequence and starting the visuals chooser were not exercised.
- No live Garuda comparison and no newcomer usability study.
- Still open from DESIGN.md: guided network diagnosis, tailored onboarding, combined GPU/game advice, diagnostics preview (waits for report redaction), restore-point picker (the preview asks for two numbers).
- `PKGBUILD` still builds tag `v1.0.0`; a release needs a version bump and tag (senior).

## Questions for the user

1. Should restoring stay in Btrfs Assistant / Timeshift, or move into this window?
