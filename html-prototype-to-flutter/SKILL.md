---
name: html-prototype-to-flutter
description: Rebuild a Flutter UI and its interactions from a runnable HTML prototype containing index.html, CSS, JavaScript, and assets. Use when Codex must reverse-engineer prototype states, generate an interaction-state checklist, capture reference screenshots, drive and verify a Flutter app, compare screenshots, and produce a parity report.
---

# HTML Prototype to Flutter

## Operating contract

Treat the runnable prototype as the behavioral and visual source of truth. Preserve the existing Flutter project's architecture and user changes, and write generated evidence under an artifact directory rather than inside the prototype or app source.

Do not reduce the task to screenshot-to-code. Read `index.html`, linked CSS, JavaScript, README notes, and referenced assets. Hidden overlays, timers, form validation, file inputs, navigation attributes, and DOM mutations are part of the contract even when they are not visible in the first screenshot.

Use the bundled scripts for deterministic inventory, scenario validation, and image comparison. Use the Browser skill for web screenshots when available. Use a Flutter runtime MCP such as Marionette or mcp_flutter when available; otherwise use Flutter's existing integration-test or web-driver setup and record the fallback in the report.

## Workflow

### 1. Establish inputs and artifacts

Identify:

- prototype root or its `index.html`;
- Flutter project root containing `pubspec.yaml`;
- target platform and reference viewport, normally the prototype's phone viewport;
- an artifact directory, preferably `<flutter-project>/.ui-parity/<run-id>`.

Keep this layout:

```text
<artifact-dir>/
  prototype-analysis.json
  interaction-states.md
  scenarios.json
  reference/
  flutter/
  diff/
  ui-parity-report.md
```

If the prototype is a local folder, serve it over HTTP when browser security or file inputs require it. Use a narrow, explicit directory, for example:

```bash
python3 -m http.server 8000 --directory "/path/to/prototype"
```

Do not expose a broad home or workspace directory just to serve the prototype.

### 2. Parse the prototype

Run the inventory script before changing Flutter code:

```bash
python3 /Users/yys/.codex/skills/html-prototype-to-flutter/scripts/inspect_prototype.py \
  "/path/to/prototype" \
  --output "/path/to/flutter/.ui-parity/<run-id>"
```

Read the generated `prototype-analysis.json` and `interaction-states.md`. Confirm the inventory manually against the source. Pay special attention to:

- `data-action`, `data-nav`, `data-*`, `aria-*`, `id`, and `class` attributes;
- event listeners, delegated events, timers, `classList` mutations, URL changes, storage, forms, file inputs, and async loading;
- screens, dialogs, sheets, overlays, panels, and elements initially hidden or active;
- CSS custom properties, typography, breakpoints, transitions, keyframes, gradients, shadows, and asset URLs;
- image dimensions, sprite crops, SVGs, fonts, and any asset with a non-relative URL.

The script's state list is a draft. It deliberately over-collects candidates; do not delete a state merely because it seems visually minor until the source behavior has been checked.

### 3. Turn candidates into a verified interaction map

Copy or edit the generated `scenarios.template.json` into `scenarios.json`. Follow [scenario-schema.md](references/scenario-schema.md).

For every important state, record:

- a stable state ID and human-readable title;
- reset/precondition actions;
- exact trigger selectors or Flutter semantic targets;
- action sequence and waits for animations or async transitions;
- visible, hidden, text, and navigation assertions;
- reference screenshot path and viewport;
- priority (`P0` for entry/navigation/core flow, `P1` for dialogs/forms, `P2` for secondary states).

Cover at least the default state, each primary navigation destination, every modal/sheet/overlay, form validation, empty and populated states, loading/analysis states, success/error states, back/close behavior, and one representative path through each timer or async branch.

### 4. Capture reference screenshots

Open the prototype at the fixed viewport and capture each scenario from a clean, deterministic starting state. Prefer the Browser skill for local pages because it can inspect visible state and interact with the page. If browser automation is available in the project, use the same viewport and device scale factor for every capture.

Capture only after the state is settled. Use explicit waits from the scenario rather than arbitrary repeated clicks. Name files exactly as the scenario declares, and store them in `reference/`.

For each capture, record failures instead of silently skipping them. A screenshot without a verified action path is evidence of appearance only, not evidence that the interaction works.

### 5. Implement Flutter from the state map

Implement in this order:

1. route/screen state and navigation;
2. shared visual tokens derived from CSS variables and measurements;
3. reusable components for repeated HTML structures;
4. modal/sheet/overlay layering and dismissal behavior;
5. forms, timers, async/loading states, and asset mapping;
6. platform-specific input or file-picker behavior.

Keep state transitions explicit. Prefer semantic Flutter widgets with stable keys or semantics labels matching scenario targets. Do not use a screenshot as a background to fake the UI, and do not replace an interaction with a no-op just to make a screenshot pass.

### 6. Validate the running Flutter app

Run the project's normal checks first:

```bash
flutter analyze
flutter test
```

For a web target, also run `flutter build web --release` when the project supports it. Then drive the app through the same `scenarios.json` states.

Use this adapter order:

1. a connected Flutter runtime MCP, preferably Marionette or mcp_flutter;
2. Flutter integration tests or an existing driver;
3. Browser skill against the Flutter web build;
4. a documented manual capture only when automation is unavailable.

Read [flutter-runtime-verification.md](references/flutter-runtime-verification.md) before choosing an adapter. Capture actual screenshots into `flutter/` with the same filenames and viewport as `reference/`. Record widget/semantic failures separately from visual failures.

### 7. Compare screenshots and produce the report

Validate the scenario file:

```bash
python3 /Users/yys/.codex/skills/html-prototype-to-flutter/scripts/validate_scenarios.py \
  "/path/to/flutter/.ui-parity/<run-id>/scenarios.json"
```

Compare matching PNGs:

```bash
python3 /Users/yys/.codex/skills/html-prototype-to-flutter/scripts/compare_screenshots.py \
  --reference-dir "/path/to/flutter/.ui-parity/<run-id>/reference" \
  --actual-dir "/path/to/flutter/.ui-parity/<run-id>/flutter" \
  --output "/path/to/flutter/.ui-parity/<run-id>/diff" \
  --strict
```

The comparator reports dimensions, mean absolute pixel error, changed-pixel ratio, missing captures, and diff PNGs. Use identical viewport, scale factor, font availability, theme, locale, and seeded demo data before interpreting a diff. Thresholds are triage signals, not proof of correctness; inspect every P0/P1 diff and all interaction failures.

Write `ui-parity-report.md` with:

- source and Flutter commit/build information;
- viewport and capture environment;
- scenario coverage and action-path results;
- per-state visual metrics and links to diff images;
- known deviations, root cause, severity, and next fix;
- a final status: `pass`, `pass with known deviations`, or `blocked`.

Do not call the work complete when only the initial screen matches. Completion requires the interaction map, reference captures, Flutter captures, comparison output, and report to be present.

## Resources

- [scenario-schema.md](references/scenario-schema.md): JSON format for deterministic web/Flutter state capture.
- [flutter-runtime-verification.md](references/flutter-runtime-verification.md): runtime MCP and fallback guidance.
- [flutter-mapping.md](references/flutter-mapping.md): practical HTML/CSS/JS to Flutter mapping rules.
- `scripts/inspect_prototype.py`: source inventory and draft state/scenario generation.
- `scripts/validate_scenarios.py`: scenario schema and selector/action validation.
- `scripts/compare_screenshots.py`: dependency-free PNG metrics, diff images, and Markdown/JSON report generation.
