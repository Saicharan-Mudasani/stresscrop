# 11. UI/UX Design System (`frontend/style.css`)

## 1. Color Palette (Extracted from `:root` & `[data-theme="dark"]`)
| Token | Light Mode Hex / Value | Dark Mode Hex / Value | Purpose |
|---|---|---|---|
| `--forest-900` | `#1b4332` | `#14532d` | Primary brand, active nav, primary CTA buttons |
| `--forest-800` | `#23533d` | `#166534` | Hover states |
| `--forest-700` | `#2d6a4f` | `#22c55e` | Accents, focus outlines, links |
| `--forest-600` | `#40916c` | `#4ade80` | Secondary green accents |
| `--mint-100` | `#e9f5ee` | `#163024` | Soft badge/pill backgrounds |
| `--mint-50` | `#f4f8f5` | `#16222f` | Subtle surface tint |
| `--surface` | `#ffffff` | `#1e293b` | Cards, panels, modals |
| `--bg` | `#f6f8f6` | `#0f172a` | Base page background |
| `--border` | `#dce5df` | `#334155` | Card & input borders |
| `--text` | `#1e293b` | `#f1f5f9` | Primary typography |
| `--muted` | `#52635a` | `#94a3b8` | Secondary labels & subtitles |
| `--high-bg` / `--high-fg` | `#fee2e2` / `#991b1b` | `#450a0a` / `#fca5a5` | High-risk / Critical badges |
| `--med-bg` / `--med-fg` | `#fef3c7` / `#92400e` | `#451a03` / `#fcd34d` | Moderate-risk / Water Soon badges |
| `--low-bg` / `--low-fg` | `#dcfce7` / `#166534` | `#052e16` / `#86efac` | Low-risk / Safe badges |

## 2. Typography, Spacing & Surfaces
- **Font Family**: `"Inter", "Segoe UI", system-ui, -apple-system, sans-serif` with `tabular-nums` on KPIs and table numbers for clean column alignment.
- **Frosted Glass Surfaces**: Inner pages layer a subtle scrim over `assets/hero-farm.jpg` (`background-attachment: fixed`) with translucent cards (`rgba(255, 255, 255, 0.74)` + `backdrop-filter: blur(12px)`).
- **Sage-Mint Chrome**: Both `.app-header` and `.nav-drawer` share a matching sage-mint frosted glass (`rgba(226, 240, 231, 0.86–0.97)`).
- **Separated Card Table**: `.farmer-table` uses `border-collapse: separate; border-spacing: 0 12px` with `12px` rounded `td` cells so every farmer row floats like an individual card.
- **70/30 Split Login**: `.login-split-shell` uses `grid-template-columns: 70% 30%` with `hero-farm.mp4` on the left and a deep botanical forest-green login card (`#10241b` -> `#173426`) on the right.

## 3. Responsive & Accessibility Patterns
- **Push Drawer (`@media (min-width: 769px)`)**: Opening `#navDrawer` shifts `.app-header`, `.page`, and strips right by `270px` (`transition: margin-left 0.24s ease`); on mobile (`<= 768px`) it slides over with a backdrop.
- **Breakpoints**: `960px` (2-column filter strip), `820px` (stacked login split), `760px` (1-column grids, stacked toolbars), `600px` (1-column filters/KPIs).
- **Accessibility**: `focus-visible` `2px solid var(--forest-700)` outlines, `aria-label` / `aria-modal` attributes, `role="alert"` on login errors, and high-contrast status pills.
