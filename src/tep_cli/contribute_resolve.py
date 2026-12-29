"""Report resolution, on-the-fly v2 analysis, and interactive prompts for `grift contribute`."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TextIO

from tep_core.analyze_v2 import analyze_subject
from tep_core.checkouts import find_checkouts, resolve_git_root
from tep_core.contribution_v2 import OBSERVATION_MATCH_CHOICES
from tep_core.identity import empty_identity
from tep_core.lineage import Lineage

_REPO_REPORT_CANDIDATES = (
    Path(".grift/report.json"),
    Path("out/report.json"),
    Path("report.json"),
)
_MAX_INTERACTIVE_REPOS = 10

OBSERVATION_MATCH_LABELS: dict[str, str] = {
    "matches_practice": "実態と合致",
    "partial_mismatch": "一部違和感がある",
    "team_workflow_driven": "チーム運用由来（squash・分担など）",
}


def analyze_repo_v2_in_memory(repo_dir: Path) -> tuple[dict[str, object] | None, str | None]:
    """Analyze a single git repository into a repo-scope `report-v2` without disk writes."""
    try:
        report = analyze_subject(
            repo_dir,
            empty_identity(),
            Lineage(),
            subject_kind="repo",
        )
    except Exception as exc:  # noqa: BLE001
        return None, f"contribute: failed to analyze {repo_dir}: {exc}\n"
    return report, None


def prompt_observation_match(
    *,
    stdin: TextIO | None = None,
    stderr: TextIO | None = None,
) -> str | None:
    """Optional 1-question subjective match prompt (Enter skips; never required)."""
    stream_in = stdin or sys.stdin
    stream_err = stderr or sys.stderr
    stream_err.write(
        "\n【任意・1問フィードバック】この統計結果はあなたの実感と合っていますか？（Enter でスキップ）\n"
    )
    for idx, key in enumerate(OBSERVATION_MATCH_CHOICES, start=1):
        stream_err.write(f"  [{idx}] {OBSERVATION_MATCH_LABELS[key]} ({key})\n")
    stream_err.write("選択 [1-3 / Enterでスキップ]: ")
    stream_err.flush()
    try:
        raw = stream_in.readline()
    except (EOFError, KeyboardInterrupt):
        stream_err.write("\n")
        return None
    choice = raw.strip().lower()
    if not choice or choice in {"s", "skip", "q"}:
        return None
    if choice in {"1", "2", "3"}:
        return OBSERVATION_MATCH_CHOICES[int(choice) - 1]
    if choice in OBSERVATION_MATCH_LABELS:
        return choice
    stream_err.write("有効な選択（1-3）ではないため、ラベルなしで続行します。\n")
    return None


def _prompt_select_repo(
    base_dir: Path,
    repos: list[Path],
    *,
    stdin: TextIO | None = None,
    stderr: TextIO | None = None,
) -> tuple[Path | None, str | None]:
    """Let an interactive TTY user pick one repository from a parent directory."""
    stream_in = stdin or sys.stdin
    stream_err = stderr or sys.stderr
    shown = repos[:_MAX_INTERACTIVE_REPOS]
    stream_err.write(
        f"contribute: {base_dir} は複数リポジトリの親フォルダです。"
        "統計を提供する 1 リポジトリを選択してください:\n"
    )
    for idx, repo in enumerate(shown, start=1):
        try:
            label = str(repo.relative_to(base_dir))
        except ValueError:
            label = str(repo)
        stream_err.write(f"  [{idx}] {label}\n")
    if len(repos) > len(shown):
        stream_err.write(
            f"  ... ほか {len(repos) - len(shown)} 件（直接指定: grift contribute <repo>）\n"
        )
    stream_err.write(f"番号 [1-{len(shown)} / Enterまたはqで中止]: ")
    stream_err.flush()
    try:
        raw = stream_in.readline()
    except (EOFError, KeyboardInterrupt):
        stream_err.write("\n")
        return None, "aborted: nothing was written or sent\n"
    text = raw.strip().lower()
    if not text or text == "q":
        return None, "aborted: nothing was written or sent\n"
    if text.isdigit():
        num = int(text)
        if 1 <= num <= len(shown):
            return shown[num - 1], None
    return None, f"contribute: 無効な選択です: {raw.strip()!r}\n"


def _load_from_explicit_dir(
    explicit: Path,
    *,
    dry_run: bool,
    interactive: bool = False,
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
        return analyze_repo_v2_in_memory(git_root)

    found = find_checkouts([explicit], include_worktrees=False)
    if interactive and found:
        chosen, err = _prompt_select_repo(explicit, found)
        if chosen is None:
            return None, err
        return _load_from_explicit_dir(chosen, dry_run=dry_run, interactive=False)

    sample_cmd = (
        f"grift contribute {found[0]} --dry-run" if found else "grift contribute ./<repo> --dry-run"
    )
    return None, (
        f"contribute: {explicit} は複数リポジトリの親フォルダ（非 Git ディレクトリ）です。\n"
        "grift contribute は 1 リポジトリ単位の統計（repo スコープ）を受け付けます。\n"
        f"  1. 対象リポジトリを直接プレビュー（送信なし）: {sample_cmd}\n"
        "  2. 対象リポジトリを直接提供: grift contribute <repo> --open\n"
    )


def _missing_report_guidance(
    explicit: Path | None,
    *,
    dry_run: bool,
    interactive: bool = False,
) -> tuple[dict[str, object] | None, str | None]:
    cwd = Path.cwd()
    cwd_root = resolve_git_root(cwd)
    if explicit is None and cwd_root is not None:
        return analyze_repo_v2_in_memory(cwd_root)
    if explicit is None:
        found = find_checkouts([cwd], include_worktrees=False)
        if found:
            if interactive:
                chosen, err = _prompt_select_repo(cwd, found)
                if chosen is None:
                    return None, err
                return _load_from_explicit_dir(chosen, dry_run=dry_run, interactive=False)
            samples = [f"./{p.relative_to(cwd)}" for p in found[:3]]
            sample_lines = "\n".join(f"    grift contribute {s} --dry-run" for s in samples)
            return None, (
                "contribute: no report.json found — 現在のフォルダは複数リポジトリを含む親フォルダです。\n"
                "grift contribute は 1 リポジトリ単位の統計（repo スコープ）を受け付けます。次の例から試せます:\n"
                f"{sample_lines}\n"
                "または対象リポジトリを指定して `grift contribute <repo>` を実行してください。\n"
            )
    return None, (
        "contribute: no report.json found (searched .grift/report.json, then legacy ./out, .grift-out, ./). "
        "対象リポジトリを指定して実行してください: grift contribute ./<repo> --dry-run "
        "(またはリポジトリ内で `grift report` を実行してから `grift contribute`)\n"
    )


def load_contribute_report(
    explicit: Path | None,
    *,
    dry_run: bool,
    resolve_report_path: Callable[[Path | None], tuple[Path | None, str]],
    interactive: bool = False,
) -> tuple[dict[str, object] | None, str | None]:
    """Resolve a repo-scope report for `grift contribute`, with on-the-fly v2 analysis."""
    if explicit is not None and explicit.is_dir():
        return _load_from_explicit_dir(explicit, dry_run=dry_run, interactive=interactive)

    report_path, _guidance = resolve_report_path(explicit)
    if report_path is None:
        return _missing_report_guidance(explicit, dry_run=dry_run, interactive=interactive)

    try:
        loaded = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"report unreadable ({report_path}): {exc}\n"

    if isinstance(loaded, dict) and loaded.get("schema_version") == "person-v1":
        return None, (
            f"contribute: {report_path} は個人まとめレポート（person-v1）のため提供対象にできません。\n"
            "grift contribute はリポジトリ統計（repo スコープ）のみ受け付けます。\n"
            "対象リポジトリで `grift contribute ./<repo> --dry-run` を実行してください。\n"
        )
    return loaded, None
