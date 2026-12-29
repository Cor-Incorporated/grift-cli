**English** | [日本語](https://github.com/Cor-Incorporated/grift-cli/blob/main/README.md)

# grift

grift helps engineers explain their own work with evidence from git, the system that records every change to a codebase. It is a CLI, a command you run in a terminal. It shows what kind of code you have changed, how much, and how often those changes came with tests, and turns that into a summary for your résumé and material for interviews, all on your own machine. Whoever receives it can recompute it from the same record.

The numbers are never folded into one score or a ranking of people: a single target is what gets gamed, and it hides the evidence. Instead each metric comes with its counts and its position among public repositories ([ADR-0004](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/adr/ADR-0004-no-score-as-means.md)).

- The counting runs on your machine. grift uses the network only when you explicitly ask it to fetch public data or submit something (see "Data and network" below).
- Every observation is extracted deterministically against fixed thresholds without verdicts or person-typing labels, paired with its numerator/denominator counts and neutral interview confirmation viewpoints.
- No large language model is involved. The same record counted by the same version gives the same numbers on anyone's machine.

The report text is currently in Japanese; the JSON output uses English keys.

## What you can do with grift

| You want to | Command | What you get |
|---|---|---|
| Explore tendencies across your workspace interactively | `grift me` (from a parent folder) / `grift me ~/Developer` | On an interactive TTY: a concise ~15-line headline plus a `[1]–[4]` drill-down menu (zero git re-scans); on pipes/CI or with `--full`: the complete 45-line factsheet |
| Export full project comparison tables, CSV, or JSON | `grift output ~/Developer --save` / `grift output --format csv --save` | Full comparison table (including change granularity median/IQR and existing-file modification share), CSV, or `grift verify`-compatible JSON with explicit save-path feedback |
| Focus strictly on a single repository | `grift me --single` (inside a repo) | Your person-facing summary for one repository: areas worked in, test co-change, granularity, tendencies, and confirmation viewpoints |
| Hand over a record with evidence for a résumé or an interview | `grift me --save-identity me-identity.toml --format both --out me` | `me.md` to read and `me.json` to recompute |
| Check that a record you received matches the history | `grift verify` | `VERIFIED` (it matches) or `MISMATCH` (it does not) |
| Preview or submit anonymized bucketed statistics | `grift contribute --dry-run` / `grift contribute --open` | On-the-fly `tep-contribution-v2` (`aggregate`) payload with bucketed granularity, rework, and test co-change metrics plus optional `--observation-match` feedback (zero code, paths, emails, or raw counts) |
| See how a whole repository is run | `grift repo` | Work areas, pace of change, how tests are added, and the position among public repositories |
| Place a project's requirements next to a candidate's record | `grift project` and `grift align` | An item-by-item comparison (no total score, no pass/fail) |

## Why it helps

- **Back up "I can do this" on your résumé**: next to "two years of Python server-side work" you can put what was counted, how many and when, such as "28 of my 58 changes were server-side code, 2024-01 to 2025-11".
- **Prepare for interviews**: every tendency and trait hypothesis comes with a question to confirm. You can think about the likely questions in advance.
- **See how you work, which is hard to notice yourself**: tendencies such as "kept maintaining without long gaps" or "kept the docs in shape" come with the counts behind them, and with whether they are from the last year or from long ago.
- **Let the recipient check it**: they recompute from the same repository and see whether the numbers match the record, so you spend less time explaining where the numbers came from.
- **Stay on your machine**: the counting runs locally. You decide which repositories to show and whether to share at all.
- **No single score to compare**: numbers come as "how many out of how many", never folded into a score or a ranking, so the recipient sees exactly what was counted.

## Getting started: from install to your own record

This walk-through assumes you have used git and have a repository on your machine (the place where code and its change history live) that contains your own commits. Follow the steps in order and your own summary appears in the terminal.

### 1. Check what you need

Run these two commands in a terminal:

```bash
git --version
git config user.email
```

- The first should print `git version 2.…`.
- The second prints the email you commit with. grift looks for your changes by this email. If it prints nothing, add `--email` in step 3.
- You do not need Python installed: uv, in the next step, provides it. Installing without uv needs Python 3.11 or newer.

### 2. Install (or upgrade) grift

The easiest way is [uv](https://docs.astral.sh/uv/), a tool that installs Python command-line tools. If you do not have uv yet, follow [uv's installation guide](https://docs.astral.sh/uv/getting-started/installation/) first.

```bash
uv tool install grift-cli
grift --version
```

It is installed when this prints `grift 1.1.2`.

- **Upgrading from an older release (`0.9.x` or a pinned pre-release such as `1.0.0a1` / `1.0.2a1` / `1.0.2a2`)**: run `uv tool install --force --refresh grift-cli` to clear any version pin and refresh the package cache.
- Without uv, `pipx install grift-cli`, or `pip install grift-cli` inside a virtual environment, works the same.
- **`pip install grift` installs a different library.** This tool's package name is `grift-cli`.
- If your shell cannot find `grift`, run `uv tool update-shell` (or `pipx ensurepath` with pipx) and open a new terminal.

### 3. Run `grift me` (workspace folder or single repository)

```bash
# Run across all repositories inside a workspace folder (no .git needed in the parent)
cd ~/Developer
grift me

# Or pass the workspace folder explicitly
grift me ~/Developer

# Restrict strictly to one repository
cd ~/Developer/your-repo
grift me --single
```

When run inside or given a parent folder such as `~/Developer` (even when that folder itself has no `.git`), `grift me` automatically discovers git working trees underneath and aggregates every history containing your commits into one report (deduplicating clones and linked worktrees with preference for the main working tree). Running inside a repository subdirectory also resolves the repository root automatically.

First, grift shows the emails and counts it will treat as yours, and asks whether to go on (the messages are in Japanese):

```text
grift me は、次のメールで書かれた変更を、あなた（hanako-example）の変更として数えます。
  - hanako@example.com: 58 件
（中略）
続けるなら yes と入力してください:
```

If the emails and counts are yours, type `yes` and press Enter. This attaches your consent record to the run. You cannot consent on behalf of someone else ([usage norms](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/norms.md), article 4). Anything other than `yes` stops without doing anything.

- If commits under the same name use another email, grift lists that email and its count too. If they are yours, pass every one: `grift me --email a@example.com --email b@example.com`. grift tells people apart by email, so changes under an email you do not pass are not counted.
- The result is printed to your terminal. No file is written (saving is step 5).

### 4. Read the output

Your person-facing summary is printed as Markdown. Here is the top of it for a made-up person (Hanako Example) in a made-up repository `my-app`:

```markdown
| プロジェクト | 主な言語 | あなたの変更 / 全体 | 担った領域（あなた / 全体） | 期間 | テスト併修（同一コミット） | 単独テスト変更 | 変更粒度（行数/ファイル数 中央値） | 取り込み方 |
|---|---|---:|---|---|---|---|---|---|
| my-app | py | 58 / 81 | サーバー側の処理 28 / 51・テスト 23 / 23・文書 7 / 7 | 2024-01〜2025-11 | 0%（0/28 件） | 23 件 | 18 行（IQR 12） / 2 ファイル（IQR 1） | 履歴が一直線 |

### my-app で見られる傾向

- [複合観測] 長期・定期的な継続保守
  - 根拠: 2024-01〜2025-11 の 23 か月のうち 23 か月（100%）で変更、変更 58 件 / 対象期間: 2024-01-05〜2025-11-06 / 直近1年（2024-11-13〜2025-11-12）: 31/58 件（53%）
  - 統計確度: 低（n=58, n<100） / 判定条件: 変更 ≥ 20 件、期間 ≥ 12 か月、活動月比率 ≥ 50%
  - 確認観点: 長期保守の中で優先していた品質維持・リファクタリングの方針
```

The columns of the table:

| Column | Meaning |
|---|---|
| あなたの変更 / 全体 (your changes / all) | Your commits, and all commits in the repository |
| 担った領域 (areas you worked in) | Commits per place in the code (server side, frontend, tests, docs and so on). Each file counts in one place |
| テスト併修（同一コミット） (same-commit test co-change) | Share and count of production-code commits that also changed tests in the same commit (rate omitted below n=20) |
| 単独テスト変更 (test-only commits) | Commits that touched test files only (`test_only`), separating split-commit testing workflows from missing tests |
| 変更粒度（行数/ファイル数 中央値） (change granularity) | Median and IQR of lines changed and files changed per commit (omitted below n=20) |
| 取り込み方 (how changes are taken in) | How the repository took changes in over its last year: merge commits, squash through the GitHub web interface, or a straight line. The integrator observation is judged only in repositories that keep merge commits |

The "見られる傾向" (composite observations) combine two or three metrics against fixed thresholds. They are structured factsheet items without hedging prose or person-typing labels: each lists its numerator/denominator, statistical confidence (`低` for n<100, `中` for n>=100), threshold condition, and a neutral confirmation viewpoint. Items with zero supporting commits in the recent window append `（過去期間の記録 / 直近1年該当なし）`.

The summary runs from top to bottom in this order (section names are in Japanese in the output):

| Section | What it holds | How to use it |
|---|---|---|
| プロジェクトをまたいだ記録（横軸）, across projects | Only with several repositories: the number of projects, total changes and their period, the share of pooled production changes that also changed tests, and the hypotheses and tendencies across projects | Material for summing up your career |
| プロジェクトごとの関わり方（縦軸）, in each project | The table shown above | Material for "what I did in which project" |
| 確かめてほしい点, points to check | Cues of work brought in from elsewhere, such as commits with the same patch as another author's. Shown only when there is one | Check that nothing that is not yours slipped in |
| 〇〇 で見られる傾向, tendencies in a project | The tendencies of each project, with questions to confirm | Talk about how you work, with evidence |
| A section named after each project | The items in the next table, for that project | Talk about one piece of work in detail |

Each project's section holds:

| Section | What it holds | How to use it |
|---|---|---|
| この記録の使い方（本人向け）, how to use this record | Uses for looking back, résumés and interviews, and a draft summary sentence | Where to start |
| 進め方, how you work | Work areas, pace of change, how tests are added and how you took part, as sentences with counts | A draft for your résumé |
| この記録から推定される特性（仮説）, trait hypotheses | Hypotheses read from single numbers, with questions to confirm | Prepare for likely interview questions |
| この記録では見えないこと, what the record cannot show | Reviews, design, work outside git | Add the work outside the record in your own words |
| 面談で確認したいこと, questions for an interview | A list of questions | Practise for the interview |
| 数字の読み方と限界, reading the numbers | How things were counted and what moves the numbers | Avoid misreading the numbers |
| 根拠, evidence | What was counted, how many and over which period | Where the numbers on your résumé come from |
| 共有するときの条件, conditions for sharing | What was shown, and the permitted and prohibited uses | Tell the recipient the conditions of use |

The numbers are material for deciding what to talk about. A missing record does not mean missing experience, and work that never reaches git, such as design and meetings, is invisible.

### 5. Save it and share it

To attach it to a résumé or hand it over before an interview, save it to files:

```bash
grift me --save-identity me-identity.toml --format both --out me
```

| File | What it holds |
|---|---|
| `me/me.md` | The summary to read (the same as on screen) |
| `me/me.json` | The record to recompute |
| `me-identity.toml` | Your ID, a digest of your email (its SHA-256 value), and the consent record. No raw email |

The recipient gets the same repository and recomputes:

```bash
grift verify me/me.json --repo path/to/your-repo --identity me-identity.toml
```

`VERIFIED` means the numbers in the JSON match a recomputation from the record. An edited file gives `MISMATCH`. Only the JSON is checked, not the Markdown (`me.md`). For several repositories (step 6), pass the saved folder and the repositories in the order they were given: `grift verify me --identity me-identity.toml --repos A B`.

`VERIFIED` confirms that this record, counted this way, gives these numbers. It does not prove that the numbers reflect the quality of the work, or that the person wrote the commits ([what verify guarantees, and what it does not](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/verify-guarantees.md)).

### 6. Choose what to count and when

You choose which repositories, and which part of their history, to count ([ADR-0008](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/adr/ADR-0008-person-scope-and-window.md), in Japanese).

| Scope | Example | Good for |
|---|---|---|
| Whole workspace folder (auto-discovery) | `grift me` (from parent) / `grift me ~/Developer` | Talking about your career (parent folder needs no `.git`) |
| Repositories you name | `grift me ~/src/app ~/src/lib` | Showing a field or track record |
| Single repository only | `grift me --single` (or `-s`) | Talking about one piece of work in detail |
| Explicit multi-root scan | `grift me --all ~/src ~/work` | Scanning multiple workspace roots (compatibility flag) |

| Period | Option | How it counts |
|---|---|---|
| Recent share (default) | none (same as `--recent 365`) | Judges over the whole history and adds each tendency's count in the last 365 days |
| Whole history | `--window all` | Judges over the whole history and shows when the evidence happened |
| A period | `--since 2025-01-01` | Counts only changes from that day. A tendency the period is too short for is reported as undecidable |

- On an interactive terminal (TTY), `grift me` prints a concise ~15-line headline followed by a `[1]–[4]` drill-down menu (reusing the in-memory scan with zero git re-scans). Pass `--full` (or pipe/redirect stdout) to print the full 45-line factsheet directly.
- The self-review feedback checklist is off by default so terminal summaries stay compact. Pass `--feedback-sheet` (capped at 15 items) or `--feedback-all` to append it (JSON output and `grift verify` are unaffected).
- Parent-folder discovery (and `--all`) reads only the git repositories under the folders that hold your commits, and skips folders such as `node_modules`. Leave one out with `--exclude PATH`. Clones and linked worktrees of the same repository are counted once, preferring the main working tree.
- `--anonymize` (or `--hide-names`) replaces repository names, remote URLs, and author names with deterministic anonymous IDs (`repo-01`, `actor-01`, etc.).
- grift also shows cues for other people's changes that sit under your name (`--parent-repo DIR` compares with the original repository).

Details are in the [usage guide](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/usage.md).

### When something goes wrong

| What you see | What to do |
|---|---|
| `command not found` for grift | Run `uv tool update-shell` (`pipx ensurepath` with pipx) and open a new terminal |
| `このメールで書かれた変更が見つかりません` (no changes under this email) | Run `grift identity --list .` to see the emails in the repository and their counts, and pass yours with `--email` |
| `git config user.email が空です` (user.email is empty) | Pass your email: `grift me --email you@example.com` |
| `非対話の環境では、内容を確かめたうえで --yes を指定してください` (non-interactive) | You ran it where nothing can be typed, such as CI. Check the emails and counts, then add `--yes` |
| `not a git repository` | Run it inside a git repository, or pass the repository's location |
| Fewer changes than expected | A shallow clone (`git clone --depth 1`) holds only part of the history. Run `git fetch --unshallow` first |
| What `pip install grift` installed does not work | That is a different library. Install `grift-cli` |

For anything else, ask in [Issues](https://github.com/Cor-Incorporated/grift-cli/issues).

## How you might use it

### If you are an engineer looking for a project

The getting-started steps above give you your own summary. It shows the areas you have worked in, how much, and how often your changes came with tests, so you can put checkable facts next to the experience listed on your résumé. You decide which repositories to show and whether to share them at all.

### If you introduce engineers to projects

You can use a record that a candidate chose to share as material when you explain why you recommend them. Pass the numbers on together with their counts, such as "12 of 40" (a made-up figure). The [usage norms](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/norms.md) treat cutting candidates on a single number, or ranking people, as non-compliant use.

### If you are looking for engineers for a project

Run `grift project --init --out .tep/project.toml` to get an empty template, and fill in the areas and testing practices you need. `grift align` then places each candidate's record next to those requirements, item by item. It produces no total score and no pass/fail result. Use the numbers to decide what to ask in an interview.

## Reading the output

`grift repo` prints values like these for the whole repository. Each value comes with its count: how many out of how many.

- Parts changed (work surface): for each of 11 areas (tests, docs, CI, frontend, and so on), how many commits (recorded changes) touched files in that area.
- Pace of change (change rhythm): on how many days in the last 180 changes were made, and how many days passed between one change and the next. These are not working hours or speed.
- How tests are added (verification profile): the share of commits that include test files, and which kinds of tests they touch (unit, integration, and so on).
- People involved: how many commits each person made, listed in ID order rather than by count.

The JSON output (`--format json`) and the output of `grift analyze` also include:

- Origin: whose work each commit is, in 11 classes, such as commits by people listed in the identity file, by other people, by bots (automated accounts), generated files, and changes inherited from an upstream fork.
- Test co-change (`test_cochange` in JSON): of the commits that changed production code, the share that also changed tests in the same commit. For example (a made-up case), if 40 commits changed production code and 12 of them also changed tests, the report says 12 of 40.

`grift align` places a project's declared requirements next to the values counted from history, item by item. Each item is one of five outcomes: overlap, outside the declared range, zero, not observed, or not declared.

The `grift actor` Markdown (for an identity the person claimed, with a recorded consent) and the `grift project` Markdown open with plain Japanese sentences on how the work shows in the record. The `grift actor` and `grift align` Markdown also list questions to confirm in an interview. The [decision tables](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/trait-profile.md) pick them from the numbers; they never become a score or a type name. An actor report for an identity registered by an administrator, or for an actor inferred from a public repository, gets no sentences, and the output says why. Alignment questions follow the same rule: an identity the person claimed, with a recorded consent.

A value that could not be measured is never written as 0. It is written as "not observed" with a reason (`not_observed` in the output). A missing record does not mean missing experience. When the population (the total number of items counted) is below 20, the report text shows counts instead of rates.

The [metrics guide](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/metrics-guide.md) explains each number in plain language. The table that maps the terms used on griftai.org and cor-jp.com to CLI terms is in the [Japanese guide](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/metrics-guide.md#サイトの訳語と-cli-の語の対応表).

## Why we built it

When a recruiting agency or an IT staffing firm recommends an engineer for a project, most of what they have to go on is a résumé and an impression from an interview. Meanwhile, "activity" such as commit counts is easy to inflate with generative AI. Cor.Inc. built grift to pull out only the facts that can be checked in git history, together with how they were counted, and released it as open source under the MIT license.

grift's numbers can also move with changes made only for show. Some of the known ways to inflate them, such as the number of days with changes, are disclosed next to the numbers in the report.

## How grift differs from self-report assessments and résumés

A personality assessment such as MBTI gives you a type based on your answers to a questionnaire. A résumé is also written by the person it describes. Both reflect how people see themselves. (grift is not affiliated with MBTI in any way.)

grift asks no questions. It counts what is recorded in git and reports tendencies together with the counts behind them. It does not sort people into types or give them labels. Because the same point in history, the same list of people and the same grift version give the same numbers on anyone's machine, a recipient can recompute them. Getting the same number again is not proof that the number is correct, or that the work is good or better than anyone else's. Work that never reaches git, such as meetings, design discussions, or private repositories, is invisible to grift.

## TEP (Technical Evidence Pipeline)

TEP (Technical Evidence Pipeline) is the name of the method grift uses. It is a set of rules: pull checkable facts out of git history, report them with what was counted, over which period, and out of how many, and make it possible for a recipient to recompute them the same way. grift is the command that carries out these rules. No large language model (LLM) is involved in measuring.

How the numbers may be used is set out in seven [usage norms](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/norms.md). Among them: do not read a missing record as missing experience, do not cut candidates on a single number, do not profile third parties without consent, do not use it for surveillance, and do not weight several numbers into one score. Compliance with these norms is a condition of using the TEP name.

## Main commands

- `grift me`: find your own commits, record your consent when you type `yes`, and present an interactive ~15-line headline plus a `[1]–[4]` drill-down menu on a TTY (or the complete 45-line factsheet with `--full` or on pipes/CI). Supports automatic parent-folder discovery (linked worktrees excluded by default; opt in with `--include-worktrees`), explicit repositories, `-x / --exclude` comma-separated globs and `.griftignore`, `--min-commits`, `--single`, `--full`, `--detail`, `--feedback-sheet` (capped at 15 items; `--feedback-all` for all), `--anonymize`, `--verbose`, and period options.
- `grift output`: export full project comparison tables (`--style table`, default; includes change granularity median/IQR and existing-file modification / new-file addition rates), compact summaries (`--style summary`), deduplicated detail reports (`--style detail`), CSV/JSON (`--format csv|json`, `-o FILE_OR_DIR`, or `--save` for standard filenames with save-path and size confirmation), or reformat saved JSON (`--from FILE`).
- `grift contribute`: build an opt-in, anonymized `tep-contribution-v2` (`aggregate`) payload on the fly from any repository (or select interactively from a parent folder on a TTY) with bucketed granularity, rework, and test co-change metrics plus optional `--observation-match` feedback (`--dry-run` previews without writing or sending; `--open` prepares a PR branch on your fork).
- `grift help`: show the quick command guide and grouped options with examples (`grift help me`, `grift help output`, `grift help contribute`).
- `grift repo`: the record for the whole repository, with its position among public repositories.
- `grift actor ID`: the record for one person (actor). The ID is a canonical_id from the identity file, or an actor id derived from history when there is no identity file.
- `grift project`: observe how the repository is run, or read a project's declared requirements (`--requirements`). `--init --out FILE` writes an empty requirements template.
- `grift align`: place declarations and records side by side, item by item. No overall score.
- `grift verify`: recompute a saved report under the same conditions and check that it matches. The result is `VERIFIED`, `MISMATCH`, or `CANNOT_VERIFY` (could not be checked).
- `grift identity`: write an identity file, which records email digests only, never the raw addresses. `grift identity --list .` lists the emails in a repository with their counts; `grift identity --init --out .tep/identity.toml --email you@example.com` writes the file ([identity schema](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/identity-schema.md)).

To compare one person's record with a project's requirements:

```bash
grift actor candidate_001 --identity .tep/identity.toml --format both --out actor-report.json
grift project --requirements .tep/project.toml --format both --out project-out
grift align \
  --actor-report actor-report.json \
  --project-report project-out/project.json \
  --format both --out alignment-out
```

Collections of several people, the identity file, public forge fetch, signing, exit codes, and upgrading from earlier versions are covered in the [usage guide](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/usage.md).

## Data and network

grift runs on your machine and uses the network only when you ask it to, for example with `--fetch-public`, `grift update`, or `grift contribute --open`. Each of these is an explicit network path; the [usage guide](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/usage.md#operations-that-use-the-network) lists every one. This CLI has no feature that sends data to us automatically, and we will not add one to this CLI. If Cor.Inc. offers a separate application or service built on grift, that service's terms of service and privacy policy will set out how it handles data.

`grift contribute`, which submits report values for the reference distributions, runs only when you choose to. Submissions go to the public [tep-contributions](https://github.com/Cor-Incorporated/tep-contributions) repository, and with `--open` the final button is yours.

## GitHub Actions

```yaml
permissions:
  contents: read
steps:
  - uses: actions/checkout@v4
    with:
      fetch-depth: 0
      persist-credentials: false
  - uses: actions/setup-python@v5
    with:
      python-version: "3.12"
  - uses: Cor-Incorporated/grift-cli@v1.1.2
    with:
      scope: repo
      comment: false
```

The action runs `grift analyze`, writes a summary to `$GITHUB_STEP_SUMMARY`, and uploads report.md and report.json as artifacts. It never turns observed values into pass/fail results or thresholds.

- It needs the caller repository's full history and Python 3.11 or newer. A missing checkout or a shallow clone stops the run before measurement (fail-closed, exit 2). Invalid inputs also fail closed.
- Run it with `contents: read` and `comment: false`, so code from a pull request never receives a write token. The `comment: true` path is implemented, but this project's own CI runs read-only, so that path is unproven. Do not grant write permission to pull-request code until a trusted follow-up workflow exists.

## Use with Docker

Build an image from a clone of this repository and run grift without installing Python on the host. Mount the repository you want to read at `/repo`.

```bash
git clone https://github.com/Cor-Incorporated/grift-cli.git
docker build -t grift-cli grift-cli
cd /path/to/target-repo
docker run --rm -v "$PWD:/repo:ro" grift-cli repo
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/repo" grift-cli repo . --format both --out .grift
```

- Fetch the full history. A shallow clone does not stop the run, but grift counts only the commits it was given and reports `revision_completeness` as incomplete (`complete: false`)
- Do not mount a linked `git worktree`: its `.git` is a file that points outside the mount, so the container cannot read the history and stops with exit 2. Mount a regular clone
- When writing with `--out`, pass your host UID with `--user "$(id -u):$(id -g)"` (the image defaults to a non-root user with uid 1000)
- The image bundles only `git` and `openssh-client`. `gh` and `cosign` are not included, so run `contribute --open` and anything that calls cosign (`attest --sign cosign`, and `verify` or `portfolio` with a cosign trust policy) on the host

## Documentation

- [Usage guide](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/usage.md)
- [How to read reports](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/metrics-guide.md)
- [Usage norms](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/norms.md)
- [Metric validation and limits](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/validation.md): the design choices behind the numbers and their limits, and results from 117 public repositories, including the comparisons that did not separate
- [What verify guarantees, and what it does not](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/verify-guarantees.md): the scope of `grift verify`, laid out as an attack tree
- [Decision tables for tendencies and trait hypotheses](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/trait-profile.md): which numbers produce which sentence
- Output formats: [report-v1](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/report-schema.md), [export](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/export-schema.md), [identity](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/identity-schema.md); in Japanese: [report-v2](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/report-v2.md), [alignment](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/alignment-schema.md), [project](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/project-schema.md)
- [Changelog](https://github.com/Cor-Incorporated/grift-cli/blob/main/CHANGELOG.md) (in Japanese) and [1.1.2 migration notes](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/en/migration-v112.md)

Product site: [griftai.org](https://griftai.org) (Japanese).

## Contributing and support

- Questions and bug reports: [Issues](https://github.com/Cor-Incorporated/grift-cli/issues) on the public repository.
- To change the code or docs, start with [CONTRIBUTING.en.md](https://github.com/Cor-Incorporated/grift-cli/blob/main/CONTRIBUTING.en.md). The code of conduct is [CODE_OF_CONDUCT.md](https://github.com/Cor-Incorporated/grift-cli/blob/main/CODE_OF_CONDUCT.md).
- Report vulnerabilities as described in [SECURITY.md](https://github.com/Cor-Incorporated/grift-cli/blob/main/SECURITY.md), not in a public issue.
- To ask for removal of an email address in the test data (taken from public commit metadata), open an issue on the public repository. The [tep-contributions](https://github.com/Cor-Incorporated/tep-contributions) README describes a private contact channel. A proxy contact can keep your name out of it, but data already published in the corpus does not become private.

## License

MIT. See [LICENSE](https://github.com/Cor-Incorporated/grift-cli/blob/main/LICENSE).

## 日本語の概要

このページは PyPI でも表示されるため、日本語の要点をここに置いています。手順つきの全文は[日本語の README](https://github.com/Cor-Incorporated/grift-cli/blob/main/README.md) をご覧ください。

grift は、エンジニアが自分の仕事を、git に残った記録から根拠つきで説明するための CLI です。どんなコードを、どれくらい、テストで確かめながら変えてきたかを件数つきで取り出し、経歴書に添える要約と面談で話す材料を手元の PC だけで作ります。複数のプロジェクトをまとめて渡すと、プロジェクトをまたいだ記録と、プロジェクトごとの関わり方も出します。受け取った人は、同じ記録から計算し直して確かめられます。

```bash
uv tool install grift-cli
cd ~/Developer   # .git が無い親フォルダでも配下を一括分析（単一リポは grift me --single）
grift me         # 対話端末では 15 行ヘッドライン＋[1]〜[4] 掘り下げメニュー（全文一括は --full）
grift output ~/Developer --save              # 全プロジェクト比較表を保存（CSV/JSON も対応）
grift contribute ./your-repo --dry-run       # 機密を除いたバケット統計を送信前に確認
```

`grift me` は、数えるメールと件数を見せて、`yes` の入力を待ちます。自分の変更で間違いなければ `yes` と入力してください。対話端末では要点を 15 行ヘッドラインで出し、再スキャンなしで `[1]` 根拠と確認観点、`[2]` 比較表の表示／保存、`[3]` 匿名統計プレビュー＆提供、`[4]` 45 行フルファクトシートへ掘り下げられます。保存して人に渡すときは `grift me --save-identity me-identity.toml --format both --out me`、受け取った人は `grift verify me/me.json --repo REPO --identity me-identity.toml` で計算し直せます。

MBTI のような性格診断は、本人の回答からタイプを出します。grift は質問をせず、git に残った記録を数えて、傾向とその根拠の件数を出します。人をタイプに分けたり、名前を付けたりはしません（grift は MBTI と関係も提携もありません）。

手法の名前は TEP（Technical Evidence Pipeline）です。git の履歴から確かめられる事実を取り出し、数え方を添えて出し、受け取った側が同じ手順で計算し直せるようにする決まりを指します。数値の使い方は[利用規範（norms）](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/norms.md)で決めています。

- [はじめての方へ（日本語の README の手順）](https://github.com/Cor-Incorporated/grift-cli/blob/main/README.md#はじめての方へ-自分の記録を見るまで)
- [コマンドの詳しい使い方](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/usage.md)
- [レポートの読み方](https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/metrics-guide.md)
- [製品サイト griftai.org](https://griftai.org)
