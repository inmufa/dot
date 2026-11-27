# Dot web UI: design brief v4 ("Liquid Glass")

Supersedes `design-brief-v3.md` where they conflict (v3 said flat, no blur). Everything else in v3 stands: type, spacing, the live state dot, the mode colours.

## Direction
Apple-style Liquid Glass, readability first. Premium comes from light (rim, sheen, depth), not from transparency for its own sake.

## The two-layer rule
- **Content layer, solid:** transcript prose, code blocks, approval/question/plan cards, widgets, tables, diffs, activity groups, user bubbles. Opaque `--surface` (user bubble `--tint-user`), hairline or `--glass-rim` edge, `--glass-inner` top light, soft lift.
- **Control layer, glass:** sidebar, top-bar capsules, composer, canvas frame, menus, popovers, tooltips, toasts, sheets, dialogs, command palette, buttons, chips, segmented and tabs.
- Never glass on glass. A control inside a glass container drops to `--fill-*` tints automatically (`Button.css` and friends key off `.sb, .composer, .floating, .sheet, .ui-menu, .pal-box, .canvas, ..., .in-glass`). A new glass container adds `.in-glass`.

## Materials (`src/styles/glass.css`)
| Material | Tint | Use |
|---|---|---|
| `--glass-regular` | 72% surface | panels with text: sidebar, composer, canvas |
| `--glass-thick` | 86% surface | text-heavy overlays: menus, popovers, sheets, dialogs, toasts, palette |
| `--glass-clear` | 45% surface | icon-only controls |

Recipe: `background: var(--glass-*)` + `border: 1px solid transparent` + `backdrop-filter: var(--glass-fx)` + `box-shadow: var(--glass-shadow*)`. Small floating controls use `--glass-fx-lens`, which refracts (SVG displacement, `GlassFilter.tsx`) on Chromium only; Safari parses `backdrop-filter: url()` and draws nothing, Firefox lacks it, so everyone else gets the frosted look, which is the main design.

## Backdrop (`src/styles/background.css`)
Aurora: four soft fields derived from the palette accent with **clamped lightness** (light 0.93-0.96, dark 0.21-0.24 OKLCH), slow 90 s drift, 3.5% grain. Readability comes from constraining the backdrop, not from stacking scrims. `uv run python scripts/glass_contrast.py` checks every palette and theme: `--text` >= 7:1, muted/faint/accent text >= 4.5:1 on the aurora and on each material. Change a stop or a tint alpha, rerun it.

## Accessibility switches
Settings > Glass: Liquid / Frosted / Solid (`data-glass`). Solid is also forced by `prefers-reduced-transparency`, `prefers-contrast: more`, and browsers without `backdrop-filter`. Drift and stretch motion stop under `prefers-reduced-motion`.

## Motion
Overlays grow from their anchor out of a short blur (`glass-in` / `glass-out`, `--t-glass`). Press scales to `--glass-press-scale`. Segmented and Tabs use one sliding bead (`useThumb` in `Segmented.tsx`) that stretches while it moves.
