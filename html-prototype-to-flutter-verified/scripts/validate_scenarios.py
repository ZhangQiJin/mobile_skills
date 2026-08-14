#!/usr/bin/env python3
"""Validate paired web/Flutter scenario JSON (v2, with v1 migration support)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


ACTION_TYPES = {
    "back",
    "check",
    "click",
    "fill",
    "hover",
    "navigate",
    "press",
    "reload",
    "screenshot",
    "scroll",
    "select",
    "submit",
    "tap",
    "uncheck",
    "wait",
}
TARGET_ACTIONS = {"check", "click", "fill", "hover", "press", "select", "submit", "tap", "uncheck"}
ASSERTION_TYPES = {"hidden", "manual_review", "text", "url", "visible"}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def error(errors: list[str], message: str) -> None:
    errors.append(message)


def validate_target(target: Any, location: str, errors: list[str], warnings: list[str]) -> None:
    if not isinstance(target, dict):
        error(errors, f"{location} must be an object")
        return
    present = []
    for key in ("web", "flutter_key", "flutter_semantics"):
        if key in target:
            if not isinstance(target[key], str) or not target[key].strip():
                error(errors, f"{location}.{key} must be a non-empty string")
            else:
                present.append(key)
    if "coordinate" in target:
        coordinate = target["coordinate"]
        if not isinstance(coordinate, dict):
            error(errors, f"{location}.coordinate must be an object")
        else:
            for key in ("x", "y"):
                if not isinstance(coordinate.get(key), (int, float)):
                    error(errors, f"{location}.coordinate.{key} must be numeric")
            if "fallback" in coordinate and not isinstance(coordinate["fallback"], bool):
                error(errors, f"{location}.coordinate.fallback must be boolean")
            present.append("coordinate")
            if not coordinate.get("fallback", False) and not any(key in target for key in ("web", "flutter_key", "flutter_semantics")):
                error(errors, f"{location}.coordinate requires fallback=true when it is the only target")
            if coordinate.get("fallback"):
                warnings.append(f"{location} uses a coordinate fallback")
    if not present:
        error(errors, f"{location} needs web, flutter_key, flutter_semantics, or coordinate")
    elif "web" not in target:
        warnings.append(f"{location} has no web target")
    elif not any(key in target for key in ("flutter_key", "flutter_semantics", "coordinate")):
        warnings.append(f"{location} has no Flutter target")


def validate_action(action: Any, location: str, version: int, errors: list[str], warnings: list[str]) -> None:
    if not isinstance(action, dict):
        error(errors, f"{location} must be an object")
        return
    kind = action.get("type")
    if kind not in ACTION_TYPES:
        error(errors, f"{location}.type must be one of: {', '.join(sorted(ACTION_TYPES))}")
        return
    if kind in TARGET_ACTIONS:
        if version >= 2:
            validate_target(action.get("target"), f"{location}.target", errors, warnings)
        elif not isinstance(action.get("selector"), str):
            error(errors, f"{location}.selector is required for {kind}")
    if kind == "fill" and not isinstance(action.get("value"), str):
        error(errors, f"{location}.value is required for fill")
    if kind == "press" and not isinstance(action.get("key"), str):
        error(errors, f"{location}.key is required for press")
    if kind == "select" and not isinstance(action.get("value"), (str, list)):
        error(errors, f"{location}.value is required for select")
    if kind == "navigate" and not isinstance(action.get("url"), str):
        error(errors, f"{location}.url is required for navigate")
    if kind == "wait":
        value = action.get("ms", action.get("value"))
        if not isinstance(value, (int, float)) or value < 0:
            error(errors, f"{location}.ms must be a non-negative number")
    if "wait_ms" in action and (not isinstance(action["wait_ms"], (int, float)) or action["wait_ms"] < 0):
        error(errors, f"{location}.wait_ms must be a non-negative number")
    if kind == "scroll":
        if version >= 2:
            if isinstance(action.get("target"), dict):
                validate_target(action["target"], f"{location}.target", errors, warnings)
            elif not any(key in action for key in ("x", "y")):
                error(errors, f"{location} needs target, x, or y for scroll")
        if version == 1 and not isinstance(action.get("selector"), str) and not any(key in action for key in ("x", "y")):
            error(errors, f"{location} needs selector, x, or y for scroll")
        for key in ("x", "y"):
            if key in action and not isinstance(action[key], (int, float)):
                error(errors, f"{location}.{key} must be numeric")
    if kind == "screenshot" and not isinstance(action.get("path"), str):
        error(errors, f"{location}.path is required for screenshot")


def validate_assertion(assertion: Any, location: str, version: int, errors: list[str], warnings: list[str]) -> None:
    if not isinstance(assertion, dict):
        error(errors, f"{location} must be an object")
        return
    assertion_type = assertion.get("type")
    if assertion_type not in ASSERTION_TYPES:
        error(errors, f"{location}.type must be one of: {', '.join(sorted(ASSERTION_TYPES))}")
        return
    if assertion_type in {"visible", "hidden", "text"}:
        if version >= 2:
            validate_target(assertion.get("target"), f"{location}.target", errors, warnings)
        elif not isinstance(assertion.get("selector"), str):
            error(errors, f"{location}.selector is required")
    if assertion_type in {"text", "url", "manual_review"} and not isinstance(assertion.get("value"), str):
        error(errors, f"{location}.value is required")


def validate(data: Any) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(data, dict):
        return ["scenario root must be an object"], warnings
    version = data.get("version")
    if version not in {1, 2}:
        error(errors, "version must be 1 or 2")
    if data.get("target") not in {"web", "flutter"}:
        error(errors, "target must be web or flutter")
    if data.get("target") == "web" and not isinstance(data.get("base_url"), str):
        error(errors, "base_url is required for web scenarios")
    viewport = data.get("viewport")
    if not isinstance(viewport, dict):
        error(errors, "viewport must be an object")
    else:
        for key in ("width", "height"):
            if not isinstance(viewport.get(key), (int, float)) or viewport[key] <= 0:
                error(errors, f"viewport.{key} must be a positive number")
        if "device_scale_factor" in viewport and (
            not isinstance(viewport["device_scale_factor"], (int, float)) or viewport["device_scale_factor"] <= 0
        ):
            error(errors, "viewport.device_scale_factor must be positive")
    default_wait = data.get("default_wait_ms", 0)
    if not isinstance(default_wait, (int, float)) or default_wait < 0:
        error(errors, "default_wait_ms must be a non-negative number")
    states = data.get("states")
    if not isinstance(states, list) or not states:
        error(errors, "states must be a non-empty array")
        return errors, warnings
    seen_ids: set[str] = set()
    seen_screenshots: set[str] = set()
    for index, state in enumerate(states):
        location = f"states[{index}]"
        if not isinstance(state, dict):
            error(errors, f"{location} must be an object")
            continue
        state_id = state.get("id")
        if not isinstance(state_id, str) or not ID_RE.match(state_id):
            error(errors, f"{location}.id must match {ID_RE.pattern}")
        elif state_id in seen_ids:
            error(errors, f"duplicate state id: {state_id}")
        else:
            seen_ids.add(state_id)
        if not isinstance(state.get("title", state_id), str):
            error(errors, f"{location}.title must be a string")
        if version >= 2 and state.get("priority") not in {"P0", "P1", "P2"}:
            error(errors, f"{location}.priority must be P0, P1, or P2")
        if "reset" in state and not isinstance(state["reset"], bool):
            error(errors, f"{location}.reset must be boolean")
        screenshot = state.get("screenshot")
        if version >= 2 and not isinstance(screenshot, str):
            error(errors, f"{location}.screenshot is required")
        if isinstance(screenshot, str):
            path = Path(screenshot)
            if path.is_absolute() or ".." in path.parts:
                error(errors, f"{location}.screenshot must be relative")
            if path.suffix.lower() not in IMAGE_SUFFIXES:
                error(errors, f"{location}.screenshot must use an image extension")
            if screenshot in seen_screenshots:
                error(errors, f"duplicate screenshot name: {screenshot}")
            seen_screenshots.add(screenshot)
        for key in ("actions", "assertions"):
            if not isinstance(state.get(key, []), list):
                error(errors, f"{location}.{key} must be an array")
        if version >= 2 and not state.get("assertions"):
            error(errors, f"{location}.assertions must not be empty")
        for action_index, action in enumerate(state.get("actions", [])):
            validate_action(action, f"{location}.actions[{action_index}]", version, errors, warnings)
        for assertion_index, assertion in enumerate(state.get("assertions", [])):
            validate_assertion(assertion, f"{location}.assertions[{assertion_index}]", version, errors, warnings)
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.scenario.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"Scenario file does not exist: {args.scenario}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"Invalid JSON: {exc}", file=sys.stderr)
        return 2
    errors, warnings = validate(data)
    if errors:
        print("Scenario validation failed:")
        for item in errors:
            print(f"- {item}")
        return 1
    for item in warnings:
        print(f"Warning: {item}")
    print(f"Scenario valid: {len(data['states'])} states")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
