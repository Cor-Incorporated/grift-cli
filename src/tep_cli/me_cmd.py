"""`grift me` — the person's own summary in one command (0.9.7, A1).

Before 0.9.7 the person-facing summary needed three steps: `grift identity
--init`, editing two commented lines by hand to record consent, and `grift
actor ID REPO --identity FILE`.  `grift me` does the same thing in one run:

1. it finds the person's commits by `git config user.email` (or `--email`);
2. it shows, on the terminal, which emails and how many commits it will count;
3. it asks the person to type ``yes`` (non-interactive runs need ``--yes``),
   the same consent gate `grift contribute` uses — the consent is the person's
   own act, never a default (norms §4, T7);
4. it writes an identity-v2 file with digests only (a private temporary file,
   or ``--save-identity FILE``) and runs `grift actor` with it.

The analysis is exactly `grift actor`'s: same parser, same defaults, same JSON,
so `grift verify` recomputes it with the saved identity file.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from argparse import Namespace
from pathlib import Path

from tep_core.checkouts import (
    find_checkouts,
    group_by_history,
    has_hidden_relative_segment,
    is_linked_worktree,
    is_promisor_repo,
    resolve_git_root,
)
from tep_core.gitutil import GitError, _run_git
from tep_core.person_window import Window
from tep_core.identity import (
    CANONICAL_ID_PATTERN,
    CANONICAL_ID_RE,
    RECORDED_EXPLICIT_CONSENT,
    RESERVED_ACTOR_HASH_RE,
)
from tep_core.identity_init import (
    author_email_counts,
    author_name_for_emails,
    dedupe_emails,
    derive_canonical_id,
    derive_canonical_id_from_name,
    render_identity_template,
)

SUBJECT_AUTHORITY = "subject-authorization"


def _fail(message: str, code: int = 2) -> int:
    sys.stderr.write(f"me: {message}\n")
    return code


def consented_identity(canonical_id: str, emails: list[str]) -> str:
    """identity-v2 text for one person, with the consent the person just gave."""

    template = render_identity_template(canonical_id, emails)
    return template.replace(
        f'# consent = "{RECORDED_EXPLICIT_CONSENT}"', f'consent = "{RECORDED_EXPLICIT_CONSENT}"'
    ).replace(f'# authority = "{SUBJECT_AUTHORITY}"', f'authority = "{SUBJECT_AUTHORITY}"')


def _mailmap_aliases(repo: Path, given: set[str]) -> set[str]:
    """Emails the repository's .mailmap (at HEAD) joins to one of the given emails.

    The repository declares them the same person; grift me still counts only what the
    person adds with --email, as `grift actor` counts identity emails only.
    """

    from tep_core.attribution import read_mailmap_at_revision
    from tep_core.identity import normalize_email

    try:
        entries = read_mailmap_at_revision(repo, "HEAD").entries
    except (GitError, ValueError, OSError, subprocess.TimeoutExpired):
        return set()
    found: set[str] = set()
    for entry in entries:
        canonical, alias = normalize_email(entry.canonical_email), normalize_email(entry.alias_email)
        if canonical in given:
            found.add(alias)
        if alias in given:
            found.add(canonical)
    return found


def other_emails(repo: Path, emails: list[str]) -> list[tuple[str, int]]:
    """Emails not given that carry an author name the given emails also carry.

    grift groups a person's commits by email, so commits under a second address
    (work and personal, an old address) are left out unless the person adds it.
    Measured on public OSS in 2026-12: one contributor's count moved by 1,492
    commits between name-based and email-based grouping.
    """

    from tep_core.identity import normalize_email
    from tep_core.origin import is_bot_email

    given = set(emails)
    rows = [
        line.split("\x00", 1)
        for line in _run_git(repo, ["log", "--format=%ae%x00%an"]).splitlines()
        if "\x00" in line
    ]
    names = {name.strip() for email, name in rows if normalize_email(email) in given}
    aliases = _mailmap_aliases(repo, given)
    counts: dict[str, int] = {}
    for email, name in rows:
        address = normalize_email(email)
        related = name.strip() in names or address in aliases
        if related and address not in given and not is_bot_email(address):
            counts[address] = counts.get(address, 0) + 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def disclosure(
    canonical_id: str, counted: list[tuple[str, int]], others: list[tuple[str, int]] | None = None
) -> str:
    rows = "\n".join(f"  - {email}: {count} 件" for email, count in counted)
    extra = ""
    if others:
        listed = "\n".join(f"  - {email}: {count} 件" for email, count in others)
        extra = (
            "同じ著者名で、ほかのメールでも変更が書かれています。あなたのものなら、"
            "--email で足してください（足さないと数えません）。\n"
            f"{listed}\n"
        )
    return (
        f"grift me は、次のメールで書かれた変更を、あなた（{canonical_id}）の変更として数えます。\n"
        f"{rows}\n"
        f"{extra}"
        "数えた結果から、本人向けの 1 枚（進め方の文・面談で確認したいこと・根拠の表）を作ります。\n"
        "計算はこの PC の中だけで行い、どこにも送りません。\n"
        "続けると、この実行に本人の同意の記録"
        f"（consent = {RECORDED_EXPLICIT_CONSENT}、authority = {SUBJECT_AUTHORITY}）を付けます。\n"
        "あなた自身の変更であることを確かめてから続けてください。"
        "ほかの人の記録に代わりに同意することはできません（docs/norms.md 4 条）。\n"
    )


def _emails(args: Namespace, repo: Path) -> list[str]:
    given = dedupe_emails(getattr(args, "emails", None) or [])
    if given:
        return given
    try:
        configured = _run_git(repo, ["config", "user.email"]).strip()
    except GitError:
        configured = ""
    return dedupe_emails([configured]) if configured else []


def _canonical_id(args: Namespace, repo: Path, emails: list[str]) -> str | None:
    explicit = getattr(args, "canonical_id", None)
    if explicit:
        return explicit
    name = author_name_for_emails(repo, emails)
    return (derive_canonical_id_from_name(name) if name else None) or derive_canonical_id(emails[0])


def _confirmed(args: Namespace, text: str) -> int | None:
    """``None`` when the person agreed; otherwise the exit code to return."""

    if getattr(args, "yes", False):
        sys.stderr.write(text + "--yes が指定されたので、同意として続けます。\n")
        return None
    if not sys.stdin.isatty():
        sys.stderr.write(
            text + "非対話の環境では、内容を確かめたうえで --yes を指定してください。\n"
        )
        return 2
    sys.stderr.write(text + "続けるなら yes と入力してください: ")
    sys.stderr.flush()
    if sys.stdin.readline().strip() != "yes":
        sys.stderr.write("中止しました。何も書いていません。\n")
        return 1
    return None


def _recorded_inputs(args: Namespace) -> dict:
    """What `grift verify` needs to rerun `grift me` under the same conditions."""

    return {
        "as_of": getattr(args, "as_of", None),
        "disclosure_level": getattr(args, "disclosure_level", None),
        "anonymized": bool(getattr(args, "anonymize", False)),
        "since": getattr(args, "since", None),
        "window": getattr(args, "window", None),
        "recent_days": getattr(args, "recent_days", None),
    }


def _window(args: Namespace, repos: list[Path]) -> Window:
    from tep_core.person_window import resolve_window
    from tep_core.timeline import head_day

    rev = getattr(args, "rev", None)
    return resolve_window(
        mode=getattr(args, "window", None),
        since=getattr(args, "since", None),
        as_of=getattr(args, "as_of", None),
        recent_days=getattr(args, "recent_days", None),
        head_days=[head_day(repo, rev) for repo in repos],
    )


def _digests(identity: Path) -> set[str]:
    from tep_core.identity import load_identity

    loaded = load_identity(identity)
    return {digest for actor in loaded.actors for digest in (actor.email_sha256 or ())}


def _timelines(
    repo: Path, digests: set[str], rev: str | None, window: Window
) -> tuple[list[dict], list[str], list[dict]]:
    """The person's changes, the days of their merges, and every human's changes in the
    project, all cut to the run's window (ADR-0008 R3).

    Commits reachable from `--rev` (default HEAD), from `--since` and up to `--as-of`
    when given; without `--as-of` every reachable commit counts, as in the actor report.
    """

    from tep_core.identity import email_identity_sha256
    from tep_core.origin import is_bot_email
    from tep_core.timeline import merge_days, records_by_email

    by_email = records_by_email(repo, rev, until=window.as_of, since=window.since)
    person: list[dict] = []
    project: list[dict] = []
    for email, rows in by_email.items():
        mine = email_identity_sha256(email) in digests
        if mine:
            person.extend(rows)
        if mine or not is_bot_email(email):
            project.extend(rows)
    merges = merge_days(repo, digests, rev, until=window.as_of, since=window.since)
    return (
        sorted(person, key=lambda row: row["day"]),
        merges,
        sorted(project, key=lambda row: row["day"]),
    )


def _parent(args: Namespace) -> tuple[Path | None, str | None]:
    """`--parent-repo` and the commit it is read at (pinned when verify recomputes)."""

    from tep_core.timeline import resolve_revision

    parent = getattr(args, "parent_repo", None)
    if parent is None:
        return None, None
    return parent, resolve_revision(parent, getattr(args, "parent_head", None))


def _copy_matches(
    repos: list[Path],
    digests: set[str],
    rev: str | None,
    mine: list[set[str]],
    parent: tuple[Path | None, str | None],
    *,
    skip_failed: bool = False,
) -> list[set[str]]:
    """Per project, the person's commits whose patch equals another author's commit in
    another project of the run or in the parent repository (ADR-0008 R5)."""

    from tep_core.copycheck import author_shas, others_table, patch_ids, same_patch

    if len(repos) < 2 and parent[0] is None:
        return [set() for _repo in repos]
    ids: list[dict[str, str]] = []
    for repo in repos:
        try:
            ids.append(patch_ids(repo, rev))
        except GitError:
            if not skip_failed:
                raise
            ids.append({})
    others = []
    for repo, table in zip(repos, ids):
        if not table:
            others.append({})
            continue
        try:
            own = author_shas(repo, digests, rev)
        except GitError:
            if not skip_failed:
                raise
            others.append({})
            continue
        others.append({sha: patch for sha, patch in table.items() if sha not in own})
    upstream = others_table(parent[0], digests, parent[1]) if parent[0] else {}
    return [
        same_patch(mine[i], ids[i], [t for j, t in enumerate(others) if j != i] + [upstream])
        for i in range(len(repos))
    ]


def _assemble(
    names: list[str],
    repos: list[Path],
    identity: Path,
    canonical_id: str,
    args: Namespace,
    window: Window,
    *,
    scope: dict | None = None,
    skip_failed: bool = False,
) -> tuple[dict, list[tuple[str, str]], list[tuple[str, dict]]]:
    """Analyse every repository and build person-v1; `grift me` and `grift verify` share it."""

    from tep_core.copycheck import root_cues
    from tep_core.report import render_markdown
    from tep_core.timeline import resolve_revision

    digests, rev = _digests(identity), getattr(args, "rev", None)
    parent = _parent(args)
    resolved = resolve_revision(repos[0], rev) if rev else None
    kept_names: list[str] = []
    kept_repos: list[Path] = []
    seen = []
    failed_names: list[str] = []
    total = len(repos)
    show_progress = total >= 5 and skip_failed
    for index, (name, repo) in enumerate(zip(names, repos), 1):
        if show_progress:
            sys.stderr.write(f"[{index}/{total}] 分析中: {name}\n")
            sys.stderr.flush()
        try:
            actor_report, repo_report = _analyze(repo, canonical_id, identity, args)
            tl = _timelines(repo, digests, rev, window)
        except (GitError, RuntimeError) as exc:
            if not skip_failed:
                raise
            failed_names.append(name)
            sys.stderr.write(
                f"警告: {name} の履歴を読み取れなかったためスキップしました（{str(exc).splitlines()[0][:120]}）。\n"
            )
            continue
        kept_names.append(name)
        kept_repos.append(repo)
        seen.append((actor_report, repo_report, *tl))
    if not seen:
        raise _Stop("読み取れるリポジトリがありませんでした（すべて履歴不完全または読み取り失敗）。")
    if failed_names and scope is not None:
        scope = {**scope, "projects_counted": len(kept_repos)}
    if show_progress and len(kept_repos) >= 2:
        sys.stderr.write(f"プロジェクト間の重複差分を照合中（{len(kept_repos)} リポジトリ）...\n")
        sys.stderr.flush()
    matches = _copy_matches(
        kept_repos,
        digests,
        rev,
        [{row["sha"] for row in item[2]} for item in seen],
        parent,
        skip_failed=skip_failed,
    )
    cues = []
    for repo, item, found in zip(kept_repos, seen, matches):
        try:
            rc = root_cues(repo, item[2], rev)
        except GitError:
            if not skip_failed:
                raise
            rc = {"authored_before_root": 0, "first_root_day": None, "bulk_root_files": None}
        cues.append(
            {
                "same_patch_as_others": len(found),
                "compared_with_projects": len(kept_repos) - 1,
                "compared_with_parent": parent[0] is not None,
                **rc,
            }
        )
    detail = bool(getattr(args, "detail", False))
    summaries = [(name, render_markdown(item[0], detail=detail)) for name, item in zip(kept_names, seen)]
    actor_reports = [(name, item[0]) for name, item in zip(kept_names, seen)]
    document = _person_document(
        kept_names,
        kept_repos,
        seen,
        matches,
        cues,
        canonical_id,
        args,
        window,
        scope,
        (parent[1], resolved),
    )
    return document, summaries, actor_reports


def _person_document(
    names: list[str],
    repos: list[Path],
    seen: list[tuple],
    matches: list[set[str]],
    cues: list[dict],
    canonical_id: str,
    args: Namespace,
    window: Window,
    scope: dict | None,
    pinned: tuple[str | None, str | None],
) -> dict:
    from tep_core.person import build_person, vertical_row
    from tep_core.timeline import summarize
    from tep_core.version import DEFINITION_VERSION, __version__
    from tep_core.workflow import integration_style

    rev = getattr(args, "rev", None)
    rows, pooled, pooled_merges = [], [], []
    for name, repo, item, found, cue in zip(names, repos, seen, matches, cues):
        actor_report, repo_report, person_records, merges, project_records = item
        kept = [row for row in person_records if row["sha"] not in found]
        pooled += kept
        pooled_merges += merges
        person = summarize(kept, merge_days=merges, recent=window.recent)
        style = integration_style(repo, rev, until=window.as_of)
        row = vertical_row(
            name, person, summarize(project_records), actor_report, repo_report, style,
            window.period_days,
        )
        rows.append({**row, "copy_checks": cue})
    person = build_person(
        canonical_id,
        rows,
        tool_version=__version__,
        definition_version=DEFINITION_VERSION,
        identity_digest=(seen[0][0].get("provenance") or {}).get("identity_digest"),
        inputs={**_recorded_inputs(args), "parent_repo_head": pinned[0], "rev": pinned[1]},
        pooled_timeline=summarize(
            sorted(pooled, key=lambda row: row["day"]),
            merge_days=sorted(pooled_merges),
            recent=window.recent,
        ),
        window=window.record(),
        scope=scope,
    )
    if getattr(args, "anonymize", False):
        from tep_core.sanitize import sanitize_person_v1

        person = sanitize_person_v1(person)
    return person


def recompute_person(
    document: dict, repos: list[Path], identity: Path, parent_repo: Path | None = None
) -> dict:
    """Rebuild a person-v1 document from the repositories, in the recorded order.

    The project names are the recorded ones: a receiver's clone may have another
    directory name, and the name is not an observation.
    """

    inputs = (document.get("provenance") or {}).get("inputs") or {}
    pinned = inputs.get("parent_repo_head")
    if pinned and parent_repo is None:
        raise ValueError("この記録は --parent-repo と突き合わせて作られています。--parent-repo を渡してください")
    is_anonymized = bool(inputs.get("anonymized"))
    args = Namespace(
        as_of=inputs.get("as_of"),
        disclosure_level=inputs.get("disclosure_level"),
        anonymize=is_anonymized,
        since=inputs.get("since"),
        window=inputs.get("window"),
        recent_days=inputs.get("recent_days"),
        rev=inputs.get("rev"),
        detail=False,
        parent_repo=parent_repo if pinned else None,
        parent_head=pinned,
    )
    canonical_id = (document.get("subject") or {}).get("canonical_id")
    if is_anonymized:
        from tep_core.identity import load_identity

        loaded = load_identity(identity)
        if len(loaded.actors) == 1:
            canonical_id = loaded.actors[0].canonical_id
    names = [str(project.get("project")) for project in document.get("projects") or []]
    window = _window(args, repos)
    person, _summaries, _reports = _assemble(
        names, repos, identity, canonical_id, args, window, scope=document.get("scope")
    )
    return person


def _common_flags(args: Namespace) -> list[str]:
    argv: list[str] = []
    for flag, name in (("--as-of", "as_of"), ("--disclosure-level", "disclosure_level"), ("--rev", "rev")):
        value = getattr(args, name, None)
        if value is not None:
            argv += [flag, str(value)]
    if getattr(args, "anonymize", False):
        argv.append("--anonymize")
    return argv


def _analyze(repo: Path, canonical_id: str, identity: Path, args: Namespace) -> tuple[dict, dict]:
    """The person's actor report and the repository's report, both report-v2.

    The repository report is read only for project-wide counts (ADR-0006 R3); it is
    never written out, because its actor directory names other people.
    """

    import io
    import json
    from contextlib import redirect_stderr, redirect_stdout

    from tep_cli.options import build_parser
    from tep_cli.subject import run_actor, run_repo

    flags = _common_flags(args)
    notices = io.StringIO()
    with (
        tempfile.TemporaryDirectory(prefix="grift-me-") as temporary,
        redirect_stdout(io.StringIO()),
        redirect_stderr(notices),
    ):
        actor_path, repo_path = Path(temporary) / "actor.json", Path(temporary) / "repo.json"
        actor_argv = ["actor", canonical_id, str(repo), "--identity", str(identity)]
        if run_actor(build_parser().parse_args([*actor_argv, "--format", "json", "--out", str(actor_path), *flags])):
            raise RuntimeError(f"grift actor failed for {repo}: {notices.getvalue().strip()[-300:]}")
        repo_flags = [flag for flag in flags if flag]  # same window and revision
        if run_repo(build_parser().parse_args(["repo", str(repo), "--format", "json", "--out", str(repo_path), *repo_flags])):
            raise RuntimeError(f"grift repo failed for {repo}: {notices.getvalue().strip()[-300:]}")
        return (
            json.loads(actor_path.read_text(encoding="utf-8")),
            json.loads(repo_path.read_text(encoding="utf-8")),
        )


def _project_names(repos: list[Path]) -> list[str]:
    names: list[str] = []
    for repo in repos:
        base = repo.resolve().name or "repo"
        name, index = base, 2
        while name in names:
            name, index = f"{base}-{index}", index + 1
        names.append(name)
    return names


def _demoted(summary: str, project: str) -> list[str]:
    lines = summary.splitlines()
    body = lines[1:] if lines and lines[0].startswith("# ") else lines
    return [f"## {project}", *[("#" + line if line.startswith("#") else line) for line in body]]


def _compose(
    canonical_id: str,
    person: dict,
    summaries: list[tuple[str, str]],
    *,
    actor_reports: list[tuple[str, dict]] | None = None,
    feedback_sheet: bool = False,
    feedback_all: bool = False,
    detail: bool = False,
    include_small_details: bool = False,
    top_n: int = 5,
    skipped_count: int = 0,
) -> str:
    from tep_core.person_render import render_person_detail, render_person_summary

    if detail:
        return render_person_detail(
            canonical_id,
            person,
            actor_reports=actor_reports,
            include_small_details=include_small_details,
            feedback_sheet=feedback_sheet or feedback_all,
            feedback_all=feedback_all,
        )
    return render_person_summary(
        canonical_id,
        person,
        actor_reports=actor_reports,
        top_n=top_n,
        skipped_count=skipped_count,
        feedback_sheet=feedback_sheet or feedback_all,
        feedback_all=feedback_all,
    )


def _write(args: Namespace, markdown: str, document: dict, actor_reports: list[tuple[str, dict]]) -> int:
    from tep_cli.output import encode_json

    fmt = getattr(args, "format", None) or "md"
    out: Path | None = getattr(args, "out", None)
    many = len(actor_reports) >= 2
    if out is None:
        sys.stdout.write(markdown if fmt == "md" else encode_json(document))
        if fmt == "both":
            sys.stdout.write("\n" + markdown)
        return 0
    if out.suffix.lower() in {".json", ".md"}:
        if many:
            return _fail("複数のプロジェクトを渡したときは、--out にフォルダを指定してください")
        target_md, target_json = out.with_suffix(".md"), out.with_suffix(".json")
    else:
        out.mkdir(parents=True, exist_ok=True)
        target_md, target_json = out / "me.md", out / "me.json"
    if fmt in {"md", "both"}:
        target_md.parent.mkdir(parents=True, exist_ok=True)
        target_md.write_text(markdown, encoding="utf-8")
    if fmt in {"json", "both"}:
        target_json.parent.mkdir(parents=True, exist_ok=True)
        target_json.write_text(encode_json(document), encoding="utf-8")
        # Each report-v2 names its repository and remote; with --hide-names or --anonymize
        # only the person-v1 record is written, and grift verify recomputes that.
        if many and not getattr(args, "hide_names", False) and not getattr(args, "anonymize", False):
            folder = target_json.parent / "repos"
            folder.mkdir(exist_ok=True)
            for project, report in actor_reports:
                (folder / f"{project}.json").write_text(encode_json(report), encoding="utf-8")
    return 0


def _format_merged_others(others: list[str]) -> str:
    if len(others) <= 5:
        return "、".join(others)
    return f"{'、'.join(others[:3])} ほか {len(others) - 3} 件"


def _one_per_history(
    repos: list[Path],
    names: list[str],
    counted: list[tuple[str, list[tuple[str, int]]]],
    rev: str | None,
    *,
    discovery_roots: tuple[Path, ...] = (),
) -> tuple[list[Path], list[str], list[tuple[str, list[tuple[str, int]]]], list[str]]:
    """Keep one checkout per history (ADR-0008 R2): prefer complete clones over
    promisor/partial clones, primary working trees over linked worktrees, non-hidden
    paths over dot-prefixed scratch directories, then the checkout holding the most of
    the person's commits (first given on a tie). Commits that only another checkout of
    the same history holds are not counted; the note says so."""

    kept: list[int] = []
    group_others: list[tuple[int, list[int]]] = []
    promisor_cache: dict[int, bool] = {}
    for members in group_by_history(repos, rev):
        if len(members) > 1:
            for i in members:
                if i not in promisor_cache:
                    promisor_cache[i] = is_promisor_repo(repos[i])
        best = max(
            members,
            key=lambda i: (
                0 if promisor_cache.get(i, False) else 1,
                0 if is_linked_worktree(repos[i]) else 1,
                0 if has_hidden_relative_segment(repos[i], discovery_roots) else 1,
                sum(count for _e, count in counted[i][1]),
                -i,
            ),
        )
        kept.append(best)
        other_indices = [i for i in members if i != best]
        if other_indices:
            group_others.append((best, other_indices))
    kept.sort()
    kept_repos = [repos[i] for i in kept]
    kept_names = _project_names(kept_repos)
    final_name_by_index = {orig_i: final_name for orig_i, final_name in zip(kept, kept_names)}
    notes: list[str] = []
    for best, other_indices in group_others:
        best_name = final_name_by_index[best]
        others = [names[i] for i in other_indices]
        notes.append(
            f"{best_name} と {_format_merged_others(others)} は根元の変更が同じ履歴なので、"
            f"1 つのプロジェクトとして数えます（数えるのは {best_name}。ほかの作業木にだけある"
            "変更は数えません）。"
        )
    return (
        kept_repos,
        kept_names,
        [(name, counted[i][1]) for name, i in zip(kept_names, kept)],
        notes,
    )


def _given_repos(args: Namespace) -> tuple[list[Path], bool, tuple[Path, ...]]:
    """The checkouts to read, whether folder discovery ran, and discovery roots (ADR-0008 R1).

    When a non-git folder (such as ~/Developer or a parent directory holding multiple
    repositories/worktrees) is passed or used as `.`, subdirectories are scanned
    automatically unless `--single` is set. Linked worktrees are excluded by default
    during folder discovery unless `--include-worktrees` is specified.
    """

    folders = getattr(args, "all_dirs", None)
    named = list(getattr(args, "repos", None) or [])
    single = bool(getattr(args, "single", False))
    exclude = list(getattr(args, "exclude", None) or [])
    include_worktrees = bool(getattr(args, "include_worktrees", False))

    if single and folders:
        raise ValueError("--single と --all は一緒に使えません")
    if single and exclude:
        raise ValueError("--exclude は --all またはフォルダ横断探索と一緒に使います")
    if single and len(named) >= 2:
        raise ValueError("--single は 1 つのリポジトリにだけ使えます")

    if folders:
        if named:
            raise ValueError("--all と REPO は一緒に使えません")
        if getattr(args, "rev", None):
            raise ValueError("--rev は、プロジェクトを 1 つだけ渡したときに使えます")
        found = find_checkouts(folders, exclude, include_worktrees=include_worktrees)
        if not found:
            raise ValueError("指定したフォルダの下に git の作業木が見つかりません")
        sys.stderr.write(
            f"{len(found)} 個の git の作業木を見つけました。あなたの変更がある履歴を数えます。\n"
        )
        return found, True, tuple(folders)

    if single:
        target = named[0] if named else Path(".")
        root = resolve_git_root(target)
        if root is None:
            raise _Stop(f"not a git repository: {target}")
        return [root], False, ()

    targets = named or [Path(".")]
    collected: list[Path] = []
    discovered = False
    roots: list[Path] = []
    for target in targets:
        if not target.exists():
            raise _Stop(f"not a git repository: {target}")
        root = resolve_git_root(target)
        if root is not None:
            collected.append(root)
            continue
        if getattr(args, "rev", None):
            raise ValueError("--rev は、プロジェクトを 1 つだけ渡したときに使えます")
        sub = find_checkouts([target], exclude, include_worktrees=include_worktrees)
        if not sub:
            raise ValueError("指定したフォルダの下に git の作業木が見つかりません")
        discovered = True
        roots.append(target)
        collected.extend(sub)

    if exclude and not discovered:
        raise ValueError("--exclude は --all またはフォルダ横断探索と一緒に使います")

    unique = list(dict.fromkeys(collected))
    if discovered:
        sys.stderr.write(
            f"{len(unique)} 個の git の作業木を見つけました。あなたの変更がある履歴を数えます。\n"
        )
    return unique, discovered, tuple(roots)


def _scope(args: Namespace, found: int, counted: int, *, discovered: bool = False) -> dict:
    """How the projects were chosen (ADR-0008 R1/R7); recorded as declared, not recomputed."""

    if discovered or getattr(args, "all_dirs", None):
        mode = "all"
    elif getattr(args, "repos", None):
        mode = "chosen"
    else:
        mode = "this"
    return {
        "mode": mode,
        "checkouts_found": found if mode == "all" else None,
        "projects_counted": counted,
        "names_hidden": bool(getattr(args, "hide_names", False) or getattr(args, "anonymize", False)),
        **(
            {"anonymized": True}
            if getattr(args, "anonymize", False)
            else {}
        ),
    }


class _Stop(Exception):
    """A reason to stop before anything is written; run_me prints it and exits 2."""


Counted = list[tuple[str, list[tuple[str, int]]]]


def _counts(
    repos: list[Path], names: list[str], emails: list[str], *, skip_broken: bool
) -> tuple[list[Path], list[str], Counted, int]:
    """Commits per given email in each checkout. With folder discovery, a checkout git
    cannot read (no commits yet, a pruned worktree) is skipped and counted, not fatal."""

    kept, kept_names, counted, skipped = [], [], [], 0
    for name, repo in zip(names, repos):
        try:
            counts = dict(author_email_counts(repo))
        except GitError:
            if not skip_broken:
                raise
            skipped += 1
            continue
        kept.append(repo)
        kept_names.append(name)
        counted.append((name, [(email, counts.get(email, 0)) for email in emails]))
    return kept, kept_names, counted, skipped


def _select(args: Namespace) -> tuple[list[Path], list[str], Counted, int, list[str], bool, int]:
    """The checkouts to count, their names and counts, how many were found, emails, discovered, skipped."""

    repos, discovered, discovery_roots = _given_repos(args)
    found = len(repos)
    if len(repos) >= 2 and getattr(args, "rev", None):
        raise _Stop("--rev は、プロジェクトを 1 つだけ渡したときに使えます")
    emails = dedupe_emails(getattr(args, "emails", None) or [])
    if not emails:
        config_repos = [Path(".")] if discovered else repos
        emails = dedupe_emails([address for repo in config_repos for address in _emails(args, repo)])
        if not emails and discovered:
            emails = dedupe_emails([address for repo in repos for address in _emails(args, repo)])
    if not emails:
        raise _Stop("git config user.email が空です。--email で自分のメールを指定してください")
    repos, names, counted, skipped = _counts(
        repos, _project_names(repos), emails, skip_broken=discovered
    )
    skipped_total = skipped
    if skipped:
        sys.stderr.write(f"読めない作業木（変更が無い・壊れている）が {skipped} 個あったので、外しました。\n")
    if discovered:
        mine = [i for i, (_n, rows) in enumerate(counted) if any(c for _e, c in rows)]
        repos, names, counted = [repos[i] for i in mine], [names[i] for i in mine], [counted[i] for i in mine]
    repos, names, counted, merged = _one_per_history(
        repos, names, counted, getattr(args, "rev", None), discovery_roots=discovery_roots
    )
    for note in merged:
        sys.stderr.write(note + "\n")
    if discovered:
        promisor_skipped: list[str] = []
        complete_indices: list[int] = []
        for index, repo in enumerate(repos):
            if is_promisor_repo(repo):
                promisor_skipped.append(names[index])
            else:
                complete_indices.append(index)
        if promisor_skipped:
            skipped_total += len(promisor_skipped)
            sys.stderr.write(
                f"履歴が不完全（partial clone / promisor）な作業木が {len(promisor_skipped)} 個"
                f"あったので、外しました（{_format_merged_others(promisor_skipped)}）。\n"
            )
            repos = [repos[i] for i in complete_indices]
            names = [names[i] for i in complete_indices]
            counted = [counted[i] for i in complete_indices]
            if not repos:
                raise _Stop(
                    "見つかった作業木はすべて partial clone（promisor）のためオフラインで集計できません。"
                    "完全なクローンで実行してください"
                )
    min_commits = int(getattr(args, "min_commits", 0) or 0)
    if min_commits > 0:
        kept_indices = [
            i for i, (_name, rows) in enumerate(counted) if sum(c for _e, c in rows) >= min_commits
        ]
        dropped = len(repos) - len(kept_indices)
        if dropped:
            skipped_total += dropped
            sys.stderr.write(
                f"変更が {min_commits} 件未満のリポジトリが {dropped} 個あったので、外しました（--min-commits {min_commits}）。\n"
            )
        repos = [repos[i] for i in kept_indices]
        names = [names[i] for i in kept_indices]
        counted = [counted[i] for i in kept_indices]
        if not repos:
            raise _Stop(f"変更が {min_commits} 件以上のリポジトリが見つかりません（--min-commits {min_commits}）")
    names = _project_names(repos)
    counted = [(name, rows) for name, (_old, rows) in zip(names, counted)]
    if not any(count for _name, rows in counted for _email, count in rows):
        raise _Stop(
            "このメールで書かれた変更が見つかりません。`grift identity --list` で"
            "メールを確かめ、--email で指定してください"
        )
    return repos, names, counted, found, emails, discovered, skipped_total


def _identity_id(args: Namespace, repos: list[Path], emails: list[str]) -> str:
    canonical_id = getattr(args, "canonical_id", None)
    for repo in repos:
        canonical_id = canonical_id or _canonical_id(args, repo, emails)
    if (
        not canonical_id
        or not CANONICAL_ID_RE.fullmatch(canonical_id)
        or RESERVED_ACTOR_HASH_RE.fullmatch(canonical_id)
    ):
        raise _Stop(f"--id を指定してください（{CANONICAL_ID_PATTERN} に合う名前）")
    return canonical_id


def _consent(args: Namespace, repos: list[Path], counted: Counted, emails: list[str], canonical_id: str) -> int | None:
    others: dict[str, int] = {}
    for repo in repos:
        try:
            for email, count in other_emails(repo, emails):
                others[email] = others.get(email, 0) + count
        except GitError:
            continue
    listed = (
        counted[0][1]
        if len(repos) == 1
        else [(f"{name}: {email}", count) for name, rows in counted for email, count in rows]
    )
    ordered = sorted(others.items(), key=lambda item: (-item[1], item[0]))
    return _confirmed(args, disclosure(canonical_id, listed, ordered))


def _keep_identity(saved: Path | None, text: str) -> None:
    if saved is None:
        return
    try:
        with saved.open("x", encoding="utf-8") as stream:
            stream.write(text)
    except FileExistsError as exc:
        raise _Stop(f"refusing to overwrite existing file: {saved}") from exc
    except OSError as exc:
        raise _Stop(f"could not write identity file {saved}: {exc.strerror or exc}") from exc
    sys.stderr.write(f"identity を {saved} に書きました（メールの digest だけ）。\n")


def collect_person_data(
    args: Namespace,
) -> tuple[int, dict | None]:
    """Shared selection, consent, and assembly pipeline for `grift me` and `grift output`.

    Returns ``(0, bundle_dict)`` on success or ``(exit_code, None)`` on stop/refusal.
    """
    try:
        repos, names, counted, found, emails, discovered, skipped_total = _select(args)
        canonical_id = _identity_id(args, repos, emails)
        window = _window(args, repos)
    except (_Stop, ValueError, GitError) as exc:
        return _fail(str(exc)), None
    refused = _consent(args, repos, counted, emails, canonical_id)
    if refused is not None:
        return refused, None
    text = consented_identity(canonical_id, emails)
    saved: Path | None = getattr(args, "save_identity", None)
    hidden = bool(getattr(args, "hide_names", False))
    anonymized = bool(getattr(args, "anonymize", False))
    if anonymized:
        shown = [f"repo-{index:02d}" for index in range(1, len(repos) + 1)]
    elif hidden:
        shown = [f"project-{index}" for index in range(1, len(repos) + 1)]
    else:
        shown = names
    try:
        _keep_identity(saved, text)
        with tempfile.TemporaryDirectory(prefix="grift-me-identity-") as temporary:
            identity = saved or Path(temporary) / "identity.toml"
            if saved is None:
                identity.write_text(text, encoding="utf-8")
                identity.chmod(0o600)
            scope = _scope(args, found, len(repos), discovered=discovered)
            person, summaries, actor_reports = _assemble(
                shown,
                repos,
                identity,
                canonical_id,
                args,
                window,
                scope=scope,
                skip_failed=discovered,
            )
    except (_Stop, RuntimeError, GitError) as exc:
        message = str(exc)
        if "promisor remote" in message or "lazy fetching disabled" in message:
            message = (
                "このリポジトリは partial clone（promisor）のため、ローカルに無い履歴をオフラインで"
                f"読み取れません。通常の完全なクローンで再実行してください（詳細: {message.splitlines()[-1]}）"
            )
        return _fail(message), None
    document = actor_reports[0][1] if len(actor_reports) == 1 and not hidden else person
    display_id = "actor-01" if anonymized else canonical_id
    return 0, {
        "display_id": display_id,
        "person": person,
        "document": document,
        "summaries": summaries,
        "actor_reports": actor_reports,
        "saved": saved,
        "skipped_count": skipped_total,
    }


def run_me(args: Namespace) -> int:
    code, bundle = collect_person_data(args)
    if code != 0 or bundle is None:
        return code
    feedback_all = bool(getattr(args, "feedback_all", False))
    feedback_sheet = bool(getattr(args, "feedback_sheet", False)) or feedback_all
    markdown = _compose(
        bundle["display_id"],
        bundle["person"],
        bundle["summaries"],
        actor_reports=bundle["actor_reports"],
        feedback_sheet=feedback_sheet,
        feedback_all=feedback_all,
        detail=bool(getattr(args, "detail", False)),
        include_small_details=bool(getattr(args, "include_small_details", False)),
        top_n=int(getattr(args, "top", 5) or 5),
        skipped_count=int(bundle["skipped_count"]),
    )
    write_code = _write(args, markdown, bundle["document"], bundle["actor_reports"])
    sys.stderr.write(
        "この 1 枚は、本人が名乗った identity（attribution_state=claimed）と、いま記録した同意に"
        "もとづきます。CLI は本人性を証明しません。\n"
    )
    if bundle["saved"] is None:
        sys.stderr.write(
            "受け取った人に JSON を検算してもらうときは、--save-identity FILE で identity を保存し、"
            "一緒に渡してください（メールの digest だけを含みます）。\n"
        )
    return write_code


__all__ = [
    "collect_person_data",
    "consented_identity",
    "disclosure",
    "other_emails",
    "recompute_person",
    "run_me",
]
