# report.json schema (report-v1) — frozen 2026-08-22

Japanese original: [report-schema.md](../report-schema.md). In case of any
discrepancy, the Japanese original is authoritative; field tables below are
mirrored verbatim.

- Constant: `tep_core.version.REPORT_SCHEMA_VERSION = "report-v1"`
- Validator: `tep_core.schema.validate_report(report, subset=False) -> list[str]`
  (pure standard library; empty list = valid)
- History (F-P10-2): v0.5.0 emitted `schema_version: "tep-report-v1"`; renamed
  to `report-v1` immediately before the freeze (identifier change only).
  **Consumers must accept only `report-v1` from v0.5.1 onward**

## Stability promise

While report-v1 lives, **additions only**. Renaming, removing, or changing the
meaning of an existing field requires report-v2. The validator does not reject
unknown keys (additive compatibility); consumers must ignore unknown keys.

## Observation encoding

| kind | Shape | Meaning |
|---|---|---|
| `observed` | `{"kind": "observed", "value": <num>, "unit": "<unit>", "sample_size": <int>=optional}` | Observed. **0 is a legal observed value** |
| `not_observed` | `{"kind": "not_observed", "reason": "<snake_case>"}` | Cannot be observed. Reason codes are an open set |

`insufficient_population` (population < 20) suppresses rate narration
(`narrate_rate: false`) and deciles; raw counts may be shown.

## Top-level structure

`schema_version` · `provenance` (tool/method/version/definition versions/
`analysis_scope`/`analyzed_commit_sha`/`analyzed_at`) · `repository` ·
`identity` · `lineage` · `origin` (11 classes) · `attribution` · `activity` ·
`core_activity_period` · `test_frameworks` · `test_cochange` · `rework` ·
`survival` · `context_profile` · `interpretation`.

`analysis_scope`: `tenant` (identity-matched evidence) or `repo` (all human
commits; the only scope that may consult reference distributions).
See the Japanese original for full per-field tables, the context_profile
(lifecycle-v2) section, and the exit-code/stdout contract.

## report-v2 extensions (v1.0.2a2)

- **`verification_profile.production_test_cochange`** (`VERIFICATION_DEFINITION_VERSION = "verification-v1.1-2026-12-22"`): Uses the single-source path classifier (`paths.classify_commit_test_role`) shared with `cochange.py` and `timeline.py` to record same-commit test co-change on production commits (`cochanged / population`) alongside standalone test commits (`test_only`, including doc/config + test commits with no production code). Returns `not_observed` (`insufficient_population` / `no_production_commits`) while preserving integer counts when `population < 20`. Existing `test_touch_share` and `test_only_commit_count` remain for backwards compatibility.

## report-v2 extensions (v1.0.2a1)

`report-v2` (JSON Schema: `src/tep_core/schemas/v060-contracts.schema.json`) adds the following deterministic fields and sanitization rules:

- **`change_granularity`** (`GRANULARITY_DEFINITION_VERSION = "change-granularity-v1-2026-12-22"`): Computed from `git log --numstat` / `--name-status` without reading file contents.
  - `lines_changed` and `files_changed`: Quartiles (`q1`, `median`, `q3`) use inclusive linear interpolation (**R-7** method, $h = p(n-1)$) with `iqr = q3 - q1`. Suppressed to `{"kind": "not_observed", "reason": "insufficient_population"}` when `population < 20`.
  - `file_change_mode`: Counts `denominator`, `new_file_commits`, `modify_existing_commits`, and `mixed_commits`. Counting is **non-exclusive**: commits that both add a new file (`A`) and modify/rename/delete an existing file are counted in both `new_file_commits` and `modify_existing_commits`, and their overlap is reported explicitly in `mixed_commits`.
- **`--disclosure-level` JSON alignment**: Under `minimal` or `standard`, withheld observation nodes are replaced in-place with `{"kind": "not_observed", "reason": "withheld_by_disclosure_level", ...}` (required keys are preserved). `usage_terms.json_retains_all_observations` is `true` only for `full` and `false` for `minimal`/`standard`. `grift verify` recomputes under the recorded `disclosure_level`.
- **`--anonymize` contract**: Sets `provenance.anonymized = true` (and `scope.anonymized = true` for `person-v1`), replaces repository names/remotes with `repo-01`..`repo-NN`, sorts actors by **SHA-256 digest** of their original ID before assigning `actor-01`..`actor-NN` (`display_status = "anonymized"`) so original alphabetical order cannot be inferred, and masks unlisted/private dependency package names into `masked_unlisted_count`. Compatible with `grift verify`.
