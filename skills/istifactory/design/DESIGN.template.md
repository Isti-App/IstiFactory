# Product design basis

Product name, main users, their most frequent task, platforms and languages. State the primary design system (Apple HIG, Material 3, Fluent 2 or Carbon), why it was chosen, and where this product deliberately differs.

## Tokens and where they live

Name the file that defines the tokens (CSS variables, theme, native styles) and keep the values only there. The values below are web defaults; replace them with the product's real ones.

| Role | Token | Default and rule |
|---|---|---|
| Body text | `--text-md`, `--leading-body` | 1rem / 1.5, system font |
| Headings | `--text-xl`, `--leading-heading` | 1.5rem / 1.3, long titles wrap |
| Numbers and amounts | | tabular figures, right-aligned in tables |
| Surface and text | `--surface`, `--text` | light and dark pairs; always use a color with its on-color |
| Primary action | `--action`, `--on-action` | contrast checked; focus ring is separate |
| Spacing | `--space-1..8` | 4, 8, 12, 16, 24, 32, 48, 64 px |
| Grouping | label to value `--space-2`; card padding `--space-4`; section gap `--space-6` | the parent owns the gap |
| Shape | `--radius-control`, `--radius-card` | 6 px, 12 px |
| Depth | `--shadow-raised`, `--shadow-overlay` | none on flat cards, overlay on popovers |
| Targets | `--target-min`, `--icon` | 44 px minimum, 20 px icons |
| Motion | `--motion-fast` | 150 ms, none under reduced motion |

## Layout

- Breakpoints: compact <600, medium 600-839, expanded 840-1199, large 1200-1599, extra-large 1600+. Panes: 1 / 1-2 / 2 / 2 / up to 3. Columns: 4 / 8 / 12. Page margin 16 px (compact), 24 px (wider). Content max width and reading width: see tokens.
- What is revealed, divided, resized, repositioned or swapped at each breakpoint (write the product's decisions).
- Text: how mixed-language titles, long identifiers and large numbers wrap or truncate.
- Tables: any horizontal scroll stays inside the table container.

## States

Default, hover, focus, disabled, error, loading and empty for buttons, inputs, tables and dialogs: what changes and what must not move. Color is never the only signal.

## Verification

Representative screens and states, widths (360, 768, 1440), themes, the check command, the rules file (`design-rules.json`) and where approved baseline images live. List every exception with its reason.
