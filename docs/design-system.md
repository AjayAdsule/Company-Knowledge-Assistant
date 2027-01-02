# People Notebook Design System

A minimalist, ChatGPT-inspired **neutral monochrome** design system for the
`People Notebook` frontend (`frontend/`). Zero green or teal accents anywhere;
all visual hierarchy comes from clean surface contrast, hairline dividers,
generous whitespace, and crisp typography.

## Color Tokens

Defined in [`frontend/src/styles.css`](../frontend/src/styles.css) under `:root`
(light mode) and `[data-theme='dark']` (dark mode).

| Token | Light | Dark | Usage |
| --- | --- | --- | --- |
| `--canvas` | `#fcfcfc` | `#212121` | Main chat canvas, auth page, home background |
| `--sidebar-bg` | `#f9f9f9` | `#171717` | Left navigation rail |
| `--surface` | `#ffffff` | `#2f2f2f` | Floating pill composer, modals, menus, popovers |
| `--surface-subtle` | `#f4f4f4` | `#2a2a2a` | Soft chips, subtle fills, secondary buttons |
| `--surface-hover` | `rgba(0, 0, 0, 0.05)` | `rgba(255, 255, 255, 0.07)` | Ghost button & row hover state |
| `--surface-active` | `rgba(0, 0, 0, 0.07)` | `rgba(255, 255, 255, 0.10)` | Active notebook item pill |
| `--ink` | `#0d0d0d` | `#ececec` | Primary text, headings, icons |
| `--ink-secondary` | `#5d5d5d` | `#b4b4b4` | Secondary labels, subtitles |
| `--muted` | `#8f8f8f` | `#8e8e8e` | Section headings, placeholders, hints |
| `--line` | `rgba(0, 0, 0, 0.08)` | `rgba(255, 255, 255, 0.08)` | Hairline dividers |
| `--line-strong` | `rgba(0, 0, 0, 0.14)` | `rgba(255, 255, 255, 0.14)` | Pill input borders, popovers |
| `--accent` | `#0d0d0d` | `#ececec` | Primary solid buttons & send button |
| `--accent-hover` | `#262626` | `#d4d4d4` | Primary button hover |
| `--accent-contrast` | `#ffffff` | `#0d0d0d` | Text/icons on `--accent` |
| `--accent-soft` | `#f0f0f0` | `rgba(255, 255, 255, 0.10)` | Active toggle pill fill |
| `--accent-ink` | `#0d0d0d` | `#ececec` | Text on `--accent-soft` |
| `--user-bubble` | `#e8f3fe` | `#173e76` | Right-aligned user chat pill |
| `--user-bubble-ink` | `#0c274a` | `#f6fafe` | Text inside user chat pill |

Semantic alert colors are used sparingly for errors and warnings only:
- Danger: `--danger: #dc2626` (light) / `#f87171` (dark)
- Warning: `--warn-ink: #b45309` (light) / `#fbbf24` (dark)

## Typography

- Primary sans stack: `'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif`
- UI base (`--text-sm`): `14px` (sidebar rows, nav controls, menus, metadata)
- Chat prose (`--text-base`): `16px`, `line-height: 1.65` (assistant markdown & user message pills)
- Small/captions (`--text-xs`): `12px` (section headers, citations, footnotes)
- Headings: `18px` (`sm`), `22px` (`md`), `28px` (`lg`), `-0.02em` tracking
- Counts, page numbers, and RRF scores use `font-variant-numeric: tabular-nums`.

## Layout & Spacing

- **Sidebar width:** `--sidebar-w: 260px` (collapses to `60px` icon rail on desktop; slide-over drawer at `<= 960px`).
- **Header height:** `--header-h: 52px`, borderless, blends into `--canvas`.
- **Chat reading column:** `--chat-max-w: 680px`, centered.
- **Auth column:** `380px` centered single-column card on `/login` and `/signup`.

## Border Radii & Elevation

- `--radius-xs: 6px` (tags, small chips)
- `--radius-sm: 8px` (nav items, icon buttons)
- `--radius-md: 12px` (menus, popovers, cards)
- `--radius-lg: 16px` (modals, panels)
- `--radius-bubble: 16px` (uniform user message pill, no speech tail)
- `--radius-composer: 26px` (floating composer bar)
- `--radius-pill: 9999px` (buttons, inputs, citation pills, strategy chips)
- Floating composer uses soft elevation (`--shadow-composer`) and a vertical canvas fade scrim rather than a heavy border.

## Component Rules

1. **Auth pages (`/login`, `/signup`)** — Mandatory gate. Unauthenticated visitors redirect to `/login` (preserving deep link destination in router state). Single-column centered card with pill inputs, solid primary CTA, inline mode toggle link, hairline `OR`, and Google Sign-In pill button.
2. **Sidebar** — Borderless ghost nav rows (`New notebook`, `Upload PDF`, `All notebooks`), single hairline right border, borderless source & notebook lists, active item shaded only with `--surface-active`.
3. **Header** — Borderless `52px` bar. Notebook title acts as a dropdown menu (Rename, Delete, Studio/Chat switch) to keep chrome minimal.
4. **Messages** — User messages are right-aligned uniform soft neutral pills without avatars. Assistant messages have **no avatar box and no card border**; prose aligns cleanly with the reading column edge, followed by monochrome citation pills and subtle icon actions.
5. **Floating pill composer** — Single rounded container with circular `+` PDF attach trigger on the left, auto-growing textarea in the center, compact `Search` popover pill for strategy toggles (`Rewrite`, `Step-back`, `Subquestions`, `HyDE`, `All`), and circular solid Send/Stop button on the right.
6. **Accessibility** — Explicit `:focus-visible` neutral outlines, `aria-label` on icon-only controls, `aria-pressed` on toggles, `aria-expanded`/`aria-controls` on dropdowns/popovers, and full keyboard navigation (`Enter`, `Escape`).
