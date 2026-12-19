# Bible Way Mini App: design notes

Palette is set by the owner (overrides the prototype's green/cream). Layout, radii, spacing and
tab-bar structure follow `docs/superpowers/specs/2026-12-18-mini-app-prototype.jpg`.

## Brand palette (fixed)

| Token | Hex | Name |
|---|---|---|
| `--brand-lilac` | `#E0B1CB` | pink lilac |
| `--brand-mauve` | `#BE95C4` | mauve |
| `--brand-lavender` | `#9F86C0` | lavender |
| `--brand-violet` | `#5E548E` | dusty violet |
| `--brand-indigo` | `#231942` | deep indigo |

Hero and verse gradient: `#231942 -> #5E548E -> #9F86C0 -> #E0B1CB` (`--gradient-hero`).

## Light / dark mapping (glass, since 2026-12-19)

Surfaces are translucent: they show the ambient gradient through them. Pick a token, never a raw
colour; the values below are what sits in `webapp/src/app/tokens.css`.

| Semantic | Light | Dark |
|---|---|---|
| `--color-bg` (solid base under the gradient; sheets use it as an opaque fill) | `#F7F1FA` | `#1C1438` |
| `--color-surface` (cards, inputs, chips, tab bar) | `rgb(255 255 255 / .6)` | `rgb(255 255 255 / .07)` |
| `--color-surface-strong` (active tab, pressed states) | `rgb(224 177 203 / .45)` | `rgb(190 149 196 / .24)` |
| `--color-text` | `#231942` | `#F5ECF4` |
| `--color-text-muted` | `#5F5675` | `#C9BEDD` |
| `--color-accent` (buttons, links) | `#5E548E` | `#BE95C4` |
| `--color-on-accent` | `#FFFFFF` | `#231942` |
| `--color-border` | `rgb(94 84 142 / .16)` | `rgb(255 255 255 / .12)` |
| `--ambient` (page background) | lilac, lavender, pearl-blue radial glows on `#F9F3FB → #F1ECF8` | mauve, violet, deep-teal glows on `#231942 → #191233` |
| `--glass-blur` | `blur(20px) saturate(160%)` | same |

Rules:
- The gradient lives on `body::before` (fixed layer), not on `body`: it stays still while the page
  scrolls, and the e2e contrast check can still read a solid `--color-bg` behind every element
  (it skips elements whose background is an image).
- Blur (`backdrop-filter`) only on what floats over scrolling content: `.tabbar`, `.reader__bar`,
  `.pastor__composer` (one rule in `theme.css`). Not on cards: costly on weak Android, little gain
  over a still background.
- Buttons stay solid `--color-accent`: a gradient fill would hide them from the contrast check and
  white text on the light end of the brand gradient fails AA.
- Do not raise blob opacity in `--ambient` without re-running `e2e/a11y.spec.ts` and checking
  muted text on the brightest blob (light: 4.6:1 today, the tightest pair).

The five brand hexes are never altered. Telegram `themeParams` are bound to `--tg-theme-*` (base
layer, SDK `bindThemeParamsCssVars`); dark mode is `data-theme="dark"` on `<html>`, derived from
`isThemeParamsDark()` (browser `prefers-color-scheme` outside Telegram). Brand tokens sit on top.

## Tab bar (floating pill, since 2026-12-19)

- Fixed pill, 12 px (`--tabbar-gap`) from the sides and above the bottom Safe Area, height 60 px
  (`--tabbar-h`), radius 999px, `--color-surface` + blur + soft shadow + 1 px border.
- Active tab: its own pill on `--color-surface-strong`, text `--color-text`, weight 600.
- Labels 11 px, one line: "Oraciones" (es) must fit at 375 px — `e2e/tabbar.spec.ts` checks uk/es.
- `--tabbar-space` = how much of the screen bottom the bar covers. Anything fixed or sticky at the
  bottom (content padding, `.reader__bar`, `.pastor__composer`) offsets by it; never hard-code
  the bar height again.
- Six tabs, lucide icons and `app.tabs.*` labels are the owner's; do not change their order or
  wording without asking.

## WCAG contrast (AA body text needs 4.5:1)

Translucent tokens are measured blended over `--color-bg`.

| Pairing | Ratio |
|---|---|
| text on bg (light) | 14.67 |
| text on surface (light) | 15.63 |
| text on surface-strong (light) | 11.76 |
| muted `#5F5675` on bg (light) | 6.15 |
| muted on surface (light) | 6.55 |
| muted on surface-strong (light) | 4.93 |
| muted on the lilac glow at its brightest (light) | 4.60 (tightest pair) |
| `#FFFFFF` on accent `#5E548E` | 6.70 |
| dark text on bg | 15.07 |
| dark text on surface | 12.52 |
| dark text on surface-strong | 9.79 |
| dark muted on bg | 9.86 |
| dark muted on surface | 8.19 |
| dark muted on the violet glow | 5.80 |
| dark accent `#BE95C4` on bg | 6.87 |
| dark accent on surface | 5.70 |
| `#231942` on accent `#BE95C4` (dark button) | 6.43 |

All pass. The automatic check is `webapp/e2e/a11y.spec.ts` (17 screens × 2 themes × uk/es,
opacity-aware, also 44 px targets). Use text on `--gradient-hero` only over its dark end.

## Type, radii, spacing

- System font stack (fast, native in Telegram). Scale: 13 / 16 / 20 / 28 px; headings 700,
  line-height 1.2; body 1.5.
- Radii: 10 (chips), 16 (cards), 24 (hero blocks), 999px (tab bar and tab items).
- Spacing: 4 / 8 / 12 / 16 / 24 / 32.
- Tap target: at least 44 px (`--tap-min`), applied to tab buttons. Check layout at 375 px width.
- Visual baselines: `pnpm e2e:visual` (34 screenshots, local only, masks over daily content).
  After any colour or layout change: `--update-snapshots=all` (plain `--update-snapshots`
  rewrites only failing ones; small diffs under 1 % stay stale), then re-run to confirm.
