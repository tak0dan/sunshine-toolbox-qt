# Ready commits for senior review

Repository: `sunshine-tools-gui` (working clone of `sunshine-toolbox-qt`)  
Branch: `goldfish/garuda-tools-gui`  
Origin: `https://github.com/tak0dan/sunshine-toolbox-qt.git`  
Remote was pulled with `--ff-only`; no new upstream commits were available. Nothing was pushed.

## Commits

- `40da20b` — Compare Garuda user tools with Sunshine and define the Sunshine Center design, feature map and licensing policy.
- `6bbe854` — Plan the recovery-first UI implementation.
- `2a0f762` — Add tested plain-language snapshot backend summaries.
- `7bde03c` — Add the installed/live Recover page in the existing Qt application.
- `28ac350` — Add the Home recovery entry, avoid privileged automatic snapshot checks, and fix Home/navigation clipping.
- `1d35296` — Clean design document formatting.
- `377f1cc` — Keep recovery status/session targeting safe; require tools, privilege read-only status checks through polkit, and show action explanations.

`tests/run.sh`: 25 tests passed. Styled offscreen screenshots were captured and inspected at 1280×800 and 960×600. Full details and remaining roadmap are in `REPORT.md`.
