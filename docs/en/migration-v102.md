# v1.0.2 Migration

1.0.2 is the first stable release of the 1.0 series. It consolidates everything introduced across `1.0.0a1`, `1.0.2a1`, and `1.0.2a2` and adds automatic workspace-folder discovery for `grift me`, `--single` (`-s`), main-worktree deduplication preference, and the feedback checklist enabled by default.

## Installation and Upgrading

Because 1.0.2 is a stable release on PyPI, no version pin is required:

```bash
uv tool install grift-cli
# or
pipx install grift-cli
# or inside a virtual environment
pip install grift-cli
```

- **Upgrading from an older release (`0.9.x` or a pinned pre-release such as `1.0.0a1` / `1.0.2a1` / `1.0.2a2`)**: clear any version pin and refresh the cache with:
  ```bash
  uv tool install --force --refresh grift-cli
  grift --version   # grift 1.0.2
  ```

## Definition Version Change

- `DEFINITION_VERSION`: `tep-v1.0.2a2-2026-12-22` → `tep-v1.0.2-2026-12-24`
- `VERIFICATION_DEFINITION_VERSION`: `verification-v1.1-2026-12-22` (unchanged from `1.0.2a2`)

- Reports saved with `1.0.2a2` or earlier return `CANNOT_VERIFY` (exit code 2) under `1.0.2` `grift verify`.
- Verify older reports with the CLI version that produced them.

## What Changed (1.0.2a2 → 1.0.2)

- **Automatic parent-folder discovery in `grift me`**: Running `grift me` inside a workspace directory that has no `.git` of its own (such as `~/Developer` or a worktree hub), or passing that directory as a positional argument (`grift me ~/Developer`), now recursively discovers git working trees underneath and aggregates every history containing your commits. The `--all` flag remains supported for backwards compatibility.
- **Repository subdirectory support**: Running `grift me` from a subdirectory inside a repository (e.g., `repo/src`) automatically resolves the repository root via `git rev-parse --show-toplevel`.
- **Single-repository mode (`--single` / `-s`)**: Pass `grift me --single` to strictly analyze one repository (exits with code 2 on non-git directories or multiple paths).
- **Prefer main working trees over linked worktrees**: When deduplicating working trees that share a root commit, main working trees are preferred over linked worktrees (`.git` file or under `.worktrees`).
- **Local `user.email` fallback**: During parent-folder discovery, if global `git config user.email` is empty, grift falls back to local `user.email` values configured in discovered repositories.
- **Self-review feedback checklist enabled by default**: `grift me` now appends the Markdown feedback checklist by default. Pass `--no-feedback-sheet` to omit it (`--feedback-sheet` remains accepted for compatibility; JSON output and `grift verify` are unaffected).

## Upgrading Directly From 0.9.6

1.0.2 includes all changes from `1.0.0a1` through `1.0.2a2`:

- Person-facing `grift me` report (horizontal cross-project summary, vertical per-project table, composite observations, single-observation trait hypotheses, and self-review checklist)
- Structured factsheet output (`[複合観測]` / `[単一観測]` / `[横断観測]`, no hedging prose or person-typing labels)
- `--anonymize` (with `grift verify` support), `--disclosure-level` JSON enforcement, `change_granularity` (median/IQR of lines and files changed), and `grift contribute --dry-run`
- Unified `production_test_cochange` definition across vertical table, prose, evidence table, and trait hypotheses
- Read-only git config isolation (`READ_ONLY_GIT_CONFIG`) against untrusted repositories

## Unchanged From Previous Releases

### Fixed Revision and Public Forge Evidence

`--fetch-public` records GitHub/GitLab evidence in a provider-neutral format. Resume `PARTIAL` (exit 3) runs with `--resume-public-evidence`, and verify saved bundles offline with `--public-evidence`. Under shallow CI clones (`fetch-depth: 1`), `history_incomplete` indicates truncated history.

### contribution-v2

`report-v1` allows only the default `reference-distributions` `--purpose`; use `report-v2` for other declared purposes. Privacy profiles are `aggregate`, `named-public`, `masked`, and `raw`; doors are `local`, `controlled`, and `public-pr`.

### attest / portfolio

`grift attest` supports `ssh|cosign`. `grift portfolio` prints eligible/included counts without scoring or ranking individuals. See [usage](usage.md) for `library_context`, `outcome`, and `align --team`.
