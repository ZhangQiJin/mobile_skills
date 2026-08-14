# Screenshot parity triage

Pixel metrics are useful for finding regressions, but they are not a substitute for state assertions or human inspection. Diagnose the diff before changing layout.

## Triage order

1. **Evidence integrity** — dimensions, filename set, reset path, action result, assertion result, and screenshot encoding.
2. **State correctness** — route, modal/sheet, data, loading phase, toast, and selected tab/date.
3. **Geometry** — viewport origin, safe area, bottom navigation, card bounds, padding, gaps, image crop, and overlay z-order.
4. **Content** — exact copy, number formatting, labels, line breaks, and list ordering.
5. **Rendering** — fonts, icon glyphs, shadows, blur, anti-aliasing, JPEG quantization, and device scale factor.

Fix in that order. A large diff caused by the wrong state must not be “solved” with a tolerance or an ignore mask.

## Classification

| Symptom | Likely cause | Response |
|---|---|---|
| Large solid region shifted | wrong route, sheet origin, safe area, or viewport | verify reset and bounding boxes first |
| Thin outlines around most text | font family, weight, scale, or rasterization | compare copy/line breaks; document environment noise if geometry is correct |
| Only icons differ | Material glyph or CSS shape mismatch | use the source asset/CSS geometry; do not change surrounding spacing blindly |
| Photo-only diff | sprite crop, fit mode, or source encoding | inspect intrinsic dimensions and crop coordinates |
| Diff concentrated in scrim | barrier alpha, blur, or modal stacking | compare layer order and alpha before content |
| Diff changes between runs | timer, random, date, network, or stale app state | reset and freeze the boundary |
| Extra/missing pair | stale capture or failed action | run `validate_artifacts.py`; do not compare until exact sets match |

## Acceptance language

- `pass`: required behavior and visual thresholds pass.
- `pass with known deviations`: action/assertion paths pass; remaining differences are classified, non-blocking, and linked to evidence.
- `needs_review`: metrics exceed a threshold or an important state needs visual inspection.
- `blocked`: a required action, assertion, or screenshot cannot be obtained.

Keep strict thresholds in CI or final review, but allow a report to separate `layout-critical` failures from `rendering-sensitive` differences. Never mark a state as passing when its action path failed.
