# Flutter runtime verification

Use the running Flutter app as a second executable specification. The goal is to replay the same scenario IDs used for the HTML reference and save screenshots with the same filenames.

## Adapter selection

1. Check whether a Flutter runtime MCP is already connected. Do not install a server just because the skill mentions it.
2. Prefer [Marionette MCP](https://github.com/leancodepl/marionette_mcp) when widget-tree inspection, taps, text entry, scroll, and screenshots are needed.
3. Prefer [mcp_flutter](https://github.com/Arenukvern/mcp_flutter) when semantic snapshots, hot reload, logs, and a closed feedback loop are useful.
4. For Flutter web, use the Browser skill against the local Flutter web server when it provides the most deterministic screenshot path.
5. Fall back to the project's integration tests or a carefully documented manual capture.

Inspect the tools exposed by the connected adapter instead of assuming tool names. The skill must work when an optional MCP is unavailable.

## Replay contract

For each scenario:

- start from the declared reset condition;
- use semantic labels, keys, or widget-tree targets before coordinate taps;
- wait for the app to settle after route changes, sheets, animations, and async work;
- assert the expected widget/semantic state before taking a screenshot;
- save the screenshot at the scenario's exact relative path under `flutter/`;
- record the first failed action and the visible state, not only the final screenshot.

For a Flutter web build, keep the browser viewport equal to the reference viewport. For native Flutter, record device, OS, pixel ratio, font scale, locale, theme, and orientation. A device-pixel screenshot cannot be compared fairly to a CSS-pixel screenshot without recording the scale conversion.

## Instrumentation guidance

Add stable `Key`s or `Semantics` labels to production widgets when the project does not already expose reliable targets. Keep them meaningful and stable across rebuilds. Do not add test-only overlays or screenshot backgrounds that alter layout.

Use deterministic demo data and freeze time or random values when they influence copy, ordering, progress, or image selection. If a source flow depends on a real camera, network, or file picker, replace only the external boundary with a deterministic fixture and document that substitution in the parity report.

## Evidence to report

For each state, keep:

- action result: passed or failed;
- assertion result: passed or failed;
- screenshot path;
- runtime/device metadata;
- visual diff path and metrics;
- root-cause note for any deviation.

Do not mark a state as visually passing when its action path failed. Mark it `blocked` or `needs review` and explain why.
