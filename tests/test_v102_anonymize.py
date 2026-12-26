"""v1.0.2a1: JSON & Markdown anonymization, disclosure filtering, and verify round-trips."""

from __future__ import annotations

import hashlib
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from git_fixture import commit, git, init_repo

from tep_cli.__main__ import main
from tep_core.schema_v2 import validate_report_v2
from tep_core.verify import VERIFIED, verify_report


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _make_sensitive_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "secret-corp-billing-engine"
    init_repo(repo)
    git(
        repo,
        "remote",
        "add",
        "origin",
        "https://github.com/secret-corp/secret-corp-billing-engine.git",
    )
    commit(
        repo,
        email="zed.secret@corp.example",
        name="Zed Confidential",
        date="2026-01-10",
        message="feat: add dependencies",
        filename="requirements.txt",
        content="requests==2.32.0\nacme-secret-internal-sdk==1.0.0\n",
    )
    commit(
        repo,
        email="zed.secret@corp.example",
        name="Zed Confidential",
        date="2026-01-11",
        message="feat: core billing module",
        filename="src/billing.py",
        content="def calc():\n    return 1\n",
    )
    commit(
        repo,
        email="amy.secret@corp.example",
        name="Amy Confidential",
        date="2026-01-12",
        message="feat: second author change",
        filename="src/helper.py",
        content="def helper():\n    return 2\n",
    )
    commit(
        repo,
        email="zed.secret@corp.example",
        name="Zed Confidential",
        date="2026-01-15",
        message="test: add unit test",
        filename="tests/test_billing.py",
        content="def test_calc():\n    assert True\n",
    )
    return repo


def test_repo_anonymize_redacts_json_and_md_and_verifies(tmp_path: Path) -> None:
    repo = _make_sensitive_repo(tmp_path)
    out_base = tmp_path / "out" / "repo-anon"
    code, _out, err = _run(
        [
            "repo",
            str(repo),
            "--anonymize",
            "--format",
            "both",
            "--out",
            str(out_base.with_suffix(".json")),
        ]
    )
    assert code == 0, err
    json_text = out_base.with_suffix(".json").read_text(encoding="utf-8")
    md_text = out_base.with_suffix(".md").read_text(encoding="utf-8")
    payload = json.loads(json_text)

    assert validate_report_v2(payload) == []
    assert payload["provenance"]["anonymized"] is True
    assert payload["repository"] == {"name": "repo-01", "remote": None}

    for needle in (
        "secret-corp-billing-engine",
        "secret-corp",
        "Zed Confidential",
        "Amy Confidential",
        "zed.secret@corp.example",
        "amy.secret@corp.example",
        str(tmp_path),
    ):
        assert needle not in json_text, f"leaked {needle!r} in JSON"
        assert needle not in md_text, f"leaked {needle!r} in Markdown"

    actors = payload["actor_directory"]["actors"]
    assert len(actors) == 2
    assert [a["actor_id"] for a in actors] == ["actor-01", "actor-02"]
    assert [a["display_name"] for a in actors] == ["actor-01", "actor-02"]
    assert all(a["display_status"] == "anonymized" for a in actors)

    # Verify ordering is digest-sorted (not original display_name alphabetical order).
    # Run non-anonymized to get original actor_ids and check their digest sort order matches commit counts.
    plain_path = tmp_path / "plain.json"
    code_plain, _o, err_plain = _run(
        ["repo", str(repo), "--format", "json", "--out", str(plain_path)]
    )
    assert code_plain == 0, err_plain
    plain = json.loads(plain_path.read_text(encoding="utf-8"))
    plain_actors = plain["actor_directory"]["actors"]
    expected_counts = [
        a["commit_count"]
        for a in sorted(
            plain_actors,
            key=lambda a: hashlib.sha256(str(a["actor_id"]).encode("utf-8")).hexdigest(),
        )
    ]
    assert [a["commit_count"] for a in actors] == expected_counts

    # grift verify must reproduce the anonymized report cleanly.
    res = verify_report(out_base.with_suffix(".json"), repo)
    assert res.status == VERIFIED, (res.status, res.differences, res.notes)


def test_actor_anonymize_masks_private_packages_and_verifies(tmp_path: Path) -> None:
    repo = _make_sensitive_repo(tmp_path)
    # Reach MIN_POPULATION (20) so dependency_introduction and library_context are observed.
    for idx in range(1, 20):
        commit(
            repo,
            email="zed.secret@corp.example",
            name="Zed Confidential",
            date=f"2026-02-{idx:02d}",
            message=f"feat: billing change {idx}",
            filename="src/billing.py",
            content=f"# step {idx}\n",
        )
    identity_path = tmp_path / "identity.toml"
    code_id, _o, err_id = _run(
        [
            "identity",
            "--init",
            "--out",
            str(identity_path),
            "--id",
            "zed-secret-id",
            "--email",
            "zed.secret@corp.example",
        ]
    )
    assert code_id == 0, err_id
    text = identity_path.read_text(encoding="utf-8")
    text = text.replace(
        '# consent = "recorded-explicit-consent"', 'consent = "recorded-explicit-consent"'
    ).replace('# authority = "subject-authorization"', 'authority = "subject-authorization"')
    identity_path.write_text(text, encoding="utf-8")

    out_base = tmp_path / "actor-anon"
    code, _o, err = _run(
        [
            "actor",
            "zed-secret-id",
            str(repo),
            "--identity",
            str(identity_path),
            "--anonymize",
            "--format",
            "both",
            "--out",
            str(out_base.with_suffix(".json")),
        ]
    )
    assert code == 0, err
    json_text = out_base.with_suffix(".json").read_text(encoding="utf-8")
    md_text = out_base.with_suffix(".md").read_text(encoding="utf-8")
    payload = json.loads(json_text)

    assert validate_report_v2(payload) == []
    assert payload["subject"]["canonical_id"] == "actor-01"
    assert payload["repository"] == {"name": "repo-01", "remote": None}

    for needle in (
        "secret-corp-billing-engine",
        "zed-secret-id",
        "Zed Confidential",
        "acme-secret-internal-sdk",
        str(tmp_path),
    ):
        assert needle not in json_text, f"leaked {needle!r} in actor JSON"
        assert needle not in md_text, f"leaked {needle!r} in actor Markdown"

    dep = payload["experience"]["metrics"]["dependency_introduction"]
    assert dep["kind"] == "observed"
    assert "requests" in dep["values"]
    assert "acme-secret-internal-sdk" not in dep["values"]
    assert dep["masked_unlisted_count"] == 1

    lib_ctx = payload["library_context"]
    assert lib_ctx["kind"] == "observed"
    assert "requests" in lib_ctx["libraries"]
    assert "acme-secret-internal-sdk" not in lib_ctx["libraries"]
    assert lib_ctx["masked_unlisted_count"] == 1

    res = verify_report(out_base.with_suffix(".json"), repo, identity_path)
    assert res.status == VERIFIED, (res.status, res.differences, res.notes)


def test_me_anonymize_single_and_multi_repo_and_verify(tmp_path: Path) -> None:
    repo1 = _make_sensitive_repo(tmp_path)
    repo2 = tmp_path / "secret-corp-web-portal"
    init_repo(repo2)
    commit(
        repo2,
        email="zed.secret@corp.example",
        name="Zed Confidential",
        date="2026-02-01",
        message="feat: portal init",
        filename="src/app.py",
        content="print('hi')\n",
    )

    # Single repo
    single_dir = tmp_path / "me-single"
    single_id = tmp_path / "me-single-id.toml"
    code1, _o1, err1 = _run(
        [
            "me",
            str(repo1),
            "--email",
            "zed.secret@corp.example",
            "--id",
            "zed-secret-id",
            "--yes",
            "--anonymize",
            "--save-identity",
            str(single_id),
            "--format",
            "both",
            "--out",
            str(single_dir),
        ]
    )
    assert code1 == 0, err1
    s_json = (single_dir / "me.json").read_text(encoding="utf-8")
    s_md = (single_dir / "me.md").read_text(encoding="utf-8")
    for needle in (
        "secret-corp-billing-engine",
        "zed-secret-id",
        "Zed Confidential",
        "acme-secret-internal-sdk",
    ):
        assert needle not in s_json, f"single me JSON leaked {needle!r}"
        assert needle not in s_md, f"single me MD leaked {needle!r}"
    res1 = verify_report(single_dir / "me.json", repo1, single_id)
    assert res1.status == VERIFIED, (res1.status, res1.differences, res1.notes)

    # Multi repo (person-v1)
    multi_dir = tmp_path / "me-multi"
    multi_id = tmp_path / "me-multi-id.toml"
    code2, _o2, err2 = _run(
        [
            "me",
            str(repo1),
            str(repo2),
            "--email",
            "zed.secret@corp.example",
            "--id",
            "zed-secret-id",
            "--yes",
            "--anonymize",
            "--save-identity",
            str(multi_id),
            "--format",
            "both",
            "--out",
            str(multi_dir),
        ]
    )
    assert code2 == 0, err2
    m_json = (multi_dir / "me.json").read_text(encoding="utf-8")
    m_md = (multi_dir / "me.md").read_text(encoding="utf-8")
    person = json.loads(m_json)
    assert person["subject"]["canonical_id"] == "actor-01"
    assert [p["project"] for p in person["projects"]] == ["repo-01", "repo-02"]
    assert not (multi_dir / "repos").exists()
    for needle in (
        "secret-corp-billing-engine",
        "secret-corp-web-portal",
        "zed-secret-id",
        "Zed Confidential",
    ):
        assert needle not in m_json, f"multi me JSON leaked {needle!r}"
        assert needle not in m_md, f"multi me MD leaked {needle!r}"

    # Verify person-v1 via CLI `grift verify`
    v_code, v_out, v_err = _run(
        [
            "verify",
            str(multi_dir / "me.json"),
            "--repos",
            str(repo1),
            str(repo2),
            "--identity",
            str(multi_id),
        ]
    )
    assert v_code == 0, (v_out, v_err)
    assert "VERIFIED" in v_out


def test_disclosure_level_filters_json_and_verifies(tmp_path: Path) -> None:
    repo = _make_sensitive_repo(tmp_path)
    out_min = tmp_path / "min.json"
    code, _o, err = _run(
        [
            "repo",
            str(repo),
            "--disclosure-level",
            "minimal",
            "--format",
            "json",
            "--out",
            str(out_min),
        ]
    )
    assert code == 0, err
    payload = json.loads(out_min.read_text(encoding="utf-8"))
    assert validate_report_v2(payload) == []
    assert payload["usage_terms"]["disclosure_level"] == "minimal"
    assert payload["usage_terms"]["json_retains_all_observations"] is False
    for withheld_key in (
        "coordination_profile",
        "event_observation",
        "change_rhythm",
        "event_rhythm",
        "tracker_lifecycle",
    ):
        assert payload[withheld_key]["kind"] == "not_observed"
        assert payload[withheld_key]["reason"] == "withheld_by_disclosure_level"

    res = verify_report(out_min, repo)
    assert res.status == VERIFIED, (res.status, res.differences, res.notes)

    # Markdown footer in actor/me detail view stays consistent with --disclosure-level JSON filtering.
    code_min_md, md_min, err_min = _run(
        [
            "me",
            str(repo),
            "--email",
            "zed.secret@corp.example",
            "--yes",
            "--detail",
            "--disclosure-level",
            "minimal",
            "--format",
            "md",
        ]
    )
    assert code_min_md == 0, err_min
    assert "いつもすべて残ります" not in md_min
    assert "withheld_by_disclosure_level" in md_min

    code_full_md, md_full, err_full = _run(
        [
            "me",
            str(repo),
            "--email",
            "zed.secret@corp.example",
            "--yes",
            "--detail",
            "--disclosure-level",
            "full",
            "--format",
            "md",
        ]
    )
    assert code_full_md == 0, err_full
    assert "いつもすべて残ります" not in md_full
    assert "開示レベルが `full` のため、JSON（`--format json`）には全観測が残ります。" in md_full


def test_anonymize_rejects_include_local_path(tmp_path: Path) -> None:
    repo = _make_sensitive_repo(tmp_path)
    code, _o, err = _run(
        ["repo", str(repo), "--anonymize", "--include-local-path", "--format", "json"]
    )
    assert code != 0
    assert "--anonymize" in err
