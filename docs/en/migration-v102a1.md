# v1.0.2a1 Migration

1.0.2a1 is a pre-release of the 1.0.0 line. It replaces conversational hedging with a structured factsheet layout, adds `--anonymize` and JSON-aligned `--disclosure-level` filtering, introduces `grift contribute --dry-run`, adds deterministic `change_granularity` statistics, and provides `grift me --feedback-sheet` for Blind Pilot studies.

## Installation

```bash
uv tool install grift-cli==1.0.2a1
# or
pip install --pre grift-cli
```

## Definition Version Change

`DEFINITION_VERSION` changed from `tep-v1.0.0a1-2026-12-06` to `tep-v1.0.2a1-2026-12-22`.

- Reports saved with 1.0.0a1 or earlier return `CANNOT_VERIFY` (exit code 2) under 1.0.2a1 `grift verify`.
- Verify older reports with the CLI version that produced them.
- `report-v2` adds `change_granularity`, `provenance.anonymized`, and `display_status = "anonymized"`.

## What's New

- **Structured factsheet output**: Work tendencies (5), single-observation trait hypotheses (10), and cross-repository hypotheses (3) use objective observation labels (`[複合観測]` / `[単一観測]` / `[横断観測]`) paired with numerator/denominator, period, recent-window counts, statistical confidence (`n<100` / `n>=100`), fixed thresholds, and neutral confirmation viewpoints. Person-typing labels are never emitted (ADR-0002 / ADR-0007 / ADR-0008).
- **`grift me` table clarity**: Shows both same-commit test co-change (`cochanged / population`, rate suppressed below n=20) and standalone test-only commits (`test_only`), plus a standard notice when `linear` or `squash_on_forge` histories make merge integration unobservable.
- **`--anonymize` & JSON-aligned `--disclosure-level`**: Under `--anonymize`, both Markdown and JSON replace repository names, remote URLs, local paths, and author display names with deterministic digest-sorted IDs (`repo-01`, `actor-01`, ...) and mask unlisted/private dependency names to counts (`masked_unlisted_count`). Under `--disclosure-level minimal|standard`, withheld observation groups are replaced in JSON with `not_observed` (`withheld_by_disclosure_level`), and `grift verify` recomputes under the recorded conditions.
- **`grift contribute --dry-run`**: Prints the full contribution payload and a 5-item privacy verification checklist (no code body, file paths, raw emails, real repo names, or real actor names) without writing or transmitting anything.
- **`change_granularity` statistics**: Deterministic median and IQR (inclusive R-7 method, suppressed below n=20) of `lines_changed` and `files_changed`, plus explicit non-exclusive `file_change_mode` commit counts (`new_file_commits`, `modify_existing_commits`, `mixed_commits`, `denominator`) from existing `git log --numstat` / `--name-status` without reading file contents.
- **`grift me --feedback-sheet`**: Appends a structured Blind Pilot self-review checklist to Markdown output only (never written to JSON).

## Unchanged From Previous Releases

### Fixed Revision and Public Forge Evidence

`--fetch-public` records GitHub/GitLab evidence in a provider-neutral format. Resume `PARTIAL` (exit 3) runs with `--resume-public-evidence`, and verify saved bundles offline with `--public-evidence`. Under shallow CI clones (`fetch-depth: 1`), `history_incomplete` indicates truncated history.

### contribution-v2

`report-v1` allows only the default `reference-distributions` `--purpose`; use `report-v2` for other declared purposes. Privacy profiles are `aggregate`, `named-public`, `masked`, and `raw`; doors are `local`, `controlled`, and `public-pr`.

### attest / portfolio

`grift attest` supports `ssh|cosign`. `grift portfolio` prints eligible/included counts without scoring or ranking individuals. See [usage](usage.md) for `library_context`, `outcome`, and `align --team`.
