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

import sys
import tempfile
from argparse import Namespace
from pathlib import Path

from tep_core.gitutil import GitError, _run_git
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
    counts: dict[str, int] = {}
    for email, name in rows:
        address = normalize_email(email)
        if name.strip() in names and address not in given and not is_bot_email(address):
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
        "数えた結果から、本人向けの 1 枚（進め方の文・面談で確かめたいこと・根拠の表）を作ります。\n"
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


def _out_target(args: Namespace) -> Path | None:
    """`--out DIR` writes DIR/me.md (and me.json), never an actor collection.

    A directory given to `grift actor` becomes a multi-actor collection whose
    per-person Markdown is a technical card, so the summary the person asked for
    would not be in it.
    """

    out: Path | None = getattr(args, "out", None)
    if out is None or out.suffix.lower() in {".json", ".md"}:
        return out
    fmt = getattr(args, "format", None) or "md"
    return out / ("me.md" if fmt == "md" else "me.json")


def _actor_argv(args: Namespace, repo: Path, canonical_id: str, identity: Path) -> list[str]:
    argv = ["actor", canonical_id, str(repo), "--identity", str(identity)]
    argv += ["--format", getattr(args, "format", None) or "md"]
    target = _out_target(args)
    if target is not None:
        argv += ["--out", str(target)]
    for flag, name in (
        ("--as-of", "as_of"),
        ("--disclosure-level", "disclosure_level"),
        ("--rev", "rev"),
    ):
        value = getattr(args, name, None)
        if value is not None:
            argv += [flag, str(value)]
    if getattr(args, "detail", False):
        argv.append("--detail")
    return argv


def run_me(args: Namespace) -> int:
    from tep_cli.options import build_parser
    from tep_cli.subject import run_actor

    repo: Path = args.repo if args.repo is not None else Path(".")
    if not (repo / ".git").exists() and not repo.joinpath("HEAD").exists():
        return _fail(f"not a git repository: {repo}")
    emails = _emails(args, repo)
    if not emails:
        return _fail("git config user.email が空です。--email で自分のメールを指定してください")
    try:
        counts = dict(author_email_counts(repo))
        canonical_id = _canonical_id(args, repo, emails)
    except GitError as exc:
        return _fail(str(exc))
    counted = [(email, counts.get(email, 0)) for email in emails]
    if not any(count for _email, count in counted):
        return _fail(
            "このメールで書かれた変更が見つかりません。`grift identity --list` で"
            "メールを確かめ、--email で指定してください"
        )
    if (
        not canonical_id
        or not CANONICAL_ID_RE.fullmatch(canonical_id)
        or RESERVED_ACTOR_HASH_RE.fullmatch(canonical_id)
    ):
        return _fail(f"--id を指定してください（{CANONICAL_ID_PATTERN} に合う名前）")
    try:
        others = other_emails(repo, emails)
    except GitError:
        others = []
    refused = _confirmed(args, disclosure(canonical_id, counted, others))
    if refused is not None:
        return refused
    text = consented_identity(canonical_id, emails)
    saved: Path | None = getattr(args, "save_identity", None)
    if saved is not None:
        try:
            with saved.open("x", encoding="utf-8") as stream:
                stream.write(text)
        except FileExistsError:
            return _fail(f"refusing to overwrite existing file: {saved}")
        except OSError as exc:
            return _fail(f"could not write identity file {saved}: {exc.strerror or exc}")
        sys.stderr.write(f"identity を {saved} に書きました（メールの digest だけ）。\n")
        return run_actor(build_parser().parse_args(_actor_argv(args, repo, canonical_id, saved)))
    with tempfile.TemporaryDirectory(prefix="grift-me-") as temporary:
        identity = Path(temporary) / "identity.toml"
        identity.write_text(text, encoding="utf-8")
        identity.chmod(0o600)
        code = run_actor(build_parser().parse_args(_actor_argv(args, repo, canonical_id, identity)))
    sys.stderr.write(
        "受け取った人に JSON を検算してもらうときは、--save-identity FILE で identity を保存し、"
        "一緒に渡してください（メールの digest だけを含みます）。\n"
    )
    return code


__all__ = ["consented_identity", "disclosure", "other_emails", "run_me"]
