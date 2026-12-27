# v1.1.1 Migration

1.1.1 refines the default one-screen `grift me` summary (40–60 lines) into a high-density, self-contained factsheet while fixing same-root checkout selection, reducing stderr noise across large workspaces, adding an exact exclusion funnel without bot misattribution, and linking the public TEP norms URL everywhere. All `report-v2` / `person-v1` JSON schemas and `grift verify` recomputation contracts remain intact.

## Upgrading

```bash
uv tool install --force --refresh grift-cli
grift --version   # grift 1.1.1
```

## Definition Version Change

- `DEFINITION_VERSION`: `tep-v1.1.0-2026-12-26` → `tep-v1.1.1-2026-12-26`
- `VERIFICATION_DEFINITION_VERSION`: `verification-v1.1-2026-12-22` (unchanged from `1.1.0`)

- Reports saved with `1.1.0` or earlier return `CANNOT_VERIFY` (exit code 2) under `1.1.1` `grift verify`.
- Verify older reports with the CLI version that produced them.

## What Changed (1.1.0 → 1.1.1)

- **Deterministic latest-commit selection for same-root checkouts**:
  - When multiple checkouts share a root commit, safety guards (complete clone > promisor partial clone, non-hidden path > hidden directory) come first, followed by newest author commit timestamp (or HEAD) → highest reachable commit count → shallowest path depth → lexicographical path order.
  - Duplicate-history notices disambiguate colliding basenames using relative paths from their common parent or discovery root.
- **Quieter multi-repository scanning with `--verbose` and default hidden-directory skipping**:
  - Parent-folder auto-discovery skips dot-prefixed hidden subdirectories (`.dsh_work`, `.cor-*`, `.cache`, etc.) by default unless explicitly passed as a target path (`.git` detection is unaffected).
  - Pre-consent disclosure compacts lists of more than 10 repositories to the 5 largest plus a summary line (pass `--verbose` for the full list).
  - Analysis progress overwrites a single stderr line on interactive TTYs unless `--verbose` is given.
- **Exact exclusion funnel under the summary header**:
  - Reports `detected commits → net personal changes` with only the non-zero exclusion buckets (`merge`, `generated/vendor`, `fork/template`, `bot`, `cross-repo duplicate patches`, `outside window`, `empty / no-file commits`, `shallow clones`). Zero-count buckets (especially `bot`) are never shown.
- **High-density 4-section 1-page factsheet for `grift me` (40–60 lines)**:
  - **1. Overview & style**: leading languages and 3 work areas, pooled same-commit test co-change rate + standalone test commits, repo-level public corpus benchmark (`v2026.11`, 68 measured of 117 repos: overall median 14%, IQR 5–28%; Group A public OSS with verification culture, n=18, median 24%), and deduplicated pooled commit granularity (median/IQR lines & files), existing-file modify / new-file create shares, and neutral 21-day fix-update / path re-edit rates.
  - **2. Matched behavioral observations (fixed thresholds)**: up to 6 entries in 2-line format with exact numerator/denominator evidence aligned to the factsheet population, statistical confidence, recency, and fixed thresholds (including `[単一観測]` for single-repository runs and matching project counts for multi-project long tenure).
  - **3. Major projects table (7 compact columns)**: `Repository | Language | Net changes (span) | Main areas (2) | Test co-change (+standalone) | Median granularity / Modify share | History style`.
  - **4. Discussion / self-review viewpoints**: 2–3 deduplicated confirmation viewpoints tied to the matched observations.
- **Public URL for TEP norms**:
  - Replaced local `docs/norms.md` references in CLI output, help text, and `usage_terms.norms_ref` with `https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/norms.md`.

## Unchanged From Previous Releases

### Fixed Revision and Public Forge Evidence

`--fetch-public` records GitHub/GitLab evidence in a provider-neutral format. Resume `PARTIAL` (exit 3) runs with `--resume-public-evidence`, and verify saved bundles offline with `--public-evidence`. Under shallow CI clones (`fetch-depth: 1`), `history_incomplete` indicates truncated history.

### contribution-v2

`report-v1` allows only the default `reference-distributions` `--purpose`; use `report-v2` for other declared purposes. Privacy profiles are `aggregate`, `named-public`, `masked`, and `raw`; doors are `local`, `controlled`, and `public-pr`.

### attest / portfolio

`grift attest` supports `ssh|cosign`. `grift portfolio` prints eligible/included counts without scoring or ranking individuals. See [usage](usage.md) for `library_context`, `outcome`, and `align --team`.
