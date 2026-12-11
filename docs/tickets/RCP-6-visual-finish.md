---
key: RCP-6
title: Finish the page in the till-slip design
line: feature
ui: true
depends_on: [RCP-3, RCP-4, RCP-5]
files_expected: [app/static/index.html]
---

## Request

The page works; now it must look like the tool it replaces. The design is a countertop: a plain, quiet claim form on the left and, on the right, a thermal till slip that prints the claim as it is built. Bring the page to that look with the tokens, type, layout and states below. No screenshot of the original is available, so this ticket describes the target in words and values. Behaviour and texts from earlier tickets stay as they are.

## Behaviour to reproduce

### Colour tokens (CSS custom properties on `:root`)

| Token | Value | Use |
|---|---|---|
| `--brand` | `#1C1F2A` | header band background only |
| `--ink` | `#1C1F2A` | body text, primary buttons, focus outlines, field focus underline, the double rule above the total, selection background, `accent-color` |
| `--ink-hover` | `#2E3242` | hover of the ink button |
| `--paper` | `#FCFCFA` | slip, panels, drop zone, paper button |
| `--counter` | `#E6E8EB` | page ground, scrollbar track |
| `--red` | `#C8202F` | the TOTAL line and figure, error status text, field errors and invalid underlines, line and rate error states, the total note when receipts are excluded |
| `--faded` | `#6B7080` | secondary text on paper: labels, line metadata, rate notes, placeholders |
| `--faded-counter` | `#575C6B` | secondary text directly on the counter ground (the status line) |
| `--rule` | `#D3D6DB` | field underlines, panel dividers, progress track |
| `--rule-strong` | `#8A909B` | drop zone dashed border, ghost button border |
| `--perf` | `#9EA3AD` | dashed perforation rules on the slip, scrollbar thumb |
| `--on-ink` | `#FCFCFA` | text inside the header band |
| `--on-ink-muted` | `#B9BDC8` | labels inside the header band, disabled paper-button text |

Two rules govern colour:
- Red marks the TOTAL and errors. No hover, selection, icon, highlight or decoration uses it.
- Secondary text uses `--faded` on paper and `--faded-counter` on the counter ground.

The page is light only (`color-scheme: light`).

### Type
Fonts: Roboto (400, 500, 700) for the interface and Roboto Mono (400, 500, 700) for the slip and every figure, loaded from Google Fonts, with the fallbacks `system-ui, -apple-system, "Segoe UI", sans-serif` and `ui-monospace, Menlo, monospace`.

| Role | Font | Size | Weight | Other |
|---|---|---|---|---|
| Total figure | Mono | 40px | 700 | line-height 1, tabular figures, at every width |
| Compact total (table header) | Mono | 22px | 700 | tabular figures |
| Headline (panel headings) | Roboto | 20px | 500 | |
| Title (header band) | Roboto | 19px | 500 | letter-spacing 0.01em |
| Title small (drop zone call, sign-off summary) | Roboto | 16px | 500 | |
| Body | Roboto | 15px | 400 | line-height 1.5; empty-state text capped at 62ch |
| Body small (buttons at 500, status line, drop zone hint, table) | Roboto | 14px | 400 | line-height 1.5 |
| Label (field labels, field errors, table column headers, flag line) | Roboto | 12px | 400 | header-band labels at 13px in `--on-ink-muted` |
| Slip heading | Mono | 15px | 700 | letter-spacing 0.08em, centred; sub-line Mono 400 12px, 0.06em, faded |
| Slip body | Mono | 13px | 400 | line-height 1.5, tabular figures; sub-lines 12px faded |
| Slip section header | Mono | 12px | 500 | letter-spacing 0.12em, centred, faded |
| Amount (converted cell) | Mono | 15px | 500 | tabular figures, right-aligned |

Amounts, rates, dates, currency codes and project codes are set in Roboto Mono with `font-variant-numeric: tabular-nums`. Prose and labels stay in Roboto. Plain-language helper texts on the slip (the empty-slip text, the empty-rates text, error reasons) are set in Roboto.

### Layout
- Page: a grid of two columns, `minmax(0, 1fr)` for the work area and `clamp(320px, 26vw, 380px)` for the slip, gap 28px, max width 1600px, centred, padding `28px 32px 56px`.
- Header band: background `--brand`, text `--on-ink`, two rows. Row one is 64px high with padding `10px 32px`: the form name, the claim details, and Download pushed to the right (gaps 14px and 28px). Row two is the "Same on every receipt" group. A hairline of white at 14% opacity separates the rows.
- From 1280px the band is sticky. A script writes its height to `--bar-h`; the slip sticks at `top: calc(var(--bar-h) + 28px)` and the table's column header sticks at `top: var(--bar-h)`. A band taller than 132px stops being sticky and `--bar-h` becomes `0px`.
- Work area, top to bottom: sign-off panel, drop zone, status line, reading queue, then the empty state or the receipt table panel.
- Table: fixed layout, 9 columns: No. 36px, photo 46px, date 128px, country 120px, category fluid, currency 60px, amount 92px, converted 88px, checked 120px.
- Detail row: a wash of ink at 3%; a photo well of `minmax(280px, 42%)` on the counter colour, at most 560px tall with its own scroll, beside the duplicate box, the description and the remarks; Close at the right.
- Spacing steps: 8, 12, 16, 20, 24, 28, 32px.

Responsive rules:

| Width | Change |
|---|---|
| up to 1439px | header row one has a column gap of 20px; the claim details and the "Same on every receipt" group have a column gap of 16px; claim-detail inputs are 160px wide, "Same on every receipt" inputs 130px, and the Client and Project inputs 190px |
| up to 1279px | one column; header and slip are static; the slip sits below the work area, max width 560px; the slip's lines scroll inside it at a height of at most `min(46vh, 520px)`; the compact `TOTAL SGD` shows in the table header |
| up to 999px | the table scrolls sideways inside its panel at a minimum width of 860px |
| up to 860px | a detail row stacks, photo above, max width 420px; sign-off fields in two columns |
| up to 560px | page and header padding 16px; Download at full width; header fields stretch with labels at the left, each input at most 240px wide; field grids in one column; the drop zone wraps with its button under the text; the total figure stays 40px |

### Depth and shape
- Panels (sign-off, empty state, table) rest on the counter with `box-shadow: 0 1px 2px rgb(28 31 42 / .08), 0 6px 20px rgb(28 31 42 / .06)`.
- The slip is the only floating object. Its wrapper carries `filter: drop-shadow(0 2px 2px rgb(28 31 42 / .10)) drop-shadow(0 12px 22px rgb(28 31 42 / .10))`, so the shadow follows the torn foot.
- Fields, buttons, the header and the drop zone are flat.
- Radii: 6px buttons and header inputs, 8px panels and drop zone, 4px photo well, table cells and remove button, 2px thumbnails and progress bar. The slip has square corners.

### Components

Buttons: 40px high, padding `0 18px`, radius 6px, Roboto 500 14px, 8px gap to an icon, 0.15s transitions on background and colour.

| Button | Rest | Hover | Disabled | Used for |
|---|---|---|---|---|
| Ink | ink fill, paper text | `--ink-hover` | opacity 0.45 | `Choose files`, `Accept N unflagged`, the row's Accept or Keep both (small: 32px high, padding `0 10px`, 13px), `Duplicate, remove this one` |
| Paper | paper fill, ink text, on the band | pure white | white at 16% with `--on-ink-muted` text | Download |
| Ghost | transparent, 1px `--rule-strong` border, ink text | ink at 5% | | `Close`, `Not a duplicate, keep both` |

A busy button (`aria-busy="true"`) shows the progress cursor.

Fields:
- Form field: no box; a 1px `--rule` underline, a 12px faded label above, a 15px value; padding `10px 0 8px`.
- Focus: the underline becomes 2px ink (`box-shadow: inset 0 -2px 0 var(--ink)`).
- Invalid: the underline becomes 2px red and a 12px red message sits under the value.
- Selects: native appearance removed, a 16px ink chevron at the right. Date inputs use an ink calendar icon.
- Header field: 34px high, radius 6px, 1px border of white at 20% on a fill of white at 8%, `--on-ink` text, a paper-coloured chevron on selects, the label inline at the left. Inputs are 190px wide in the claim details and 170px in the "Same on every receipt" group; both groups space their fields with gaps of 10px between rows and 20px between columns.

Table:
- Column header: 12px faded on paper, 36px high, with a `--rule-strong` bottom rule. Rows are split by `--rule` hairlines.
- Group rows: 14px at 500 with a 13px faded hint. The "No issues found" group row carries a 1.5px dashed `--perf` rule above it.
- Cells: 34px high, transparent, radius 4px, a 1px `--rule` underline at rest, a border that turns `--rule` on hover and ink with a 1px ink ring on focus, red when invalid. Currency, amount and date cells in Mono.
- Flag line: 12px under the category select; red for blocking problems, ink at 500 for decisions.
- Converted cell: dotted underline while the rate loads, red `no rate` on error.
- Checked cell: a native checkbox of 18px with the ink accent, or the small Accept button, plus a 28px remove button.
- Thumbnails: buttons of 34 by 44px; an open one carries a 2px ink ring.
- A row that just joined fades from 35% to full opacity over 0.6s.

Other containers:
- Drop zone: paper, 1.5px dashed `--rule-strong` border, radius 8px, min height 76px, padding `14px 22px`, a 24px upload icon, title and faded hint, the ink button at the right. Hover or drag-over: ink border, white fill. Focus within: 2px ink outline at 2px offset.
- Empty state: a panel with padding `36px 40px`.
- Sign-off: a collapsed panel; its summary carries the faded status and a 16px ink chevron that turns 180 degrees when open.
- Status line: 14px `--faded-counter` on the counter; red for an error; while work runs, a track of 120 by 3px with an ink bar of 40% width that sweeps across in 1.1s, repeating.
- Duplicate box: a dashed ink border, the two pictures side by side.

### The slip
- Paper background, 320 to 380px wide, Mono 13px, padding `26px 24px 44px`.
- Torn foot: a CSS mask cuts the bottom 12px into a zigzag of teeth 16px wide and 12px high.
- Heading centred; dashed 1.5px `--perf` rules separate the heading, the lines and the rates block.
- Line: a grid of the number (22px wide, faded), a thumbnail of 30 by 38px with radius 2px and cover fit, the description with its faded sub-line, and the right-aligned value with the original amount under it.
- Line states: pending shows the value faded with a 1.5px dotted underline; ok shows solid ink; error shows a red value and a red reason line.
- Rates block: the section header, then two columns per row: the term at the left, the IDR rate right-aligned with the small text in faded 12px under it. Pending rows are dotted. Error rows are red with an underlined `Try again`.
- Close: a 3px double ink rule, then `TOTAL SGD` (Mono 700, letter-spacing 0.06em) and the 40px figure, both red.
- Reimbursed line: ink, Mono 500, 13px label and 15px figure, dotted while its rate loads.
- Note: centred, faded; red when receipts are excluded.
- From 1280px the slip is capped at the viewport height under the header (`max-height: calc(100vh - var(--bar-h) - 56px)`). The lines and the rates block form one section that shrinks to a minimum of 96px and scrolls; the heading, the total, the reimbursed line and the note always show in full.

### Motion
- Easing token `--ease: cubic-bezier(.16, 1, .3, 1)`.
- Line feed: a new slip line animates `clip-path` from `inset(0 0 100% 0)` to `inset(0)` with 10px of downward travel over 0.46s, then scrolls into view.
- State changes: 0.15s on colour, background, border and underline.
- `prefers-reduced-motion: reduce` removes the line feed, the row fade and the progress sweep; lines appear in place.

### Accessibility floor
- Text contrast of 4.5:1 or more: red on paper 5.5:1, `--faded` on paper 4.8:1, `--faded-counter` on counter 5.4:1, `--on-ink-muted` on the band 8.7:1. Control boundaries at 3:1 or more (`--rule-strong` on paper 3.12:1).
- Every control keeps a visible focus mark in ink.
- No logo and no further brand colour: the band reads `--brand`, the single token to change when a brand colour is supplied.

### Earlier tests
This ticket may change earlier tests in two ways only:
- A test that pins an error colour moves to `--red`, `rgb(200, 32, 47)`.
- The Google Fonts requests (`fonts.googleapis.com`, `fonts.gstatic.com`) are the page's only requests off the local server. Page tests may block them, and a check of blocked requests leaves those two hosts out.

## Acceptance criteria

1. `getComputedStyle(document.documentElement)` returns the 13 token values of the table above (for example `--red` is `#C8202F` and `--counter` is `#E6E8EB`); the body background computes to `rgb(230, 232, 235)` and the header band to `rgb(28, 31, 42)`.
2. At a viewport of 1440 by 900 with two receipts, the page has two columns, the slip is between 320 and 380px wide, the header band and the slip stay in view after the page scrolls by 600px, and the total figure computes to `font-size: 40px`, weight 700, colour `rgb(200, 32, 47)` in a Roboto Mono stack.
3. At a viewport of 1366 by 800 a claim-detail input in the header computes to 160px wide. At 1024 by 800 the slip sits below the table with a width of at most 560px, the header scrolls away with the page, and the table header shows the compact `TOTAL SGD` figure. At 900 by 800 the table scrolls sideways inside its panel and the page itself has no sideways scroll. At 480 by 800 the Download button spans the header's content width.
4. A text search of the page's CSS finds `#C8202F` or `var(--red)` only in rules for the total, errors, invalid fields and the excluded-receipts note; an Amount cell with a blocking flag shows a red underline, and a focused cell shows an ink border.
5. With `prefers-reduced-motion: reduce` emulated, a new receipt's slip line and table row appear with no animation (`animation-name: none`), and every behaviour criterion of RCP-3 part A to RCP-5 part C still passes.

## Out of scope

- New behaviour, new texts and new endpoints.
- A dark theme, a logo and brand colours beyond the `--brand` token.
- Print styles and languages other than English.
