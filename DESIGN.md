# DESIGN.md — Ethical Hacking Range Design System

> **Status:** Active — covers `web/src` (Next.js 15 App Router + Tailwind v4).
> **Source of truth for tokens:** [`web/src/app/globals.css`](web/src/app/globals.css).
> **Visual direction:** *Field Manual / Terminal Broadsheet* — printed security manual in light mode, green-black terminal in dark mode.

---

## 1. Non-negotiables (anti-AI-slop contract)

These rules are enforced globally and must be kept in every new component:

1. **Square corners only.** No `rounded`, `rounded-md`, `rounded-lg`, `rounded-xl`, `rounded-full`, or pill shapes. `globals.css` contains a `* { border-radius: 0 !important; }` guard so even third-party primitives stay sharp.
2. **No gradients.** No `bg-gradient-*`, `from-*`, `via-*`, `to-*`, conic/radial color washes, or glow meshes. Depth comes from flat surface tokens, border weight, and hard offset blocks.
3. **No glassmorphism.** No `backdrop-blur`, translucent floating cards, or blurred overlays. Modal overlays use the flat `--eh-overlay` token.
4. **No generic drop shadows.** Elevation is a hard offset block (`--eh-shadow-offset`: `5px 5px 0`) used only on `.eh-panel-raised`, `.eh-terminal`, and `.eh-dialog`. Cards are flat bordered panels.
5. **No hardcoded palette colors in components.** Use `var(--eh-*)` tokens or the `.eh-*` component classes. Never write `bg-sky-950/45`, `#1e2736`, or any Tailwind color literal for UI surfaces, text, borders, or status.
6. **Light and dark are equal citizens.** Every surface/status must work in both themes through semantic tokens. Only the terminal banner keeps a fixed dark identity in both themes.
7. **Motion is restrained and interruptible.** Only functional motion is allowed (loading rotation, live indicator, typewriter tagline). Everything collapses under `prefers-reduced-motion: reduce`.

---

## 2. Art direction

| Theme | Personality | Palette | Use |
|---|---|---|---|
| **Light (default)** | Warm paper field manual, ink-green print, high-contrast black CTA | Canvas `#f2eee3`, panel `#fbf8ef`, inset `#e1d9c7`, ink `#131712`, accent `#0b6b4b` | Default for daylight reading, docs, and print-like clarity |
| **Dark** | Terminal green-black, phosphor mint accent, paper-white CTA | Canvas `#0a0d0a`, panel `#101511`, inset `#080b09`, text `#eef3ea`, accent `#4be09f` | Low-light lab work and terminal affinity |

Aesthetic signatures:

- Monospace metadata, uppercase 11px tracked kickers (`.eh-kicker`), and tabular numerals (`.font-mono-data`).
- 3px colored status edges (`.eh-edge-*`, `.eh-edge-left-*`) instead of colored card backgrounds.
- Dashed borders for "unavailable / locked" and solid tinted borders for active status.
- Hard offset blocks for the hero terminal, raised panels, and dialogs.

---

## 3. Token system

Tokens are plain CSS custom properties declared in `web/src/app/globals.css`:

- `:root` → light theme (default, `color-scheme: light`)
- `[data-theme="dark"]` → dark theme (`color-scheme: dark`)

Use them in Tailwind v4 arbitrary values:

```tsx
<div className="eh-panel p-4 text-[var(--eh-text-primary)]">
  <span className="eh-badge eh-badge-info">Tracked</span>
</div>
```

### 3.1 Core surfaces and text

| Token | Role | Light | Dark |
|---|---|---|---|
| `--eh-canvas` | Page background | `#f2eee3` | `#0a0d0a` |
| `--eh-surface-1` | Panels, cards | `#fbf8ef` | `#101511` |
| `--eh-surface-2` | Hover, raised controls, tabs | `#e8e1d2` | `#182019` |
| `--eh-inset` | Inputs, code, inset lists | `#e1d9c7` | `#080b09` |
| `--eh-border` | Standard 1px border | `#c3baa5` | `#2b382d` |
| `--eh-border-strong` | Emphasis / hover border | `#766f5f` | `#536455` |
| `--eh-text-primary` | Headings, primary copy | `#131712` | `#eef3ea` |
| `--eh-text-secondary` | Body copy | `#303830` | `#c5cec0` |
| `--eh-text-tertiary` | Supporting copy | `#4c564b` | `#9aa696` |
| `--eh-text-muted` | Meta, placeholder | `#616b5f` | `#7c897c` |

### 3.2 Accent, CTA, and focus

| Token | Role | Light | Dark |
|---|---|---|---|
| `--eh-accent` | Links, accents, focus, progress | `#0b6b4b` | `#4be09f` |
| `--eh-accent-hover` | Accent hover | `#08533a` | `#78ebb7` |
| `--eh-on-accent` | Text on accent | `#f8fbf5` | `#04150d` |
| `--eh-cta-bg` | Primary button background | `#131712` | `#eef3ea` |
| `--eh-cta-hover` | Primary button hover | `#2a3329` | `#ffffff` |
| `--eh-cta-fg` | Primary button text | `#fbf8ef` | `#0a0d0a` |
| `--eh-focus` | `:focus-visible` outline | `#0b6b4b` | `#78ebb7` |

### 3.3 Status families

Each family exposes `-fg` (text/icon/edge), `-bg` (tint), and `-border`; warning and danger also expose `-hover-bg`. Destructive solid actions use `--eh-danger-solid`, `--eh-danger-solid-hover`, and `--eh-on-danger`.

| Family | Light (fg / bg / border) | Dark (fg / bg / border) | Meaning |
|---|---|---|---|
| `info` | `#0e567c` / `#dbeaf2` / `#84b1c8` | `#71c8f0` / `#0d2531` / `#225b73` | Modules, reading, neutral info |
| `success` | `#0d6245` / `#d8ebde` / `#7fb397` | `#5ee3a5` / `#0b281b` / `#1f6a47` | Independent solve, healthy, read |
| `warning` | `#7c4e05` / `#f4e5be` / `#d0a858` | `#f2c14e` / `#2c230f` / `#74601f` | Guided solves, hints, TTL, degraded |
| `danger` | `#98251f` / `#f5dcd7` / `#d58e87` | `#ff8a80` / `#301311` / `#7b2e28` | Destructive actions, failures |
| `violet` | `#563585` / `#e8def3` / `#b094d2` | `#c5a8ff` / `#20162f` / `#5b3f83` | Writeups, notes, score |
| `fuchsia` | `#7a276c` / `#f2dcef` / `#cc94c5` | `#ee9be2` / `#2b1228` / `#7a3a6e` | Insane difficulty |
| `indigo` | `#34408a` / `#e0e3f5` / `#9aa5d6` | `#aeb9ff` / `#171d3d` / `#414e9c` | K3s runtime |
| `live` | `#08655d` / `#d4ede8` / `#76b9ae` | `#5fd6ca` / `#0a2725` / `#1f635d` | Running lab instance |

### 3.4 Pillars

| Token | Pillar | Light | Dark |
|---|---|---|---|
| `--eh-pillar-web` | Web | `#0b6b4b` | `#5ee3a5` |
| `--eh-pillar-cloud` | Cloud | `#0e567c` | `#71c8f0` |
| `--eh-pillar-net` | Network | `#7c4e05` | `#f2c14e` |

### 3.5 Terminal banner tokens (fixed dark artifact)

The banner intentionally reads as a terminal window in both themes: `--eh-term-bg #070a08`, `--eh-term-surface #0d130f`, `--eh-term-border` (`#27342a` light context / `#314236` dark), `--eh-term-text #e8f0e5`, `--eh-term-dim #8a9a8c`, `--eh-term-green #4be09f`, `--eh-term-amber #f2c14e`, `--eh-term-cyan #6ac8ef`, `--eh-term-red #ff7b72`.

### 3.6 Elevation and overlay

| Token | Value (light → dark) | Used by |
|---|---|---|
| `--eh-overlay` | `rgba(15, 19, 14, 0.72)` → `rgba(0, 0, 0, 0.78)` | `.eh-overlay` behind dialogs |
| `--eh-shadow-block` | `rgba(19, 23, 18, 0.22)` → `rgba(0, 0, 0, 0.55)` | Offset block shadow color |
| `--eh-shadow-offset` | `5px 5px 0 var(--eh-shadow-block)` | `.eh-panel-raised`, `.eh-terminal`, `.eh-dialog` |
| `--eh-shadow-offset-sm` | `3px 3px 0 var(--eh-shadow-block)` | Compact raised elements |

---

## 4. Typography

| Role | Face | Size / weight | Notes |
|---|---|---|---|
| Page title (`h1`) | Plus Jakarta Sans | `text-2xl`–`text-3xl`, bold, `tracking-tight`, `text-balance` | One per page |
| Hero display | Plus Jakarta Sans | `text-3xl`–`text-[2.85rem]`, bold, `leading-[1.02]`, `tracking-[-0.03em]` | Banner hero only |
| Section title (`h2`) | Plus Jakarta Sans | `text-xl` bold or `text-base` semibold | |
| Card title (`h3`) | Plus Jakarta Sans | `text-sm`–`text-base` semibold | |
| Body | Plus Jakarta Sans | `text-sm leading-relaxed text-pretty` | Keep paragraphs ≤ `60–68ch` |
| Fine print / meta | Plus Jakarta Sans | `text-xs` (`12px`) or `text-[11px]` | |
| Kicker | JetBrains Mono | `.eh-kicker`: `0.6875rem`, uppercase, `letter-spacing: 0.12em` | Section/panel labels |
| Data & code | JetBrains Mono | `.font-mono-data`: tabular numerals | Points, TTL, URLs, IDs, flags |

Headings use `text-balance`; paragraphs use `text-pretty`.

---

## 5. Layout, spacing, and shape

- **Container:** `max-w-[1380px]`, horizontal padding `px-4 sm:px-6 lg:px-8`, main vertical padding `py-6 sm:py-8`.
- **Rhythm:** page sections `space-y-6` (or `space-y-8` on progress), card grids `gap-3` / `gap-4` / `gap-6`.
- **Panel padding:** compact `p-4`, standard `p-5`, spacious `p-6`; empty states `p-8 text-center`.
- **Borders:** 1px `var(--eh-border)` minimum; strong borders for emphasis. Status edges are 3px: `.eh-edge-*` (top) and `.eh-edge-left-*` (left) in `info`, `success`, `warn`, `violet`, `live`, `accent`.
- **Radii:** `0` everywhere.
- **Scrollbars:** 10px square track in `--eh-inset`, thumb in `--eh-border-strong`.

---

## 6. Component library

Component classes live in `@layer components` in `globals.css`. Prefer composing these instead of re-deriving styles.

### 6.1 Surfaces

| Class | Purpose |
|---|---|
| `.eh-panel` | Flat bordered panel (`surface-1`, 1px border) |
| `.eh-panel-raised` | Strong border + hard offset shadow (hero, popovers) |
| `.eh-panel-inset` | Inset surface (`inset` background) for nested data blocks |

### 6.2 Buttons (`.eh-btn`)

Min heights: `.eh-btn` 44px, `.eh-btn-sm` 40px, `.eh-btn-xs` 36px. Always include a visible focus outline, disabled opacity/cursor, and 1px active press.

| Variant | Use |
|---|---|
| `.eh-btn-primary` | Main CTA (black paper CTA in light, paper-white in dark) |
| `.eh-btn-secondary` | Standard action |
| `.eh-btn-ghost` | Low-emphasis action / toolbar button |
| `.eh-btn-danger` | Destructive trigger (stop lab) using tinted danger background |
| `.eh-btn-danger-solid` | Final destructive confirmation (dialog action) |
| `.eh-btn-violet` | Writeup-related emphasis |
| `.eh-btn-warn` | Guided/warning emphasis |

Use the default `.eh-btn` (44px) for primary CTAs; reserve `.eh-btn-sm` (40px) and `.eh-btn-xs` (36px) for compact toolbar and in-row actions. Avoid stacking `min-h-10` on default `.eh-btn` since utility classes override component-layer heights.

### 6.3 Inputs

`.eh-input`, `.eh-select` are 44px tall with inset background, 1px border, strong hover border, and 2px `--eh-focus` outline. `.eh-textarea` shares styling with `resize: vertical`. Always pair with a `<label>` or `aria-label`.

### 6.4 Badges

`.eh-badge` (11px mono, uppercase-friendly, square) + one of:

`eh-badge-neutral`, `eh-badge-outline`, `eh-badge-dashed` (unavailable/locked), `eh-badge-info`, `eh-badge-success`, `eh-badge-warn`, `eh-badge-danger`, `eh-badge-violet`, `eh-badge-fuchsia`, `eh-badge-indigo`, `eh-badge-live`.

Tag filters are `<button>` elements using `.eh-badge` plus `aria-pressed`.

### 6.5 Alerts, progress, and code

- Alerts: `.eh-alert` + `.eh-alert-danger` / `-success` / `-warn` / `-info`. Use `role="alert"` for errors and `role="status"` for success feedback.
- Progress: `.eh-progress` track (8px, bordered, square) + `.eh-progress-bar` fill with `.eh-bar-info`, `.eh-bar-success`, `.eh-bar-warn`, `.eh-bar-live`, or `.eh-bar-violet`.
- Code: `.eh-code-inline` and `.eh-code-block`.
- Links: `.eh-link` (underline offset 3px, accent hover).

### 6.6 Dialogs (Radix primitives)

```tsx
<AlertDialog.Overlay className="eh-overlay" />
<AlertDialog.Content className="eh-dialog w-[92vw] max-w-md p-5">
  …
</AlertDialog.Content>
```

`.eh-dialog` is fixed, centered, bordered with `--eh-border-strong`, and carries the hard offset shadow. Auth and writeup dialogs use the same pattern with `Dialog`.

### 6.7 Terminal / banner classes

`.eh-terminal`, `.eh-terminal-header`, `.eh-terminal-square`, `.eh-terminal-square-fill`, `.eh-cursor`, `.eh-boot-progress`, `.eh-live-dot`.

---

## 7. Theme system

- **Attribute:** `<html data-theme="light" | "dark">`; no Tailwind `dark:` class strategy is required for tokens.
- **Bootstrap:** inline script in `web/src/app/layout.tsx` runs before paint: reads `localStorage["eh-theme"]`, falls back to `prefers-color-scheme`, and defaults to light. `suppressHydrationWarning` is set on `<html>`.
- **Toggle:** `web/src/components/ThemeToggle.tsx` in the Navbar flips `data-theme`, persists `eh-theme`, and shows a moon in light mode / sun in dark mode via `.theme-icon-*` CSS.
- **CSS support:** `color-scheme` is set per theme so native controls/scrollbars match. Selection uses accent/on-accent.
- **Storage failures** (private mode / blocked storage) are caught; the toggle still applies for the page view.

---

## 8. Banner integration (user script)

- Canonical source: [`scripts/ethical_hacking_banner.py`](scripts/ethical_hacking_banner.py) — the user's animated terminal banner (skull art, taglines, boot lines, footer, 7 opener modes, themes, presets). It stays intact in the repo.
- Web mirror: [`web/src/lib/banner.ts`](web/src/lib/banner.ts) copies the curated `TAGLINES`, `BOOT_DEFAULT`, and `FOOTER` (`"Hack ethically. Get permission. Stay legal."`) from the script.
- [`web/src/components/BannerHero.tsx`](web/src/components/BannerHero.tsx) renders a `.eh-terminal` window with:
  - the `Ethical Hacking` wordmark in place of the script's skull art,
  - a typewriter tagline with blinking square cursor (static full text under reduced motion),
  - `[ OK ]` boot lines,
  - a stepped 100% "Scope check" bar,
  - the footer motto.
- The tagline container is labelled "Ethical hacking tagline". No flashing/glitch motion runs under `prefers-reduced-motion: reduce`.
- The Python script remains runnable standalone (`python scripts/ethical_hacking_banner.py --preset shell`); the web copy is read-only reference and should be kept in sync if the script's constants change.

---

## 9. Destructive action & status feedback pattern

Used by the "Stop Lab" flow (`LabDock`, `RunningLabsPanel`, `Navbar` tray, `/admin`):

- **Trigger:** `.eh-btn-danger` with explicit label (`Stop`, `Stop Lab`), icon + text, `disabled` while its instance is busy.
- **Confirm:** `AlertDialog` with `.eh-dialog`, copy stating state loss, ghost cancel ("Keep running"), solid danger confirm (`.eh-btn-danger-solid`, "Stop & Clean" / "Confirm Stop").
- **Pending:** button label becomes `Stopping...`, all buttons in the dialog disabled, close is blocked while stopping.
- **Completion:** dialog closes on success or error; instance removed from local state; running list refreshed.
- **Errors:** backend `502` problem details or API failures surface in `.eh-alert-danger` (`role="alert"`) in the panel, dialog surface, or navbar tray; shared `lastError` lives in `ActiveInstancesProvider`.
- **States:** use the status families above (live = teal, warning = amber TTL, danger = red stop/error, success = green solved/independent, info = blue read/module, violet = writeup/notes).

---

## 10. Accessibility floor

- Visible 2px `--eh-focus` outline on `:focus-visible` (offset 2px) for all interactive elements; inputs use `outline-offset: 1px`.
- Primary actions target ≥ 44px; compact toolbar buttons never go below 36px height; interactive tag chips (`.eh-badge` buttons/links) meet ≥ 28px.
- Icon-only buttons require `aria-label` (theme toggle, close dialogs, copy URL, admin stop).
- Toggles use `aria-pressed`; disclosure/trays use `aria-expanded`; modal titles/descriptions use Radix `Dialog.Title` / `Dialog.Description`.
- Error messages use `role="alert"`; success feedback uses `role="status"`.
- A skip link ("Skip to main content") precedes the Navbar and targets `#main-content`.
- All animation/transition motion is disabled or collapsed to a single frame under `prefers-reduced-motion: reduce`.
- Status is never conveyed by color alone: badges/edges are paired with text labels and icons.

---

## 11. Do / Don't quick reference

| Do | Don't |
|---|---|
| `eh-panel p-5` | `rounded-xl border ... bg-slate-900/50` |
| `eh-btn eh-btn-primary min-h-10` | `rounded-lg bg-emerald-500 hover:bg-emerald-400` |
| `eh-badge eh-badge-warn` | `rounded-full bg-amber-950/40 text-amber-300` |
| `text-[var(--eh-text-tertiary)]` | `text-slate-400` |
| `border-[var(--eh-border-strong)]` | `border-white/10` |
| `eh-alert eh-alert-danger` | `rounded-md border-red-500/30 bg-red-950/40` |
| `eh-dialog` | `rounded-2xl bg-slate-900 shadow-2xl` |

### Grep guard

Before shipping UI changes, these should return no component matches (only the explanatory comment in `globals.css`):

```bash
rg "rounded-|gradient|backdrop-blur|shadow-(sm|md|lg|xl|2xl)|(bg|text|border)-(sky|emerald|amber|violet|teal|red|slate|black)-" web/src
```

---

## 12. Verification

```bash
pnpm --dir web build        # typecheck + production build
pnpm --dir web lint         # eslint (Next.js)
rg "rounded-|gradient|backdrop-blur" web/src
```

Runtime check for the stop flow: launch a lab from `/topics/01-web-http-foundations`, stop it from the Lab Dock, the Running Labs panel, and the Navbar tray; confirm the button shows `Stopping...`, the dialog closes, the lab disappears from the list, and a forced driver failure surfaces the API error in `.eh-alert-danger`.
