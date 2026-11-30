# Final V3 presentation adjustments

## Changes

- Explicit light/dark surface and text pairs for dialog shells, quote popovers, alerts, selected buttons and reference tables.
- Correct modal sizing: outer shell holds the width; inner dialog fills it. This removes the exposed white strip beside dark content.
- Button-style selectors support current Streamlit React Aria markup as well as older selectors. Native keyboard input is retained.
- Small read-only reference tables use native HTML tables, allowing header and row styling in both modes. Developer evaluation keeps its interactive grid.
- Four monthly watchlist cards share a desktop row; additional items would form another row. Annual graph and monthly context sit side by side.
- Market history occupies the left column; outlook and research explanation stack on the right.
- Extra top spacing prevents the Streamlit header from covering navigation.
- Server configuration accepts hosting connections on `0.0.0.0`.

No model, forecast, EIA interpretation, news content or authentication rules were changed. Existing data availability and historical/draft labels remain visible.

## Verification

- Automated regression suite: 126 passed, one existing skip.
- Focused navigation/dialog/reference tests: 14 passed.
- Explicit foreground/background colour pairs for text, muted text, buttons and notices exceed 4.5:1 contrast in both modes (minimum tested: 5.38:1). This checks palette values, not every rendered pixel.
- Wheel build includes CSS assets; hosting startup health check returns HTTP 200.
- Pixel-level browser review remains necessary, particularly popup sizing and narrow screens. No cloud deployment or merge is included in this update.

See `DEPLOY_RESEARCH.md` for Windows launch, GitHub merge and Community Cloud deployment instructions, including the distinction between the public snapshot and local private chart data.
