# Design System — About Despatch

The product uses the **Despatch** design system: warm paper surfaces, crisp ruled hairlines, ink typography, a single bottle-green action colour and sparing marigold accents. It is intentionally editorial rather than "SaaS card soup" — fewer pills and floating cards, more ruled ledgers, stamps, numerals and direct hierarchy.

Source of truth:

- Tokens: `packages/design/src/tokens.css` (`:root` light + `.dark`)
- Tailwind preset: `packages/design/tailwind-preset.js`
- React primitives: `packages/design/src/components/ui/index.tsx` (re-exported from `@asc/design`)
- Contrast verification: `scripts/check_contrast.py`
- Raw-colour guard: `scripts/check_tokens.mjs`

No app source in `dashboard/src`, `widget/src`, or `landing/src` may contain raw hex/rgb/hsl colours outside `tokens.css` and test files.

## Colour tokens

| Token | Light | Dark | Use |
|---|---|---|---|
| `canvas` | `#F3EFE6` | `#0B1110` | Warm paper page background |
| `surface` | `#FBF9F4` | `#121A17` | Panels, cards, inputs |
| `surface-raised` | `#FFFFFF` | `#18231F` | Dialogs, drawers, popovers |
| `sunken` | `#EAE4D6` | `#080D0C` | Wells, tracks, secondary states |
| `ink` | `#171A18` | `#ECE9DF` | Primary text, customer bubbles, active nav, ink CTAs |
| `ink-muted` | `#5A5F57` | `#A4AA9F` | Secondary text |
| `line` | `#D9D3C4` | `#25312B` | Decorative rules and dividers only |
| `line-strong` | `#B6AE9C` | `#3D4A42` | Interactive control borders |
| `primary` | `#123D32` | `#7FC4A6` | Bottle-green actions, focus rings, charts |
| `primary-hover` | `#0C2E25` | `#97D5BA` | Primary hover |
| `primary-ink` | `#FFFFFF` | `#072018` | Text on primary |
| `primary-soft` | `#DFEAE4` | `#163228` | Soft selected / status surfaces |
| `accent` | `#D08A1F` | `#E6AC4A` | Marigold highlight: marks, rules, unread indicators, charts |
| `accent-ink` | `#1B1204` | `#1C1304` | Text on accent / accent-soft |
| `accent-soft` | `#F4E4C8` | `#3B2E16` | Warning and highlight surfaces |
| `success` | `#1F6B47` | `#6BC79A` | Positive status |
| `success-soft` | `#DCEBE2` | `#143226` | Positive status surface |
| `danger` | `#B33F2C` | `#E68675` | Destructive actions, errors |
| `danger-ink` | `#FFFFFF` | `#2A0B06` | Text on danger |
| `danger-soft` | `#F6E2DC` | `#3A1F1A` | Error surface |
| `info` | `#2C5F8D` | `#8FB8E8` | Informational status |
| `info-soft` | `#DFE9F4` | `#16283B` | Informational surface |

`scripts/check_contrast.py` verifies every documented text/background pair against WCAG AA (4.5:1 for text, 3:1 for UI glyphs/focus, with `line-strong` treated as a decorative hairline where noted). Marigold `accent` is a graphic/highlight colour and is **not** used for small text on paper; use `accent-ink` on `accent-soft` or `ink-muted` for mono indices. `line` is decorative and must not be the only border of an interactive control — inputs use `border-line-strong`.

## Typography

All fonts are self-hosted via `@fontsource` packages at the repo root; widget font files are copied into `widget/dist/fonts` by `widget/scripts/copy-fonts.mjs`.

| Role | Font | Package |
|---|---|---|
| Display / headings | Bricolage Grotesque Variable | `@fontsource-variable/bricolage-grotesque` |
| Body / UI | Instrument Sans Variable | `@fontsource-variable/instrument-sans` |
| Bangla | Anek Bangla (400/500/600/700) | `@fontsource/anek-bangla` |
| IDs, labels, numerals | JetBrains Mono Variable | `@fontsource-variable/jetbrains-mono` |

- Latin display headings use tight tracking (−0.02em to −0.04em); Bangla (`:lang(bn)`) never receives negative letter-spacing and uses generous line-height (1.75 body, 1.4+ headings).
- UI numerals use `.nums` (`font-variant-numeric: tabular-nums`) and JetBrains Mono for IDs, timestamps, counts and code.
- Scale: 11 micro / 13 small / 14 default / 16 reading / 22–36 display titles / 48–68 editorial hero.
- Eyebrow labels are uppercase mono at 10–11px with `.06em` tracking and muted ink.

## Shape, elevation, motion

- Radii by role: `rounded-xs` 4px (stamps, tiny marks), `rounded-control` 6px (inputs, buttons, nav items), `rounded-card` 10px (panels, cards), `rounded-overlay` 14px (modals, drawers, widget window), `rounded-widget` 20px (widget preview), `rounded-full` for avatars and launcher.
- Elevation: ruled surfaces are flat with 1px `line` borders; floating layers (menus, dialogs, drawers, widget, hero frame) use `shadow-elev1/2/3` tinted warm green-black.
- Motion: 140ms (`duration-fast`) / 220ms (`duration-base`) with `cubic-bezier(0.23, 1, 0.32, 1)`. Tactile `scale(0.97)` press feedback on native buttons. All motion and smooth scrolling are disabled under `prefers-reduced-motion`.
- Texture helpers: `.paper-dots` and `.hairline-grid` in `tokens.css` for expressive surfaces (login brand panel, hero, demo storefront).
- Icons: `lucide-react` (dashboard/landing), 1.75 stroke, 16/18/20px. Widget icons are inline SVG to respect the bundle budget.

## Shared components (`@asc/design`)

- **Core:** `Button` (primary / secondary / ghost / danger / outline; 44px min-height), `Input`, `Textarea`, `Select`, `Label`, `Badge` (rectangular mono stamp), `Card` (default / flat / sunken), `Skeleton`, `EmptyState`.
- **Editorial primitives:** `PageHeader` (ruled header with mono meta row, title, description, actions), `Kbd`, `CodeBlock`, `Notice` (info / success / warning / danger ruled banner).
- **Overlays:** `Modal`, `Drawer` (focus trap, Esc close, focus restore, `role="dialog" aria-modal="true"`), `SegmentedControl` (`aria-pressed`), `Switch` (`role="switch"`), `Progress` (`role="progressbar"`).
- `@asc/design` also exports `cn`, `pickReadableText`, `contrastRatio`, `meetsContrast` from `lib/contrast`.

## Surface patterns

### Dashboard (`dashboard/`)

- **Shell:** grouped sidebar (Desk → Inbox/Conversations; Knowledge → Knowledge/Knowledge gaps/Connections; Configure → Analytics/Settings) with an ink-filled active row and marigold dot, collapsible rail persisted in `asc.railCollapsed`, and an off-canvas navigation drawer below `lg` (focus returns to trigger, Esc closes, body scroll locks). Top bar holds the business switcher, command-palette trigger (`Ctrl K`), language toggle, theme toggle, user and logout.
- **Home:** editorial PageHeader; setup progress ledger with numbered steps and hairline progress; "Needs attention" ruled list with large tabular counts; "At a glance" dl with stamps.
- **Inbox:** three-pane flat bordered ledger — ticket list with status accent bar, conversation thread with ink customer bubbles / surface bot bubbles / mono `BOT · ANSWER` labels and clickable provenance, and context rail with Answer provenance receipt + Ticket details. Bot answers open a source receipt (`SEARCH NN` style meta, page number, confidence bar, quoted passage, "Wrong answer? Fix it").
- **Analytics:** single hairline-grid surface (`gap-px bg-line`): emphasized bot-resolution tile with meter and integrated average confidence, plus four ruled KPI cells; Recharts with tokenised lines/bars, custom tooltip and sr-only data tables.
- **Knowledge gaps:** ruled ledger with large `×N` count figures, variant `<details>` and an answer Drawer with side-by-side EN/BN fields and bilingual preview cards.
- **Knowledge:** segmented Documents / FAQs / Test the bot tabs; hairline document ledger with mono dates and step dots; bilingual FAQ editor tabs; chat-style Test the bot with suggestion chips and source details.
- **Connections:** ruled 4-step wizard strip with numbered mono markers and accent underline; source/scan steps as bordered two-column ledger; mapping table in a single surface card with rectangular confidence stamps and canonical value-map inputs.
- **Settings:** tabbed ruled sections (Widget appearance, Business profile, Widget keys). Widget appearance uses a single divided form panel + sticky live preview with EN/বাংলা toggle; Business profile uses tiled day/language checkboxes; Widget keys uses ruled key cards with masked public key, `CodeBlock` embed snippet, domain list and rotate confirmation modal.
- **Login:** split editorial brand panel (ink with paper-dots, marigold rule, "Get your bot live" and `EN · বাংলা · BANGLISH`) and warm paper form card.
- **Language & theme:** every string has EN and Bangla copy in `dashboard/src/lib/i18n.ts`; `document.documentElement.lang` follows locale. Theme persists in `asc.theme` and applies `.dark` to `<html>`.
- **States:** every query has a skeleton, an error state with Retry, and an empty state with a next action. Colour is never the only signal.

### Widget (`widget/`)

- Shadow-DOM isolated, token-inlined CSS and injected font faces (Bricolage Grotesque, Instrument Sans, JetBrains Mono, Anek Bangla).
- Paper window (14px radius, hairline border, surface header/footer), brand-colour avatar/launcher, ink customer bubbles, surface bot bubbles with mono labels, rectangular stock/status stamps, ruled order-card rows and step tracker, source buttons with accent passage rule, bordered verification form, CSAT score tiles and keyboard-focusable transcript.
- Full-screen sheet under 480px; reduced motion respected; focus trap/Escape; size gate: launcher ≤ 9.2 KB gzip and total JS ≤ 60 KB gzip (`npm run size --workspace widget`).

### Landing & demo (`landing/`, `docs/demo.html`)

- Editorial hero with bilingual display headline, ruled live storefront frame with the real embedded widget, timeline "How it works", alternating capability showcases (provenance, order tracking, human handoff, knowledge gaps), ruled trust list, rate-card pricing table in BDT with monthly/yearly toggle, FAQ accordion, lead form and paper footer.
- Demo storefront (`landing/public/demo.html`, mirrored at `docs/demo.html`, with local demo fonts in `fonts/`) uses the same tokens and live widget script.

## Do / Don't

- **Do** use semantic HTML and labelled controls; **don't** use placeholder-only labels.
- **Do** keep touch targets ≥44px, visible focus rings, and full keyboard operation (including the widget transcript and mobile drawer).
- **Do** keep one accent: marigold for marks, rules, highlights and unread dots only. **Don't** use raw gradients, blobs, extra palettes, pill spam or card soup.
- **Do** use Bangla-native copy and Anek Bangla with natural line-height; **don't** letter-space or squeeze Bangla.
- **Do** keep answer provenance prominent (document title, page, passage, confidence); **don't** bury sources behind hover.
- **Do** verify with `node scripts/check_tokens.mjs`, `py -3.12 scripts/check_contrast.py`, workspace lint/typecheck/tests/builds, widget size gate, `scripts/axe.ts` and a fresh `scripts/screenshots.ts` run.

## Verification

```powershell
node scripts/check_tokens.mjs
py -3.12 scripts/check_contrast.py
npm run lint --workspace dashboard; npm run typecheck --workspace dashboard; npm run test --workspace dashboard; npm run build --workspace dashboard
npm run lint --workspace widget; npm run typecheck --workspace widget; npm run test --workspace widget; npm run build --workspace widget; npm run size --workspace widget
npm run lint --workspace landing; npm run typecheck --workspace landing; npm run test --workspace landing; npm run build --workspace landing
$env:DASHBOARD_URL='http://localhost:5173'; npx tsx scripts/axe.ts
$env:DASHBOARD_URL='http://localhost:5173'; npx tsx scripts/screenshots.ts
```

Screenshots are regenerated into `docs/screenshots/dashboard/{en,bn}/{light,dark}/{login,home,inbox,knowledge-gaps,knowledge,analytics,connections,connection-mapping,settings}-{375,768,1280}.png`. Axe checks zero serious/critical violations across 375/1280px, light/dark, EN/BN for dashboard routes plus the connection mapping wizard; landing and demo (including embedded widget shadow DOM) are also audited with zero serious/critical findings.
