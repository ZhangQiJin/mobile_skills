#!/usr/bin/env python3
"""Validate that scenario screenshots exist exactly once in both evidence sets."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def image_files(root: Path) -> set[str]:
    if not root.exists():
        return set()
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    }


def scenario_files(data: object) -> tuple[set[str], list[str]]:
    errors: list[str] = []
    if not isinstance(data, dict) or not isinstance(data.get("states"), list):
        return set(), ["scenario.states must be a non-empty array"]
    names: set[str] = set()
    for index, state in enumerate(data["states"]):
        location = f"states[{index}]"
        if not isinstance(state, dict):
            errors.append(f"{location} must be an object")
            continue
        name = state.get("screenshot")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{location}.screenshot is required")
            continue
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            errors.append(f"{location}.screenshot must be relative and stay under the capture directory")
        if path.suffix.lower() not in IMAGE_SUFFIXES:
            errors.append(f"{location}.screenshot must use an image extension")
        normalized = path.as_posix()
        if normalized in names:
            errors.append(f"duplicate screenshot name: {normalized}")
        names.add(normalized)
    return names, errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path, required=True)
    parser.add_argument("--reference-dir", type=Path, required=True)
    parser.add_argument("--actual-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    try:
        data = json.loads(args.scenario.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"Scenario file does not exist: {args.scenario}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"Invalid scenario JSON: {exc}", file=sys.stderr)
        return 2

    expected, errors = scenario_files(data)
    reference = image_files(args.reference_dir)
    actual = image_files(args.actual_dir)
    missing_reference = sorted(expected - reference)
    missing_actual = sorted(expected - actual)
    extra_reference = sorted(reference - expected)
    extra_actual = sorted(actual - expected)

    result = {
        "expected_count": len(expected),
        "reference_count": len(reference),
        "actual_count": len(actual),
        "missing_reference": missing_reference,
        "missing_actual": missing_actual,
        "extra_reference": extra_reference,
        "extra_actual": extra_actual,
        "errors": errors,
        "valid": not (errors or missing_reference or missing_actual or extra_reference or extra_actual),
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(result, indent=2))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
