"""Interactive TTY headline + drill-down menu for `grift me` (v1.1.2).

Reuses the in-memory `bundle` produced by `collect_person_data()` so every
drill-down view and file export executes with zero additional git re-scans.
"""

from __future__ import annotations

import hashlib
import json
import sys
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TextIO

from tep_cli.contribute_resolve import analyze_repo_v2_in_memory, prompt_observation_match
from tep_cli.output import encode_json
from tep_cli.output_cmd import default_save_target, format_byte_size, write_person_output
from tep_core.contribute import (
    prepare_contribution,
    render_dry_run,
    validate_contribution_payload,
    write_contribution_text_atomic,
)
from tep_core.person_render import (
    render_person_csv,
    render_person_headline,
    render_person_summary,
    render_person_table,
    render_person_traits_and_questions,
)

_MAX_CONTRIBUTE_CHOICES = 5


def _read_choice(prompt: str, *, stdin: TextIO, stderr: TextIO) -> str | None:
    stderr.write(prompt)
    stderr.flush()
    try:
        raw = stdin.readline()
    except (EOFError, KeyboardInterrupt):
        stderr.write("\n")
        return None
    if raw == "":
        return None
    return raw.strip().lower()


def _menu_projects_view_or_save(
    args: Namespace,
    bundle: dict[str, Any],
    *,
    stdin: TextIO,
    stdout: TextIO,
    stderr: TextIO,
) -> None:
    display_id = str(bundle["display_id"])
    person = bundle["person"]
    document = bundle["document"]
    actor_reports = bundle["actor_reports"]
    hide_names = bool(getattr(args, "hide_names", False))
    anonymized = bool(getattr(args, "anonymize", False))

    stderr.write(
        "\n── [2] 全プロジェクト比較表の表示 / 保存（再スキャンなし） ──\n"
        "  [s] 画面に比較表を表示\n"
        "  [m] Markdown で保存 (grift-projects.md)\n"
        "  [c] CSV で保存 (grift-projects.csv)\n"
        "  [j] JSON で保存 (grift-output/me.json)\n"
        "  [Enter] メニューへ戻る\n"
    )
    sub = _read_choice("選択 [s/m/c/j / Enterで戻る]: ", stdin=stdin, stderr=stderr)
    if not sub or sub == "q":
        return
    if sub == "s":
        stdout.write("\n" + render_person_table(display_id, person, actor_reports=actor_reports))
        stdout.flush()
        return

    fmt_map = {"m": ("markdown", "table"), "c": ("csv", "table"), "j": ("json", "table")}
    if sub not in fmt_map:
        stderr.write(f"無効な選択です: {sub!r}\n")
        return
    fmt, style = fmt_map[sub]
    if fmt == "json":
        rendered = encode_json(document)
    elif fmt == "csv":
        rendered = render_person_csv(person, actor_reports=actor_reports)
    else:
        rendered = render_person_table(display_id, person, actor_reports=actor_reports)

    target = default_save_target(fmt=fmt, style=style)
    code, written = write_person_output(
        target,
        fmt=fmt,
        style=style,
        rendered_text=rendered,
        document=document,
        actor_reports=actor_reports,
        hide_names=hide_names,
        anonymized=anonymized,
    )
    if code == 0 and written is not None:
        size_text = format_byte_size(written.stat().st_size)
        stderr.write(f"✔ ファイルに保存しました: {written} ({size_text})\n")


def _ordered_repo_candidates(bundle: dict[str, Any]) -> list[tuple[str, Path, int]]:
    repo_paths: dict[str, Path] = dict(bundle.get("repo_paths") or {})
    rows = [r for r in (bundle.get("person", {}).get("projects") or []) if isinstance(r, dict)]
    by_name = {str(r.get("project") or ""): int(r.get("person_commits") or 0) for r in rows}
    candidates = [
        (name, path, by_name.get(name, 0))
        for name, path in repo_paths.items()
        if isinstance(path, Path) and path.exists()
    ]
    candidates.sort(key=lambda item: (-item[2], item[0]))
    return candidates


def _menu_contribute_flow(
    bundle: dict[str, Any],
    *,
    stdin: TextIO,
    stdout: TextIO,
    stderr: TextIO,
) -> None:
    candidates = _ordered_repo_candidates(bundle)
    if not candidates:
        stderr.write("匿名統計の対象リポジトリを特定できませんでした。\n")
        return

    if len(candidates) == 1:
        chosen_name, chosen_path, _cnt = candidates[0]
    else:
        shown = candidates[:_MAX_CONTRIBUTE_CHOICES]
        stderr.write("\n── [3] 匿名統計の対象リポジトリを選択（実変更上位） ──\n")
        for idx, (name, _path, cnt) in enumerate(shown, start=1):
            stderr.write(f"  [{idx}] {name}（実変更 {cnt:,} 件）\n")
        pick = _read_choice(
            f"番号 [1-{len(shown)} / Enterで戻る]: ", stdin=stdin, stderr=stderr
        )
        if not pick or pick == "q":
            return
        if not pick.isdigit() or not (1 <= int(pick) <= len(shown)):
            stderr.write(f"無効な選択です: {pick!r}\n")
            return
        chosen_name, chosen_path, _cnt = shown[int(pick) - 1]

    stderr.write(f"匿名統計（tep-contribution-v2 / aggregate）を生成しています: {chosen_name} ...\n")
    report, err = analyze_repo_v2_in_memory(chosen_path)
    if report is None:
        stderr.write(err or "解析に失敗しました。\n")
        return

    try:
        preview_bundle = prepare_contribution(
            report,
            privacy="aggregate",
            door="public-pr",
        )
    except ValueError as exc:
        stderr.write(f"匿名統計の構築に失敗しました: {exc}\n")
        return

    dry_text, ok = render_dry_run(preview_bundle.payload, source_report=report)
    stdout.write("\n" + dry_text)
    stdout.flush()
    if not ok:
        stderr.write("事前検査で問題が検出されたため、提供を中止しました。\n")
        return

    observation_match = prompt_observation_match(stdin=stdin, stderr=stderr)
    if observation_match is not None:
        try:
            final_bundle = prepare_contribution(
                report,
                privacy="aggregate",
                door="public-pr",
                observation_match=observation_match,
            )
        except ValueError as exc:
            stderr.write(f"ラベル付与に失敗しました: {exc}\n")
            return
    else:
        final_bundle = preview_bundle

    stderr.write(
        "\n次の操作を選択してください:\n"
        "  [s] ローカルに保存のみ (.grift/contribution.json)\n"
        "  [o] ローカル保存して GitHub PR 作成画面を開く (--open 相当)\n"
        "  [Enter] 何も保存・送信せずメニューへ戻る\n"
    )
    action = _read_choice("選択 [s/o / Enterで戻る]: ", stdin=stdin, stderr=stderr)
    if action not in {"s", "o"}:
        stderr.write("保存・送信せずメニューへ戻りました。\n")
        return

    confirm = _read_choice(
        "上記 payload の公開統計としての書き出し"
        + ("・PR準備" if action == "o" else "")
        + "に同意しますか? [yes/No]: ",
        stdin=stdin,
        stderr=stderr,
    )
    if confirm not in {"y", "yes"}:
        stderr.write("中止しました。何も保存・送信していません。\n")
        return

    payload = final_bundle.payload
    violations = validate_contribution_payload(payload)
    if violations:
        stderr.write("事前検査に失敗したため中止しました:\n")
        for item in violations:
            stderr.write(f"  - {item}\n")
        return

    payload_text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    target = chosen_path / ".grift" / "contribution.json"
    try:
        write_contribution_text_atomic(target, payload_text)
    except (OSError, RuntimeError, ValueError) as exc:
        stderr.write(f"書き出しに失敗しました: {exc}\n")
        return

    resolved = target.resolve()
    size_text = format_byte_size(resolved.stat().st_size)
    stderr.write(f"✔ ファイルに保存しました: {resolved} ({size_text})\n")

    if action == "o":
        from tep_cli.__main__ import _open_submission_flow

        digest = hashlib.sha256(payload_text.encode("utf-8")).hexdigest()
        now = datetime.now(timezone.utc)
        submission_id = now.strftime("%m%d-%H%M") + "-" + digest[:8]
        _open_submission_flow(payload_text, submission_id, digest, now, resolved)


def run_me_interactive_menu(
    args: Namespace,
    bundle: dict[str, Any],
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Render the ~15-line headline and run the interactive `[1]-[4]` drill-down menu."""
    stream_in = stdin or sys.stdin
    stream_out = stdout or sys.stdout
    stream_err = stderr or sys.stderr

    display_id = str(bundle["display_id"])
    person = bundle["person"]
    actor_reports = bundle["actor_reports"]
    skipped_count = int(bundle.get("skipped_count") or 0)
    top_n = int(getattr(args, "top", 5) or 5)

    headline = render_person_headline(
        display_id,
        person,
        actor_reports=actor_reports,
        skipped_count=skipped_count,
    )
    stream_out.write(headline)
    stream_out.flush()

    while True:
        stream_err.write(
            "\n── 掘り下げメニュー（再スキャンなし / Enter または q で終了） ──\n"
            "  [1] 行動特性の根拠・統計基準と「面談・自己振り返りでの確認観点」を表示\n"
            "  [2] 全プロジェクト比較表の表示 / ファイル保存（md / csv / json）\n"
            "  [3] ロジック改善のための匿名統計プレビュー＆提供（tep-contribution-v2）\n"
            "  [4] 45行フルファクトシート全文を表示（--full 相当）\n"
        )
        choice = _read_choice("番号 [1-4 / Enterで終了]: ", stdin=stream_in, stderr=stream_err)
        if choice is None or choice == "" or choice == "q":
            break
        if choice == "1":
            stream_out.write(
                "\n"
                + render_person_traits_and_questions(
                    display_id,
                    person,
                    actor_reports=actor_reports,
                )
            )
            stream_out.flush()
        elif choice == "2":
            _menu_projects_view_or_save(
                args, bundle, stdin=stream_in, stdout=stream_out, stderr=stream_err
            )
        elif choice == "3":
            _menu_contribute_flow(bundle, stdin=stream_in, stdout=stream_out, stderr=stream_err)
        elif choice == "4":
            stream_out.write(
                "\n"
                + render_person_summary(
                    display_id,
                    person,
                    actor_reports=actor_reports,
                    top_n=top_n,
                    skipped_count=skipped_count,
                )
            )
            stream_out.flush()
        else:
            stream_err.write(f"1〜4 の番号、または Enter / q を入力してください（入力: {choice!r}）\n")

    stream_err.write(
        "この 1 枚は、本人が名乗った identity（attribution_state=claimed）と、いま記録した同意に"
        "もとづきます。CLI は本人性を証明しません。\n"
    )
    if bundle.get("saved") is None:
        stream_err.write(
            "受け取った人に JSON を検算してもらうときは、--save-identity FILE で identity を保存し、"
            "一緒に渡してください（メールの digest だけを含みます）。\n"
        )
    return 0


__all__ = ["run_me_interactive_menu"]
