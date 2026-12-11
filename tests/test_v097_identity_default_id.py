"""`grift identity --init` suggests the id the actor table already shows (0.9.7, A4).

Before 0.9.7 the default canonical_id was the local part of the first email,
so a company address produced headings such as "`company` の記録". The id now
comes from the author name recorded for that email in the repository history,
through the same `slug_author` report-v2 uses for inferred actors. Without a
matching commit the old local-part rule still applies, and `--id` still wins.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from git_fixture import commit, init_repo
from tep_cli.__main__ import main
from tep_core.attribution import slug_author
from tep_core.identity import load_identity
from tep_core.identity_init import author_name_for_emails, derive_canonical_id_from_name


def _repo(tmp_path: Path) -> Path:
    repo = init_repo(tmp_path / "repo")
    for day, name in ((1, "Hanako Example"), (2, "Hanako Example"), (3, "h.example")):
        commit(
            repo,
            email="company@example.com",
            date=f"2025-01-0{day}",
            message=f"feat: {day}",
            name=name,
        )
    return repo


def test_author_name_is_the_most_frequent_name_for_the_email(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    assert author_name_for_emails(repo, ["Company@Example.com"]) == "Hanako Example"
    assert author_name_for_emails(repo, ["nobody@example.com"]) is None


def test_id_from_name_uses_the_actor_table_slug() -> None:
    assert derive_canonical_id_from_name("Hanako Example") == slug_author("Hanako Example")
    assert derive_canonical_id_from_name("Hanako Example") == "hanako-example"
    assert derive_canonical_id_from_name("   ") is None


def test_init_takes_the_id_from_the_author_name(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path)
    out = tmp_path / "identity.toml"
    rc = main(
        ["identity", "--init", "--out", str(out), "--email", "company@example.com", str(repo)]
    )
    assert rc == 0
    assert load_identity(out).actors[0].canonical_id == "hanako-example"
    assert "hanako-example" in capsys.readouterr().err


def test_init_falls_back_to_the_local_part_without_history(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    out = tmp_path / "identity.toml"
    rc = main(["identity", "--init", "--out", str(out), "--email", "alice@example.com", str(repo)])
    assert rc == 0
    assert load_identity(out).actors[0].canonical_id == "alice"


def test_explicit_id_still_wins(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    out = tmp_path / "identity.toml"
    rc = main(
        [
            "identity",
            "--init",
            "--out",
            str(out),
            "--email",
            "company@example.com",
            "--id",
            "kt",
            str(repo),
        ]
    )
    assert rc == 0
    assert load_identity(out).actors[0].canonical_id == "kt"
