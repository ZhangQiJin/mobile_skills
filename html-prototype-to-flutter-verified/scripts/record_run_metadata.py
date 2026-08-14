#!/usr/bin/env python3
"""Record reproducibility metadata for an HTML-to-Flutter parity run."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


SKIP_DIRS = {".git", ".dart_tool", ".ui-parity", "build", "dist", "node_modules", "__pycache__"}


def command_output(command: list[str]) -> str | None:
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def tree_digest(root: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    count = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.parts):
            continue
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
        count += 1
    return digest.hexdigest(), count


def parse_viewport(value: str) -> tuple[int, int]:
    try:
        width, height = value.lower().split("x", 1)
        return int(width), int(height)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("viewport must look like 430x844") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prototype", type=Path, required=True)
    parser.add_argument("--flutter-project", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--viewport", type=parse_viewport, default=(430, 844))
    parser.add_argument("--device-scale-factor", type=float, default=1.0)
    parser.add_argument("--locale", default="en-US")
    parser.add_argument("--theme", default="light")
    parser.add_argument("--seed", default="")
    args = parser.parse_args()

    prototype = args.prototype.expanduser().resolve()
    flutter_project = args.flutter_project.expanduser().resolve()
    prototype_digest, prototype_file_count = tree_digest(prototype)
    flutter_digest, flutter_file_count = tree_digest(flutter_project)
    git_commit = command_output(["git", "-C", str(flutter_project), "rev-parse", "HEAD"])
    git_branch = command_output(["git", "-C", str(flutter_project), "branch", "--show-current"])
    flutter_version_output = command_output(["flutter", "--version", "--machine"])
    try:
        flutter_version: object = json.loads(flutter_version_output) if flutter_version_output else None
    except json.JSONDecodeError:
        flutter_version = flutter_version_output

    width, height = args.viewport
    result = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "browser_capture": {"viewport": {"width": width, "height": height}, "device_scale_factor": args.device_scale_factor},
        "determinism": {"locale": args.locale, "theme": args.theme, "seed": args.seed},
        "prototype": {"path": str(prototype), "file_count": prototype_file_count, "tree_sha256": prototype_digest},
        "flutter_project": {"path": str(flutter_project), "file_count": flutter_file_count, "tree_sha256": flutter_digest},
        "flutter": {"version": flutter_version},
        "git": {"commit": git_commit, "branch": git_branch},
        "tools": {"python": shutil.which("python3"), "flutter": shutil.which("flutter"), "sips": shutil.which("sips")},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
