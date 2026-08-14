# Web runtime verification

Use the Browser skill as the single capture adapter for both runtimes. This keeps CSS pixels, browser chrome, device scale factor, and screenshot encoding under one controlled path.

## Environment

1. Serve the prototype from its exact root with a narrow HTTP server.
2. Run Flutter Web with a separate port.
3. Set one viewport, normally `430 × 844`, before opening either page.
4. Record device scale factor, locale, theme, font availability, and browser version.
5. Reload between `reset: true` scenarios and wait for the page to settle.

Example servers:

```bash
python3 -m http.server 8765 --bind 127.0.0.1 --directory "/path/to/prototype"
flutter run -d web-server --web-hostname 127.0.0.1 --web-port 8766
```

## Replay contract

For each state:

1. navigate/reload from the declared reset condition;
2. resolve the `target.web` selector for the prototype or `target.flutter_key`/semantics label for Flutter;
3. use the declared wait after every transition;
4. assert the expected state before taking a screenshot;
5. save the exact `screenshot` filename;
6. record action, assertion, screenshot, and console/runtime errors.

Do not use a coordinate when a stable target exists. When the Flutter implementation has no key or semantics label, add one to the production widget and rerun the state. Keep coordinate fallbacks only for controls that cannot expose a stable target, and record them as evidence limitations.

## Deterministic boundaries

Freeze or fixture external boundaries that would make captures nondeterministic:

- camera and album input: use a local fixture;
- network: use a deterministic mock or bundled response;
- timers/analysis: wait for a named settled state, not a guessed screenshot moment;
- date/random/list ordering: seed or freeze them;
- fonts: use the same installed fonts or document the fallback.

When a state depends on a timer, capture at least the pre-transition and settled states. When a real browser action fails, keep the failure record and do not substitute a screenshot from another path.

## Flutter Web screenshot guidance

Use the same browser viewport for Flutter Web as for the reference. Do not compare a device-pixel native screenshot with a CSS-pixel browser screenshot in this skill. If `tab.screenshot` returns JPEG bytes with a `.png` name, keep the name declared by the scenario and let the comparator normalize the bytes; record the encoding in `run-metadata.json`.
