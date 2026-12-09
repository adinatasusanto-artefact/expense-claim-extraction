---
key: RCP-3
title: Build the claim screen: header, review table, flags and rate slip
line: feature
ui: true
depends_on: [RCP-1, RCP-2]
files_expected: [app/static/index.html]
---

## Parts

| Part | Slice |
|---|---|
| A | Add the claim header form |
| B | Build the receipt review table |
| C | Flag receipts that need a look |
| D | Print the claim on the rate slip |

Build the parts in order. Each part has its own behaviour section and its own acceptance criteria.

## Request

Some facts are the same for the whole claim: who files it, from which office, in which currency the money comes back, and which client and project the trip belongs to. Ask for them once, in a header that stays above the receipts, so no row repeats them. The sign-off names also live here.

An employee drops a month of receipts at once and must check each one before it reaches the claim file. Replace the skeleton's plain table with a review table: every receipt joins it as soon as it is read, the fields the model got wrong are edited in place, and rows that need attention sit in their own group on top. The file can be downloaded once every row is checked.

The reviewer's time should go to the receipts that have a problem. Mark each such row, say what is wrong in a few words, and collect those rows in the "Needs a look" group above the rest. A row with a blocking problem cannot be accepted, so a claim file never carries a missing amount, a missing rate or an unnoticed duplicate.

The employee and the approver both ask the same question about a claim: which rate produced this total. Show the answer beside the table as a slip that reads like a till receipt: one line per receipt, the Bank Indonesia rate of each currency for the claim month, the total in SGD, and the same total in the currency the employee is paid back in. The total on the slip must equal the total in the downloaded file.

## Behaviour to reproduce

### Part A: Add the claim header form

#### Header, first row: claim details

| Control | id | Type | Rules |
|---|---|---|---|
| Page heading | | `h1` | `Expense Claim` |
| Employee | `employee_name` | text input | placeholder `Your full name`, `autocomplete="name"`, empty at load |
| Office | `office` | select | options `SG`, `MY`, `ID` in this order; `ID` selected at load |
| Reimburse in | `payout_currency` | select | 15 options in this order: `SGD, IDR, MYR, USD, EUR, GBP, AUD, JPY, CNY, HKD, KRW, PHP, THB, VND, AED` |
| Download | `downloadBtn` | button | label element `downloadLabel` with the text `Download claim`; disabled; wired in part B and RCP-4 part C |

"Reimburse in" rules:
- At load it holds the office's currency from `office_currency` of `GET /api/lists`: ID gives IDR, MY gives MYR, SG gives SGD. Before the lists arrive the page uses the same built-in map.
- A change of Office sets it to that office's currency, replacing a manual choice.
- The user may pick any of the 15 options afterwards. The choice holds until the next change of Office.
- Claim amounts stay in SGD whatever this field holds. The field decides cell D3 of the file and the second total line on the slip.

#### Header, second row: "Same on every receipt"
A group labelled `Same on every receipt`. Each value applies to every receipt of the claim.

| Control | id | Type | Rules |
|---|---|---|---|
| Client | `client` | text input with a datalist | free text; suggestions are `clients` from `GET /api/lists`; placeholder `Client name` |
| Project | `project` | text input with a datalist | free text; suggestions are `projects` from `GET /api/lists`; placeholder `Project name` |
| Project code | `project_code` | text input | free text, typed by the user, `spellcheck="false"`; placeholder `Project code` |
| Chargeable? | `chargeable` | select | first option `Not set` with an empty value, then the 3 values of `GET /api/chargeable-options` |
| Which entity | `chargeable_other_entity` | text input | placeholder `Entity name`; its wrapper (`otherWrap`) is hidden unless Chargeable? holds the second of the three served values, the "other entity" value |

Client and Project suggestions are independent lists. A typed value outside the suggestions is valid. `autocomplete="off"` on Client, Project, Project code and Which entity.

#### Sign-off panel
A collapsed `details` element (`claimPanel`) at the top of the work area, with the summary `Sign-off` followed by a status text (`claimSummary`).

| Field | id | Rules |
|---|---|---|
| Validated by | `validated_by` | filled with `validated_by` from `GET /api/lists` when the field is empty at load |
| Business Director or Leader | `business_director` | empty at load |
| Director | `director` | empty at load |

Status text, updated on every input:

| Business Director or Leader | Director | Text |
|---|---|---|
| empty | empty | `Business Director and Director not set` |
| empty | filled | `Business Director not set` |
| filled | empty | `Director not set` |
| filled | filled | `approvers set` |

#### Loading the lists
At load the page requests `/api/categories`, `/api/chargeable-options`, `/api/countries` and `/api/lists` in parallel. When any of them fails, the status line (a `role="status"` element with the id `status`) shows `Couldn't load the template lists. Is the app server still running?` in its error style.

#### Values kept in the page only
Nothing in the header is saved between page loads. The header values travel to the server only in the download request (RCP-4 part C).

### Part B: Build the receipt review table

#### Adding and reading receipts
- A drop zone (`drop`) holds a file input (`fileInput`, `multiple`, `accept="image/*,.pdf"`). Files arrive by drop or by the picker. Title `Add receipts`, text `Drop the month's photos or PDFs here, or choose them all at once. Each one is read in about 8 seconds and joins the table below.`, button text `Choose files`.
- Each file enters a reading queue (`queue`, an ordered list, hidden when empty). Two files are read at a time (`READERS = 2`); each read is one `POST /api/extract`.
- The page computes the SHA-256 of each file's bytes in the browser (hex string) and keeps it with the receipt for the duplicate check (part C).
- Capacity: `MAX_ROWS = 54`. Receipts in the table plus files in the queue never exceed 54. Extra files are left out, and the status line shows `The claim template holds 54 receipts; N file(s) left out.` in its error style (`1 file`, `2 files`).
- The drop zone stays usable while receipts are read.

Queue entry states:

| State | Label | Controls |
|---|---|---|
| waiting | `waiting` | none |
| reading | `reading…` | none |
| failed | `couldn't read` | `Retry` (back to waiting) and `Remove` (leaves the queue); the entry's tooltip holds the error `detail` |

Status line (`status`) while reading:

| Situation | Text |
|---|---|
| Files waiting or reading | `Reading N receipt(s)… about 8 seconds each, 2 at a time. Each one joins the table once read.` with a progress indicator |
| None reading, some failed | `N receipt(s) couldn't be read: <detail of the first failure>` in the error style |
| The queue has emptied after reading | `All N receipt(s) read.` followed, when rows sit under "Needs a look", by ` K needs a look at the top of the table.` (`need` for K above 1), and, when R rows are ready to accept, by ` Check them against their photos, then accept R unflagged.` (`the rest` in place of `them` when K is above 0) |

#### A receipt joins the table
On a 200 from `/api/extract` the receipt leaves the queue and becomes the last row:

| Row value | From the response |
|---|---|
| date | `date`, or empty |
| description | `description`, else `vendor`, else empty |
| country | `country_of_booking`, or none |
| currency | `currency`, trimmed, upper-cased, `RM` turned into `MYR` |
| amount | `amount` as a number; missing or `null` gives no amount |
| category | `category`, or empty |
| remarks | `remarks`, or empty |
| vendor | `vendor`, or none (used in labels and on the slip, part D) |
| picture | the local file; for a response with `rendered_from_pdf` true, the `image_url` of the stored PNG |

A new row starts unchecked. Before the first receipt, an empty state shows the heading `Nothing on the claim yet` and the text `Add every receipt for the claim at once. Each one lands in a table with its date, country, category and amount. Rows that need you sit at the top; the rest take one click to accept.` With one or more receipts, the empty state hides and the table section (`sheet`, heading `Receipts`) shows.

#### Columns

| Column | Cell | Rules |
|---|---|---|
| No. | text | position in the claim, two digits (`01`, `02`); renumbered after a removal |
| Photo | thumbnail button | opens and closes the detail row; `aria-expanded` follows |
| Date | `input type="date"` | the receipt date |
| Country | select | `Not set` (empty value), then the 15 countries of `/api/countries` |
| Category | select | `Pick a category` (empty value), then the 29 categories of `/api/categories`; the flag line sits under it (part C) |
| Currency | text input, 3 characters | upper-cased as typed; `RM` stored as `MYR` |
| Amount | text input, `inputmode="decimal"` | parsed and formatted as below |
| In SGD | read-only | the converted amount, states below |
| Checked | checkbox or Accept button, plus a remove button | see "Groups and checking" |

Each control carries an `aria-label` with its column and the row number, for example `Date, No. 3`.

Category change: when the description is empty or still equals the default description of the previous category, it becomes the default of the new category (`descriptions` of `/api/lists`). A description the user typed is kept.

Amount parsing:

| Typed | Parsed |
|---|---|
| `1.234,56` (both separators, comma last) | 1234.56 |
| `1,234.56` (both separators, dot last) | 1234.56 |
| `12,5` or `12,50` (digits, comma, 1 or 2 digits) | 12.5 |
| `44,000` (any other comma) | 44000 |
| spaces | removed |
| empty | no amount |

Amount formatting: on arrival and when the field loses focus with a positive amount, the value is shown with 2 decimals, or as a whole number for `IDR`, `JPY`, `KRW` and `VND`.

#### Claim month and the "In SGD" cell
- The page recomputes the claim month on every change with the rule of RCP-2 part B: the most common receipt month, ties to the later one.
- Every row converts at the claim month's rates.
- The page keeps one entry per currency and month and requests `GET /api/rates?currency=<code>&year=<y>&month=<m>` once per entry. IDR needs no request: its rate is 1.
- Converted amount = `amount * rate(currency) / rate(SGD)`. A row in SGD shows its own amount with no request.

| State | Condition | Cell text |
|---|---|---|
| incomplete | no usable month, currency outside `^[A-Z]{3}$`, or no amount | `–` |
| pending | a needed rate is still loading | `rate…` |
| error | a needed rate request failed | `no rate` |
| ok | both rates known | the amount with 2 decimals and thousands separators, for example `17.31` |

The line under the heading (`sheetMeta`) reads `N receipt(s) dated <months>. Claim month <Mon YYYY>, from most of the receipts: the form's Month and the Bank Indonesia rates for every amount.` Months of one year read `Sep and Oct 2026`; three read `Aug, Sep and Oct 2026`. The second sentence is absent while no row has a date.

#### Detail row
A click on the photo opens a row under the receipt, spanning all 9 columns:
- the picture, with a link `Open full size` (new tab);
- `Claim description`, a text input;
- `Remarks`, a textarea of 3 rows;
- `File: <file name>`;
- a `Close` button that closes the row and returns focus to the photo button.

Several detail rows can be open at once.

#### Groups and checking
The table has two groups. The group headers are `Needs a look · N` with the hint `Fix what is red, compare possible duplicates, then accept.` and `No issues found · N` with the hint `X of N checked`. The first header shows when the group has rows. The second shows when both groups have rows.

- A row with a flag belongs under "Needs a look". The flag rules arrive in part C. This ticket provides the mechanism: one function returns the list of flags of a row, and it returns an empty list until part C. Until then every row sits in the unflagged group.
- Within a group, rows keep claim order (No.).
- A row in the unflagged group has a checkbox. It is disabled while the row's "In SGD" state is other than ok.
- `Accept N unflagged` (`acceptAllBtn`) counts the rows that are unchecked, have no flag and are converted. It is hidden when N is 0. A click checks those rows, and the status line reads `Accepted N receipt(s).` followed by ` Every receipt is checked; download when ready.` or ` K still need a look at the top of the table.` (`needs` for 1).
- Editing a row never unchecks it.

#### Removing a receipt
Each row has a remove button (label `Remove No. N, <name>`). Removal renumbers the later rows. The status line reads `Removed No. N, <name>.`, plus ` Later receipts moved up.` when rows followed it, with an `Undo` button. Undo puts the last removed receipt back at its position and the status reads `Restored No. N, <name>.` One removal can be undone. `<name>` is the vendor, else the description, else the file name.

#### Download button state
A row is done when it is checked, converted and free of the problems part C defines. `open` is the number of rows that are still to do.

| Situation, first match wins | Button | Label |
|---|---|---|
| No receipts | disabled | `Download claim` |
| Files waiting or reading | disabled | `Reading receipts…` |
| Failed files left in the queue | disabled | `N unread: retry or remove` |
| `open` above 0 | disabled | `N to check` |
| Every row done | enabled | `Download · N receipt(s)` |

### Part C: Flag receipts that need a look

#### Flag rules
The flags of a row are computed on every render, in this order. A blocking flag stops the row from being accepted. A "look" flag asks for a decision.

| # | Condition | Kind | Marks field | Flag text |
|---|---|---|---|---|
| 1 | the date has no year and month | block | Date | `Date missing` |
| 2 | the category is empty | block | Category | `Pick a category` |
| 3 | the currency, after trimming, upper-casing and `RM` to `MYR`, fails `^[A-Z]{3}$` | block | Currency | `Currency missing` |
| 4 | the amount is absent, zero or negative | block | Amount | `Amount missing` |
| 5 | the claim description is empty or whitespace | block | Claim description | `Description missing: open the photo` |
| 6 | the row's conversion state is error (a needed Bank Indonesia rate request failed) | block, rate flag | Currency | `No Bank Indonesia rate for <CODE>` |
| 7 | no country of booking | look | | `Country not set` |
| 8 | possible duplicate of an earlier row | look | | `Same photo as No. N` or `Same date and amount as No. N` |

An INR receipt triggers rule 6: `/api/rates` answers 422 for INR, so its conversion state is error. Such a row blocks the download until the user removes it or corrects its currency. The page has no manual rate field.

#### Possible duplicate
A row is compared with the rows above it only, so the earlier receipt of a pair carries no flag.

| Check, in this order | Match | Flag text |
|---|---|---|
| Same file | the SHA-256 of the file equals that of an earlier row; the first such row wins | `Same photo as No. N` |
| Near match | the row has a date, and an earlier row has the same date, the same currency (after `RM` to `MYR`) and an amount within 0.005 | `Same date and amount as No. N` |

A row the user has confirmed as separate (see "How a flag clears") is never compared again.

#### How the flags show
- The flag line sits under the category select: every flag text of the row joined with ` · `. Its style depends on the row: blocking when any flag blocks, look otherwise.
- Date, Category, Currency and Amount get `aria-invalid="true"` while their blocking flag is present. The Claim description field in the detail row is marked invalid while rule 5 holds.
- With a duplicate flag, the detail row shows a box above the description:

| Part | Same file | Near match |
|---|---|---|
| Heading | `Same photo as No. N` | `Looks like No. N` |
| Text | `This exact file is already on the claim. Remove it unless you meant to claim it twice.` | `Same date, currency and amount as a receipt already on the claim. Compare the photos and decide.` |
| Other receipt | its picture and `No. N · <name> · <date> · <CODE> <amount>` | same |
| Buttons | `Duplicate, remove this one` and `Not a duplicate, keep both` | same |

#### Which group a row is in
- On arrival, a row with one or more flags goes under "Needs a look"; a row with none goes to the unflagged group.
- Later, a row in the unflagged group moves up when it gains a blocking flag, or when it gains any flag while it is unchecked and the user has never edited it.
- A row never moves while the keyboard focus is inside it. It moves once focus leaves the row.
- A row under "Needs a look" shows an Accept button in place of the checkbox. The button is disabled while the row has a blocking flag or its "In SGD" state is other than ok. Its text is `Keep both` when the duplicate flag is the row's only flag, `Accept` otherwise.
- Accept checks the row, confirms it as separate from its possible duplicate, and moves it to the unflagged group. The status line reads `No. N accepted.` Focus moves to the next row under "Needs a look".
- Fixing the fields of a row removes its flag texts, and the row stays under "Needs a look" until the user accepts it.
- One exception: a row that moved up only because of rate flags (rule 6), and that the user has never edited, returns to the unflagged group by itself when the rate arrives and no flag is left.

#### How a flag clears

| Flag | Clears when |
|---|---|
| Date, category, currency, amount, description | the field holds a valid value |
| No Bank Indonesia rate | the rate arrives after `Try again` on the slip (part D), or the currency is changed to one with a rate; for INR the receipt is removed |
| Country not set | a country is chosen; Accept is also allowed with the flag in place |
| Possible duplicate | `Not a duplicate, keep both` (status: `Kept No. N as a separate receipt.`), Accept or `Keep both`, ticking the row's checkbox, or `Duplicate, remove this one`, which removes the row; a removal of the earlier receipt clears it too |

#### Effect on checking and download
- A row counts as done when it is checked, has no blocking flag, has no open duplicate flag and is converted. A "Country not set" flag does not stop a checked row from being done.
- In the unflagged group the checkbox is disabled while the row has a blocking flag or is unconverted, and it shows unticked while a blocking or duplicate flag is present.
- `Accept N unflagged` skips every row that has any flag, "Country not set" included.
- Download stays disabled while any row is not done (labels in part B).

### Part D: Print the claim on the rate slip

The slip is an `aside` beside the work area. It is print only: editing and removal happen in the table. It re-renders on every change of a row, the header or a rate.

#### Heading

| Element | id | Text |
|---|---|---|
| Title | `slipMonth` | `CLAIM` while no claim month exists; otherwise `CLAIM · <MON YYYY>` in upper case, for example `CLAIM · OCT 2026` |
| Sub-line | `slipWho` | `<EMPLOYEE NAME IN UPPER CASE> · <OFFICE> OFFICE`; the name reads `EMPLOYEE` while the field is empty, for example `EMPLOYEE · ID OFFICE` or `ALEX TAN · SG OFFICE` |

#### Receipt lines (`lines`, an ordered list)
One line per receipt, in claim order:

| Part | Content |
|---|---|
| Number | two digits, `01` |
| Thumbnail | the receipt's picture |
| Description | the vendor, else the claim description, else the file name; under it `<DD.MM> · <category>`, with `no date` and `no category` as fallbacks, for example `05.10 · Meal` |
| Value | the converted amount in SGD with 2 decimals; `rate…` while pending; `no rate` on error; `–` when incomplete |
| Under the value | `<CODE> <original amount>`, 2 decimals, or whole numbers for IDR, JPY, KRW and VND; `???` when the currency is missing, `–` when the amount is missing |
| Error reason | on error only: `No Bank Indonesia rate. Remove it or convert by hand.` |

Each line carries its state (`ok`, `pending`, `error`, `incomplete`) as a data attribute for styling. With no receipts the list is empty and the text `No receipts yet. Each one prints here with its converted amount once it is read.` shows.

#### Rates block
Section header `BI KURS TRANSAKSI · SELL MAX`, a definition list (`rates`), and the note `Highest daily BI Sell rate in the claim month, for every receipt, cross-rated through IDR.`

Which rows appear: for every receipt with a usable claim month and a 3-letter currency, the set {SGD, the receipt's currency, the "Reimburse in" currency}, each for the claim month. A receipt in SGD on a claim reimbursed in SGD adds nothing. Rows are unique per currency and month and sorted with SGD first, then by currency code. With no rows the block shows `Rates appear here once a receipt needs converting.`

Each row has the term `<CODE> <Mon YYYY>`, for example `MYR Oct 2026`, and a value:

| Row | Main text | Small text |
|---|---|---|
| Loading | `reading Bank Indonesia…` | `first lookup of a month: about 10 s` |
| Failed | the error `detail` from `/api/rates` | a `Try again` button, absent when the status was 422 (unsupported currency); the button drops the cached entry and requests the rate again |
| IDR | `base currency` | `10,000 IDR = <10000 / rate(SGD), 4 decimals> SGD` |
| SGD | `<rate, 2 decimals> IDR` | `per 1 SGD · max of <days> days` |
| Any other currency | `<rate, 2 decimals> IDR` | `max of <days> days · 1 <CODE> = <rate / rate(SGD), 4 decimals> SGD` |

`<days>` is the `days` field of `/api/rates`. Numbers use the `en-US` format with thousands separators.

#### Totals

| Element | id | Content |
|---|---|---|
| Total label | `totalCur` | `TOTAL SGD` |
| Total figure | `total` | the sum of the unrounded converted amounts of every receipt in state ok, shown with 2 decimals |
| Table header copy | `sheetTotal` | the same figure, in the table section's header as `TOTAL SGD <figure>` |
| Reimbursed line | `payTotal`, `payLabel`, `payValue` | `REIMBURSED IN <CODE>` and the total in that currency |
| Note | `totalNote` | see below |

- The total is the sum of unrounded values, so it equals the Total cell of the downloaded file, which sums the unrounded row formulas (RCP-4 part A).
- Reimbursed line: hidden when the "Reimburse in" currency is SGD, when there are no receipts, or when no claim month exists. Value = `total * rate(SGD) / rate(payout)` at the claim month, with `rate(IDR) = 1`; 2 decimals, or a whole number for IDR, JPY, KRW and VND; `rate…` while a rate is loading.

Note text, first match wins:

| Situation | Text | Style |
|---|---|---|
| E receipts in state error | `Excludes E receipt(s) without a Bank Indonesia rate.` | error |
| I receipts incomplete | `Excludes I receipt(s) missing a date, currency or amount.` | error |
| P conversions pending | `Waiting for P conversion(s).` | normal |
| Receipts present, K rows not done | `N receipt(s) · K still to check` | normal |
| Receipts present, all done | `N receipt(s) · all checked · ready to download` | normal |
| No receipts | empty | normal |

### Further page behaviour (applies to parts B, C and D)

**Focus after an action**

| Action | Focus moves to |
|---|---|
| Accept on a row | the next row in "Needs a look": its Accept button, or when that button is disabled the row's first field with `aria-invalid="true"`, or else its photo button. With no such row: the "Accept N unflagged" button when it is shown, else the "Receipts" heading |
| "Accept N unflagged" | the "Receipts" heading while any row is still unchecked, else the Download button |
| Remove | the Remove button of the row now at that position, else of the row before it, else the file input |
| Undo | the Remove button of the restored row |
| Close in a detail row | that row's photo button |
| "Keep" in the duplicate box | that row's description field |

**Touched rows**

- A row counts as touched once the user edits one of its fields or ticks or unticks its checkbox.
- A touched row no longer moves up to "Needs a look" when it later gains a flag that does not block; a blocking flag still moves it.

**Reading**

- A receipt that has been read waits until the template lists have loaded before it joins the table.
- When the server answers with an error that carries no `detail`, the queue entry shows `The server could not read this receipt.`
- A file whose name ends in `.pdf` but which the server did not render as a PDF keeps a document icon in the table, and its detail row previews it in an `<object type="application/pdf">` with `aria-label` `Receipt <name>`. Every other receipt previews as an `<img>` with alt text `Receipt photo: <name>`.

**Table summary line** (`sheetMeta`)

- Text: `<N receipts>[ dated <span>].[ Claim month <Month YYYY>, from most of the receipts: the form's Month and the Bank Indonesia rates for every amount.]`
- ` dated <span>` is left out when no receipt has a date. The span names each month once and prints the year for every month when the receipts cover more than one year.
- The claim-month sentence is left out when no claim month can be derived.

**Rate slip**

- In the row of the base currency (the target, SGD) the small text reads `10,000 IDR = <rate to four decimals> SGD` once the SGD rate has loaded and is one blank space until then.

**Labels for assistive technology** (N is the row number, `<name>` the receipt's name)

| Control | `aria-label` |
|---|---|
| photo button | `Photo and remarks, No. N, <name>` |
| date | `Date, No. N` |
| country | `Country of booking, No. N` |
| category | `Category, No. N` |
| currency | `Currency, No. N` |
| amount | `Amount, No. N` |
| remove button | `Remove No. N, <name>` |
| accept button | `<button text>, No. N` |
| checkbox | `Checked, No. N, <name>` |
| queue Retry and Remove | `Retry <file name>`, `Remove <file name>` |

## Acceptance criteria

**Part A: Add the claim header form**

1. On page load (`make run`), Office shows `ID` and "Reimburse in" shows `IDR`. Choosing Office `MY` sets "Reimburse in" to `MYR`; choosing `SG` sets it to `SGD`. After a manual choice of `USD`, choosing Office `ID` sets it to `IDR`.
2. The "Reimburse in" select has the 15 options in the listed order; the Chargeable? select has 4 options, `Not set` first, then the 3 values served by `/api/chargeable-options`.
3. "Which entity" is hidden at load, visible after Chargeable? is set to its third option in the select (the "other entity" value), and hidden again after `Yes to client` or `No`.
4. The Client and Project inputs offer the names served by `/api/lists` as suggestions and accept a typed name that is absent from them, for example `Client B` and `Project B`.
5. The Sign-off status reads `Business Director and Director not set` at load, `Director not set` after `Sam Lee` is typed in Business Director or Leader, and `approvers set` after `Jo Lim` is typed in Director.

**Part B: Build the receipt review table**

6. With the model stubbed to return `{"vendor": "Shop", "date": "2026-10-05", "amount": 12.5, "currency": "MYR", "category": "Meal", "description": "Meals", "country_of_booking": "Malaysia", "remarks": "Lunch at Shop"}`, choosing 3 sample images adds 3 rows numbered `01` to `03`, each with date 2026-10-05, country Malaysia, category Meal, currency MYR, amount `12.50` and "In SGD" `3.94` (`12.5 * 4488.46 / 14257.56`); the line under the heading names `Claim month Oct 2026`.
7. Typing `1.250,00` in an Amount cell of an MYR row shows "In SGD" `393.52`; typing `12,5` shows `3.94`; changing the currency to `IDR` and the amount to `44,000` shows `3.09`; clearing the date of every row shows `–`.
8. Changing a row's category from Meal to Taxi changes its claim description from `Meals` to `Transport`; after the description is typed as `Team dinner`, a change of category leaves `Team dinner` in place.
9. With 3 unchecked converted rows, the button reads `Accept 3 unflagged` and Download is disabled with the label `3 to check`; after a click on the button it disappears, the group hint reads `3 of 3 checked` when the group header shows, and Download is enabled with the label `Download · 3 receipts`.
10. Removing row 2 of 3 renumbers the last row to `02` and shows `Removed No. 2, Shop. Later receipts moved up.` with `Undo`; Undo restores the row at position 2. Choosing 60 files adds 54 to the queue and reports `The claim template holds 54 receipts; 6 files left out.`

**Part C: Flag receipts that need a look**

11. With the model stubbed to return `date`, `amount` and `currency` as `null` and category `Coffee`, the receipt arrives under `Needs a look · 1`, its flag line reads `Date missing · Currency missing · Amount missing · Country not set`, the three fields carry `aria-invalid="true"`, and its Accept button is disabled. After the user enters 2026-10-05, `MYR`, `12.50` and Malaysia, the flag line is empty, the row is still under "Needs a look", Accept is enabled, and one click moves the row to the unflagged group as checked.
12. A receipt read as INR 500.00 dated 2026-10-05 shows `no rate` in "In SGD" and the flag `No Bank Indonesia rate for INR`; its Accept button is disabled and Download is disabled. Removing the receipt, with every other row checked, enables Download.
13. Uploading the same image file twice flags the second row with `Same photo as No. 1` and leaves the first row unflagged; the second row's button reads `Keep both` when the duplicate is its only flag. Two different files read as 2026-10-05, MYR, 12.50 flag the second with `Same date and amount as No. 1`.
14. On a duplicate row, `Not a duplicate, keep both` clears the flag and shows `Kept No. 2 as a separate receipt.`; `Duplicate, remove this one` removes the row and leaves the first receipt in place.
15. A receipt with every field read and no country arrives under "Needs a look" with `Country not set`; `Accept 1 unflagged` never counts it; Accept on the row is enabled and moves it to the unflagged group with the flag text still shown.

**Part D: Print the claim on the rate slip**

16. Office ID, "Reimburse in" IDR, two checked receipts dated 2026-10-05: MYR 55.00 and IDR 44,000. The slip shows the lines `17.31` over `MYR 55.00` and `3.09` over `IDR 44,000`, `TOTAL SGD` `20.40`, `REIMBURSED IN IDR` `290,865`, and the note `2 receipts · all checked · ready to download`.
17. For the same claim the rates block lists three rows in this order: `SGD Oct 2026` with `14,257.56 IDR` and `per 1 SGD · max of 22 days`; `IDR Oct 2026` with `base currency` and `10,000 IDR = 0.7014 SGD`; `MYR Oct 2026` with `4,488.46 IDR` and `max of 22 days · 1 MYR = 0.3148 SGD`.
18. Changing "Reimburse in" to SGD hides the reimbursed line; the `IDR Oct 2026` row stays because one receipt is in IDR. A claim of one SGD receipt reimbursed in SGD shows `Rates appear here once a receipt needs converting.`
19. Adding an INR receipt shows a red line value `no rate` with `No Bank Indonesia rate. Remove it or convert by hand.`, an `INR Oct 2026` row with the server's message and no `Try again`, and the note `Excludes 1 receipt without a Bank Indonesia rate.`; the total stays `20.40`.
20. With the employee `Alex Tan` and office `SG`, the heading reads `CLAIM · OCT 2026` and `ALEX TAN · SG OFFICE`. The table section's header shows the same `TOTAL SGD 20.40` as the slip.

## Out of scope

- Sending the header values and the missing-name check at download (RCP-4 part C).
- Writing the header cells and the sign-off block to the file (RCP-4 part A).
- The header's colours, sticky behaviour and responsive layout (RCP-5).
- The download request (RCP-4 part C).
- Colours, type, column widths, motion and responsive layout (RCP-5).
- Server-side validation of the claim request (RCP-4 part C).
- The red and ink styles of the flag line and invalid fields (RCP-5).
- Reading the rates and the `/api/rates` endpoint (RCP-2 part A).
- The conversion rule (RCP-2 part B) and the table's "In SGD" column (part B).
- The rate table inside the Excel file (RCP-4 part A).
- The slip's paper look, the torn foot, the red total, the sticky position and the line animation (RCP-5).
