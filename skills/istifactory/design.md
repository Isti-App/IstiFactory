# IstiFactory: design and layout (UI work)

Read this file before you create or change anything a person looks at: pages, components, CSS or theme files, layouts, native views, emails or reports with a visual layout. It applies to both modes: the manager writes UI issues against it, the agent implements against it. It does not apply to server-only or CLI-only work.

The directives below come from four official layout guidelines (Apple HIG, Material 3, Fluent 2, Carbon). Numbers and sources are in `design/references.md`; the reconciled defaults are in `design/tokens.css`.

## The loop (agent, for every UI issue)

1. **Read the product's design basis.** Find the `DESIGN.md` nearest to the app root and the file that defines its tokens (CSS variables, theme, native styles). Read both and a similar existing screen. Follow them over anything in this file.
2. **No `DESIGN.md` yet?** Creating it is part of the issue. Copy `design/DESIGN.template.md` to the product root, pick the primary system with the table below, record why, and replace every example with the product's real decisions. Put the tokens in the product's own stack (start from `design/tokens.css`); keep one source of truth. Do not install a new UI framework for this.
3. **Implement with tokens only.** Spacing, type, color, radius, shadow, target size and breakpoints come from the tokens. A raw value outside the token source is a defect. New values are chosen from the existing scale; a new token needs a reason in `DESIGN.md`.
4. **Render and look.** Render at three widths: mobile 360, tablet 768, desktop 1440 (they sit inside the compact, medium and large breakpoints). On the web, run the check:

   ```
   node "<IstiFactory>/scripts/design/check-web.cjs" --url <url> --output .cache/design/<issue> --rules design-rules.json
   ```

   Then open every PNG with the Read tool and judge it against the checklist below. The script finds measurable defects; hierarchy and whitespace are your judgment.
5. **Fix and re-verify.** For each problem found, fix the cause (not the symptom), then rerun the same check at the same widths. Do not update a baseline to make a check pass. When the same problem survives two rounds, stop, state the assumption you are testing, and report the evidence in the issue comment.
6. **Report.** In the issue comment list the widths checked, the evidence folder, what failed and was fixed, and anything not rendered. Visual results that no person has seen carry "not verified by a person".

## Choose the primary system

Decide once per product, record it in `DESIGN.md`, and keep the brand and platform conventions that already exist.

| Product | Primary reference |
|---|---|
| Native Apple app, or controls that must feel native on Apple devices | Apple HIG |
| Android, or a layout that must adapt across many window sizes | Material 3 |
| Business web app or desktop tool, mouse and keyboard first | Fluent 2 |
| Tables, data and dashboards | Carbon |

If the numbers of two systems differ, choose one value for the product and write it down. The defaults in `design/tokens.css` apply when the product states nothing.

## Directives (the same for every system)

- **Hierarchy:** the most important content comes first in reading order (top, leading side). More space around an element signals more importance. Use indentation for subordinate items. Reveal detail progressively instead of showing everything at once.
- **Alignment and grouping:** items that belong together share an alignment line and sit closer to each other than to other groups; space groups content without needing dividers. Left-align text; center only to focus.
- **Spacing:** use the 4px-based scale. Inside a component use small steps, between components and sections use larger steps. A parent owns the gap between its children; a child does not add its own margin on top.
- **Adapt to the space you have, not to the device:** decide by breakpoint (available width), not by device name or orientation. Keep functionality the same across breakpoints; change how much is visible and how it is arranged: reveal, divide, resize, reposition, swap.
- **Breakpoints and panes:** compact (<600) one pane; medium (600-839) one pane, or two when the content is light; expanded (840-1199) and large (1200-1599) two panes; extra-large (1600+) up to three. Columns: 4 / 8 / 12.
- **Reading width:** 40-60 characters per line for running text.
- **Targets:** interactive elements are at least 44 x 44 px on the web (48 on Android) with room around them.
- **Text size and language:** layouts survive larger text (stack side-by-side items, let rows grow) and longer strings (translations, long identifiers, large numbers). Truncate only on purpose, with an ellipsis.
- **States:** default, hover, focus, disabled, error, loading and empty. Focus or selection must not move neighbours. Never rely on color alone.
- **Safe areas and margins:** respect system safe areas; do not add the same margin twice (toolbar and content).

## Visual review checklist (read each PNG)

Visual hierarchy is clear (what is first, second, third). Alignment lines are shared. Whitespace is even within a group and larger between groups, with no accidental gaps or crowding. Nothing overflows, overlaps or is clipped; no page-level horizontal scroll (a wide table may scroll inside its own container). Long text wraps well. Icons sit on the text baseline or center. Targets are large enough. Dark mode and empty/error states look right when the product supports them.

## Other stacks

- **Unity UI:** capture the Game view at several resolutions and aspect ratios with the `unity-pipeline` skill (screenshots), then review the images with the same checklist.
- **Native apps:** use a simulator or emulator at the smallest and largest sizes, with large text on.
- **Cannot render:** say so, review the code statically, and mark the issue comment "not rendered".

## Manager

When an issue touches UI, write its acceptance criteria so they include: "rendered at 360, 768 and 1440; `check-web` passes; screenshots reviewed", and mention `design.md`. Review the agent's evidence before the merge.
