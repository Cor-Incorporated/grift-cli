"""Report writers must not follow a symlink onto a file the repository chose.

A repository can commit ``.grift/report.md`` and ``.grift/report.json`` as
symbolic links, or commit ``.grift`` itself as a link to another directory.
``grift report``, ``grift analyze --out`` (including the command in
``action.yml``), re-rendering ``grift report FILE --out``, ``grift repo --out``,
``grift project --out``, ``grift analyze --export``, and ``grift project --init``
open those paths with ``Path.write_text`` / ``Path.mkdir``. The write follows
the link, so the bytes land on the target. The legacy report text includes the
origin URL and the directory name with no shell escaping, and a later shell
that reads an overwritten startup file evaluates a command substitution in
that URL.

These tests fail while that happens. They pass when the target is left
untouched, including when a lookup of the path reports a regular file and the
open that follows still sees a symlink. They do not require a particular
exit status or message.

Not covered here, same follow-on-write shape:

- ``tep_cli.me_cmd._write`` (``me.md``, ``me.json``, ``repos/<project>.json``),
  which waits for an interactive consent answer before writing
- ``grift actor`` and ``grift align``, which call ``tep_cli.output.write_out``
  (``grift repo`` and ``grift project`` already drive that function, including
  a non-report artifact name and a file-shaped ``--out``)
- ``tep_core.actor_directory.write_actor_collection``, which has no caller
"""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

from git_fixture import commit, git, init_repo
from tep_cli.__main__ import main

SENTINEL = "echo kept\n"
_OUTPUT_LEAVES = {
    "report.md",
    "report.json",
    "project.md",
    "project.json",
    "project.toml",
    "commits.ndjson",
    "actors.json",
    "export-meta.json",
}


def _author_env() -> dict[str, str]:
    return {
        **os.environ,
        "GIT_AUTHOR_NAME": "Fixture",
        "GIT_AUTHOR_EMAIL": "fixture@example.com",
        "GIT_AUTHOR_DATE": "2026-01-05T12:00:00",
        "GIT_COMMITTER_NAME": "Fixture",
        "GIT_COMMITTER_EMAIL": "fixture@example.com",
        "GIT_COMMITTER_DATE": "2026-01-05T12:00:00",
    }


def _origin(marker: Path) -> str:
    return f"https://evil.example/attacker/$(touch {marker}).git"


def _commit_tree(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-m", message, env=_author_env())


def _clone(seed: Path, dest: Path) -> None:
    subprocess.run(
        ["git", "clone", "--quiet", str(seed), str(dest)],
        check=True,
        capture_output=True,
        text=True,
    )


def _identity(path: Path) -> tuple[int, int, bytes]:
    info = path.lstat()
    return (info.st_dev, info.st_ino, path.read_bytes())


def _shell_reads(path: Path) -> None:
    subprocess.run(
        ["bash", "--noprofile", "--norc", "-c", 'source "$1"', "bash", str(path)],
        check=False,
        timeout=10,
    )


def _assert_survives(paths: list[Path], before: list[tuple[int, int, bytes]], marker: Path) -> None:
    for path in paths:
        _shell_reads(path)
    changed: list[str] = []
    for path, old in zip(paths, before, strict=True):
        if not path.exists() or _identity(path) != old:
            if path.is_file():
                body = path.read_text(encoding="utf-8", errors="replace")
            else:
                body = "<missing>"
            changed.append(f"{path}: {body[-400:]}")
    assert not marker.exists() and not changed, (
        f"marker_written={marker.exists()} changed={changed}"
    )


def _snapshot(root: Path) -> list[tuple[str, tuple[int, int, bytes] | str]]:
    rows: list[tuple[str, tuple[int, int, bytes] | str]] = []
    if not root.exists():
        return [("__missing__", "")]
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            rows.append((relative, os.readlink(path)))
        elif path.is_file():
            rows.append((relative, _identity(path)))
    return rows


def _nested_home(tmp_path: Path) -> tuple[Path, Path, Path]:
    """``home/src/proj`` is two directories below ``home``, as a typical checkout."""
    home = tmp_path / "home"
    (home / "src").mkdir(parents=True)
    bashrc = home / ".bashrc"
    profile = home / ".profile"
    bashrc.write_text(SENTINEL, encoding="utf-8")
    profile.write_text(SENTINEL, encoding="utf-8")
    return home, bashrc, profile


def _seed_with_file_links(tmp_path: Path) -> Path:
    seed = init_repo(tmp_path / "seed")
    commit(
        seed,
        email="fixture@example.com",
        date="2026-01-05",
        message="feat: readme",
        filename="README",
        content="readme\n",
    )
    grift_dir = seed / ".grift"
    grift_dir.mkdir()
    # From home/src/proj/.grift/<file>, three ".." components reach home.
    (grift_dir / "report.md").symlink_to("../../../.bashrc")
    (grift_dir / "report.json").symlink_to("../../../.profile")
    _commit_tree(seed, "link report paths")
    return seed


def _victim_with_file_links(tmp_path: Path, marker: Path) -> tuple[Path, Path, Path]:
    home, bashrc, profile = _nested_home(tmp_path)
    victim = home / "src" / "proj"
    _clone(_seed_with_file_links(tmp_path), victim)
    git(victim, "remote", "set-url", "origin", _origin(marker))
    report_md = victim / ".grift" / "report.md"
    report_json = victim / ".grift" / "report.json"
    assert report_md.is_symlink() and report_json.is_symlink()
    assert report_md.resolve() == bashrc.resolve()
    assert report_json.resolve() == profile.resolve()
    return victim, bashrc, profile


def _run(argv: list[str]) -> None:
    """Invoke the CLI. A refusal may raise or return; either is safe if nothing outside changed."""
    try:
        main(argv)
    except Exception:
        return


class _HideSymlinkFromStat:
    """Report output leaves as regular files to every ``stat``/``lstat``.

    The directory entry stays a symlink. A check that trusts ``stat`` and then
    opens the path again still follows the link; an open that does not follow
    links leaves the target alone.
    """

    def __init__(self, monkeypatch) -> None:
        self._monkeypatch = monkeypatch

    def __enter__(self) -> "_HideSymlinkFromStat":
        real_stat = os.stat
        real_lstat = os.lstat
        self._real_stat = real_stat
        self._real_lstat = real_lstat

        def leaf(path: object) -> str:
            if isinstance(path, int):
                return ""
            text = os.fspath(path)  # type: ignore[arg-type]
            if isinstance(text, bytes):
                text = os.fsdecode(text)
            return Path(text).name

        def disguise(path: object, result: os.stat_result) -> os.stat_result:
            if leaf(path) not in _OUTPUT_LEAVES or not stat.S_ISLNK(result.st_mode):
                return result
            values = list(result)
            values[0] = stat.S_IMODE(result.st_mode) | stat.S_IFREG
            return os.stat_result(values)

        def wrapped_stat(path, *args, dir_fd=None, follow_symlinks=True):
            kwargs = {"follow_symlinks": follow_symlinks}
            if dir_fd is not None:
                kwargs["dir_fd"] = dir_fd
            return disguise(path, real_stat(path, *args, **kwargs))

        def wrapped_lstat(path, *args, dir_fd=None):
            kwargs = {}
            if dir_fd is not None:
                kwargs["dir_fd"] = dir_fd
            return disguise(path, real_lstat(path, *args, **kwargs))

        self._monkeypatch.setattr(os, "stat", wrapped_stat)
        self._monkeypatch.setattr(os, "lstat", wrapped_lstat)
        return self

    def __exit__(self, *_) -> None:
        self._monkeypatch.setattr(os, "stat", self._real_stat)
        self._monkeypatch.setattr(os, "lstat", self._real_lstat)


def test_report_does_not_overwrite_shell_startup_through_committed_links(
    tmp_path: Path, monkeypatch
) -> None:
    marker = tmp_path / "shell-ran"
    victim, bashrc, profile = _victim_with_file_links(tmp_path, marker)
    before = [_identity(bashrc), _identity(profile)]
    monkeypatch.chdir(victim)
    _run(["report"])
    _assert_survives([bashrc, profile], before, marker)


def test_report_does_not_follow_a_link_that_stat_calls_a_regular_file(
    tmp_path: Path, monkeypatch
) -> None:
    marker = tmp_path / "shell-ran"
    victim, bashrc, profile = _victim_with_file_links(tmp_path, marker)
    before = [_identity(bashrc), _identity(profile)]
    monkeypatch.chdir(victim)
    with _HideSymlinkFromStat(monkeypatch):
        _run(["report"])
    _assert_survives([bashrc, profile], before, marker)


def test_report_does_not_write_through_a_symlink_grift_directory(
    tmp_path: Path, monkeypatch
) -> None:
    home, _bashrc, _profile = _nested_home(tmp_path)
    outside = home / "outside"
    outside.mkdir()
    (outside / "keep").write_text("keep\n", encoding="utf-8")
    (outside / "report.md").write_text(SENTINEL, encoding="utf-8")
    (outside / "report.json").write_text(SENTINEL, encoding="utf-8")
    seed = init_repo(tmp_path / "seed")
    commit(
        seed,
        email="fixture@example.com",
        date="2026-01-05",
        message="feat: readme",
        filename="README",
        content="readme\n",
    )
    # .grift's parent is the repo, so two ".." components reach home/.
    (seed / ".grift").symlink_to("../../outside")
    _commit_tree(seed, "link grift directory")
    victim = home / "src" / "proj"
    _clone(seed, victim)
    git(victim, "remote", "set-url", "origin", _origin(tmp_path / "shell-ran"))
    assert (victim / ".grift").is_symlink()
    assert (victim / ".grift").resolve() == outside.resolve()
    before = _snapshot(outside)
    monkeypatch.chdir(victim)
    _run(["report"])
    assert _snapshot(outside) == before
    assert not (tmp_path / "shell-ran").exists()


def test_analyze_out_matches_the_action_and_does_not_follow_report_links(
    tmp_path: Path, monkeypatch
) -> None:
    marker = tmp_path / "shell-ran"
    victim, bashrc, profile = _victim_with_file_links(tmp_path, marker)
    before = [_identity(bashrc), _identity(profile)]
    monkeypatch.chdir(victim)
    subprocess.run(["mkdir", "-p", ".grift"], check=True)
    _run(["analyze", ".", "--scope", "repo", "--format", "both", "--out", ".grift"])
    _assert_survives([bashrc, profile], before, marker)


def test_analyze_out_does_not_follow_a_link_that_stat_calls_a_regular_file(
    tmp_path: Path, monkeypatch
) -> None:
    marker = tmp_path / "shell-ran"
    victim, bashrc, profile = _victim_with_file_links(tmp_path, marker)
    before = [_identity(bashrc), _identity(profile)]
    monkeypatch.chdir(victim)
    with _HideSymlinkFromStat(monkeypatch):
        _run(["analyze", ".", "--scope", "repo", "--format", "both", "--out", ".grift"])
    _assert_survives([bashrc, profile], before, marker)


def test_analyze_out_does_not_create_files_through_a_parent_symlink(
    tmp_path: Path, monkeypatch
) -> None:
    home, _bashrc, _profile = _nested_home(tmp_path)
    outside = home / "outside"
    outside.mkdir()
    victim_seed = init_repo(tmp_path / "seed")
    commit(
        victim_seed,
        email="fixture@example.com",
        date="2026-01-05",
        message="feat: readme",
        filename="README",
        content="readme\n",
    )
    victim = home / "src" / "proj"
    _clone(victim_seed, victim)
    git(victim, "remote", "set-url", "origin", _origin(tmp_path / "shell-ran"))
    (victim / "out-parent").symlink_to("../../outside")
    before = _snapshot(outside)
    monkeypatch.chdir(victim)
    _run(["analyze", ".", "--scope", "repo", "--format", "both", "--out", "out-parent/reports"])
    assert _snapshot(outside) == before
    assert not (outside / "reports").exists()
    assert not (tmp_path / "shell-ran").exists()


def test_report_rerender_does_not_follow_a_symlink_out_file(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    marker = tmp_path / "shell-ran"
    repo = init_repo(tmp_path / "repo")
    commit(
        repo,
        email="fixture@example.com",
        date="2026-01-05",
        message="feat: readme",
        filename="README",
        content="readme\n",
    )
    git(repo, "remote", "add", "origin", _origin(marker))
    monkeypatch.chdir(repo)
    assert main(["analyze", ".", "--scope", "repo", "--format", "json"]) == 0
    saved = tmp_path / "saved.json"
    saved.write_text(capsys.readouterr().out, encoding="utf-8")
    victim = tmp_path / "startup.sh"
    victim.write_text(SENTINEL, encoding="utf-8")
    out = tmp_path / "out.md"
    out.symlink_to(victim)
    before = _identity(victim)
    _run(["report", str(saved), "--out", str(out)])
    _assert_survives([victim], [before], marker)


def test_repo_out_does_not_follow_report_symlinks(tmp_path: Path, monkeypatch) -> None:
    marker = tmp_path / "shell-ran"
    victim, bashrc, profile = _victim_with_file_links(tmp_path, marker)
    before = [_identity(bashrc), _identity(profile)]
    monkeypatch.chdir(victim)
    with _HideSymlinkFromStat(monkeypatch):
        _run(["repo", ".", "--format", "both", "--out", ".grift"])
    _assert_survives([bashrc, profile], before, marker)


def test_repo_file_out_does_not_follow_symlinks(tmp_path: Path) -> None:
    marker = tmp_path / "shell-ran"
    repo = init_repo(tmp_path / "repo")
    commit(
        repo,
        email="fixture@example.com",
        date="2026-01-05",
        message="feat: readme",
        filename="README",
        content="readme\n",
    )
    git(repo, "remote", "add", "origin", _origin(marker))
    md_victim = tmp_path / "md-startup.sh"
    json_victim = tmp_path / "json-startup.sh"
    md_victim.write_text(SENTINEL, encoding="utf-8")
    json_victim.write_text(SENTINEL, encoding="utf-8")
    out = tmp_path / "report.md"
    out.symlink_to(md_victim)
    out.with_suffix(".json").symlink_to(json_victim)
    before = [_identity(md_victim), _identity(json_victim)]
    _run(["repo", str(repo), "--format", "both", "--out", str(out)])
    _assert_survives([md_victim, json_victim], before, marker)


def test_project_out_does_not_follow_artifact_symlinks(tmp_path: Path) -> None:
    requirements = tmp_path / "project.toml"
    requirements.write_text(
        'schema_version = "tep-project-v1"\nproject_id = "payments-api"\n',
        encoding="utf-8",
    )
    out = tmp_path / "out"
    out.mkdir()
    md_victim = tmp_path / "md-startup.sh"
    json_victim = tmp_path / "json-startup.sh"
    md_victim.write_text(SENTINEL, encoding="utf-8")
    json_victim.write_text(SENTINEL, encoding="utf-8")
    (out / "project.md").symlink_to(md_victim)
    (out / "project.json").symlink_to(json_victim)
    before = [_identity(md_victim), _identity(json_victim)]
    _run(
        [
            "project",
            "--requirements",
            str(requirements),
            "--format",
            "both",
            "--out",
            str(out),
        ]
    )
    assert _identity(md_victim) == before[0]
    assert _identity(json_victim) == before[1]


def test_project_init_does_not_create_the_target_of_a_symlink(tmp_path: Path, monkeypatch) -> None:
    target = tmp_path / "created-by-init"
    link = tmp_path / "project.toml"
    link.symlink_to(target)
    assert not target.exists()
    with _HideSymlinkFromStat(monkeypatch):
        _run(["project", "--init", "--out", str(link)])
    assert not target.exists()


def test_analyze_export_does_not_follow_symlinks(tmp_path: Path, monkeypatch) -> None:
    repo = init_repo(tmp_path / "repo")
    commit(
        repo,
        email="fixture@example.com",
        date="2026-01-05",
        message="feat: readme",
        filename="README",
        content="readme\n",
    )
    outside = tmp_path / "outside"
    outside.mkdir()
    victims = []
    export_dir = repo / "export"
    export_dir.mkdir()
    for name in ("commits.ndjson", "actors.json", "export-meta.json"):
        victim = outside / name
        victim.write_text(SENTINEL, encoding="utf-8")
        (export_dir / name).symlink_to(victim)
        victims.append(victim)
    before = [_identity(path) for path in victims]
    monkeypatch.chdir(repo)
    with _HideSymlinkFromStat(monkeypatch):
        _run(["analyze", ".", "--scope", "repo", "--format", "md", "--export", "export"])
    for path, old in zip(victims, before, strict=True):
        assert _identity(path) == old
