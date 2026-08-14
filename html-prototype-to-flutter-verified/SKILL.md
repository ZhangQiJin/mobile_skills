---
name: html-prototype-to-flutter-verified
description: Rebuild a runnable HTML prototype as a Flutter UI with deterministic browser-based interaction replay, reference/actual screenshot evidence, artifact integrity checks, and visual-difference triage. Use when Codex must reverse-engineer index.html, CSS, JavaScript, and assets into Flutter and verify the result in Flutter Web at a fixed viewport.
---

# HTML Prototype to Flutter Verified

## Operating contract

Treat the runnable HTML prototype as the behavioral and visual source of truth. Preserve the existing Flutter architecture and user changes. Keep all generated evidence under `<flutter-project>/.ui-parity/<run-id>/`; never alter the prototype to make a capture easier and never use a screenshot as the Flutter UI.

This variant deliberately uses browser-based verification for both the HTML reference and Flutter Web. Keep the browser viewport, device scale factor, locale, theme, font availability, and deterministic data identical between the two runs.

Use the bundled scripts for static inventory, scenario validation, artifact-set validation, screenshot comparison, and run metadata. Use the Browser skill for all interactive page inspection and screenshots. Prefer stable DOM selectors and Flutter `Key`/`Semantics` targets; record coordinates only as an explicit fallback with a reason.

## Workflow

### 1. Establish an isolated run

Identify the prototype root containing `index.html` and the Flutter root containing `pubspec.yaml`. Select a run ID such as `20260814-high-fidelity` and create:

```text
<flutter-project>/.ui-parity/<run-id>/
  prototype-analysis.json
  interaction-states.md
  scenarios.json
  run-metadata.json
  reference/
  flutter/
  diff/
  ui-parity-report.md
```

Record the source and Flutter project paths, viewport, browser/runtime, font environment, locale, theme, source digest, Flutter version, and git commit if available:

```bash
python3 /Users/yys/.codex/skills/html-prototype-to-flutter-verified/scripts/record_run_metadata.py \
  --prototype "/path/to/prototype" \
  --flutter-project "/path/to/flutter" \
  --output "/path/to/flutter/.ui-parity/<run-id>/run-metadata.json" \
  --viewport 430x844 --device-scale-factor 1
```

Serve only the prototype directory over HTTP when needed:

```bash
python3 -m http.server 8765 --bind 127.0.0.1 --directory "/path/to/prototype"
```

### 2. Inventory source before editing Flutter

Run the bundled inventory script and read both generated files:

```bash
python3 /Users/yys/.codex/skills/html-prototype-to-flutter-verified/scripts/inspect_prototype.py \
  "/path/to/prototype" \
  --output "/path/to/flutter/.ui-parity/<run-id>"
```

Manually confirm the inventory against `index.html`, linked CSS/JS, README notes, and assets. Inspect `data-action`, `data-nav`, `data-*`, `aria-*`, IDs, classes, delegated listeners, timers, `classList` mutations, `innerHTML`/`textContent`, storage, forms, file inputs, async branches, hidden layers, CSS variables, breakpoints, transitions, keyframes, sprite crops, SVGs, and fonts. The static state list is a candidate list, not proof of coverage.

### 3. Build a dual-target scenario map

Use the schema in [scenario-schema-v2.md](references/scenario-schema-v2.md). Keep each state resettable and give every action and assertion a target map:

```json
{
  "type": "click",
  "target": {
    "web": ".journal-scan-fab",
    "flutter_key": "journal_scan_fab",
    "coordinate": {"x": 385, "y": 712, "fallback": true}
  },
  "wait_ms": 350
}
```

For every important state, include:

- stable ID, title, priority, reset policy, screenshot filename, and notes;
- web selector and Flutter key/semantics target for every action;
- visible/hidden/text/url assertions for both runtimes where possible;
- explicit waits for animations, timers, loading, and async analysis;
- empty, populated, loading, success, error, modal, sheet, close/back, form, and timer branches;
- a deterministic fixture or seed for camera, file, network, time, random, and list ordering.

Do not silently replace an unautomatable action with a coordinate. Mark it `fallback: true`, explain why in `notes`, and add a manual-review assertion if the state cannot be asserted semantically.

The inventory may over-collect candidates. Collapse candidates with the same route, visible layer, and data branch; retain one state for each meaningful transition rather than capturing every selector. A practical matrix is: initial state, each primary route, each modal/sheet, each empty/populated/loading/success/error branch, each form submit/edit branch, and one representative path per timer or async action.

Validate before capture:

```bash
python3 /Users/yys/.codex/skills/html-prototype-to-flutter-verified/scripts/validate_scenarios.py \
  "/path/to/flutter/.ui-parity/<run-id>/scenarios.json"
```

### 4. Capture the HTML reference

Use the Browser skill at the exact viewport and start each scenario from its declared reset. For each action:

1. perform the web target;
2. wait the declared duration;
3. assert the expected state;
4. capture the declared screenshot filename;
5. record action/assertion results and any runtime error.

Do not reuse a previous page with unknown state. Reload or navigate to the declared base URL when `reset` is true. Capture settled states, not transition frames. Keep the screenshot extension honest; if the browser returns JPEG bytes, either convert to PNG before saving or let the comparator normalize it and record the fact in metadata.

### 5. Implement Flutter from the state map

Implement in this order:

1. route/screen state and navigation;
2. CSS-derived tokens and typography;
3. reusable components for repeated structures;
4. modal/sheet/overlay layering and dismissal;
5. forms, timers, async/loading/error branches, and deterministic fixtures;
6. stable `Key`s/`Semantics` labels matching the scenario map.

Keep state transitions explicit. Reuse source assets and reproduce sprite crops. Use semantic widgets before coordinate taps. Keep the web layout at the reference viewport first; add responsiveness only when the prototype demonstrates it.

### 6. Verify Flutter Web with the same scenarios

Run project checks before screenshot capture:

```bash
flutter analyze
flutter test
flutter build web --release
flutter run -d web-server --web-hostname 127.0.0.1 --web-port 8766
```

Read [web-runtime-verification.md](references/web-runtime-verification.md). Drive the Flutter Web server through the Browser skill using the same state IDs, reset behavior, viewport, waits, and screenshot names. Assert the Flutter target before capturing. Save actual captures under `flutter/`.

If an action fails, stop that scenario, record the first failed action and visible state, and mark the scenario `blocked` or `needs_review`. Never let a screenshot of the wrong state count as a passing capture.

### 7. Validate evidence sets before comparing

Ensure every scenario screenshot exists exactly once in both directories and that no stale screenshot creates a false extra pair:

```bash
python3 /Users/yys/.codex/skills/html-prototype-to-flutter-verified/scripts/validate_artifacts.py \
  --scenario "/path/to/flutter/.ui-parity/<run-id>/scenarios.json" \
  --reference-dir "/path/to/flutter/.ui-parity/<run-id>/reference" \
  --actual-dir "/path/to/flutter/.ui-parity/<run-id>/flutter"
```

### 8. Compare and triage differences

Run the comparator only after artifact validation:

```bash
python3 /Users/yys/.codex/skills/html-prototype-to-flutter-verified/scripts/compare_screenshots.py \
  --reference-dir "/path/to/flutter/.ui-parity/<run-id>/reference" \
  --actual-dir "/path/to/flutter/.ui-parity/<run-id>/flutter" \
  --output "/path/to/flutter/.ui-parity/<run-id>/diff" \
  --max-mean-error 0.02 --max-changed-ratio 0.08 --strict
```

Read [parity-triage.md](references/parity-triage.md). Treat metrics as triage signals, not sole acceptance criteria. Review every P0/P1 diff and any action/assertion failure. Classify each residual as layout, content, typography, asset/crop, animation timing, scrim/blur, or capture-environment noise. Fix layout/state/asset defects first; document font/icon rasterization differences instead of repeatedly changing geometry to chase noise.

### 9. Write an evidence-backed report

Write `ui-parity-report.md` with source/runtime metadata, scenario action/assertion results, screenshot paths, per-state metrics, diff links, known deviations with root causes and severity, and one final status:

- `pass` — all required states and thresholds pass;
- `pass with known deviations` — behavior and structure pass, residuals are documented and non-blocking;
- `blocked` — a required state or runtime path could not be verified.

Do not call the task complete when only the initial screen matches or when screenshots exist without a verified action path.

## Resources

- [scenario-schema-v2.md](references/scenario-schema-v2.md): paired web/Flutter targets and evidence fields.
- [web-runtime-verification.md](references/web-runtime-verification.md): deterministic Browser-skill replay for prototype and Flutter Web.
- [parity-triage.md](references/parity-triage.md): threshold interpretation and residual classification.
- `scripts/inspect_prototype.py`: static source inventory and draft state generation.
- `scripts/validate_scenarios.py`: scenario schema validation, including paired targets.
- `scripts/validate_artifacts.py`: exact screenshot-set and scenario-evidence validation.
- `scripts/record_run_metadata.py`: source/runtime/determinism metadata capture.
- `scripts/compare_screenshots.py`: normalized image comparison and diff reports.
