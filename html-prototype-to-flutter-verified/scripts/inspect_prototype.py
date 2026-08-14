#!/usr/bin/env python3
"""Inventory a runnable HTML prototype and generate a draft interaction map.

The script intentionally uses only the Python standard library so it can run in a
new project before any project-specific dependencies are installed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


SKIP_DIRS = {".git", ".dart_tool", "build", "dist", "node_modules", "__pycache__"}
SOURCE_EXTENSIONS = {".html", ".htm", ".css", ".js", ".mjs", ".ts", ".tsx"}
ASSET_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".svg",
    ".ico",
    ".avif",
    ".bmp",
    ".ttf",
    ".otf",
    ".woff",
    ".woff2",
}
INTERACTIVE_TAGS = {
    "a",
    "button",
    "form",
    "input",
    "label",
    "option",
    "select",
    "textarea",
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def relative(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def slug(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return value or "state"


def css_selector(node: dict[str, Any]) -> str:
    attrs = node.get("attributes", {})
    if attrs.get("id"):
        return f"#{attrs['id']}"
    if attrs.get("data-action"):
        action = attrs["data-action"]
        extra = ""
        if attrs.get("data-meal-slot"):
            extra = f'[data-meal-slot="{attrs["data-meal-slot"]}"]'
        return f'[data-action="{action}"]{extra}'
    if attrs.get("data-nav"):
        return f'[data-nav="{attrs["data-nav"]}"]'
    parts = [node["tag"]]
    classes = attrs.get("class", "").split()
    parts.extend(f".{item}" for item in classes[:2])
    return "".join(parts)


class PrototypeParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[dict[str, Any]] = []
        self.stack: list[int] = []
        self.assets: list[dict[str, str]] = []
        self.forms: list[dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key: value or "" for key, value in attrs}
        node: dict[str, Any] = {
            "tag": tag,
            "attributes": attributes,
            "text": "",
            "depth": len(self.stack),
        }
        index = len(self.elements)
        self.elements.append(node)
        self.stack.append(index)

        for key in ("src", "href", "poster"):
            if attributes.get(key):
                self.assets.append({"source": attributes[key], "via": key})

        if tag == "form":
            self.forms.append(
                {
                    "selector": css_selector(node),
                    "id": attributes.get("id", ""),
                    "method": attributes.get("method", "get"),
                    "action": attributes.get("action", ""),
                }
            )

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if self.stack:
            self.stack.pop()

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, -1, -1):
            element_index = self.stack[index]
            if self.elements[element_index]["tag"] == tag:
                del self.stack[index:]
                return

    def handle_data(self, data: str) -> None:
        if not self.stack:
            return
        clean = re.sub(r"\s+", " ", data).strip()
        if not clean:
            return
        current = self.elements[self.stack[-1]]
        current["text"] = (current["text"] + " " + clean).strip()[:160]


def parse_css(root: Path, source_files: list[Path]) -> dict[str, Any]:
    variables: dict[str, str] = {}
    selectors: Counter[str] = Counter()
    animations: set[str] = set()
    transitions: list[str] = []
    media_queries: list[str] = []
    css_assets: list[str] = []

    for path in source_files:
        if path.suffix.lower() != ".css":
            continue
        text = read_text(path)
        for match in re.finditer(r"--([\w-]+)\s*:\s*([^;}{]+)", text):
            variables[match.group(1)] = match.group(2).strip()
        for match in re.finditer(r"@keyframes\s+([\w-]+)", text, re.IGNORECASE):
            animations.add(match.group(1))
        for match in re.finditer(r"(?:^|[;{])\s*(?:animation(?:-name)?|transition)\s*:\s*([^;}]+)", text, re.IGNORECASE):
            value = match.group(1).strip()
            if value not in transitions:
                transitions.append(value)
        for match in re.finditer(r"@media\s*([^\{]+)", text, re.IGNORECASE):
            query = re.sub(r"\s+", " ", match.group(1).strip())
            if query not in media_queries:
                media_queries.append(query)
        for match in re.finditer(r"url\(\s*['\"]?([^)'\"]+)", text, re.IGNORECASE):
            value = match.group(1).strip()
            if not value.startswith(("data:", "http:", "https:", "#")):
                css_assets.append(value)
        for match in re.finditer(r"([^{}]+)\{", text):
            selector = re.sub(r"\s+", " ", match.group(1).strip())
            if selector and not selector.startswith(("@", "/*")):
                selectors[selector] += 1

    return {
        "custom_properties": dict(sorted(variables.items())),
        "selector_count": sum(selectors.values()),
        "top_selectors": [
            {"selector": selector, "occurrences": count}
            for selector, count in selectors.most_common(40)
        ],
        "animations": sorted(animations),
        "transition_declarations": transitions[:80],
        "media_queries": media_queries[:80],
        "asset_urls": sorted(set(css_assets)),
    }


def parse_javascript(source_files: list[Path]) -> dict[str, Any]:
    events: Counter[str] = Counter()
    selectors: Counter[str] = Counter()
    functions: set[str] = set()
    class_mutations: Counter[str] = Counter()
    timers: list[str] = []
    browser_apis: set[str] = set()
    source_signals: list[dict[str, str]] = []

    patterns = {
        "event": re.compile(r"addEventListener\s*\(\s*['\"]([^'\"]+)", re.IGNORECASE),
        "selector": re.compile(r"querySelector(?:All)?\s*\(\s*['\"]([^'\"]+)", re.IGNORECASE),
        "id": re.compile(r"getElementById\s*\(\s*['\"]([^'\"]+)", re.IGNORECASE),
        "function": re.compile(r"\bfunction\s+([A-Za-z_$][\w$]*)\s*\(", re.IGNORECASE),
        "class": re.compile(r"classList\.(add|remove|toggle|replace)\s*\(\s*['\"]([^'\"]+)", re.IGNORECASE),
        "timer": re.compile(r"\b(setTimeout|setInterval|requestAnimationFrame)\s*\(", re.IGNORECASE),
    }

    for path in source_files:
        if path.suffix.lower() not in {".js", ".mjs", ".ts", ".tsx"}:
            continue
        text = read_text(path)
        for match in patterns["event"].finditer(text):
            events[match.group(1)] += 1
        for match in patterns["selector"].finditer(text):
            selectors[match.group(1)] += 1
        for match in patterns["id"].finditer(text):
            selectors[f"#${match.group(1)}"] += 1
        functions.update(patterns["function"].findall(text))
        for match in patterns["class"].finditer(text):
            class_mutations[f"{match.group(1)}:{match.group(2)}"] += 1
        timers.extend(match.group(1) for match in patterns["timer"].finditer(text))
        for api in ("FileReader", "localStorage", "sessionStorage", "fetch(", "URLSearchParams", "history."):
            if api in text:
                browser_apis.add(api.rstrip("("))
        for signal in ("data-action", "data-nav", "aria-hidden", "classList", "innerHTML", "textContent"):
            if signal in text:
                source_signals.append({"file": path.name, "signal": signal})

    return {
        "event_types": dict(sorted(events.items())),
        "selectors": [
            {"selector": selector.replace("#$", "#"), "occurrences": count}
            for selector, count in selectors.most_common(80)
        ],
        "functions": sorted(functions),
        "class_mutations": dict(sorted(class_mutations.items())),
        "timers": dict(Counter(timers)),
        "browser_apis": sorted(browser_apis),
        "signals": sorted(source_signals, key=lambda item: (item["file"], item["signal"])),
    }


def discover_files(root: Path) -> tuple[list[Path], list[Path]]:
    source_files: list[Path] = []
    asset_files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.parts):
            continue
        suffix = path.suffix.lower()
        if suffix in SOURCE_EXTENSIONS:
            source_files.append(path)
        elif suffix in ASSET_EXTENSIONS:
            asset_files.append(path)
    return sorted(source_files), sorted(asset_files)


def resolve_asset(source: str, source_file: Path, root: Path) -> str:
    parsed = urlparse(source)
    if parsed.scheme or source.startswith("//"):
        return source
    path = (source_file.parent / parsed.path).resolve()
    if path.exists():
        return relative(path, root)
    return source


def collect_assets(parser: PrototypeParser, source_files: list[Path], asset_files: list[Path], root: Path) -> dict[str, Any]:
    references: list[dict[str, str]] = []
    html_path = next((path for path in source_files if path.name.lower() == "index.html"), None)
    if html_path:
        references.extend(
            {
                "source": item["source"],
                "resolved": resolve_asset(item["source"], html_path, root),
                "via": item["via"],
            }
            for item in parser.assets
        )
    for path in source_files:
        if path.suffix.lower() != ".css":
            continue
        text = read_text(path)
        for match in re.finditer(r"url\(\s*['\"]?([^)'\"]+)", text, re.IGNORECASE):
            source = match.group(1).strip()
            if source.startswith(("data:", "http:", "https:", "#")):
                continue
            references.append(
                {
                    "source": source,
                    "resolved": resolve_asset(source, path, root),
                    "via": f"css:{relative(path, root)}",
                }
            )

    files: list[dict[str, Any]] = []
    for path in asset_files:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        files.append(
            {
                "path": relative(path, root),
                "extension": path.suffix.lower().lstrip("."),
                "bytes": path.stat().st_size,
                "sha256_12": digest,
            }
        )
    return {"references": references, "files": files}


def interactive_nodes(elements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for node in elements:
        attrs = node["attributes"]
        data = {key: value for key, value in attrs.items() if key.startswith("data-")}
        is_interactive = (
            node["tag"] in INTERACTIVE_TAGS
            or bool(data)
            or "onclick" in attrs
            or attrs.get("role") in {"button", "link", "tab", "menuitem"}
        )
        if not is_interactive:
            continue
        output.append(
            {
                "tag": node["tag"],
                "selector": css_selector(node),
                "id": attrs.get("id", ""),
                "classes": attrs.get("class", "").split(),
                "text": node["text"],
                "aria_label": attrs.get("aria-label", ""),
                "data": data,
                "type": attrs.get("type", ""),
                "hidden": "hidden" in attrs or "hidden" in attrs.get("class", "").split() or attrs.get("aria-hidden") == "true",
            }
        )
    return output


def screens_and_layers(elements: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    screens: list[dict[str, Any]] = []
    layers: list[dict[str, Any]] = []
    for node in elements:
        attrs = node["attributes"]
        classes = attrs.get("class", "").split()
        if attrs.get("data-screen") or "screen" in classes or node["tag"] in {"main", "section"} and attrs.get("id", "").endswith("Screen"):
            screens.append(
                {
                    "id": attrs.get("id", ""),
                    "name": attrs.get("data-screen", ""),
                    "selector": css_selector(node),
                    "classes": classes,
                    "initially_active": "active" in classes and "hidden" not in classes,
                }
            )
        layer_signal = any(token in " ".join(classes).lower() for token in ("modal", "overlay", "sheet", "drawer", "dialog"))
        layer_signal = layer_signal or any(token in attrs.get("id", "").lower() for token in ("modal", "overlay", "sheet", "drawer", "dialog"))
        if layer_signal:
            layers.append(
                {
                    "id": attrs.get("id", ""),
                    "selector": css_selector(node),
                    "classes": classes,
                    "initially_hidden": "hidden" in classes or attrs.get("aria-hidden") == "true",
                }
            )
    return screens, layers


def unique_action_selectors(nodes: list[dict[str, Any]], key: str) -> list[tuple[str, str]]:
    values: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for node in nodes:
        value = node["attributes"].get(key, "")
        if value:
            selector = css_selector(node)
            item = (value, selector)
            if item not in seen:
                seen.add(item)
                values.append(item)
    return values


def build_state_candidates(nodes: list[dict[str, Any]], screens: list[dict[str, Any]], layers: list[dict[str, Any]], forms: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = [
        {
            "id": "initial",
            "title": "Initial render",
            "priority": "P0",
            "trigger": None,
            "actions": [],
            "screenshot": "initial.png",
            "assertions": [{"type": "manual_review", "value": "Confirm active screen and visible navigation."}],
        }
    ]
    seen: set[str] = {"initial"}

    def add(candidate: dict[str, Any]) -> None:
        candidate_id = candidate["id"]
        if candidate_id not in seen:
            seen.add(candidate_id)
            candidates.append(candidate)

    for screen in screens:
        name = screen["name"] or screen["id"] or "screen"
        candidate_id = f"screen-{slug(name)}"
        if candidate_id == "screen-dashboard" and screen.get("initially_active"):
            continue
        add(
            {
                "id": candidate_id,
                "title": f"Screen: {name}",
                "priority": "P0",
                "trigger": screen["selector"],
                "actions": [],
                "screenshot": f"screens/{slug(name)}.png",
                "assertions": [{"type": "visible", "selector": screen["selector"]}],
            }
        )

    for layer in layers:
        name = layer["id"] or "layer"
        add(
            {
                "id": f"layer-{slug(name)}",
                "title": f"Layer: {name}",
                "priority": "P1",
                "trigger": layer["selector"],
                "actions": [],
                "screenshot": f"layers/{slug(name)}.png",
                "assertions": [{"type": "visible", "selector": layer["selector"]}],
            }
        )

    for key, label in (("data-nav", "Navigate"), ("data-action", "Action")):
        for value, selector in unique_action_selectors(nodes, key):
            selector_suffix = selector.replace("[", "-").replace("]", "").replace('="', "-").replace('"', "")
            candidate_id = f"{slug(key.replace('data-', ''))}-{slug(value + selector_suffix)}"
            priority = "P0" if key == "data-nav" or any(word in value.lower() for word in ("scan", "analysis", "login", "ria")) else "P1"
            add(
                {
                    "id": candidate_id,
                    "title": f"{label}: {value}",
                    "priority": priority,
                    "trigger": selector,
                    "actions": [{"type": "click", "selector": selector}],
                    "screenshot": f"states/{candidate_id}.png",
                    "assertions": [{"type": "manual_review", "value": "Confirm resulting screen, layer, text, and scroll position."}],
                }
            )

    for form in forms:
        form_name = form["id"] or "form"
        add(
            {
                "id": f"submit-{slug(form_name)}",
                "title": f"Submit: {form_name}",
                "priority": "P1",
                "trigger": form["selector"],
                "actions": [{"type": "submit", "selector": form["selector"]}],
                "screenshot": f"states/submit-{slug(form_name)}.png",
                "assertions": [{"type": "manual_review", "value": "Confirm validation, loading, success, and error behavior."}],
            }
        )
    return candidates


def write_markdown(path: Path, manifest: dict[str, Any]) -> None:
    lines = [
        "# Interaction states (generated draft)",
        "",
        "> Validate every row against the live prototype. This file is a coverage map, not proof that the action works.",
        "",
        f"- HTML entry: `{manifest['html']}`",
        f"- Source files: `{manifest['summary']['source_file_count']}`",
        f"- Interactive elements: `{manifest['summary']['interactive_element_count']}`",
        f"- Candidate states: `{len(manifest['state_candidates'])}`",
        "",
        "## Candidate states",
        "",
        "| ID | Priority | Trigger | Screenshot | Verification |\n|---|---|---|---|---|",
    ]
    for state in manifest["state_candidates"]:
        trigger = state["trigger"] or "(initial load)"
        verification = state["assertions"][0].get("value", state["assertions"][0].get("selector", "manual"))
        values = [state["id"], state["priority"], trigger, state["screenshot"], verification]
        lines.append("| " + " | ".join(str(value).replace("|", "\\|") for value in values) + " |")

    lines.extend(["", "## Screens", "", "| Name | Selector | Initially active |", "|---|---|---|"])
    for screen in manifest["screens"]:
        lines.append(f"| {screen['name'] or screen['id']} | `{screen['selector']}` | {screen['initially_active']} |")

    lines.extend(["", "## Layers", "", "| ID | Selector | Initially hidden |", "|---|---|---|"])
    for layer in manifest["layers"]:
        lines.append(f"| {layer['id']} | `{layer['selector']}` | {layer['initially_hidden']} |")

    lines.extend(["", "## Source signals to inspect", ""])
    for item in manifest["javascript"]["signals"]:
        lines.append(f"- `{item['file']}`: `{item['signal']}`")
    if not manifest["javascript"]["signals"]:
        lines.append("- None detected by the static scan; inspect inline scripts and framework code manually.")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def paired_action(action: dict[str, Any]) -> dict[str, Any]:
    """Upgrade a draft selector action to the paired-target schema."""
    upgraded = dict(action)
    selector = upgraded.pop("selector", None)
    if isinstance(selector, str) and selector:
        target = upgraded.get("target") if isinstance(upgraded.get("target"), dict) else {}
        upgraded["target"] = {**target, "web": selector}
    return upgraded


def paired_assertion(assertion: dict[str, Any]) -> dict[str, Any]:
    """Upgrade a draft selector assertion to the paired-target schema."""
    upgraded = dict(assertion)
    selector = upgraded.pop("selector", None)
    if isinstance(selector, str) and selector:
        target = upgraded.get("target") if isinstance(upgraded.get("target"), dict) else {}
        upgraded["target"] = {**target, "web": selector}
    return upgraded


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prototype", type=Path, help="Prototype directory or index.html file")
    parser.add_argument("--output", type=Path, default=Path(".ui-parity"), help="Artifact output directory")
    parser.add_argument("--html", default="index.html", help="HTML entry file when prototype is a directory")
    args = parser.parse_args()

    input_path = args.prototype.expanduser().resolve()
    if input_path.is_file():
        root = input_path.parent
        html_path = input_path
    elif input_path.is_dir():
        root = input_path
        html_path = root / args.html
    else:
        print(f"Prototype path does not exist: {input_path}", file=sys.stderr)
        return 2
    if not html_path.exists():
        print(f"HTML entry does not exist: {html_path}", file=sys.stderr)
        return 2

    source_files, asset_files = discover_files(root)
    if html_path not in source_files:
        source_files.append(html_path)
        source_files.sort()
    parser_instance = PrototypeParser()
    parser_instance.feed(read_text(html_path))
    nodes = parser_instance.elements
    interactive = interactive_nodes(nodes)
    screens, layers = screens_and_layers(nodes)
    css = parse_css(root, source_files)
    javascript = parse_javascript(source_files)
    actions = sorted(
        {
            value
            for node in nodes
            for key, value in node["attributes"].items()
            if key in {"data-action", "data-nav"} and value
        }
    )
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "prototype_root": str(root),
        "html": relative(html_path, root),
        "summary": {
            "source_file_count": len(source_files),
            "asset_file_count": len(asset_files),
            "element_count": len(nodes),
            "interactive_element_count": len(interactive),
            "screen_count": len(screens),
            "layer_count": len(layers),
            "action_count": len(actions),
        },
        "source_files": [relative(path, root) for path in source_files],
        "screens": screens,
        "layers": layers,
        "interactive_elements": interactive,
        "actions": actions,
        "forms": parser_instance.forms,
        "assets": collect_assets(parser_instance, source_files, asset_files, root),
        "css": css,
        "javascript": javascript,
    }
    manifest["state_candidates"] = build_state_candidates(nodes, screens, layers, parser_instance.forms)

    output = args.output.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    (output / "prototype-analysis.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_markdown(output / "interaction-states.md", manifest)
    scenario_template = {
        "version": 2,
        "target": "web",
        "base_url": "http://127.0.0.1:8000/",
        "viewport": {"width": 430, "height": 844, "device_scale_factor": 1},
        "default_wait_ms": 250,
        "determinism": {"locale": "en-US", "theme": "light", "seed": "TODO-freeze-time-and-fixtures"},
        "states": [
            {
                "id": state["id"],
                "title": state["title"],
                "priority": state["priority"],
                "reset": True,
                "actions": [paired_action(action) for action in state["actions"]],
                "assertions": [paired_assertion(assertion) for assertion in state["assertions"]],
                "screenshot": state["screenshot"],
                "notes": "Replace draft actions/assertions with steps verified against the prototype.",
            }
            for state in manifest["state_candidates"]
        ],
    }
    (output / "scenarios.template.json").write_text(json.dumps(scenario_template, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "summary": manifest["summary"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
