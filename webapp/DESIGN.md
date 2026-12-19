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

## Light / dark mapping

| Semantic | Light | Dark |
|---|---|---|
| `--color-bg` | `#FBF5FA` (lilac tint) | `#231942` |
| `--color-surface` (cards, tab bar) | `#F6E6F0` | `#33285A` |
| `--color-surface-strong` | `#EBD3E6` | `#4B3F7A` |
| `--color-text` | `#231942` | `#F5ECF4` |
| `--color-text-muted` | `#665D7A` | `#C9BEDD` |
| `--color-accent` (buttons, active tab) | `#5E548E` | `#BE95C4` |
| `--color-on-accent` | `#FFFFFF` | `#231942` |

Tints (`#665D7A`, `#FBF5FA`, `#F6E6F0`, `#EBD3E6`, `#33285A`, `#4B3F7A`, `#F5ECF4`, `#C9BEDD`) are derived;
the five base hexes are never altered.

Telegram `themeParams` are bound to `--tg-theme-*` (base layer, SDK `bindThemeParamsCssVars`);
dark mode is `data-theme="dark"` on `<html>`, derived from `isThemeParamsDark()` (browser
`prefers-color-scheme` outside Telegram). Brand tokens sit on top of that layer.

## WCAG contrast (AA body text needs 4.5:1)

| Pairing | Ratio |
|---|---|
| text `#231942` on bg `#FBF5FA` | 15.16 |
| text `#231942` on surface `#F6E6F0` | 13.57 |
| text `#231942` on surface-strong `#EBD3E6` | 11.63 |
| muted `#665D7A` on bg `#FBF5FA` | 5.73 |
| muted `#665D7A` on surface `#F6E6F0` | 5.13 |
| muted `#665D7A` on surface-strong `#EBD3E6` | 4.39 (below AA: do not use muted text on surface-strong) |
| `#FFFFFF` on accent `#5E548E` | 6.70 |
| dark text `#F5ECF4` on `#231942` | 14.11 |
| dark text `#F5ECF4` on surface `#33285A` | 11.42 |
| dark muted `#C9BEDD` on `#231942` | 9.23 |
| dark muted `#C9BEDD` on surface `#33285A` | 7.47 |
| dark accent `#BE95C4` on `#231942` | 6.43 |
| dark accent `#BE95C4` on surface `#33285A` | 5.20 |
| `#231942` on accent `#BE95C4` (dark button) | 6.43 |
| `#231942` on `#9F86C0` | 5.15 |
| `#E0B1CB` on `#231942` | 8.78 |

All pass. Use text on gradient only over its dark end (`#231942`/`#5E548E` with white/`#F5ECF4`).

## Type, radii, spacing

- System font stack (fast, native in Telegram). Scale: 13 / 16 / 20 / 28 px; headings 700,
  line-height 1.2; body 1.5.
- Radii: 10 (chips, tab items), 16 (cards), 24 (hero blocks).
- Spacing: 4 / 8 / 12 / 16 / 24 / 32.
- Tap target: at least 44 px (`--tap-min`), applied to tab buttons. Check layout at 375 px width.
