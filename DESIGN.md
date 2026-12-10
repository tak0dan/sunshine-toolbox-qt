# Sunshine Center: Garuda tools comparison and design

Date: 2026-12-10

Scope: user-facing system tools in `sunshine-tools-gui` (the Qt toolbox repository, cloned for this task).

Evidence: Sunshine source in sibling `repos/`; Garuda official Toolbox source at `https://gitlab.com/garuda-linux/applications/toolbox` (checkout `51501ad8528f7937142434256c9c3d5214b9d623`) and official Garuda application documentation. Source inspection is not runtime proof.

## Intent

Make Sunshine's existing Qt toolbox the single, approachable place to keep a computer healthy, recover it, set it up, and find its system controls. Preserve the useful breadth and low-friction tasks of Garuda Toolbox, while making Sunshine's existing health checks, restore points, and recovery paths understandable to someone who does not know Linux commands. The first implementation priority is self-repair and recovery.

## Approaches considered

1. **Keep the present Qt toolbox and improve it in place (chosen).** One window, existing queue/catalogue/helper, and existing Sunshine backends. Lowest duplication and privilege risk; can improve recovery first.
2. Replace it with a new application or a collection of separate windows. Rejected because it would duplicate package, repair, and settings code and fragment recovery.
3. Port Garuda Toolbox or bundle its individual applications. Rejected because Sunshine already has native backends and the GPL source is not needed to achieve feature parity; it would add dependencies and maintenance burden.

## Product shape

Keep one application and its visible, reviewable task queue. Organize navigation around user goals: **Home**, **Keep healthy**, **Recover**, **Get started**, **Games**, and **More settings**. Existing specialist pages (apps, services, boot options, configuration reset, diagnostics) stay reachable within this window. The Home page summarizes health and gives direct routes to recovery and the next safe action. The Recover page distinguishes an installed desktop from a live USB, shows snapshot availability and limitations, and routes through existing Sunshine commands. Destructive or privileged actions require clear explanation and the existing queue/confirmation flow. No new universal root shell and no duplicate implementation of backend repair logic.

Visual direction: Sunshine OS dark aubergine surfaces with warm sun-orange highlights, legible headings and generous spacing; use the Sunshine logo/wallpaper palette where it is already provided. Avoid copying Garuda's visual assets or adding a Windows-like style. Adapt within the existing PyQt6/Fusion application and honor reduced viewport sizes.

## Garuda tools and Sunshine coverage

Garuda Toolbox is the current central application; the former standalone apps are included where they still represent user tasks or backend packages. “Sunshine has” records source found, not runtime verification. “Build” describes the intended toolbox role; focused Sunshine packages remain the owners of the actual operation.

| Garuda tool / user task | What Sunshine already has (evidence) | Missing or weaker | What to build in this application | Reuse/licence |
|---|---|---|---|---|
| Garuda Toolbox / former Rani: maintenance, components, settings, diagnostics, boot, gaming | `sunshine-toolbox-qt/sunshine_toolbox/gui.py`, `catalogue/*.toml`; queue, catalogue validation, polkit helper and action history. Older Electron UI is in `repos/sunshine-toolbox`. | Main page is action-centric; key recovery and first-run paths are not the first things a new user sees. | Keep one Qt app; goal-oriented landing page, guided Recover and Get started, consistent status, action explanations and queue review. | No Garuda code/assets reused. Qt project GPL-3.0-or-later per its `LICENSE` (retain it and existing notices). |
| Setup Assistant / first login | `repos/sunshine-tools/usr/local/bin/sunshine-welcome`; Store onboarding and flavor selection in `repos/sunshine-evolution`; Toolbox already links actions. | No single post-install flow in this window; use-case recommendations and progress are fragmented. | Get started: optional general/gaming/creative/developer choices, discover available Sunshine actions/packages, explain impact, then present one reviewable queue. Never install before review. | Same Sunshine GPL-3.0-or-later; do not copy Garuda package lists or prose. |
| Garuda Assistant / system switches | Qt catalogue covers DNS, config reset, performance; backends in `sunshine-tools` and `sunshine-performance`. | Toggles are spread across categories and tradeoffs/undo are not consistently visible. | Gather safe toggles in More settings, show current state and plain-language effect, provide reset/undo where a Sunshine backend supports it. | Existing Sunshine code and licences stay with their packages; GUI calls documented commands only. |
| Garuda System Maintenance / Rani maintenance | `10-maintenance.toml`, `20-repair.toml`; `sunshine-update`, `sunshine-preflight`, `sunshine-doctor`, `sunshine-fix-pacman`. | Update/preflight/health/restore-point relationship is not a single readable timeline; repair is not framed by detected issue. | Keep healthy page: check, preflight, update, snapshot result, post-update check and next step; explicit blockers before mutation. | No backend duplication; Sunshine package licences/notices stay intact. |
| Garuda Health | `sunshine-doctor`, `sunshine-preflight`, `sunshine-health-scan`; Home has basic probes. | Health output is command-oriented and incidents are not surfaced as a friendly recovery story. | Summarize health by severity and explain each recommended action; expose the raw report in Details. Read existing health/incident outputs only when their format is stable. | Sunshine GPL-3.0-or-later application; no Garuda code. |
| Snapper Tools / Btrfs Assistant / restore points | `repos/sunshine-snapshot/bin/sunshine-snapshot` provides `status`, `check`, `list`, `changes`, `restore`; Snapper on Btrfs and Timeshift on supported non-Btrfs roots. | Toolbox does not yet present a novice-friendly restore journey or clearly state snapshot/home-data limits. | Recover page lists restore points, selects a point for change preview when supported, labels backend and readiness, and launches the backend's safe restore UI. Keep the pre-restore point/undo route visible when supported. Never claim snapshots are backups or that unsnapshotted files are protected. | Call `sunshine-snapshot`; do not copy Snapper/Btrfs Assistant code. Their upstream notices remain their own. |
| Boot Repair and live Chroot | `sunshine-boot-repair`, `sunshine-rescue`, `sunshine-repair-mode`; Qt has boot repair and live rescue actions. | Users may confuse repair from installed OS with rescue from USB; current choices do not tell them which applies. | Recover page detects live session, offers the matching path, explains what it changes, and keeps repair output/confirmation in the existing action flow. | Sunshine-owned commands; preserve notices in `sunshine-tools`. |
| Boot Options / kernel manager | `70-boot.toml`, `sunshine-kernel`, GRUB configuration controls. | The choices are technical (timeout/loglevel/arguments); safety and boot fallback are not prominent. | Group common options, explain default and recovery entry, make advanced kernel arguments clearly advanced, retain current validation and helper. | No copied code; Sunshine GPL. |
| Network Assistant | Sunshine `fix.network`, `sunshine-fix network`, DNS controls; NetworkManager is the desktop backend. | No simple connection status/troubleshooting path or guided, non-destructive diagnosis in the toolbox. | Add a network status and diagnostics view using read-only NetworkManager/system commands; link to existing repair and DNS actions. Do not collect/share SSIDs or credentials. | No Garuda code; use system CLI interfaces and Sunshine commands. |
| Settings Manager / system components | Qt `30-components.toml`, `40-settings.toml`, `60-kernels.toml`, plus Store and UNI. | Coverage is broad but scattered, and missing-package states are not always tied to a clear install path. | Preserve specialized pages; group system components and hardware by user goal, explain dependencies, route app installs to Sunshine Store. | Do not embed Store/UNI package logic. |
| Gamer / Gaming apps | `50-gaming.toml`; `sunshine-gaming`, `sunshine-hwdetect`, `sunshine-performance`; Store app discovery. | No combined detected-GPU recommendation and no unified “set up games” path or clear rollback for tuning. | Games page combines read-only GPU/status, optional gaming setup recommendations, and current install/tune actions with impact and undo labels. | Sunshine backend only; no Garuda package-list/code reuse. |
| Hardware Tool / graphics profiles | `sunshine-hwdetect`, `sunshine-drivers`, gaming GPU detection. | Detection and driver installation are split; proprietary-driver and reboot implications need clearer presentation. | Show detected hardware and an explanation/deep-link to the supported driver action; never guess or silently switch drivers. | Call Sunshine drivers tools; no reimplementation. |
| System Cleaner / cache and orphan cleanup | Existing maintenance catalogue includes cache and orphan actions. | Destructive scope and reclaimed-space estimates are not consistently apparent. | Keep as queued maintenance actions, show what is removed and estimate only when the backend can calculate it. | Existing Sunshine action commands. |
| Welcome, help, news and diagnostics/report | Sunshine Welcome, `sunshine-diagnose`, `sunshine-support`, `docs/FIRST-AID.md`; report redaction gaps are tracked in `research/ux-compare.md`. | Help is split across Welcome/docs; report privacy and preview need work before adding sharing. | Put offline first-aid and local report preview/export in the same Center after redaction is fixed in the backend. No upload without explicit review and consent. | Sunshine text/code only; retain source notices. |
| Other Garuda Toolbox entries: users, locale, services, package/app discovery, firmware, install/chroot shortcuts | Qt has services, apps and package operations; Sunshine Store/UNI, installer, live rescue; OS tools handle firmware. | Some features are partial or belong to an existing dedicated Sunshine application. | Keep safe service/app controls discoverable; deep-link to Store, installer and firmware UI rather than duplicate their logic. Add only workflows supported by Sunshine packages. | No third-party code copied. Preserve upstream notices in any linked project. |

## Implementation order

1. **Recovery and self-repair first (M):** goal-oriented Home and Recover surfaces; status/readiness for health and restore points; installed-vs-live rescue choices; clear action consequences and existing queue flow. Test with command fakes, malformed/unavailable status, snapshot backends, live marker, and offscreen Qt rendering.
2. **Make existing maintenance approachable (M):** health severity, update sequence/progress, failure-to-recovery links and safe cleanup explanations. Reuse existing backend commands. Test failure stops, action order, and queue/helper validation.
3. **Get started and network help (M):** reviewed setup queue, read-only network status and safe repair route. Test first-run, offline, cancellation and credential non-disclosure.
4. **Games, hardware and settings (M):** consolidate existing pages and explain driver/tuning effects; improve undo routes. Test no-GPU, AMD/Intel/NVIDIA fixtures and missing dependencies.
5. **Diagnostics and polish (M):** local report preview/export after backend redaction is fixed, help entry, responsive/keyboard accessibility, Sunshine visuals. Test redaction fixture and UI at compact and normal sizes.

Each implementation commit must be one coherent change with relevant tests. No host mutation. UI verification uses offscreen Qt rendering or the authorized `tools/vm-run.sh`; inspect saved screenshots. Keep at least 180 GB free and remove temporary upstream checkouts/disks.

## Licence and attribution policy

This work modifies the Sunshine Qt toolbox, whose `LICENSE` is GNU GPL version 3. No Garuda source, UI text, icons, or other assets are copied. The official Garuda Toolbox source is GPL-3.0; inspection for feature research creates no derivative work. If later work intentionally reuses any third-party source or asset, first record its exact origin and licence, retain required copyright and licence notices, and satisfy that licence before including it. Sunshine logos and wallpapers are used only from the Sunshine repositories and keep their existing copyright/licence notices. No new asset is required for the first recovery implementation.

## References

- [Garuda Toolbox guide](https://wiki.garudalinux.org/en/garuda-apps/toolbox/) and [Garuda apps index](https://wiki.garudalinux.org/en/garuda-apps/)
- [Garuda setup assistant](https://wiki.garudalinux.org/en/garuda-apps/setup-assistant/), [update/rescue workflow](https://wiki.garudalinux.org/en/maintenance/garuda-update/), [post-install tasks](https://wiki.garudalinux.org/en/installation/post-installation-tasks/)
- Official source: [Garuda Toolbox GitLab](https://gitlab.com/garuda-linux/applications/toolbox); inspected revision `51501ad8528f7937142434256c9c3d5214b9d623`, GPL-3.0 `LICENSE`
- Sunshine comparison inputs: `../research/codex-tools-design.md`, `../research/ux-compare.md`, `../research/self-repair.md`
- Sunshine implementation sources: `../repos/sunshine-toolbox-qt`, `../repos/sunshine-tools`, `../repos/sunshine-snapshot`, `../repos/sunshine-store`, `../repos/UNI-pkg-manager`, `../repos/sunshine-evolution`, `../repos/SunshineOS/branding`

## Limits and open points

This is source comparison, not a usability study or runtime comparison with Garuda. The broad list includes older Garuda standalone apps now gathered into Toolbox; the current exact feature set can vary by edition and package availability. Sunshine restore behavior and what user data is excluded depend on filesystem/layout and must be explained from detection, not assumed. Report sharing remains out of scope until the identified redaction issues are fixed and tested.
