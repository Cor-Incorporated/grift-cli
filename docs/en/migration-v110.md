# v1.1.0 Migration

1.1.0 redesigns the CLI output experience for real-world multi-repository workspaces: `grift me` now prints a crisp one-screen summary (40–70 lines), while full comparison tables, CSV exports, and deduplicated detail reports move to the new `grift output` command. All `person-v1` / `report-v2` JSON schemas and `grift verify` recomputation contracts remain fully compatible.

## Upgrading

```bash
uv tool install --force --refresh grift-cli
grift --version   # grift 1.1.0
```

## Definition Version Change

- `DEFINITION_VERSION`: `tep-v1.0.3-2026-12-25` → `tep-v1.1.0-2026-12-26`
- `VERIFICATION_DEFINITION_VERSION`: `verification-v1.1-2026-12-22` (unchanged from `1.0.3`)

- Reports saved with `1.0.3` or earlier return `CANNOT_VERIFY` (exit code 2) under `1.1.0` `grift verify`.
- Verify older reports with the CLI version that produced them.

## What Changed (1.0.3 → 1.1.0)

- **Compact 1-screen default for `grift me` (40–70 lines)**:
  - Shows a single header, cross-repository observations (pooled test co-change + top 3 work areas), top 5 major project excerpt (with remaining major and `<20`-commit small repositories folded into 1–2 lines), a minimal 3-line notice, and next-step guidance (`grift output` / `grift contribute --dry-run`).
  - Use `grift me --detail` or `grift output --style detail` when you want per-project detail sections.
- **New `grift output` subcommand**:
  - Supports `--style {table,summary,detail}` (default: `table`), `--format {markdown,csv,json}`, `-o / --out <FILE_OR_DIR>`, `--include-small-details`, and `--from <FILE.json>` to reformat a saved `person-v1` or `report-v2` JSON without re-scanning.
  - Even in `--style detail`, boilerplate sections ("how to use", "limits", "sharing conditions") are emitted once for the entire document instead of repeated per repository, and `<20`-commit repositories are folded into one summary table unless `--include-small-details` is set.
- **Unified target selection, exclusions, and worktree handling**:
  - `-x / --exclude <PATTERN>` supports repeatable and comma-separated globs (e.g., `-x "work*,*-archived,.github"`) alongside path exclusions, plus automatic `.griftignore` loading in scanned root folders.
  - Linked git worktrees (`.git` files / `.worktrees`) are excluded by default during parent-directory scans (`--include-worktrees` opts back in).
  - `--min-commits <N>` filters out repositories below `N` commits by you.
- **Fixed shallow-clone evidence dump bug**:
  - Shallow clones no longer spill the ~120-line `# TEP 証拠レポート` internal dump; they appear as a single-line notice recommending `git fetch --unshallow`.
- **Substantive work-area subject when `other` dominates**:
  - When unclassified (`other`) files are the most frequent bucket, the summary sentence leads with the largest substantive work area and adds a separate note for unclassified changes (`place_other_note`).
- **Capped `--feedback-sheet` (max 15 items) and off by default**:
  - Omitted from the compact default `grift me` output; when `--feedback-sheet` is passed, items are capped at 15 (cross-repo observations + top 3 projects + overall notes). Use `--feedback-all` for every item.
- **`grift help` and `grift contribute --dry-run` guidance**:
  - Added `grift help [COMMAND]` and grouped options with leading `Examples:` on `grift me --help` and `grift output --help`.
  - `grift contribute <repo> --dry-run` previews anonymous stats on the fly without writing `.grift/`, and running in a parent directory or passing a `person-v1` file prints concrete copy-paste next commands.

## Unchanged From Previous Releases

### Fixed Revision and Public Forge Evidence

`--fetch-public` records GitHub/GitLab evidence in a provider-neutral format. Resume `PARTIAL` (exit 3) runs with `--resume-public-evidence`, and verify saved bundles offline with `--public-evidence`. Under shallow CI clones (`fetch-depth: 1`), `history_incomplete` indicates truncated history.

### contribution-v2

`report-v1` allows only the default `reference-distributions` `--purpose`; use `report-v2` for other declared purposes. Privacy profiles are `aggregate`, `named-public`, `masked`, and `raw`; doors are `local`, `controlled`, and `public-pr`.

### attest / portfolio

`grift attest` supports `ssh|cosign`. `grift portfolio` prints eligible/included counts without scoring or ranking individuals. See [usage](usage.md) for `library_context`, `outcome`, and `align --team`.
