# v1.0.3 Migration

1.0.3 is a patch release on top of 1.0.2 that fixes real-world workspace discovery failures (promisor/partial clones, nested `.worktrees`, verbose deduplication logs) and dramatically speeds up dependency manifest collection on large monorepos.

## Upgrading

```bash
uv tool install --force --refresh grift-cli
grift --version   # grift 1.0.3
```

## Definition Version Change

- `DEFINITION_VERSION`: `tep-v1.0.2-2026-12-24` → `tep-v1.0.3-2026-12-25`
- `VERIFICATION_DEFINITION_VERSION`: `verification-v1.1-2026-12-22` (unchanged from `1.0.2`)

- Reports saved with `1.0.2` or earlier return `CANNOT_VERIFY` (exit code 2) under `1.0.3` `grift verify`.
- Verify older reports with the CLI version that produced them.

## What Changed (1.0.2 → 1.0.3)

- **Promisor/partial-clone resilience**: History deduplication now prefers complete clones over promisor/partial clones, main working trees over linked worktrees, and normal paths over dot-prefixed scratch directories. Standalone partial clones or unreadable repositories encountered during workspace auto-discovery are skipped safely with an explicit stderr notice instead of aborting the whole run (`grift verify` remains strict).
- **Skip nested `.worktrees` and summarize duplicate notices**: `find_checkouts` no longer descends into `.worktrees` inside an already-discovered git checkout (while still discovering worktrees if a `.worktrees` directory itself is passed as the root). Duplicate-history notices with more than 5 extra checkouts are summarized concisely.
- **Clean project naming**: Project names are assigned after history deduplication so discarded hidden copies cannot steal the base project name.
- **Batched manifest reading (`git cat-file --batch`)**: `collect_dependency_introductions` now reads manifest blobs in a single `git cat-file --batch` invocation instead of spawning `git show` per manifest per commit, cutting analysis time on 20k-commit monorepos from 15+ minutes to ~1 minute with identical results.

## Unchanged From Previous Releases

### Fixed Revision and Public Forge Evidence

`--fetch-public` records GitHub/GitLab evidence in a provider-neutral format. Resume `PARTIAL` (exit 3) runs with `--resume-public-evidence`, and verify saved bundles offline with `--public-evidence`. Under shallow CI clones (`fetch-depth: 1`), `history_incomplete` indicates truncated history.

### contribution-v2

`report-v1` allows only the default `reference-distributions` `--purpose`; use `report-v2` for other declared purposes. Privacy profiles are `aggregate`, `named-public`, `masked`, and `raw`; doors are `local`, `controlled`, and `public-pr`.

### attest / portfolio

`grift attest` supports `ssh|cosign`. `grift portfolio` prints eligible/included counts without scoring or ranking individuals. See [usage](usage.md) for `library_context`, `outcome`, and `align --team`.
