# v1.0.2a2 Migration

1.0.2a2 is a pre-release of the 1.0.0 line. It fixes the definition and numeric mismatch between the vertical summary table (`grift me`) and the prose/evidence table and single-observation trait hypotheses (`trait_profile`, `trait_evidence`, `trait_hypotheses`) for same-commit test co-change rates.

## Installation

```bash
uv tool install grift-cli==1.0.2a2
# or
pip install --pre grift-cli
```

## Definition Version Change

- `DEFINITION_VERSION`: `tep-v1.0.2a1-2026-12-22` → `tep-v1.0.2a2-2026-12-22`
- `VERIFICATION_DEFINITION_VERSION`: `verification-v1-2026-08-29` → `verification-v1.1-2026-12-22`

- Reports saved with 1.0.2a1 or earlier return `CANNOT_VERIFY` (exit code 2) under 1.0.2a2 `grift verify`.
- Verify older reports with the CLI version that produced them.
- `report-v2` adds `verification_profile.production_test_cochange` while keeping existing `test_touch_share` and `test_only_commit_count` fields for backwards compatibility.

## What Changed

- **Unified per-commit classification across modules**: `paths.classify_commit_test_role` is now the single source of truth shared by `cochange.py`, `verification_profile.py`, and `timeline.py`, ensuring exact agreement on `production_commits`, `cochanged_commits`, `test_only_commits` (including doc/config + test commits with no production code), and `test_touching_commits`.
- **Consistent denominator for single-observation test hypotheses**: `tests_with_changes` (≥ 30%) and `tests_apart` (≤ 5%) now evaluate `production_test_cochange` (`cochanged / production_commits`, population `production_commits >= 20`) instead of `test_touch_share` (`test_touch / all_commits`). Histories that commit tests separately from production code (e.g., 0/28 co-changed and 23 standalone test commits) no longer misfire `≥ 30%`; instead, they fire `≤ 5%` with evidence matching the vertical table (`0/28 (0%) / standalone test commits: 23`).
- **`fix_with_test_pairing` population key alignment**: Observed `fix_with_test_pairing` nodes now emit `population` alongside `sample_size`, and `trait_hypotheses` reads both, fixing real-report evaluation of `fix_with_tests`.
- **Clear separation in prose and evidence table**: Removed the misleading wording that counted standalone test commits as co-changed in the same commit. Prose and the evidence table now clearly distinguish same-commit test co-change on production commits (rate shown when `production >= 20`, counts only below 20 per ADR-0007), standalone test commits (`test_only`), and the reference count of all commits touching test files.

## Unchanged From Previous Releases

### Fixed Revision and Public Forge Evidence

`--fetch-public` records GitHub/GitLab evidence in a provider-neutral format. Resume `PARTIAL` (exit 3) runs with `--resume-public-evidence`, and verify saved bundles offline with `--public-evidence`. Under shallow CI clones (`fetch-depth: 1`), `history_incomplete` indicates truncated history.

### contribution-v2

`report-v1` allows only the default `reference-distributions` `--purpose`; use `report-v2` for other declared purposes. Privacy profiles are `aggregate`, `named-public`, `masked`, and `raw`; doors are `local`, `controlled`, and `public-pr`.

### attest / portfolio

`grift attest` supports `ssh|cosign`. `grift portfolio` prints eligible/included counts without scoring or ranking individuals. See [usage](usage.md) for `library_context`, `outcome`, and `align --team`.
