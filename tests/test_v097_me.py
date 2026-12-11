"""`grift me` — the person's own summary in one command (0.9.7, A1).

Falsification pairs:

- consent is the person's act: a non-interactive run without --yes, or any
  answer other than "yes", writes nothing and runs no analysis;
- the identity it records holds digests and the consent marker only, loads
  through the normal loader, and lets `grift verify` recompute the JSON;
- the summary never prints a raw email.
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from git_fixture import commit, git, init_repo
from tep_cli.__main__ import main
from tep_cli.me_cmd import consented_identity
from tep_core.identity import RECORDED_EXPLICIT_CONSENT, load_identity

EMAIL = "kt@example.com"
AS_OF = "2025-03-01"


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    path = init_repo(tmp_path / "repo")
    git(path, "config", "user.email", EMAIL)
    for index in range(24):
        name = f"tests/test_{index}.py" if index % 3 == 0 else f"src/mod_{index}.py"
        commit(
            path,
            email=EMAIL,
            date=f"2025-02-{index + 1:02d}",
            message=f"feat: {index}",
            filename=name,
            name="Hanako Example",
        )
    commit(path, email="other@example.com", date="2025-02-26", message="docs: x", name="Other")
    return path


class _Terminal(io.StringIO):
    def isatty(self) -> bool:  # noqa: D401 - a fake interactive stdin
        return True


def test_non_interactive_without_yes_refuses_and_writes_nothing(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    saved = tmp_path / "identity.toml"
    code, out, err = _run(["me", str(repo), "--save-identity", str(saved), "--as-of", AS_OF])
    assert code == 2
    assert out == ""
    assert not saved.exists()
    assert f"{EMAIL}: 24 件" in err
    assert "--yes" in err


def test_an_answer_other_than_yes_stops(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.stdin", _Terminal("y\n"))
    saved = tmp_path / "identity.toml"
    code, out, _err = _run(["me", str(repo), "--save-identity", str(saved), "--as-of", AS_OF])
    assert code == 1
    assert out == ""
    assert not saved.exists()


def test_typing_yes_produces_the_summary(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.stdin", _Terminal("yes\n"))
    code, out, _err = _run(["me", str(repo), "--as-of", AS_OF])
    assert code == 0
    assert out.startswith("# `hanako-example` の記録（1 つのプロジェクト）")
    assert "## プロジェクトごとの関わり方（縦軸）" in out
    assert "### 面談で確認したいこと" in out
    assert "@" not in out


def test_saved_identity_lets_others_verify(repo: Path, tmp_path: Path) -> None:
    saved = tmp_path / "identity.toml"
    report = tmp_path / "me.json"
    code, _out, _err = _run(
        ["me", str(repo), "--yes", "--save-identity", str(saved), "--as-of", AS_OF]
        + ["--format", "json", "--out", str(report)]
    )
    assert code == 0
    text = saved.read_text(encoding="utf-8")
    assert EMAIL not in text
    actor = load_identity(saved).actors[0]
    assert actor.canonical_id == "hanako-example"
    assert json.loads(report.read_text(encoding="utf-8"))["subject"]["canonical_id"] == (
        "hanako-example"
    )
    code, out, _err = _run(["verify", str(report), "--repo", str(repo), "--identity", str(saved)])
    assert code == 0, out
    assert "VERIFIED" in out


def test_saved_identity_is_never_overwritten(repo: Path, tmp_path: Path) -> None:
    saved = tmp_path / "identity.toml"
    saved.write_text("keep me\n", encoding="utf-8")
    code, out, _err = _run(["me", str(repo), "--yes", "--save-identity", str(saved)])
    assert code == 2
    assert out == ""
    assert saved.read_text(encoding="utf-8") == "keep me\n"


def test_an_email_without_commits_is_refused(repo: Path) -> None:
    code, out, err = _run(["me", str(repo), "--yes", "--email", "nobody@example.com"])
    assert code == 2
    assert out == ""
    assert "identity --list" in err


def test_consented_identity_records_consent_and_digests_only() -> None:
    text = consented_identity("kt", [EMAIL])
    assert EMAIL not in text
    assert f'consent = "{RECORDED_EXPLICIT_CONSENT}"' in text
    assert 'authority = "subject-authorization"' in text
    assert "# consent" not in text


def test_other_emails_with_the_same_name_are_offered_not_counted(repo: Path) -> None:
    for index in range(5):
        commit(
            repo,
            email="kt.personal@example.com",
            date=f"2025-03-0{index + 1}",
            message=f"chore: personal {index}",
            name="Hanako Example",
        )
    code, _out, err = _run(["me", str(repo), "--yes", "--as-of", AS_OF])
    assert code == 0
    assert "kt.personal@example.com: 5 件" in err
    assert "--email で足してください" in err
    assert "other@example.com" not in err  # a different author name is not offered


def test_adding_the_other_email_counts_both(repo: Path, tmp_path: Path) -> None:
    for index in range(5):
        commit(
            repo,
            email="kt.personal@example.com",
            date=f"2025-03-0{index + 1}",
            message=f"chore: personal {index}",
            name="Hanako Example",
        )
    report = tmp_path / "me.json"
    code, _out, err = _run(
        ["me", str(repo), "--yes", "--email", EMAIL, "--email", "kt.personal@example.com"]
        + ["--format", "json", "--out", str(report)]
    )
    assert code == 0
    assert "--email で足してください" not in err
    activity = json.loads(report.read_text(encoding="utf-8"))["activity"]
    assert activity["tenant_commits"]["value"] == 29


def test_out_directory_writes_the_summary_not_a_collection(repo: Path, tmp_path: Path) -> None:
    target = tmp_path / "me"
    code, _out, _err = _run(
        ["me", str(repo), "--yes", "--format", "both", "--out", str(target), "--as-of", AS_OF]
    )
    assert code == 0
    assert sorted(path.name for path in target.iterdir()) == ["me.json", "me.md"]
    assert (target / "me.md").read_text(encoding="utf-8").startswith(
        "# `hanako-example` の記録（1 つのプロジェクト）"
    )
