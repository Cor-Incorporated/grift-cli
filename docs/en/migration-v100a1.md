# Migrating to v1.0.0a1

1.0.0a1 is the alpha of 1.0.0. Engineers can now read their own record within each project (the vertical axis) and across repositories (the horizontal axis) ([ADR-0006](../adr/ADR-0006-person-across-repositories.md), Japanese). Thresholds and wording will be revised from how people use it before 1.0.0.

## Installing

It is a pre-release, so `pip install grift-cli` and `uv tool install grift-cli` do not pick it. Name the version:

```bash
uv tool install grift-cli==1.0.0a1
# or
pip install --pre grift-cli
```

## The definition version changes

`DEFINITION_VERSION` moves from `tep-v0.9.6-2026-11-24` to `tep-v1.0.0a1-2026-12-06`.

- Reports saved with 0.9.6 or earlier give `CANNOT_VERIFY` (exit code 2) under `grift verify` of 1.0.0a1.
- To check an older report, use the CLI version it records.
- report-v2 JSON has no new fields since 0.9.6.

## New

- **`grift me`**: finds your commits, records your consent when you type `yes`, and writes your person-facing summary.
  - With several repositories it adds the record across projects and a table of how you contributed within each project.
  - The combined record is `person-v1`; `grift verify DIR --identity FILE --repos A B …` recomputes it ([usage](usage.md)).
- **Tendencies**: two or three observations combined, phrased as how the record looks ("〜のように見えます", "〜の傾向が見られます"), for example an area changed with tests, or integrating changes toward a release ([ADR-0007](../adr/ADR-0007-work-patterns.md), Japanese).
- **Scope and period**: choose this repository, the repositories you name, or every local checkout (`--all DIR...`), and the recent share (default), the whole history (`--window all`) or a period (`--since`). By default each tendency names the period of its supporting changes and how many are recent; one with no recent support reads "〜していた時期があったように見えます". Clones of one history count once. `--hide-names` hides project names ([ADR-0008](../adr/ADR-0008-person-scope-and-window.md), Japanese).
- **Cues for copied history**: your commits with the same patch as another author's commit leave the table and the tendencies and are listed under "確かめてほしい点". `--parent-repo DIR` compares with an upstream; a receiver can also use `grift verify --parent-repo`.
- **Trait hypotheses**: the summary lists hypotheses read from one number each, with the evidence, a strength, the threshold and a question that would confirm or refute it ([ADR-0005](../adr/ADR-0005-trait-hypotheses.md), Japanese).
- **Position among public repositories**: the Markdown of `grift repo` shows the decile of test co-change and corrective rework ([ADR-0004](../adr/ADR-0004-no-score-as-means.md), Japanese).

## Changed

- Bot detection covers GitLab's bot forms (`ORIGIN_DEFINITION_VERSION` = `origin-v1.2-2026-12-06`), and subject references include GitLab merge requests (`!123`; `COORDINATION_DEFINITION_VERSION` = `coordination-v1.1-2026-12-06`). On GitLab repositories, the number of people and the share of linked subjects can differ from 0.9.6.
- The table of `grift me` counts the same way as the tendencies. The integrator tendency is judged only in projects that take changes in with merge commits.
- With a consent record, the Markdown of `grift actor` is the person-facing summary alone; `--detail` appends the technical record. The JSON is unchanged.
- `grift identity --init` derives the default id from the author name recorded for the email in the history (the id the actor list of `grift repo` shows).
- Gaps shorter than a day are shown in hours or minutes instead of "0.0 日".
- Inside the checkout, `grift verify REPORT --repo .` no longer differs on `repository.name`. Up to 0.9.6 this field alone gave a MISMATCH.

## Security

- Up to 0.9.6, `grift repo --rev` and `grift verify` ran the smudge filter and `core.fsmonitor` command configured in the analysed repository's `.git/config`. 1.0.0a1 disables them when it checks a revision out.
- Up to 0.9.6, a git call that read the analysed repository could run the command set as `core.fsmonitor` in its configuration. 1.0.0a1 turns off fsmonitor, hooks and signature checks in every git call that reads a repository.
- If you stay on 0.9.6, run `grift verify` on a repository you cloned yourself with `git clone`, not on one received with its `.git` directory.

## Unchanged since 0.9.6

### Pinned revision and public forge evidence

`--fetch-public` records GitHub and GitLab public history in a provider-neutral form. On PARTIAL (exit 3), resume with `--resume-public-evidence` and verify saved evidence with `--public-evidence`. When CI uses `fetch-depth: 1`, only the fetched history is measured; if the output shows `history_incomplete`, fetch the full history and compare again.

### contribution-v2

report-v1 accepts only the default `--purpose reference-distributions`; use report-v2 for other purposes. A report-v1 run with `outcome-linkage` exits 2 before writing a contribution or opening a pull request. contribution-v2 offers the information levels aggregate / named-public / masked / raw and the destinations local / controlled / public-pr. Review the output before sharing.

### attest / portfolio

`grift attest` signs with `ssh|cosign`. On receipt, check the signature, the report hash and the repository recomputation separately. `grift portfolio` prints eligible and included counts and never builds a score or rank from an individual's email/handle. See the [usage guide](usage.md) for `library_context`, `outcome` and `align --team`.

## For contributors

- R01 and R02, whose source repositories no longer exist, left the offline scenario registry (`evidence/v060/scenarios`); it closes four scenarios.
- `RELEASE_VERSION_PATTERN` (X.Y.Z with an optional aN, bN or rcN) is the release form; the publish.yml tag checks use the same form.
