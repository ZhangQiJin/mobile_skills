# Scenario schema

Use one JSON file to describe the states that must be captured in the web reference and reproduced in Flutter. The schema is intentionally adapter-neutral: web actions use selectors, while Flutter adapters may map `tap`/`fill`/`assert_*` to semantic labels or keys.

## Root

```json
{
  "version": 1,
  "target": "web",
  "base_url": "http://127.0.0.1:8000/",
  "viewport": {
    "width": 430,
    "height": 844,
    "device_scale_factor": 1
  },
  "default_wait_ms": 250,
  "states": []
}
```

- `target`: `web` for the reference page or `flutter` for an app-specific adapter.
- `base_url`: required for `web`; include a route or query string when it is part of the state.
- `viewport`: use the same values for reference and Flutter captures.
- `default_wait_ms`: settle time after actions; use an explicit `wait` for animation or async boundaries.
- `states`: ordered state records with unique lowercase IDs.

## State record

```json
{
  "id": "quick-add-open",
  "title": "Quick add sheet open",
  "priority": "P1",
  "reset": true,
  "actions": [
    {"type": "click", "selector": "[data-action=\"openQuickAddSearch\"]"},
    {"type": "wait", "ms": 250}
  ],
  "assertions": [
    {"type": "visible", "selector": "#quickAddSheet"},
    {"type": "text", "selector": "#quickAddTitle", "value": "Quick add"}
  ],
  "screenshot": "layers/quick-add-open.png",
  "notes": "Verify the sheet, scrim, keyboard-safe spacing, and close behavior."
}
```

Set `reset` to `true` when the adapter should reload/reset before entering the state. Use `false` only when the state intentionally depends on the previous state and document that dependency in `notes`.

## Actions

Supported by the validator:

- `click`, `tap`, `hover`, `check`, `uncheck`, `submit`: `selector`;
- `fill`: `selector`, `value`;
- `press`: `selector`, `key`;
- `select`: `selector`, `value`;
- `scroll`: `selector` or `x`/`y`;
- `navigate`: `url`;
- `reload`, `back`: no required fields;
- `wait`: `ms`;
- `screenshot`: `path`;
- `assert_visible`, `assert_hidden`, `assert_text`: `selector`, with `value` for text.

Adapters may support additional fields, but keep the portable fields above in the scenario file. Prefer stable IDs, `data-*` hooks, semantic labels, or Flutter keys. Avoid nth-child selectors and raw screen coordinates unless the source itself has no stable target.

## Coverage rules

Create at least one scenario for:

1. initial render and each primary route;
2. every modal, sheet, drawer, overlay, and close/back path;
3. empty, populated, loading, success, and error states;
4. form input, validation, submit, and keyboard behavior;
5. timers, async analysis, file/album selection, and stateful list updates;
6. one representative interaction for every distinct source action.

Keep assertions about behavior separate from screenshot evidence. A screenshot can pass while a button is not tappable or a transition is missing.
