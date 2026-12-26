"""v1.0.2a2 regression tests: test co-change definition consistency across modules.

Ensures that:
1. `cochange.py`, `verification_profile.py`, and `timeline.py` agree on
   `production_commits`, `cochanged_commits`, `test_only_commits`, and
   `test_touching_commits` (including doc/config + test commits without production code).
2. `grift me` vertical summary table, `grift actor` prose & evidence table, and
   `trait_hypotheses` single-observation hypotheses all use the same numerator and
   denominator (`cochanged / production_commits`) with `test_only` separated.
3. Small-sample boundaries (`production_commits < 20`), `fix_with_test_pairing`
   real-report firing, and `--anonymize` + `grift verify` (`VERIFIED`) hold.
"""

from __future__ import annotations

import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from pathlib import Path

from git_fixture import git, init_repo
from tep_cli.__main__ import main
from tep_core import trait_hypotheses as hyp
from tep_core import trait_tables as tables
from tep_core.cochange import test_cochange as compute_test_cochange
from tep_core.gitutil import read_commits
from tep_core.identity import email_identity_sha256, load_identity
from tep_core.identity_init import render_identity_template
from tep_core.lineage import Lineage
from tep_core.origin import classify_commits
from tep_core.timeline import commit_records, summarize
from tep_core.verification_profile import verification_profile

EMAIL = "dev@example.com"
NAME = "Dev"


def _commit_files(
    repo: Path,
    *,
    day: date,
    message: str,
    files: dict[str, str],
) -> None:
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        existing = target.read_text(encoding="utf-8") if target.exists() else ""
        target.write_text(existing + content + "\n", encoding="utf-8")
        git(repo, "add", rel)
    iso = f"{day.isoformat()}T12:00:00+00:00"
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": NAME,
        "GIT_AUTHOR_EMAIL": EMAIL,
        "GIT_AUTHOR_DATE": iso,
        "GIT_COMMITTER_NAME": NAME,
        "GIT_COMMITTER_EMAIL": EMAIL,
        "GIT_COMMITTER_DATE": iso,
    }
    git(repo, "commit", "-m", message, env=env)


def _consented_identity(path: Path) -> Path:
    template = render_identity_template("dev", [EMAIL])
    content = template.replace("# consent = ", "consent = ").replace(
        "# authority = ", "authority = "
    )
    path.write_text(content, encoding="utf-8")
    return path


def _run_cli(args: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def _assert_three_modules_agree(
    repo: Path,
    identity_path: Path,
    *,
    expected_total: int,
    expected_prod: int,
    expected_cochanged: int,
    expected_test_only: int,
) -> None:
    commits = read_commits(repo, include_files=True)
    identity = load_identity(identity_path)
    origin = classify_commits(commits, identity, Lineage())
    nonmerge = [c for c in commits if not c.is_merge]

    co = compute_test_cochange(
        commits,
        origin,
        tests_observed=True,
        pending_attribution=False,
        head_date=nonmerge[0].date,
        scope="actor_cluster",
    )
    vp = verification_profile(nonmerge, tests_observed=True, empty_reason="no_actor_commits")
    digests = {email_identity_sha256(EMAIL)}
    tl = summarize(commit_records(repo, digests))

    # 1) cochange.py
    if expected_prod > 0:
        all_time = co["all_time"]
        assert all_time["population"] == expected_prod
        assert all_time["cochanged"] == expected_cochanged
        assert all_time["test_only"] == expected_test_only
    else:
        assert co["all_time"]["kind"] == "not_observed"

    # 2) verification_profile.py
    assert vp["sample_size"] == expected_total
    ptc = vp["production_test_cochange"]
    assert ptc["population"] == expected_prod
    assert ptc["cochanged"] == expected_cochanged
    assert ptc["test_only"] == expected_test_only
    assert vp["test_only_commit_count"]["value"] == expected_test_only
    expected_touch = expected_cochanged + expected_test_only
    assert vp["test_touch_share"]["test_touch"] == expected_touch

    # 3) timeline.py
    assert tl["commits"] == expected_total
    assert tl["production_commits"] == expected_prod
    assert tl["production_with_tests"] == expected_cochanged
    assert tl["test_only_commits"] == expected_test_only


def test_separated_test_commits_case_matches_vertical_table_and_hypotheses(
    tmp_path: Path,
) -> None:
    """my-app equivalent: 28 prod-only + 23 test-only + 7 docs-only = 58 commits (0 cochanged)."""
    repo = init_repo(tmp_path / "my-app")
    identity = _consented_identity(tmp_path / "identity.toml")
    day = date(2026, 1, 2)

    for i in range(28):
        _commit_files(
            repo,
            day=day + timedelta(days=i),
            message=f"feat: prod change {i}",
            files={f"src/app_{i % 4}.py": f"val = {i}"},
        )
    for i in range(23):
        _commit_files(
            repo,
            day=day + timedelta(days=28 + i),
            message=f"test: standalone test {i}",
            files={f"tests/test_app_{i % 4}.py": f"def test_{i}(): assert True"},
        )
    for i in range(7):
        _commit_files(
            repo,
            day=day + timedelta(days=51 + i),
            message=f"docs: update readme {i}",
            files={"README.md": f"note {i}"},
        )

    _assert_three_modules_agree(
        repo,
        identity,
        expected_total=58,
        expected_prod=28,
        expected_cochanged=0,
        expected_test_only=23,
    )

    me_code, me_md, me_err = _run_cli(["me", str(repo), "--email", EMAIL, "--yes", "--detail"])
    assert me_code == 0, me_err
    assert "0%（0/28 件）" in me_md
    assert "23 件" in me_md
    assert (
        "本番コードの変更 28 件のうち、同一コミットでテストも更新した変更は 0 件（0%）です。"
        in me_md
    )
    assert hyp.HYPOTHESES["tests_with_changes"] not in me_md
    assert hyp.HYPOTHESES["tests_apart"] in me_md

    actor_json_path = tmp_path / "actor.json"
    actor_code, _actor_out, actor_err = _run_cli(
        [
            "actor",
            "dev",
            str(repo),
            "--identity",
            str(identity),
            "--format",
            "json",
            "--out",
            str(actor_json_path),
        ]
    )
    assert actor_code == 0, actor_err
    actor_md_code, actor_md, actor_md_err = _run_cli(
        ["actor", "dev", str(repo), "--identity", str(identity)]
    )
    assert actor_md_code == 0, actor_md_err
    report = json.loads(actor_json_path.read_text(encoding="utf-8"))
    ptc = report["verification_profile"]["production_test_cochange"]
    assert ptc["kind"] == "observed"
    assert ptc["population"] == 28
    assert ptc["cochanged"] == 0
    assert ptc["test_only"] == 23
    assert ptc["value"] == 0.0

    # Prose and evidence table must clearly distinguish same-commit cochange from standalone tests
    assert (
        "本番コードの変更 28 件のうち、同一コミットでテストも更新した変更は 0 件（0%）です。"
        in actor_md
    )
    assert (
        "本番コードを含まない単独テスト変更は 23 件です（全変更 58 件のうち、テストファイルを含む変更は計 23 件）。"
        in actor_md
    )
    assert "テストのファイルも一緒に変えた変更が、58 件のうち 23 件" not in actor_md
    assert (
        "| 本番コード変更のうち、同一コミットでテストも更新した変更 | 28 件中 0 件（0%） |"
        in actor_md
    )
    assert "| 本番コードを含まない単独テスト変更 | 23 件 |" in actor_md
    assert "| テストファイルを含む変更（単独テスト変更を含む参考値） | 58 件中 23 件 |" in actor_md

    # Hypothesis: >=30% must NOT fire; <=5% MUST fire with 0/28 (0%) and 23 test-only
    assert hyp.HYPOTHESES["tests_with_changes"] not in actor_md
    assert hyp.HYPOTHESES["tests_apart"] in actor_md
    assert "根拠: 同一コミットでのテスト更新 0/28 件（0%） / 単独テスト変更 23 件" in actor_md
    assert "23/58 件（40%）" not in actor_md


def test_same_commit_cochange_case_matches_across_all_views(tmp_path: Path) -> None:
    """sample-app equivalent: 34 prod (32 cochanged, 2 prod-only) + 2 test-only + 24 docs = 60."""
    repo = init_repo(tmp_path / "sample-app")
    identity = _consented_identity(tmp_path / "identity.toml")
    day = date(2026, 1, 2)

    for i in range(32):
        _commit_files(
            repo,
            day=day + timedelta(days=i),
            message=f"feat: prod and test {i}",
            files={
                f"src/service_{i % 4}.py": f"x = {i}",
                f"tests/test_service_{i % 4}.py": f"def test_{i}(): assert True",
            },
        )
    for i in range(2):
        _commit_files(
            repo,
            day=day + timedelta(days=32 + i),
            message=f"feat: prod only {i}",
            files={f"src/helper_{i}.py": f"y = {i}"},
        )
    for i in range(2):
        _commit_files(
            repo,
            day=day + timedelta(days=34 + i),
            message=f"test: extra test {i}",
            files={f"tests/test_extra_{i}.py": f"def test_e_{i}(): assert True"},
        )
    for i in range(24):
        _commit_files(
            repo,
            day=day + timedelta(days=36 + i),
            message=f"docs: doc note {i}",
            files={f"docs/note_{i % 3}.md": f"doc {i}"},
        )

    _assert_three_modules_agree(
        repo,
        identity,
        expected_total=60,
        expected_prod=34,
        expected_cochanged=32,
        expected_test_only=2,
    )

    me_code, me_md, me_err = _run_cli(["me", str(repo), "--email", EMAIL, "--yes", "--detail"])
    assert me_code == 0, me_err
    assert "94%（32/34 件）" in me_md
    assert hyp.HYPOTHESES["tests_with_changes"] in me_md
    assert "34/60 件（57%）" not in me_md
    assert "同一コミットでのテスト更新 34/60" not in me_md

    actor_code, actor_md, actor_err = _run_cli(
        ["actor", "dev", str(repo), "--identity", str(identity)]
    )
    assert actor_code == 0, actor_err
    assert (
        "本番コードの変更 34 件のうち、同一コミットでテストも更新した変更は 32 件（94%）です。"
        in actor_md
    )
    assert (
        "本番コードを含まない単独テスト変更は 2 件です（全変更 60 件のうち、テストファイルを含む変更は計 34 件）。"
        in actor_md
    )
    assert (
        "| 本番コード変更のうち、同一コミットでテストも更新した変更 | 34 件中 32 件（94%） |"
        in actor_md
    )
    assert hyp.HYPOTHESES["tests_with_changes"] in actor_md
    assert hyp.HYPOTHESES["tests_apart"] not in actor_md
    assert "根拠: 同一コミットでのテスト更新 32/34 件（94%） / 単独テスト変更 2 件" in actor_md
    assert "34/60 件（57%）" not in actor_md
    assert "同一コミットでのテスト更新 34/60" not in actor_md


def test_boundary_doc_plus_test_small_sample_fix_pairing_and_anonymize_verify(
    tmp_path: Path,
) -> None:
    """Boundary cases:
    1) doc/config + test commits (no prod) count as test_only across all 3 modules;
    2) production_commits < 20 with total >= 20 withholds % and suppresses test hypotheses;
    3) fix_with_test_pairing >= 20 fires fix_with_tests hypothesis on real report JSON;
    4) --anonymize outputs pass `grift verify` as VERIFIED.
    """
    # --- Subcase A: doc+test commits + small production sample (12 prod, 10 test_only [incl 5 doc+test], 4 docs = 26) ---
    small_repo = init_repo(tmp_path / "small-prod")
    identity = _consented_identity(tmp_path / "identity.toml")
    day = date(2026, 2, 1)

    for i in range(6):
        _commit_files(
            small_repo,
            day=day + timedelta(days=i),
            message=f"feat: prod with test {i}",
            files={
                f"src/mod_{i % 3}.py": f"v = {i}",
                f"tests/test_mod_{i % 3}.py": f"def test_{i}(): assert True",
            },
        )
    for i in range(6):
        _commit_files(
            small_repo,
            day=day + timedelta(days=6 + i),
            message=f"feat: prod only {i}",
            files={f"src/only_{i % 3}.py": f"w = {i}"},
        )
    for i in range(5):
        _commit_files(
            small_repo,
            day=day + timedelta(days=12 + i),
            message=f"test: docs and test without prod {i}",
            files={
                "docs/testing.md": f"guide {i}",
                f"tests/test_doc_{i}.py": f"def test_doc_{i}(): assert True",
            },
        )
    for i in range(5):
        _commit_files(
            small_repo,
            day=day + timedelta(days=17 + i),
            message=f"test: pure test {i}",
            files={f"tests/test_pure_{i}.py": f"def test_p_{i}(): assert True"},
        )
    for i in range(4):
        _commit_files(
            small_repo,
            day=day + timedelta(days=22 + i),
            message=f"docs: readme {i}",
            files={"README.md": f"line {i}"},
        )

    _assert_three_modules_agree(
        small_repo,
        identity,
        expected_total=26,
        expected_prod=12,
        expected_cochanged=6,
        expected_test_only=10,
    )

    actor_json = tmp_path / "small-actor.json"
    code, _actor_out, actor_err = _run_cli(
        [
            "actor",
            "dev",
            str(small_repo),
            "--identity",
            str(identity),
            "--anonymize",
            "--format",
            "json",
            "--out",
            str(actor_json),
        ]
    )
    assert code == 0, actor_err
    md_code, actor_md, md_err = _run_cli(
        [
            "actor",
            "dev",
            str(small_repo),
            "--identity",
            str(identity),
            "--anonymize",
        ]
    )
    assert md_code == 0, md_err
    assert tables.SENTENCES["verify_lead_few"].format(n=12, c=6) in actor_md
    assert "| 本番コード変更のうち、同一コミットでテストも更新した変更 | 12 件中 6 件 |" in actor_md
    assert "12 件中 6 件（50%）" not in actor_md
    assert hyp.HYPOTHESES["tests_with_changes"] not in actor_md
    assert hyp.HYPOTHESES["tests_apart"] not in actor_md

    # Verify anonymized actor report JSON
    v_actor_code, v_actor_out, v_actor_err = _run_cli(
        ["verify", str(actor_json), "--repo", str(small_repo), "--identity", str(identity)]
    )
    assert v_actor_code == 0, v_actor_err
    assert "VERIFIED" in v_actor_out

    # Verify anonymized `grift me` JSON
    me_stem = tmp_path / "small-me"
    saved_identity = tmp_path / "saved-me-identity.toml"
    me_code, _me_out, me_err = _run_cli(
        [
            "me",
            str(small_repo),
            "--email",
            EMAIL,
            "--yes",
            "--detail",
            "--anonymize",
            "--save-identity",
            str(saved_identity),
            "--format",
            "both",
            "--out",
            str(me_stem),
        ]
    )
    assert me_code == 0, me_err
    me_md = (me_stem / "me.md").read_text(encoding="utf-8")
    me_json = me_stem / "me.json"
    assert "6/12 件" in me_md
    assert "50%（6/12 件）" not in me_md
    assert "12 件中 6 件（50%）" not in me_md
    v_me_code, v_me_out, v_me_err = _run_cli(
        ["verify", str(me_json), "--repo", str(small_repo), "--identity", str(saved_identity)]
    )
    assert v_me_code == 0, v_me_err
    assert "VERIFIED" in v_me_out

    # --- Subcase B: fix_with_test_pairing >= 20 fires fix_with_tests on real report ---
    fix_repo = init_repo(tmp_path / "fix-repo")
    for i in range(12):
        _commit_files(
            fix_repo,
            day=day + timedelta(days=i),
            message=f"fix: bug with test {i}",
            files={
                f"src/fix_{i % 3}.py": f"f = {i}",
                f"tests/test_fix_{i % 3}.py": f"def test_f_{i}(): assert True",
            },
        )
    for i in range(8):
        _commit_files(
            fix_repo,
            day=day + timedelta(days=12 + i),
            message=f"fix: bug without test {i}",
            files={f"src/fix_{i % 3}.py": f"g = {i}"},
        )
    fix_code, fix_md, _ = _run_cli(["actor", "dev", str(fix_repo), "--identity", str(identity)])
    assert fix_code == 0
    assert hyp.HYPOTHESES["fix_with_tests"] in fix_md
    assert "根拠: 修正コミットのうちテスト併修 12/20 件（60%）" in fix_md
    assert "直し（fix）の変更 20 件のうち 12 件で、テストも一緒に変えています。" in fix_md
