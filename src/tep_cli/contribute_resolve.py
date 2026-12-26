"""Report resolution and next-step guidance for `grift contribute`."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from tep_core.analyze import analyze_repository
from tep_core.checkouts import find_checkouts, resolve_git_root
from tep_core.identity import empty_identity
from tep_core.lineage import Lineage

_REPO_REPORT_CANDIDATES = (
    Path(".grift/report.json"),
    Path("out/report.json"),
    Path("report.json"),
)


def _analyze_repo_in_memory(repo_dir: Path) -> tuple[dict[str, object] | None, str | None]:
    try:
        report = analyze_repository(repo_dir, empty_identity(), Lineage(), scope="repo")
    except Exception as exc:  # noqa: BLE001
        return None, f"contribute: failed to analyze {repo_dir}: {exc}\n"
    return report, None


def _load_from_explicit_dir(
    explicit: Path, *, dry_run: bool
) -> tuple[dict[str, object] | None, str | None]:
    git_root = resolve_git_root(explicit)
    if git_root is not None:
        for rel in _REPO_REPORT_CANDIDATES:
            cand = explicit / rel
            if cand.is_file():
                try:
                    return json.loads(cand.read_text(encoding="utf-8")), None
                except (OSError, json.JSONDecodeError) as exc:
                    return None, f"report unreadable ({cand}): {exc}\n"
        if dry_run:
            return _analyze_repo_in_memory(git_root)
        return None, (
            f"contribute: no report.json found inside {explicit}.\n"
            f"先にプレビューする場合: grift contribute {explicit} --dry-run\n"
            f"レポートを保存して提供する場合: (cd {explicit} && grift report && grift contribute)\n"
        )

    found = find_checkouts([explicit], include_worktrees=False)
    sample_cmd = (
        f"grift contribute {found[0]} --dry-run" if found else "grift contribute ./<repo> --dry-run"
    )
    return None, (
        f"contribute: {explicit} は複数リポジトリの親フォルダ（非 Git ディレクトリ）です。\n"
        "grift contribute は 1 リポジトリ単位の統計（repo スコープ）を受け付けます。\n"
        f"  1. 対象リポジトリを直接プレビュー（送信なし）: {sample_cmd}\n"
        "  2. 対象リポジトリ内で作成して提供: cd <repo> && grift report && grift contribute --dry-run\n"
    )


def _missing_report_guidance(
    explicit: Path | None, *, dry_run: bool
) -> tuple[dict[str, object] | None, str | None]:
    cwd = Path.cwd()
    cwd_root = resolve_git_root(cwd)
    if explicit is None and cwd_root is not None:
        if dry_run:
            return _analyze_repo_in_memory(cwd_root)
        return None, (
            "contribute: no report.json found (searched .grift/report.json, then legacy ./out, .grift-out, ./). "
            "Run `grift report` first — it will analyze the repo and write .grift/report.json.\n"
            "（送信内容を先に確認するだけなら `grift contribute --dry-run` でも試せます）\n"
        )
    if explicit is None:
        found = find_checkouts([cwd], include_worktrees=False)
        if found:
            samples = [f"./{p.relative_to(cwd)}" for p in found[:3]]
            sample_lines = "\n".join(f"    grift contribute {s} --dry-run" for s in samples)
            return None, (
                "contribute: no report.json found — 現在のフォルダは複数リポジトリを含む親フォルダです。\n"
                "grift contribute は 1 リポジトリ単位の統計（repo スコープ）を受け付けます。次の例から試せます:\n"
                f"{sample_lines}\n"
                "または対象リポジトリへ移動して `grift report` のあとに `grift contribute` を実行してください。\n"
            )
    return None, (
        "contribute: no report.json found (searched .grift/report.json, then legacy ./out, .grift-out, ./). "
        "Run `grift report` first — it will analyze the repo and write .grift/report.json.\n"
        "対象リポジトリを指定して事前確認する場合: grift contribute ./<repo> --dry-run\n"
    )


def load_contribute_report(
    explicit: Path | None,
    *,
    dry_run: bool,
    resolve_report_path: Callable[[Path | None], tuple[Path | None, str]],
) -> tuple[dict[str, object] | None, str | None]:
    """Resolve a repo-scope report for `grift contribute`, with actionable guidance."""
    if explicit is not None and explicit.is_dir():
        return _load_from_explicit_dir(explicit, dry_run=dry_run)

    report_path, _guidance = resolve_report_path(explicit)
    if report_path is None:
        return _missing_report_guidance(explicit, dry_run=dry_run)

    try:
        loaded = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"report unreadable ({report_path}): {exc}\n"

    if isinstance(loaded, dict) and loaded.get("schema_version") == "person-v1":
        return None, (
            f"contribute: {report_path} は個人まとめレポート（person-v1）のため提供対象にできません。\n"
            "grift contribute はリポジトリ統計（repo スコープ）のみ受け付けます。\n"
            "対象リポジトリで `grift contribute ./<repo> --dry-run` または `grift report` を実行してください。\n"
        )
    return loaded, None
