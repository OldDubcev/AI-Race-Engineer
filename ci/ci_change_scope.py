"""Fail-closed PR change classification for future cost-aware CI routing.

No workflow consumes this module yet: validate the exact scope policy and
regression tests before wiring it to required GitHub check jobs.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import PurePosixPath
import re
import subprocess
from typing import Iterable


SHA = re.compile(r"^[0-9a-fA-F]{40}$")
DOC_EXTENSIONS = frozenset({".md", ".mdx"})


@dataclass(frozen=True)
class ChangeScope:
    frozen_needed: bool
    classification: str


def classify_paths(paths: Iterable[str]) -> ChangeScope:
    """Only nonempty, exclusively-Markdown change sets may skip frozen EXE.

    A release acceptance JSON, workflow YAML, deleted source file, asset or
    unknown path is never classified as documentation-only. Directories are
    not trusted; only file extensions decide.
    """
    files = list(paths)
    if not files:
        return ChangeScope(True, "empty-or-unknown")
    for name in files:
        if (
            not isinstance(name, str)
            or not name
            or "\x00" in name
            or "\n" in name
            or "\r" in name
            or "\\" in name
            or PurePosixPath(name).is_absolute()
            or ".." in PurePosixPath(name).parts
            or PurePosixPath(name).suffix.lower() not in DOC_EXTENSIONS
        ):
            return ChangeScope(True, "non-markdown-or-unsafe")
    return ChangeScope(False, "markdown-only")


def changed_paths(base: str, head: str) -> list[str]:
    """Read repository changes from fixed commit SHAs, not untrusted shell."""
    if not SHA.fullmatch(base) or not SHA.fullmatch(head):
        raise ValueError("Both comparison refs must be full commit SHAs")
    proc = subprocess.run(
        ["git", "diff", "--name-only", "-z", base, head, "--"],
        check=True,
        capture_output=True,
    )
    return [part.decode("utf-8", "surrogateescape") for part in proc.stdout.split(b"\0") if part]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--head-sha", required=True)
    args = parser.parse_args()
    try:
        scope = classify_paths(changed_paths(args.base_sha, args.head_sha))
    except (ValueError, OSError, subprocess.CalledProcessError):
        scope = ChangeScope(True, "failed-closed")
    print(f"frozen_needed={'true' if scope.frozen_needed else 'false'}")
    print(f"classification={scope.classification}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
