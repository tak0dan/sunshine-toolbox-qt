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
- Home reads only the unprivileged snapshot backend identifier. It no longer runs a snapshot readiness check that can call `sudo`, and it does not present a live USB's configuration as the installed system's state.
- Recovery buttons show the catalogue's action explanations. Missing commands disable their actions. Doctor health checks and snapshot status use the existing polkit helper; live USB includes the read-only live health check and installed-system rescue.
- Fixed clipped navigation and queue labels and the Home horizontal overflow exposed by screenshot review.
- New application code remains under the existing GPL-3.0 project licence. No Sunshine image assets were copied into the change, so no additional asset notice was needed.

## Verified by running

- `tests/run.sh` completed successfully: **25 tests passed**. It emits existing `ResourceWarning`s from subprocess/file handles in `sunshine_toolbox/runner.py` and older tests; there were no test failures.
- Focused offscreen tests cover known and malformed snapshot backend identifiers, live versus installed Home behavior, live health/rescue routes, missing catalogue actions and executables, action explanations, and queue/navigation behavior.
- `git diff --check origin/main...HEAD` passed.
- Rendered the production Fusion stylesheet offscreen at 1280×800 and 960×600, then opened and inspected each screenshot. Files are in `/tmp` and are not committed:
  - `/tmp/sunshine-tools-gui-home-1280x800.png`
  - `/tmp/sunshine-tools-gui-recovery-1280x800.png`
  - `/tmp/sunshine-tools-gui-recovery-960x600.png`
- Screenshot status and Home metrics use fixture values. This verified layout and visual states, not installed-system runtime behavior.
- Current free space was about 193 GB when checked, above the 180 GB minimum. No VM was started; no host packages/settings were changed; no signing keys were read, created, or used.

## Not verified / remaining design work

- No installed Sunshine system or live USB was booted. Real polkit authentication, snapshot readiness/listing, restore, GRUB repair and the backend outcomes were not exercised. Running repair actions on the host would be unsafe; these need backend tests in an authorized VM.
- Garuda was source/documentation research only; there was no live Garuda usability comparison.
- This branch completes the first recovery-focused slice. Design stages 2–5 remain follow-on work: update/preflight progress, a post-install Get Started flow, network status/troubleshooting, combined GPU/game recommendations, and a privacy-reviewed local diagnostics preview after the known support-report redaction issues are fixed.
- The current restore action still opens Sunshine's selected Snapper/Btrfs Assistant or Timeshift interface. The UI does not yet list points or show a change preview inside the Center.
- No newcomer usability study was run. The report's design claims are not user-study evidence.
- Deferred minor polish from final review: the Home recovery shortcut is not orange-highlighted, and Refresh status remains visible in live mode although it only repeats the live-session explanation.

## Questions for the user

1. For the next implementation stage, should the priority be the in-app restore-point list/change preview, or the Get Started and Network Assistant flows?
2. Should restore continue to open the existing backend GUI, or should the next stage integrate its list and preview into Sunshine Center while retaining Sunshine's snapshot backend for changes?
