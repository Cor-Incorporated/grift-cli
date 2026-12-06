"""Every copy of the release-version form agrees with RELEASE_VERSION_PATTERN.

The form lives in six places: report-v1 and report-v2 validation, three
tool_version patterns in the JSON contracts, and two tag checks in publish.yml.
Until 1.0.0 alpha each said X.Y.Z only, so a pre-release could not ship. This
test asks each copy about the same versions and names the copy that disagrees.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from tep_core import schema, schema_v2
from tep_core.version import RELEASE_VERSION_PATTERN

ROOT = Path(__file__).resolve().parents[1]
ACCEPT = ("0.9.6", "1.0.0", "1.0.0a1", "1.0.0b2", "1.0.0rc10", "12.34.56")
REJECT = ("1.0", "1.0.0-alpha", "v1.0.0", "1.0.0a", "1.0.0.dev1", "1.0.0alpha1", "")


def _schema_patterns() -> list[str]:
    found: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            tool = node.get("tool_version")
            if isinstance(tool, dict) and "pattern" in tool:
                found.append(tool["pattern"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(json.loads((ROOT / "src/tep_core/schemas/v060-contracts.schema.json").read_text()))
    return found


def _publish_tag_patterns() -> list[str]:
    text = (ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8")
    return re.findall(r'\[\[ "\$RELEASE_TAG" =~ (\S+) \]\]', text)


@pytest.mark.parametrize("version", ACCEPT + REJECT)
def test_every_copy_answers_like_the_source(version: str) -> None:
    expected = re.fullmatch(RELEASE_VERSION_PATTERN, version) is not None
    answers = {
        "schema.py": schema._SEMVER_RE.match(version) is not None,
        "schema_v2.py": schema_v2._SEMVER_RE.match(version) is not None,
    }
    patterns = _schema_patterns()
    assert len(patterns) == 3, patterns
    for index, pattern in enumerate(patterns):
        answers[f"v060-contracts tool_version #{index}"] = re.search(pattern, version) is not None
    tags = _publish_tag_patterns()
    assert len(tags) == 2, tags
    for index, pattern in enumerate(tags):
        done = subprocess.run(
            ["bash", "-c", f'[[ "v$1" =~ {pattern} ]]', "_", version], capture_output=True
        )
        answers[f"publish.yml tag check #{index}"] = done.returncode == 0
    disagree = {name: answer for name, answer in answers.items() if answer is not expected}
    assert not disagree, (version, "source says", expected, disagree)


def test_the_source_accepts_and_rejects_the_intended_forms() -> None:
    assert all(re.fullmatch(RELEASE_VERSION_PATTERN, version) for version in ACCEPT)
    assert not any(re.fullmatch(RELEASE_VERSION_PATTERN, version) for version in REJECT)
