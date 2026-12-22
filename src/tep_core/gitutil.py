"""Git subprocess helpers. Standard library only."""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

_GIT_TIMEOUT_SECONDS = 120
_SCP_REMOTE_RE = re.compile(r"^(?:(?P<user>[^@/:]+)@)?(?P<host>\[[^]]+\]|[^/:]+):(?P<path>.+)$")
_WINDOWS_PATH_RE = re.compile(r"^[A-Za-z]:[\\/]", re.ASCII)
_FULL_GIT_OID_RE = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$", re.IGNORECASE)


class GitError(RuntimeError):
    pass


@dataclass
class GitCommit:
    sha: str
    author_email: str
    parents: tuple[str, ...]
    date: str  # YYYY-MM-DD from %ad --date=short (v0.5.9 compatible)
    subject: str
    files: tuple[str, ...] = field(default_factory=tuple)
    author_iso: str = ""  # Git %aI; never overwrite `date`
    author_name: str = ""
    numstat: tuple[tuple[str, int, int], ...] = field(default_factory=tuple)

    @property
    def is_merge(self) -> bool:
        return len(self.parents) > 1


# Configuration for every git process that reads a repository grift analyses. Such a
# repository may come from someone else (`grift verify`, `grift me --all` finds
# checkouts the user never named), and its .git/config can name commands that git runs
# on its own: an fsmonitor program, hooks, or a signature checker when
# log.showSignature is set. None of them may run.
READ_ONLY_GIT_CONFIG: tuple[str, ...] = (
    "-c",
    "safe.directory=*",
    "-c",
    "log.showSignature=false",
    "-c",
    "core.fsmonitor=false",
    "-c",
    f"core.hooksPath={os.devnull}",
)


def _run_git(repo: Path, args: list[str], timeout: int = _GIT_TIMEOUT_SECONDS) -> str:
    try:
        result = subprocess.run(  # noqa: S603
            # `log.showSignature=true` in a user's config prints each signed
            # commit's signature check into `git log` / `git show` stdout, where
            # it was read as commit fields and file names.
            [
                "git",
                *READ_ONLY_GIT_CONFIG,
                "-C",
                str(repo),
                *args,
            ],
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise GitError(f"git {' '.join(args)} timed out") from exc
    if result.returncode != 0:
        raise GitError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout


def rev_parse(repo: Path, rev: str = "HEAD") -> str:
    return _run_git(repo, ["rev-parse", rev]).strip()


def normalize_remote(url: str | None) -> str | None:
    """Return a credential-free remote identity, never a filesystem path.

    This compatibility helper keeps the historic ``host/path`` shape for
    ordinary HTTPS and SCP remotes.  Unlike the live Forge parser it is
    intentionally forgiving: query/fragment/userinfo are dropped so an
    offline report cannot disclose them.  Explicit public fetch remains
    fail-closed in ``parse_forge_locator``.
    """

    if not url:
        return None
    text = url.strip()
    if not text or text.startswith(("/", "./", "../", "~/", "\\")):
        return None
    if _WINDOWS_PATH_RE.match(text):
        return None

    host: str | None = None
    port: int | None = None
    path = ""
    if "://" in text:
        try:
            parsed = urlsplit(text)
            port = parsed.port
        except ValueError:
            return None
        if parsed.scheme.casefold() == "file" or not parsed.hostname:
            return None
        if parsed.scheme.casefold() not in {"http", "https", "ssh", "git", "git+ssh"}:
            return None
        host = parsed.hostname.casefold().rstrip(".")
        path = parsed.path
    else:
        # Remove components which must never become part of an offline
        # repository identity before parsing SCP-style syntax.
        without_suffix = text.split("#", 1)[0].split("?", 1)[0]
        authority = without_suffix.split("/", 1)[0]
        bare_port = re.fullmatch(r"(?:\[[^]]+\]|[^:]+):[0-9]+", authority)
        match = None
        if bare_port and "/" in without_suffix:
            try:
                parsed = urlsplit("//" + without_suffix)
                port = parsed.port
            except ValueError:
                return None
            if not parsed.hostname:
                return None
            host = parsed.hostname.casefold().rstrip(".")
            path = parsed.path
        else:
            match = _SCP_REMOTE_RE.fullmatch(without_suffix)
        if host is not None:
            pass
        elif match:
            raw_host = match.group("host")
            host = raw_host.strip("[]").casefold().rstrip(".")
            path = match.group("path")
        else:
            pieces = without_suffix.split("/", 1)
            if len(pieces) != 2 or "." not in pieces[0]:
                return None
            host = pieces[0].casefold().rstrip(".")
            path = pieces[1]

    if not host or any(character.isspace() for character in host):
        return None
    clean_path = path.strip("/")
    if clean_path.endswith(".git"):
        clean_path = clean_path[:-4]
    parts = clean_path.split("/") if clean_path else []
    if any(part in {"", ".", ".."} for part in parts):
        return None
    rendered_host = f"[{host}]" if ":" in host else host
    if port is not None:
        rendered_host = f"{rendered_host}:{port}"
    return "/".join((rendered_host, *parts))


def raw_remote_url(repo: Path, name: str = "origin") -> str | None:
    try:
        return _run_git(repo, ["remote", "get-url", name]).strip() or None
    except GitError:
        return None


def remote_url(repo: Path, name: str = "origin") -> str | None:
    return normalize_remote(raw_remote_url(repo, name))


def repository_identity(repo: Path, *, include_local_path: bool) -> dict[str, object]:
    # The resolved name: `grift verify --repo .` run inside the checkout must name it
    # the way the report did (Path(".").name is empty).
    payload: dict[str, object] = {
        "name": repo.resolve().name,
        "remote": remote_url(repo),
    }
    if include_local_path:
        payload["path"] = str(repo.resolve())
    return payload


# Every field is NUL-terminated and each record starts with a NUL. A subject or
# author name can hold 0x1f or U+2028; with 0x1f separators and `splitlines()`
# such a commit was dropped, or lost its author time, name and paths. NUL
# cannot occur in a commit header, and `--name-only` quotes unusual paths.
_LOG_FORMAT = "%x00%H%x00%ae%x00%P%x00%ad%x00%s%x00%aI%x00%an%x00"
_LOG_FIELDS = 7


def read_commits(repo: Path, *, include_files: bool = False) -> list[GitCommit]:
    """Read commit metadata. File names are optional (vendor heuristic)."""
    args = ["log", f"--format={_LOG_FORMAT}", "--date=short"]
    if include_files:
        args.append("--name-only")
    raw = _run_git(repo, args)
    return _parse_log(raw, include_files=include_files)


def _parse_log(raw: str, *, include_files: bool) -> list[GitCommit]:
    tokens = raw.split("\x00")
    stray = (len(tokens) - 1) % (_LOG_FIELDS + 1)
    if tokens[0].strip() or stray:
        raise GitError(
            f"git log output does not split into commits of {_LOG_FIELDS} fields "
            f"(observed {len(tokens) - 1} fields, {stray} left over, "
            f"leading {tokens[0][:40]!r})"
        )
    commits: list[GitCommit] = []
    # tokens[0] precedes the first record; each record is 7 fields + its tail.
    for start in range(1, len(tokens) - _LOG_FIELDS, _LOG_FIELDS + 1):
        sha, email, parents, date, subject, author_iso, author_name = tokens[
            start : start + _LOG_FIELDS
        ]
        tail = tokens[start + _LOG_FIELDS]
        files = (
            tuple(line.strip() for line in tail.split("\n") if line.strip())
            if include_files
            else ()
        )
        commits.append(
            GitCommit(
                sha=sha,
                author_email=email,
                parents=tuple(p for p in parents.split() if p),
                date=date,
                subject=subject,
                author_iso=author_iso,
                author_name=author_name,
                files=files,
            )
        )
    return commits


def coauthor_shas(repo: Path) -> set[str]:
    try:
        raw = _run_git(repo, ["log", "--grep=Co-authored-by", "--format=%H", "-i"])
    except GitError:
        return set()
    return {
        line.strip()
        for line in raw.splitlines()
        if _FULL_GIT_OID_RE.fullmatch(line.strip()) is not None
    }


def read_numstat(repo: Path, rev: str | None = None) -> dict[str, tuple[tuple[str, int, int], ...]]:
    args = ["log", "--format=%H", "--numstat"]
    if rev:
        args.extend([rev, "--"])
    raw = _run_git(repo, args)
    table: dict[str, tuple[tuple[str, int, int], ...]] = {}
    sha = ""
    rows: list[tuple[str, int, int]] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        if "\t" not in line and _FULL_GIT_OID_RE.fullmatch(line.strip()) is not None:
            if sha:
                table[sha] = tuple(rows)
            sha = line.strip()
            rows = []
            continue
        parts = line.split("\t")
        if len(parts) != 3 or not sha:
            continue
        added, deleted, path = parts
        if added == "-" or deleted == "-":
            continue
        try:
            rows.append((path, int(added), int(deleted)))
        except ValueError:
            continue
    if sha:
        table[sha] = tuple(rows)
    return table


def apply_numstat(
    commits: list[GitCommit], table: dict[str, tuple[tuple[str, int, int], ...]]
) -> None:
    for commit in commits:
        commit.numstat = table.get(commit.sha, ())


def read_name_status(repo: Path, rev: str | None = None) -> dict[str, tuple[str, ...]]:
    """Read diff status letters (A/C/M/D/R/...) per commit without reading file contents."""
    args = ["log", "--format=%H", "--name-status"]
    if rev:
        args.extend([rev, "--"])
    raw = _run_git(repo, args)
    table: dict[str, tuple[str, ...]] = {}
    sha = ""
    statuses: list[str] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        if "\t" not in line and _FULL_GIT_OID_RE.fullmatch(line.strip()) is not None:
            if sha:
                table[sha] = tuple(statuses)
            sha = line.strip()
            statuses = []
            continue
        parts = line.split("\t")
        if len(parts) < 2 or not sha:
            continue
        code = parts[0].strip()
        if code:
            statuses.append(code[0].upper())
    if sha:
        table[sha] = tuple(statuses)
    return table
