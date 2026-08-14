# Scenario schema v2

Use one scenario file for both the HTML reference and Flutter Web replay. The same state ID and screenshot name must be used by both runtimes; only the action/assertion target differs.

## Root

```json
{
  "version": 2,
  "target": "web",
  "base_url": "http://127.0.0.1:8765/index.html",
  "viewport": {"width": 430, "height": 844, "device_scale_factor": 1},
  "default_wait_ms": 300,
  "determinism": {"locale": "en-US", "theme": "light", "seed": "demo-v1"},
  "states": []
}
```

`target` remains `web` because the capture adapter is browser-based. `determinism` documents conditions that can change text, ordering, timing, or image selection.

## State

```json
{
  "id": "quick-add-open",
  "title": "Quick Add dialog",
  "priority": "P1",
  "reset": true,
  "actions": [
    {"type": "navigate", "url": "http://127.0.0.1:8765/index.html", "wait_ms": 300},
    {
      "type": "click",
      "target": {
        "web": "#addFoodModal [data-action=\"openQuickAddSearch\"]",
        "flutter_key": "add_food_quick_add",
        "coordinate": {"x": 130, "y": 454, "fallback": true}
      },
      "wait_ms": 350
    }
  ],
  "assertions": [
    {"type": "visible", "target": {"web": "#textModal", "flutter_key": "quick_add_dialog"}},
    {"type": "text", "target": {"web": "#quickAddTitle", "flutter_key": "quick_add_title"}, "value": "Quick add"}
  ],
  "screenshot": "quick-add-open.png",
  "notes": "Coordinate is a documented fallback until the Flutter target is semantic."
}
```

## Actions

Portable types are `navigate`, `reload`, `back`, `click`, `tap`, `fill`, `press`, `select`, `check`, `uncheck`, `submit`, `scroll`, `hover`, `wait`, and `screenshot`.

- `navigate`: requires `url`.
- `fill`: requires `value` and a target.
- `press`: requires `key` and a target.
- `scroll`: requires a target or numeric `x`/`y`.
- `wait`: requires non-negative `ms`; prefer local waits after the triggering action.
- target-bearing actions require `target.web` and/or `target.flutter_key`/`target.flutter_semantics`/`target.coordinate`.

Use `coordinate.fallback: true` only when there is no stable target. Keep coordinates tied to the declared viewport and explain the fallback in `notes`.

## Assertions

Supported types are `visible`, `hidden`, `text`, `url`, and `manual_review`.

- `visible`, `hidden`, and `text` require a target.
- `text` and `url` require `value`.
- `manual_review` requires a human-readable `value` and must not be the only assertion for a P0 state when a semantic assertion is possible.

Keep behavior assertions separate from screenshot evidence. A screenshot may look correct while the target is missing, untappable, or on the wrong route.

## Coverage

Include states for the initial render, each primary route, every modal/sheet/overlay and close/back path, empty/populated/loading/success/error branches, form validation, async/timer transitions, file or camera fixtures, and each distinct source action. Mark a state `P0` when it is an entry, navigation, or core business path; use `P1` for dialogs/forms and `P2` for secondary states.
