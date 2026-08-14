# HTML/CSS/JavaScript to Flutter mapping

Use the source structure and state model as the bridge. Match behavior first, then tune visual tokens and geometry.

| Prototype source | Flutter implementation | Verification focus |
|---|---|---|
| `data-screen`, route sections | `Navigator`, `IndexedStack`, or explicit screen enum | Initial route, back behavior, tab state |
| CSS custom properties | `ThemeData`, immutable token class, or local constants | Color, spacing, radius, type scale |
| Flex row/column | `Row`, `Column`, `Expanded`, `Spacer` | Alignment and intrinsic sizing |
| CSS grid/chips | `Wrap`, `GridView`, or measured `LayoutBuilder` | Wrapping, gap, responsive breakpoints |
| absolute/fixed layers | `Stack`, `Positioned`, `Scaffold` slots | Z-order, safe area, keyboard overlap |
| `.hidden`, `.active`, `.open` | Explicit enum/bool state | Visibility and transition entry/exit |
| `classList.add/remove/toggle` | State transition that rebuilds a widget | All branches, not just the default class |
| modal/overlay/sheet | `showDialog`, `showModalBottomSheet`, or overlay entry | Scrim, dismissal, focus, back button |
| `setTimeout`/async callback | `Timer`, `Future`, `AnimationController` | Settled copy, progress, cancellation |
| form submit/input event | `Form`, `TextEditingController`, `FocusNode` | Validation, keyboard, submit state |
| `<input type=file>`/album tile | `ImagePicker` or deterministic fixture | Permission/error path and selected preview |
| CSS `url()`/`<img>`/sprite | `assets`, `Image.asset`, `DecorationImage`, or crop | Exact asset, crop, scale, fallback |

## Practical rules

- Convert repeated colors, spacing, radii, and type sizes into tokens before tuning individual widgets.
- Preserve the source's content hierarchy; do not use a single giant `Container` when the source has independent interactive regions.
- Match the prototype viewport before making the layout broadly responsive. Add responsive behavior only when the source demonstrates it.
- Use `SafeArea` deliberately. Compare both the content origin and bottom navigation position against the reference.
- Prefer `ClipRRect` and `BoxDecoration` for CSS radius, border, shadow, and background combinations; verify clipping of images and scrims.
- Model loading, analysis, empty, error, and populated states explicitly. A delayed state is still a state.
- Reuse source assets when available. Do not substitute generated icons or emoji when the source contains a real asset or CSS shape.
- Keep text exact, including punctuation, capitalization, line breaks, and units. Font fallback is a visual difference and should be called out.
