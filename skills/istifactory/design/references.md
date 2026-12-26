# Design references (paraphrased, with the numbers each page states)

Read in December 2026. Apple and Material pages are rendered by JavaScript; their numbers were read in a browser. Where a page gives no number, none is invented here.

## Apple HIG: [Layout](https://developer.apple.com/design/human-interface-guidelines/layout)

- Order content by importance in reading order (top and leading side first). Alignment makes content scannable; indentation reads as "subordinate". Group related items with space, containers or separators. Use progressive disclosure.
- Decide layout from size classes (compact or regular width and height), not from device type or orientation. Keep functionality the same as the class changes; change how much is shown (for example tab bar to sidebar).
- Respect safe areas and layout guides; layout guides also limit text width for readability.
- Support larger text: stack side-by-side views, let rows grow. Test the smallest and largest layouts.
- Numbers on the page: tvOS safe insets 60 pt (top and bottom) and 80 pt (sides); visionOS control centers at least 60 pt apart. No web breakpoints or spacing scale are given.

## Material 3: [Breakpoints](https://m3.material.io/foundations/layout/breakpoints/overview) and [canonical layouts](https://m3.material.io/foundations/layout/canonical-examples/overview)

- Breakpoints (dp): compact under 600, medium 600-839, expanded 840-1199, large 1200-1599, extra-large 1600+. They apply to Android and web.
- Panes: compact 1; medium 1 (2 only for light content); expanded 1-2 (2 recommended); large 1-2 (2 recommended); extra-large 1-3. Rotating can change the breakpoint.
- Moving across breakpoints, ask what to reveal, divide, resize, reposition or swap. Swap only functionally equivalent components (navigation bar to navigation rail).
- Keep running text at 40-60 characters per line by adjusting margins and type.
- Canonical layouts: feed (grid of cards), list-detail (two side-by-side panes), supporting pane (primary about two thirds, supporting rest).

## Fluent 2: [Layout](https://fluent2.microsoft.design/layout)

- Breakpoints (px): small 320-479, medium 480-639, large 640-1023, x-large 1024-1365, xx-large 1366-1919, xxx-large 1920+.
- Spacing is a 4px-based ramp: 0, 2, 4, 6, 8, 10, 12, 16, 20, 24, 28, 32, 36, 40, 48, 52, 56 (2, 6, 10 mainly for icon padding).
- A 12-column grid is common; gutters are multiples of the base unit; margins can change per breakpoint. No pixel values for gutters, margins or content width are given.
- Minimum touch target: 44 x 44 on web and iOS, 48 x 48 on Android.
- More space around an element signals importance; space groups content without dividers. Align text left; centered alignment draws focus. Responsive techniques: reposition, resize, reflow, show/hide, re-architect.

## Carbon: [Spacing](https://www.carbondesignsystem.com/building-blocks/foundations/spacing/overview) and [2x grid](https://carbondesignsystem.com/elements/2x-grid/overview/)

- Spacing tokens (px): 2, 4, 8, 12, 16, 24, 32, 40, 48, 64, 80, 96, 160. The grid's basic unit is the 8px mini unit.
- Tokens are not responsive by themselves; at larger breakpoints a role may step to another token.
- Breakpoints (px) with columns and margin: small 320 (4 cols, margin 0), medium 672 (8, 16), large 1056 (16, 16), x-large 1312 (16, 16), max 1584 (16, 24). Padding 16. Gutters are optional; with them the total is 32.
- The Stack component spaces siblings with a gap, so components need not carry their own margins.

## How the defaults were reconciled

`tokens.css` uses Fluent's 4px base and 44px target, a Carbon-compatible step list, and Material's five breakpoints (they are explicitly for web). Columns 4 / 8 / 12 and the 16 / 24 page margins are a product default informed by Carbon and Fluent, not a number any one page states. Radius, type, color and shadow are defaults too.
