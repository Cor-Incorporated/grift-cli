# v1.1.2 Migration

1.1.2 introduces an interactive ~15-line headline plus zero-rescan `[1]–[4]` drill-down menu for `grift me` on TTYs (with `--full` for the full 45-line factsheet), clearer save UX and granularity/modify-rate columns in `grift output`, and on-the-fly `tep-contribution-v2` standardization with bucketed granularity/rework/test co-change metrics and optional `--observation-match` feedback in `grift contribute`. Non-interactive (pipe/CI/`-o`/`--yes`) behavior, `report-v2` / `person-v1` JSON schemas, and `grift verify` recomputation contracts remain unchanged.

## Upgrading

```bash
uv tool install --force --refresh grift-cli
grift --version   # grift 1.1.2
```

## Definition Version and contribution-v2 Digests

- `DEFINITION_VERSION`: `tep-v1.1.1-2026-12-26` → `tep-v1.1.2-2026-12-29`
- `VERIFICATION_DEFINITION_VERSION`: `verification-v1.1-2026-12-22` (unchanged from `1.1.1`)
- `contribution-v2` `transformation_spec_digest` (updated for `change_granularity`, `rework`, and `production_test_cochange` buckets):
  - `aggregate`: `sha256:72d2285b646c64d74d40791d8cd7b7bd019bb1e496169bb590f98d04e3f371f7`
  - `named-public`: `sha256:391e13f8ad8645e19b72c80e6492e48f42e353867f7a1d0e48e25807362e5738`
  - The companion repository (`Cor-Incorporated/tep-contributions`) accepts both v0.6.0–v1.1.1 legacy digests and v1.1.2 digests for backward compatibility.

- Reports saved with `1.1.1` or earlier return `CANNOT_VERIFY` (exit code 2) under `1.1.2` `grift verify`.
- Verify older reports with the CLI version that produced them.

## What Changed (1.1.1 → 1.1.2)

- **Interactive ~15-line headline + `[1]–[4]` drill-down menu for `grift me` (`--full` added)**:
  - On an interactive TTY (without `-o`, `--full`, `--detail`, `--yes`, `--feedback-sheet`, or JSON format), `grift me` prints a ~15-line headline followed by an in-memory drill-down menu with zero git re-scans: `[1]` observation evidence & confirmation viewpoints, `[2]` full project comparison table (display or save as md/csv/json), `[3]` anonymized contribution preview & submit, and `[4]` full 45-line factsheet.
  - Pipes, redirects, CI, `-o`, `--yes`, `--full`, `--detail`, and JSON output preserve the complete 45-line factsheet directly.
- **`grift output` UX polish and granularity/modify-rate columns**:
  - Consent and disclosure prompts now identify `grift output` accurately.
  - Added `--save` to write standard filenames (`grift-projects.md`, `grift-projects.csv`, etc.) without passing `-o`; saving prints the absolute path and human-readable file size to stderr, while stdout-only runs clarify that nothing was written to disk.
  - Added change granularity (median/IQR) and existing-file modification / new-file addition columns to Markdown tables and 9 matching columns to CSV exports (rates and medians suppressed below `n=20` per ADR-0007).
- **`grift contribute` v2 standardization, new metric buckets, and optional `--observation-match`**:
  - Single repositories without `.grift/report.json` now run on-the-fly `report-v2` analysis for both `--dry-run` and live output without creating `.grift/` (explicit `report-v1` file inputs remain supported).
  - Parent folders containing multiple repositories offer interactive numbered selection on TTYs and exit 2 with concrete command examples on non-TTYs.
  - Extended `aggregate` / `named-public` payloads with bucketed `change_granularity`, `rework`, and `production_test_cochange` metrics plus optional `--observation-match` (`matches_practice`, `partial_mismatch`, `team_workflow_driven`).

## Unchanged From Previous Releases

### Fixed Revision and Public Forge Evidence

`--fetch-public` records GitHub/GitLab evidence in a provider-neutral format. Resume `PARTIAL` (exit 3) runs with `--resume-public-evidence`, and verify saved bundles offline with `--public-evidence`. Under shallow CI clones (`fetch-depth: 1`), `history_incomplete` indicates truncated history.

### contribution-v2

`report-v1` allows only the default `reference-distributions` `--purpose`; use `report-v2` for other declared purposes. Privacy profiles are `aggregate`, `named-public`, `masked`, and `raw`; doors are `local`, `controlled`, and `public-pr`.

### attest / portfolio

`grift attest` supports `ssh|cosign`. `grift portfolio` prints eligible/included counts without scoring or ranking individuals. See [usage](usage.md) for `library_context`, `outcome`, and `align --team`.
