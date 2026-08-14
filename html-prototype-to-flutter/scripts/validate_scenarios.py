#!/usr/bin/env python3
"""Validate html-prototype-to-flutter scenario JSON."""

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
    "assert_hidden",
    "assert_text",
    "assert_visible",
}
SELECTOR_TYPES = {
    "assert_hidden",
    "assert_text",
    "assert_visible",
    "check",
    "click",
    "fill",
    "hover",
    "press",
    "select",
    "submit",
    "tap",
    "uncheck",
}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


def error(errors: list[str], message: str) -> None:
    errors.append(message)


def validate_action(action: Any, location: str, errors: list[str]) -> None:
    if not isinstance(action, dict):
        error(errors, f"{location} must be an object")
        return
    kind = action.get("type")
    if kind not in ACTION_TYPES:
        error(errors, f"{location}.type must be one of: {', '.join(sorted(ACTION_TYPES))}")
        return
    if kind in SELECTOR_TYPES and not isinstance(action.get("selector"), str):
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
    if kind == "scroll":
        if not isinstance(action.get("selector"), str) and not any(key in action for key in ("x", "y")):
            error(errors, f"{location} needs selector, x, or y for scroll")
        for key in ("x", "y"):
            if key in action and not isinstance(action[key], (int, float)):
                error(errors, f"{location}.{key} must be numeric")
    if kind == "screenshot" and not isinstance(action.get("path"), str):
        error(errors, f"{location}.path is required for screenshot")


def validate(data: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["scenario root must be an object"]
    if data.get("version") != 1:
        error(errors, "version must be 1")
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
        return errors
    seen: set[str] = set()
    for index, state in enumerate(states):
        location = f"states[{index}]"
        if not isinstance(state, dict):
            error(errors, f"{location} must be an object")
            continue
        state_id = state.get("id")
        if not isinstance(state_id, str) or not ID_RE.match(state_id):
            error(errors, f"{location}.id must match {ID_RE.pattern}")
        elif state_id in seen:
            error(errors, f"duplicate state id: {state_id}")
        else:
            seen.add(state_id)
        if not isinstance(state.get("title", state_id), str):
            error(errors, f"{location}.title must be a string")
        for key in ("actions", "assertions"):
            if not isinstance(state.get(key, []), list):
                error(errors, f"{location}.{key} must be an array")
        for action_index, action in enumerate(state.get("actions", [])):
            validate_action(action, f"{location}.actions[{action_index}]", errors)
        for assertion_index, assertion in enumerate(state.get("assertions", [])):
            if not isinstance(assertion, dict):
                error(errors, f"{location}.assertions[{assertion_index}] must be an object")
                continue
            assertion_type = assertion.get("type")
            if assertion_type not in {"visible", "hidden", "text", "url", "manual_review"}:
                error(errors, f"{location}.assertions[{assertion_index}].type is invalid")
            if assertion_type in {"visible", "hidden", "text"} and not isinstance(assertion.get("selector"), str):
                error(errors, f"{location}.assertions[{assertion_index}].selector is required")
            if assertion_type in {"text", "url"} and not isinstance(assertion.get("value"), str):
                error(errors, f"{location}.assertions[{assertion_index}].value is required")
    return errors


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
    errors = validate(data)
    if errors:
        print("Scenario validation failed:")
        for item in errors:
            print(f"- {item}")
        return 1
    print(f"Scenario valid: {len(data['states'])} states")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
