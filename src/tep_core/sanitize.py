"""Deterministic JSON & Markdown sanitization and disclosure filtering (1.0.2a1).

Applies sanitization directly to the JSON document before Markdown rendering,
so both outputs share the exact same redacted/anonymized representation and no
raw repository name, remote URL, local path, author display name, or private
dependency name can leak into either output.

All replacements are deterministic (sequential IDs `repo-01`, `actor-01`, ...)
so `grift verify` can recompute and verify an anonymized or filtered report
without external key material.
"""

from __future__ import annotations

import copy
import hashlib
from functools import lru_cache
from typing import Any

from tep_core.prevalence import load_table
from tep_core.usage_terms import LEVEL_SECTIONS, shown_sections, validate_disclosure_level
from tep_core.version import (
    COORDINATION_DEFINITION_VERSION,
    RHYTHM_DEFINITION_VERSION,
)

WITHHELD_REASON = "withheld_by_disclosure_level"

_PROFILE_VERSIONS: dict[str, str] = {
    "change_rhythm": RHYTHM_DEFINITION_VERSION,
    "coordination_profile": COORDINATION_DEFINITION_VERSION,
}

ANONYMIZE_LIMITATION = (
    "Anonymization enabled (--anonymize): repository identifiers, remote URLs, "
    "author display names, and unlisted dependency names are replaced with "
    "deterministic anonymous IDs or counts."
)
MASKED_DEPENDENCY_LIMITATION = (
    "Unlisted/private dependency names are masked under --anonymize; only names "
    "present in the bundled public prevalence table are retained."
)


@lru_cache(maxsize=4)
def known_public_packages(version: str | None = None) -> frozenset[str]:
    """All public package names registered in the bundled prevalence table."""
    table = load_table(version)
    ecosystems = table.get("ecosystems") or {}
    names: set[str] = set()
    for block in ecosystems.values():
        if isinstance(block, dict):
            libraries = block.get("libraries") or {}
            if isinstance(libraries, dict):
                names.update(str(name) for name in libraries)
    return frozenset(names)


@lru_cache(maxsize=4)
def known_public_packages_by_ecosystem(version: str | None = None) -> dict[str, frozenset[str]]:
    """Public package names grouped by ecosystem from the bundled prevalence table."""
    table = load_table(version)
    ecosystems = table.get("ecosystems") or {}
    result: dict[str, frozenset[str]] = {}
    for eco, block in ecosystems.items():
        if isinstance(block, dict):
            libraries = block.get("libraries") or {}
            if isinstance(libraries, dict):
                result[str(eco)] = frozenset(str(name) for name in libraries)
    return result


def is_known_public_package(
    name: str, *, ecosystem: str | None = None, version: str | None = None
) -> bool:
    if ecosystem:
        eco_map = known_public_packages_by_ecosystem(version)
        if ecosystem in eco_map:
            return name in eco_map[ecosystem]
    return name in known_public_packages(version)


def apply_disclosure_filter(report: dict[str, Any], level: str | None) -> dict[str, Any]:
    """Remove withheld observation groups from report-v2 JSON to match disclosure level."""
    chosen = validate_disclosure_level(level)
    if chosen == "full":
        return report
    visible = set(shown_sections(chosen))
    filtered = copy.deepcopy(report)
    for key in LEVEL_SECTIONS["full"]:
        if key in visible or key not in filtered:
            continue
        replacement: dict[str, Any] = {
            "kind": "not_observed",
            "reason": WITHHELD_REASON,
        }
        if key in _PROFILE_VERSIONS:
            replacement["definition_version"] = _PROFILE_VERSIONS[key]
        filtered[key] = replacement
    return filtered


def _append_unique(items: list[str], note: str) -> None:
    if note not in items:
        items.append(note)


def _sanitize_binding(node: Any, repo_label: str) -> None:
    if not isinstance(node, dict):
        return
    binding = node.get("binding")
    if isinstance(binding, dict):
        if "project_path" in binding:
            binding["project_path"] = repo_label
        if "project_id" in binding:
            binding["project_id"] = repo_label


def _sanitize_dependencies(report: dict[str, Any]) -> None:
    exp = report.get("experience")
    if isinstance(exp, dict) and exp.get("kind") == "observed":
        metrics = exp.get("metrics")
        if isinstance(metrics, dict):
            dep = metrics.get("dependency_introduction")
            if isinstance(dep, dict) and dep.get("kind") == "observed":
                raw_values = list(dep.get("values") or [])
                public_values = [name for name in raw_values if is_known_public_package(str(name))]
                masked = len(raw_values) - len(public_values)
                dep["values"] = public_values
                dep["masked_unlisted_count"] = masked
                limitations = list(dep.get("limitations") or [])
                _append_unique(limitations, MASKED_DEPENDENCY_LIMITATION)
                dep["limitations"] = limitations

    ctx = report.get("library_context")
    if isinstance(ctx, dict) and ctx.get("kind") == "observed":
        libraries = ctx.get("libraries")
        if isinstance(libraries, dict):
            kept: dict[str, Any] = {}
            masked = 0
            for name, entry in libraries.items():
                eco = entry.get("ecosystem") if isinstance(entry, dict) else None
                if is_known_public_package(str(name), ecosystem=eco):
                    kept[name] = entry
                else:
                    masked += 1
            ctx["libraries"] = kept
            ctx["masked_unlisted_count"] = masked
            limitations = list(ctx.get("limitations") or [])
            _append_unique(limitations, MASKED_DEPENDENCY_LIMITATION)
            ctx["limitations"] = limitations


def sanitize_report_v2(
    report: dict[str, Any],
    *,
    repo_label: str = "repo-01",
    actor_label: str = "actor-01",
) -> dict[str, Any]:
    """Deterministically anonymize a report-v2 JSON payload for both JSON & Markdown output."""
    out = copy.deepcopy(report)

    out["repository"] = {
        "name": repo_label,
        "remote": None,
    }

    prov = out.get("provenance")
    if isinstance(prov, dict):
        prov["anonymized"] = True
        prov["include_local_path"] = False
        prov_lineage = prov.get("lineage")
        if isinstance(prov_lineage, dict) and prov_lineage.get("parent"):
            prov_lineage["parent"] = None

    lineage = out.get("lineage")
    if isinstance(lineage, dict) and lineage.get("parent"):
        lineage["parent"] = None

    subject = out.get("subject")
    if isinstance(subject, dict) and subject.get("kind") == "actor":
        subject["canonical_id"] = actor_label
        if "actor_id" in subject:
            subject["actor_id"] = actor_label

    directory = out.get("actor_directory")
    if isinstance(directory, dict):
        actors = directory.get("actors")
        if isinstance(actors, list):
            # Sort by SHA-256 digest of the original actor_id so sequential IDs
            # do not leak the alphabetical order of display_name / actor_id,
            # while remaining 100% deterministic for `grift verify`.
            ordered = sorted(
                (a for a in actors if isinstance(a, dict)),
                key=lambda a: hashlib.sha256(
                    str(a.get("actor_id") or "").encode("utf-8")
                ).hexdigest(),
            )
            for index, actor in enumerate(ordered, 1):
                label = f"actor-{index:02d}"
                actor["actor_id"] = label
                actor["display_name"] = label
                actor["display_status"] = "anonymized"
                actor["public_account_status"] = "not_requested"
                actor["public_accounts"] = []
            directory["actors"] = ordered

    for key in ("experience", "role_profile"):
        block = out.get(key)
        if isinstance(block, dict) and "actor_id" in block:
            block["actor_id"] = actor_label

    _sanitize_dependencies(out)

    for key in ("event_observation", "tracker_lifecycle"):
        _sanitize_binding(out.get(key), repo_label)
    coverage = out.get("input_coverage")
    if isinstance(coverage, dict):
        for key in ("forge", "tracker"):
            _sanitize_binding(coverage.get(key), repo_label)

    limitations = list(out.get("limitations") or [])
    _append_unique(limitations, ANONYMIZE_LIMITATION)
    out["limitations"] = limitations

    notices = list(out.get("notices") or [])
    _append_unique(notices, ANONYMIZE_LIMITATION)
    out["notices"] = notices
    return out


def sanitize_person_v1(
    person: dict[str, Any],
    *,
    actor_label: str = "actor-01",
) -> dict[str, Any]:
    """Deterministically anonymize a person-v1 JSON payload."""
    out = copy.deepcopy(person)
    subject = out.get("subject")
    if isinstance(subject, dict):
        subject["canonical_id"] = actor_label

    name_map: dict[str, str] = {}
    projects = out.get("projects")
    if isinstance(projects, list):
        for index, row in enumerate(projects, 1):
            if not isinstance(row, dict):
                continue
            label = f"repo-{index:02d}"
            old_name = str(row.get("project") or "")
            if old_name:
                name_map[old_name] = label
            row["project"] = label

    cross = out.get("cross_repo")
    if isinstance(cross, dict) and isinstance(cross.get("sustained_projects"), list):
        cross["sustained_projects"] = [
            name_map.get(str(name), str(name)) for name in cross["sustained_projects"]
        ]

    scope = out.get("scope")
    if isinstance(scope, dict):
        scope["names_hidden"] = True
        scope["anonymized"] = True

    prov = out.get("provenance")
    if isinstance(prov, dict):
        inputs = prov.get("inputs")
        if isinstance(inputs, dict):
            inputs["anonymized"] = True

    return out


__all__ = [
    "ANONYMIZE_LIMITATION",
    "MASKED_DEPENDENCY_LIMITATION",
    "WITHHELD_REASON",
    "apply_disclosure_filter",
    "is_known_public_package",
    "known_public_packages",
    "known_public_packages_by_ecosystem",
    "sanitize_person_v1",
    "sanitize_report_v2",
]
