"""`grift actor` leads with the person-facing summary (0.9.7, A2).

With a consented identity the Markdown is the summary alone, plus the sharing
conditions and what a receiver needs to recompute; `--detail` appends the
technical report. Without consent the summary cannot be shown, so the
technical report stays. The JSON never changes, so `grift verify` sees the
same document either way.
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from git_fixture import commit, init_repo
from tep_cli.__main__ import main
from tep_core.identity_init import render_identity_template
from tep_core.report_v2 import SUMMARY_DETAIL_HEADING

AS_OF = "2025-03-01"
TECHNICAL = "# TEP 証拠レポート"


def _cli(argv: list[str]) -> str:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    assert code == 0, err.getvalue()
    return out.getvalue()


@pytest.fixture(scope="module")
def setup(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path, Path]:
    tmp = tmp_path_factory.mktemp("v097summary")
    repo = init_repo(tmp / "repo")
    for index in range(24):
        name = f"tests/test_{index}.py" if index % 3 == 0 else f"src/mod_{index}.py"
        commit(
            repo,
            email="alice@example.com",
            date=f"2025-02-{index + 1:02d}",
            message=f"feat: {index}",
            filename=name,
            name="Alice",
        )
    template = render_identity_template("alice", ["alice@example.com"])
    consented = tmp / "consented.toml"
    consented.write_text(
        template.replace("# consent = ", "consent = ").replace("# authority = ", "authority = "),
        encoding="utf-8",
    )
    plain = tmp / "plain.toml"
    plain.write_text(template, encoding="utf-8")
    return repo, consented, plain


def _actor(repo: Path, identity: Path, *extra: str) -> list[str]:
    return ["actor", "alice", str(repo), "--identity", str(identity), "--as-of", AS_OF, *extra]


def test_consented_markdown_is_the_summary_alone(setup: tuple[Path, Path, Path]) -> None:
    repo, consented, _plain = setup
    text = _cli(_actor(repo, consented, "--format", "md"))
    assert text.startswith("# `alice` の記録から見える進め方")
    assert "## この記録の使い方（本人向け）" in text
    assert "## 面談で確認したいこと" in text
    assert "## 共有するときの条件" in text
    assert SUMMARY_DETAIL_HEADING in text
    assert TECHNICAL not in text


def test_detail_appends_the_technical_report(setup: tuple[Path, Path, Path]) -> None:
    repo, consented, _plain = setup
    summary = _cli(_actor(repo, consented, "--format", "md"))
    detail = _cli(_actor(repo, consented, "--format", "md", "--detail"))
    assert TECHNICAL in detail
    assert detail.index("# `alice` の記録から見える進め方") < detail.index(TECHNICAL)
    assert len(summary.splitlines()) < len(detail.splitlines())


def test_without_consent_the_technical_report_stays(setup: tuple[Path, Path, Path]) -> None:
    repo, _consented, plain = setup
    assert TECHNICAL in _cli(_actor(repo, plain, "--format", "md"))


def test_json_is_the_same_with_or_without_detail(
    setup: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    repo, consented, _plain = setup
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    _cli(_actor(repo, consented, "--format", "json", "--out", str(first)))
    _cli(_actor(repo, consented, "--format", "json", "--detail", "--out", str(second)))
    documents = []
    for path in (first, second):
        document = json.loads(path.read_text(encoding="utf-8"))
        document["provenance"].pop("analyzed_at")  # wall-clock time of the run
        documents.append(document)
    assert documents[0] == documents[1]
