"""v1.1.1 tests: same-root latest selection, verbose/compact disclosure, exact funnel
without bot misattribution, 4-section 1-page factsheet, 7-column compact table,
pooled cross-repo aggregation, repo-level corpus reference note, forbidden-vocab gate,
and public NORMS_URL links."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from git_fixture import commit, git, init_repo
from tep_cli.__main__ import main
from tep_cli.me_cmd import disclosure
from tep_cli.me_select import select_repositories
from tep_core.checkouts import find_checkouts
from tep_core.person import _cross_basis, build_person
from tep_core.person_render import render_person_summary, render_person_table
from tep_core.usage_terms import NORMS_URL

COMPARISON_WORDS = (
    "上位",
    "下位",
    "平均",
    "ほかの人より",
    "他の人より",
    "順位",
    "十分位",
    "パーセンタイル",
    "偏差",
    "参照分布",
)
TYPE_WORDS = ("タイプ", "型の", "系エンジニア", "人物像", "まとめると", "総合")
NORMATIVE_WORDS = (
    "良い",
    "悪い",
    "優れ",
    "劣る",
    "健全",
    "理想",
    "優秀",
    "優劣",
    "質が高",
    "質が低",
)

EMAIL = "alice@example.com"
OTHER = "bob@example.com"


def _assert_no_forbidden_vocab(text: str) -> None:
    for word in (*COMPARISON_WORDS, *TYPE_WORDS, *NORMATIVE_WORDS):
        assert word not in text, f"forbidden word {word!r} found in:\n{text}"
    assert "`docs/norms.md`" not in text
    assert "（docs/norms.md" not in text


def _make_rich_repo(
    path: Path,
    *,
    prod_count: int,
    cochange_count: int,
    test_only_count: int = 0,
    email: str = EMAIL,
    start_month: int = 1,
) -> Path:
    repo = init_repo(path)
    # Initial file unique per repo so root commit SHAs differ across distinct test repos
    commit(
        repo,
        email=email,
        name="Alice",
        date=f"2026-{start_month:02d}-01",
        message=f"feat({path.name}): bootstrap service",
        filename="src/service.py",
        content=f"REPO = {path.name!r}\nBASE = 0\n",
    )
    for idx in range(1, prod_count):
        month = start_month + (idx // 25)
        day = (idx % 25) + 1
        d = f"2026-{month:02d}-{day:02d}"
        if idx <= cochange_count:
            (repo / "src").mkdir(parents=True, exist_ok=True)
            (repo / "tests").mkdir(parents=True, exist_ok=True)
            (repo / "src" / "service.py").write_text(
                f"REPO = {path.name!r}\nBASE = {idx}\n", encoding="utf-8"
            )
            (repo / "tests" / "test_service.py").write_text(
                f"def test_{path.name.replace('-', '_')}_{idx}(): assert {idx} == {idx}\n",
                encoding="utf-8",
            )
            git(repo, "add", "src/service.py", "tests/test_service.py")
            env = {
                "GIT_AUTHOR_NAME": "Alice",
                "GIT_AUTHOR_EMAIL": email,
                "GIT_COMMITTER_NAME": "Alice",
                "GIT_COMMITTER_EMAIL": email,
                "GIT_AUTHOR_DATE": f"{d}T12:00:00+0000",
                "GIT_COMMITTER_DATE": f"{d}T12:00:00+0000",
            }
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "commit",
                    "-m",
                    f"feat({path.name}): change {idx} with test",
                ],
                check=True,
                capture_output=True,
                text=True,
                env={**subprocess.os.environ, **env},
            )
        else:
            commit(
                repo,
                email=email,
                name="Alice",
                date=d,
                message=f"feat({path.name}): change {idx}",
                filename="src/service.py",
                content=f"REPO = {path.name!r}\nBASE = {idx}\n",
            )
    for idx in range(test_only_count):
        commit(
            repo,
            email=email,
            name="Alice",
            date=f"2026-{start_month + 2:02d}-{(idx % 20) + 1:02d}",
            message=f"test({path.name}): standalone test {idx}",
            filename="tests/test_extra.py",
            content=f"def test_{path.name.replace('-', '_')}_extra_{idx}(): assert True\n",
        )
    return repo


# --- Requirement 1: same-root latest commit selection & collision labels ---


def test_same_root_prefers_latest_commit_and_disambiguates_basename(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workspace = tmp_path / "dev"
    old_repo = init_repo(workspace / "team-a" / "app")
    commit(
        old_repo,
        email=EMAIL,
        name="Alice",
        date="2026-01-05",
        message="feat: root",
        filename="src/main.py",
        content="x = 1\n",
    )
    # Clone into a sibling parent with the same basename and add a newer commit
    new_parent = workspace / "team-b"
    new_parent.mkdir(parents=True, exist_ok=True)
    new_repo = new_parent / "app"
    subprocess.run(
        ["git", "clone", str(old_repo), str(new_repo)],
        check=True,
        capture_output=True,
        text=True,
    )
    commit(
        new_repo,
        email=EMAIL,
        name="Alice",
        date="2026-06-15",
        message="feat: newer work",
        filename="src/main.py",
        content="x = 2\n",
    )

    from argparse import Namespace

    args = Namespace(
        repos=[workspace],
        all_dirs=None,
        single=False,
        exclude=None,
        exclude_file=None,
        include_worktrees=False,
        min_commits=None,
        emails=[EMAIL],
        verbose=False,
    )
    repos, _names, _counted, _found, _emails, _discovered, _skipped = select_repositories(
        args, read_emails=lambda _a, _r: [EMAIL]
    )
    err = capsys.readouterr().err
    assert [r.resolve() for r in repos] == [new_repo.resolve()]
    assert "team-b/app" in err
    assert "team-a/app" in err


def test_same_root_dedup_message_compacts_without_verbose(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workspace = tmp_path / "dev"
    # Create 6 distinct same-root collision groups so default mode compacts (>5 groups) after 3.
    for g in range(6):
        base = init_repo(workspace / f"grp-{g}-old")
        commit(
            base,
            email=EMAIL,
            name="Alice",
            date=f"2026-01-0{g + 1}",
            message=f"feat: root {g}",
            filename=f"src/g{g}.py",
            content=f"g = {g}\n",
        )
        dst = workspace / f"grp-{g}-new"
        subprocess.run(["git", "clone", str(base), str(dst)], check=True, capture_output=True)
        commit(
            dst,
            email=EMAIL,
            name="Alice",
            date=f"2026-05-0{g + 1}",
            message=f"feat: latest {g}",
            filename=f"src/g{g}.py",
            content=f"g = {g + 100}\n",
        )

    from argparse import Namespace

    for verbose in (False, True):
        args = Namespace(
            repos=[workspace],
            all_dirs=None,
            single=False,
            exclude=None,
            exclude_file=None,
            include_worktrees=False,
            min_commits=None,
            emails=[EMAIL],
            verbose=verbose,
        )
        select_repositories(args, read_emails=lambda _a, _r: [EMAIL])
        err = capsys.readouterr().err
        if not verbose:
            assert "ほか 3 組の重複履歴を統合しました" in err
            assert "--verbose" in err
        else:
            assert "ほか 3 組の重複履歴を統合しました" not in err
            assert "grp-5-new" in err


# --- Requirement 2: disclosure compaction & NORMS_URL ---


def test_disclosure_compacts_over_ten_repos_and_uses_norms_url() -> None:
    counted = [(f"proj-{i:02d}: {EMAIL}", (i + 1) * 10) for i in range(12)]
    compact = disclosure("alice", counted, verbose=False)
    assert "ほか 7 件" in compact
    assert "--verbose" in compact
    assert NORMS_URL in compact
    _assert_no_forbidden_vocab(compact)

    full = disclosure("alice", counted, verbose=True)
    assert "ほか 7 件" not in full
    assert "proj-00" in full
    assert "proj-11" in full
    assert NORMS_URL in full


# --- Requirement 3 + Guideline #2: exact funnel, zero bot misattribution, verify compat ---


def test_funnel_exact_exclusion_counts_without_bot_misattribution_and_verify(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workspace = tmp_path / "dev"
    repo_a = _make_rich_repo(workspace / "alpha", prod_count=6, cochange_count=2)
    # Add a merge commit authored by Alice
    git(repo_a, "checkout", "-b", "topic")
    commit(
        repo_a,
        email=EMAIL,
        name="Alice",
        date="2026-02-01",
        message="feat: topic change",
        filename="src/topic.py",
        content="t = 1\n",
    )
    git(repo_a, "checkout", "main")
    env = {
        **subprocess.os.environ,
        "GIT_AUTHOR_NAME": "Alice",
        "GIT_AUTHOR_EMAIL": EMAIL,
        "GIT_COMMITTER_NAME": "Alice",
        "GIT_COMMITTER_EMAIL": EMAIL,
        "GIT_AUTHOR_DATE": "2026-02-02T12:00:00+0000",
        "GIT_COMMITTER_DATE": "2026-02-02T12:00:00+0000",
    }
    subprocess.run(
        ["git", "-C", str(repo_a), "merge", "--no-ff", "topic", "-m", "Merge branch 'topic'"],
        check=True,
        capture_output=True,
        env=env,
    )
    # Add an empty commit (--allow-empty) authored by Alice
    subprocess.run(
        ["git", "-C", str(repo_a), "commit", "--allow-empty", "-m", "chore: empty trigger"],
        check=True,
        capture_output=True,
        env=env,
    )

    out_dir = tmp_path / "out"
    id_file = tmp_path / "id.toml"
    code = main(
        [
            "me",
            str(repo_a),
            "--email",
            EMAIL,
            "--yes",
            "--save-identity",
            str(id_file),
            "--format",
            "both",
            "--out",
            str(out_dir),
        ]
    )
    assert code == 0, capsys.readouterr().err
    capsys.readouterr()

    md = (out_dir / "me.md").read_text(encoding="utf-8")
    assert "集計内訳:" in md
    assert "merge 1 件" in md
    assert "ファイル変更なし等 1 件" in md
    # Must NEVER falsely label non-bot exclusions as bot or vendor
    assert "bot " not in md
    assert "生成物・vendor" not in md
    assert "fork・テンプレート由来" not in md
    _assert_no_forbidden_vocab(md)

    # Multi-repo person-v1 JSON must preserve exact funnel identity and pass `grift verify`
    repo_b = _make_rich_repo(workspace / "beta", prod_count=4, cochange_count=1)
    out_multi = tmp_path / "out-multi"
    id_multi = tmp_path / "id-multi.toml"
    code2 = main(
        [
            "me",
            str(workspace),
            "--email",
            EMAIL,
            "--yes",
            "--save-identity",
            str(id_multi),
            "--format",
            "both",
            "--out",
            str(out_multi),
        ]
    )
    assert code2 == 0
    capsys.readouterr()
    person = json.loads((out_multi / "me.json").read_text(encoding="utf-8"))
    f = person["funnel"]
    assert f["raw_commits"] == (
        f["net_commits"]
        + f["merge_commits"]
        + f["dup_patches"]
        + f["fork_or_template"]
        + f["bot_commits"]
        + f["vendor_generated"]
        + f["out_of_window"]
        + f["empty_no_files"]
        + f["shallow_excluded"]
    )
    assert f["bot_commits"] == 0
    assert f["merge_commits"] == 1
    assert f["empty_no_files"] == 1

    vcode = main(
        [
            "verify",
            str(out_multi),
            "--identity",
            str(id_multi),
            "--repos",
            str(repo_a),
            str(repo_b),
        ]
    )
    vout = capsys.readouterr().out
    assert vcode == 0 and vout.startswith("VERIFIED"), vout


# --- Requirement 4 + Guidelines #1, #3, #4: 4-section factsheet, 7-col table, pooled stats ---


def test_single_repo_factsheet_shows_single_hypotheses_corpus_note_and_line_budget(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _make_rich_repo(
        tmp_path / "single-app",
        prod_count=26,
        cochange_count=12,
        test_only_count=4,
    )
    code = main(["me", str(repo), "--email", EMAIL, "--yes"])
    assert code == 0
    out = capsys.readouterr().out
    lines = out.splitlines()

    assert len(lines) <= 65, f"expected <=65 lines, got {len(lines)}:\n{out}"
    assert "## 1. 開発実績・スタイルの要約" in out
    assert "## 2. 条件合致した行動特性（固定閾値による機械抽出）" in out
    assert "## 3. 対象プロジェクト一覧" in out
    assert "## 4. 面談・自己振り返りでの確認観点" in out
    # Single-repo hypotheses surfaced directly on the 1-page summary
    assert "[単一観測]" in out
    assert "根拠:" in out and "確度:" in out and "基準:" in out
    # Repo-level public corpus benchmark (v2026.11, 117 repos, n=68, Group A n=18 median 24%)
    assert "repo単位" in out
    assert "117件中計測対象68件" in out
    assert "全体中央値 14%（四分位範囲 5〜28%）" in out
    assert "検証文化のある公開OSS群（A群, n=18）中央値 24%" in out
    # 7-column compact table header
    assert (
        "| リポジトリ | 言語 | 実変更(期間) | 主要領域(2区分) | テスト併修(+単独) | 粒度中央値 / 既存改修 | 履歴構造 |"
        in out
    )
    assert NORMS_URL in out
    _assert_no_forbidden_vocab(out)


def test_multi_repo_uses_pooled_aggregation_not_simple_average(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workspace = tmp_path / "pooled-ws"
    # Repo A: 60 production commits, 48 with tests (80%)
    # Repo B: 20 production commits, 0 with tests (0%)
    # Simple repo average = 40%, true pooled rate = 48 / 80 = 60%
    _make_rich_repo(workspace / "repo-a", prod_count=60, cochange_count=48, test_only_count=3)
    _make_rich_repo(workspace / "repo-b", prod_count=20, cochange_count=0, test_only_count=1)

    out_dir = tmp_path / "out"
    code = main(
        [
            "me",
            str(workspace),
            "--email",
            EMAIL,
            "--yes",
            "--format",
            "both",
            "--out",
            str(out_dir),
        ]
    )
    assert code == 0, capsys.readouterr().err
    capsys.readouterr()

    md = (out_dir / "me.md").read_text(encoding="utf-8")
    assert "同一コミット併修 60%（48/80 件）・単独テスト 4 件" in md
    assert "同一コミット併修 40%" not in md
    assert len(md.splitlines()) <= 65
    _assert_no_forbidden_vocab(md)

    # Also verify `render_person_table` obeys forbidden vocab and NORMS_URL
    person = json.loads((out_dir / "me.json").read_text(encoding="utf-8"))
    table_md = render_person_table("alice", person)
    assert NORMS_URL in table_md
    _assert_no_forbidden_vocab(table_md)

    # And `render_person_summary` works identically from saved JSON (`--from`)
    summary_from_json = render_person_summary("alice", person)
    assert "同一コミット併修 60%（48/80 件）・単独テスト 4 件" in summary_from_json
    _assert_no_forbidden_vocab(summary_from_json)


# --- Post-review fixes: single-repo denominator parity, dup rework exclusion, neutral label,
#     hidden-dir default skip, and multi-project long_tenure count ---


def test_single_repo_denominators_align_and_neutral_rework_label_used(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = init_repo(tmp_path / "parity-app")
    # Bootstrap 1 backend file, 1 doc file, 1 test file so subsequent commits modify existing files.
    commit(
        repo,
        email=EMAIL,
        name="Alice",
        date="2026-01-01",
        message="feat: init backend",
        filename="src/app.py",
        content="v = 0\n",
    )
    commit(
        repo,
        email=EMAIL,
        name="Alice",
        date="2026-01-02",
        message="docs: init readme",
        filename="docs/guide.md",
        content="# Guide\n",
    )
    commit(
        repo,
        email=EMAIL,
        name="Alice",
        date="2026-01-03",
        message="test: init test",
        filename="tests/test_app.py",
        content="def test_init(): assert True\n",
    )
    env_base = {
        **subprocess.os.environ,
        "GIT_AUTHOR_NAME": "Alice",
        "GIT_AUTHOR_EMAIL": EMAIL,
        "GIT_COMMITTER_NAME": "Alice",
        "GIT_COMMITTER_EMAIL": EMAIL,
    }
    # 21 production commits touching backend + docs + test (with fix subjects for rework)
    for idx in range(1, 22):
        day = f"2026-01-{idx + 3:02d}"
        (repo / "src" / "app.py").write_text(f"v = {idx}\n", encoding="utf-8")
        (repo / "docs" / "guide.md").write_text(f"# Guide {idx}\n", encoding="utf-8")
        (repo / "tests" / "test_app.py").write_text(
            f"def test_step_{idx}(): assert {idx} == {idx}\n", encoding="utf-8"
        )
        git(repo, "add", "src/app.py", "docs/guide.md", "tests/test_app.py")
        msg = f"fix: refine step {idx}" if idx % 2 == 0 else f"feat: step {idx}"
        subprocess.run(
            ["git", "-C", str(repo), "commit", "-m", msg],
            check=True,
            capture_output=True,
            env={
                **env_base,
                "GIT_AUTHOR_DATE": f"{day}T12:00:00+0000",
                "GIT_COMMITTER_DATE": f"{day}T12:00:00+0000",
            },
        )
    # Add 2 empty commits (--allow-empty): must be excluded from EVERY section denominator (24, never 26)
    for idx in range(2):
        day = f"2026-01-{25 + idx:02d}"
        subprocess.run(
            ["git", "-C", str(repo), "commit", "--allow-empty", "-m", f"chore: empty {idx}"],
            check=True,
            capture_output=True,
            env={
                **env_base,
                "GIT_AUTHOR_DATE": f"{day}T12:00:00+0000",
                "GIT_COMMITTER_DATE": f"{day}T12:00:00+0000",
            },
        )

    code = main(["me", str(repo), "--email", EMAIL, "--yes"])
    assert code == 0, capsys.readouterr().err
    out = capsys.readouterr().out

    # Header & funnel: 26 detected -> 24 net (2 empty excluded)
    assert "実変更: 24 件" in out
    assert "検出 26 commit → 本人実変更 24 件（除外: ファイル変更なし等 2 件）" in out
    # Overview & single-repo hypotheses share exact denominator 24 (not 26!) and prod denominator 22
    assert "（21/22 件）" in out
    assert "21日内fix更新" in out
    assert "再編集（磨き直し）" in out
    assert "（n=22）" in out
    assert "21日手戻り" not in out
    assert "（n=24 件）" in out
    assert "/24 件" in out
    assert "/26 件" not in out
    assert "間隔 23 回" in out
    _assert_no_forbidden_vocab(out)


def test_multi_repo_rework_excludes_cross_repo_duplicate_patches(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workspace = tmp_path / "dup-rework-ws"
    repo_a = _make_rich_repo(workspace / "repo-a", prod_count=20, cochange_count=5)
    # Other author makes a unique patch in repo_a
    commit(
        repo_a,
        email=OTHER,
        name="Bob",
        date="2026-03-01",
        message="feat: bob shared helper",
        filename="src/shared_helper.py",
        content="SHARED = 42\n",
    )

    repo_b = _make_rich_repo(workspace / "repo-b", prod_count=6, cochange_count=2)
    # Alice applies the exact same patch as Bob's commit in repo_a -> counted as cross-repo dup_patch
    commit(
        repo_b,
        email=EMAIL,
        name="Alice",
        date="2026-03-05",
        message="fix: bring helper into repo-b",
        filename="src/shared_helper.py",
        content="SHARED = 42\n",
    )

    out_dir = tmp_path / "out-dup"
    code = main(
        [
            "me",
            str(workspace),
            "--email",
            EMAIL,
            "--yes",
            "--format",
            "both",
            "--out",
            str(out_dir),
        ]
    )
    assert code == 0, capsys.readouterr().err
    capsys.readouterr()

    person = json.loads((out_dir / "me.json").read_text(encoding="utf-8"))
    md = (out_dir / "me.md").read_text(encoding="utf-8")
    assert person["funnel"]["dup_patches"] == 1
    pooled_prod = person["cross_repo"]["pooled_production_commits"]
    assert pooled_prod == 26  # 20 + 6 (the 1 duplicate patch is excluded)
    assert person["rework_pooled"]["population"] == pooled_prod
    assert f"/{pooled_prod} 件）" in md
    assert f"（n={pooled_prod}）" in md
    assert "21日内fix更新" in md
    assert "21日手戻り" not in md
    _assert_no_forbidden_vocab(md)


def test_find_checkouts_skips_hidden_dirs_by_default_but_allows_explicit_target(
    tmp_path: Path,
) -> None:

    workspace = tmp_path / "dev"
    real = _make_rich_repo(workspace / "real-proj", prod_count=2, cochange_count=0)
    hidden_work = _make_rich_repo(
        workspace / ".dsh_work" / "tmp-repo", prod_count=2, cochange_count=0
    )
    _make_rich_repo(workspace / ".cor-astra-20261216" / "cached", prod_count=2, cochange_count=0)
    _make_rich_repo(workspace / ".cache" / "mirror", prod_count=2, cochange_count=0)

    # Default parent-folder scan skips all dot-prefixed subdirectories
    found = find_checkouts([workspace])
    assert found == [real.resolve()]

    # Explicitly passing a hidden folder still scans inside it
    explicit = find_checkouts([workspace / ".dsh_work"])
    assert explicit == [hidden_work.resolve()]


def test_long_tenure_basis_reports_matching_project_count_when_multiple() -> None:

    def _p_row(name: str, first: str, last: str, months: int, commits: int) -> dict:
        return {
            "project": name,
            "analyzed_commit_sha": None,
            "main_language": "py",
            "person_commits": commits,
            "project_commits": commits,
            "areas": [{"area": "backend", "person": commits, "project": commits}],
            "production_commits": commits,
            "production_with_tests": 0,
            "test_only_commits": 0,
            "change_granularity": None,
            "first_date": first,
            "last_date": last,
            "active_months": months,
            "integration_style": "merge_commits",
            "timeline": {},
            "patterns": [],
        }

    single_doc = build_person(
        "alice",
        [
            _p_row("long-a", "2024-01-01", "2025-06-01", 10, 120),
            _p_row("short-b", "2025-01-01", "2025-03-01", 3, 25),
        ],
        tool_version="1.1.1",
        definition_version="tep-v1.1.1-2026-12-26",
        identity_digest=None,
    )
    basis_one, n_one = _cross_basis("long_tenure", single_doc)
    assert n_one == 120
    assert basis_one.startswith("long-a（2024-01-01〜2025-06-01")
    assert "該当" not in basis_one

    multi_doc = build_person(
        "alice",
        [
            _p_row("long-a", "2024-01-01", "2025-06-01", 10, 120),
            _p_row("long-b", "2024-03-01", "2025-05-01", 8, 90),
            _p_row("long-c", "2023-06-01", "2025-06-01", 14, 210),
        ],
        tool_version="1.1.1",
        definition_version="tep-v1.1.1-2026-12-26",
        identity_digest=None,
    )
    basis_multi, n_multi = _cross_basis("long_tenure", multi_doc)
    assert n_multi == 210
    assert "該当 3 件（最長: long-c 2023-06-01〜2025-06-01" in basis_multi
    assert "ほか 2 件）" in basis_multi
    md = render_person_summary("alice", multi_doc)
    assert "該当 3 件（最長: long-c" in md
    _assert_no_forbidden_vocab(md)
