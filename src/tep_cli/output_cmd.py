"""`grift output` — table, CSV, JSON, and deduplicated detail export (v1.1.0).

Shares the exact target resolution, exclusion, consent, and analysis pipeline with
`grift me`, and also supports reformatting a saved `person-v1` or `report-v2` JSON
file via `--from FILE` without re-scanning git repositories.
"""

from __future__ import annotations

import json
import sys
from argparse import Namespace
from pathlib import Path
from typing import Any

from tep_cli.me_cmd import collect_person_data
from tep_cli.output import encode_json
from tep_core.person_render import (
    person_from_actor_report,
    render_person_csv,
    render_person_detail,
    render_person_summary,
    render_person_table,
)


def _fail(message: str, code: int = 2) -> int:
    sys.stderr.write(f"output: {message}\n")
    return code


def _load_from_json(
    path: Path,
) -> tuple[str, dict[str, Any], dict[str, Any], list[tuple[str, dict[str, Any]]]]:
    """Load a saved `person-v1` or `report-v2` JSON (plus sibling `repos/*.json` if present)."""
    target = path / "me.json" if path.is_dir() and (path / "me.json").is_file() else path
    if not target.is_file():
        raise ValueError(f"JSON ファイルが見つかりません: {path}")
    try:
        doc = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"JSON を読み取れません ({target}): {exc}") from exc
    if not isinstance(doc, dict):
        raise ValueError(f"JSON の形式が不正です: {target}")

    schema = doc.get("schema_version")
    if schema == "person-v1":
        cid = str((doc.get("subject") or {}).get("canonical_id") or "actor")
        actor_reports: list[tuple[str, dict[str, Any]]] = []
        repos_dir = target.parent / "repos"
        if repos_dir.is_dir():
            for proj in doc.get("projects") or []:
                pname = str(proj.get("project") or "")
                cand = repos_dir / f"{pname}.json"
                if cand.is_file():
                    try:
                        loaded = json.loads(cand.read_text(encoding="utf-8"))
                        if isinstance(loaded, dict):
                            actor_reports.append((pname, loaded))
                    except (OSError, json.JSONDecodeError):
                        continue
        return cid, doc, doc, actor_reports

    if schema == "report-v2":
        person = person_from_actor_report(doc)
        cid = str((person.get("subject") or {}).get("canonical_id") or "actor")
        pname = str((person.get("projects") or [{}])[0].get("project") or "repository")
        return cid, person, doc, [(pname, doc)]

    raise ValueError(
        f"未対応の schema_version です（person-v1 または report-v2 を指定してください）: {schema!r}"
    )


def _filter_person_min_commits(person: dict[str, Any], min_commits: int) -> dict[str, Any]:
    if min_commits <= 0:
        return person
    projects = [
        p
        for p in (person.get("projects") or [])
        if isinstance(p, dict) and int(p.get("person_commits") or 0) >= min_commits
    ]
    return {**person, "projects": projects}


def _write_output(
    out: Path | None,
    *,
    fmt: str,
    style: str,
    rendered_text: str,
    document: dict[str, Any],
    actor_reports: list[tuple[str, dict[str, Any]]],
    hide_names: bool,
    anonymized: bool,
) -> int:
    if out is None:
        sys.stdout.write(rendered_text)
        return 0

    suffix = out.suffix.lower()
    if fmt == "json":
        if suffix == ".json":
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(rendered_text, encoding="utf-8")
            target_dir = out.parent
        else:
            out.mkdir(parents=True, exist_ok=True)
            (out / "me.json").write_text(rendered_text, encoding="utf-8")
            target_dir = out
        if len(actor_reports) >= 2 and not hide_names and not anonymized:
            folder = target_dir / "repos"
            folder.mkdir(exist_ok=True)
            for project, report in actor_reports:
                (folder / f"{project}.json").write_text(encode_json(report), encoding="utf-8")
        return 0

    if fmt == "csv":
        target = out if suffix == ".csv" else (out / "projects.csv")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rendered_text, encoding="utf-8")
        return 0

    # markdown / md
    default_name = {"table": "projects.md", "summary": "summary.md", "detail": "me.md"}.get(
        style, "output.md"
    )
    target = out if suffix in {".md", ".markdown"} else (out / default_name)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(rendered_text, encoding="utf-8")
    return 0


def run_output(args: Namespace) -> int:
    from_json: Path | None = getattr(args, "from_json", None)
    style = str(getattr(args, "style", "table") or "table")
    raw_fmt = str(getattr(args, "format", "markdown") or "markdown")
    fmt = "markdown" if raw_fmt in {"md", "markdown"} else raw_fmt
    min_commits = int(getattr(args, "min_commits", 0) or 0)
    feedback_all = bool(getattr(args, "feedback_all", False))
    feedback_sheet = bool(getattr(args, "feedback_sheet", False)) or feedback_all

    if from_json is not None:
        if getattr(args, "repos", None) or getattr(args, "all_dirs", None):
            return _fail("--from とリポジトリ/フォルダパスは同時に指定できません")
        try:
            display_id, person, document, actor_reports = _load_from_json(from_json)
        except ValueError as exc:
            return _fail(str(exc))
        person = _filter_person_min_commits(person, min_commits)
        skipped_count = 0
        saved: Path | None = None
    else:
        code, bundle = collect_person_data(args)
        if code != 0 or bundle is None:
            return code
        display_id = bundle["display_id"]
        person = bundle["person"]
        document = bundle["document"]
        actor_reports = bundle["actor_reports"]
        skipped_count = int(bundle["skipped_count"])
        saved = bundle["saved"]

    if fmt == "json":
        rendered = encode_json(document)
    elif fmt == "csv":
        rendered = render_person_csv(person, actor_reports=actor_reports)
    elif style == "summary":
        rendered = render_person_summary(
            display_id,
            person,
            actor_reports=actor_reports,
            top_n=int(getattr(args, "top", 5) or 5),
            skipped_count=skipped_count,
            feedback_sheet=feedback_sheet,
            feedback_all=feedback_all,
        )
    elif style == "detail":
        rendered = render_person_detail(
            display_id,
            person,
            actor_reports=actor_reports,
            include_small_details=bool(getattr(args, "include_small_details", False)),
            feedback_sheet=feedback_sheet,
            feedback_all=feedback_all,
        )
    else:
        rendered = render_person_table(
            display_id,
            person,
            actor_reports=actor_reports,
        )

    out: Path | None = getattr(args, "out", None)
    write_code = _write_output(
        out,
        fmt=fmt,
        style=style,
        rendered_text=rendered,
        document=document,
        actor_reports=actor_reports,
        hide_names=bool(getattr(args, "hide_names", False)),
        anonymized=bool(getattr(args, "anonymize", False)),
    )
    if out is not None and write_code == 0:
        sys.stderr.write(f"output: 書き出しました -> {out}\n")
    if from_json is None and fmt == "json" and saved is None:
        sys.stderr.write(
            "受け取った人に JSON を検算してもらうときは、--save-identity FILE で identity を保存し、"
            "一緒に渡してください（メールの digest だけを含みます）。\n"
        )
    return write_code


__all__ = ["run_output"]
