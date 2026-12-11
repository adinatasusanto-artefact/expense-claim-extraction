"""Ticket RCP-5: the page in the till-slip design, read from the live DOM of the real page."""
import io
import json
import re

import pytest
from PIL import Image

RED = "rgb(200, 32, 47)"
TOKENS = {"--brand": "#1C1F2A", "--ink": "#1C1F2A", "--ink-hover": "#2E3242", "--paper": "#FCFCFA",
          "--counter": "#E6E8EB", "--red": "#C8202F", "--faded": "#6B7080", "--faded-counter": "#575C6B",
          "--rule": "#D3D6DB", "--rule-strong": "#8A909B", "--perf": "#9EA3AD", "--on-ink": "#FCFCFA",
          "--on-ink-muted": "#B9BDC8"}


def _style_js(selector: str, prop: str, pseudo: str | None = None) -> str:
    return (f"getComputedStyle(document.querySelector({json.dumps(selector)}), {json.dumps(pseudo)})"
            f".getPropertyValue({json.dumps(prop)}).trim()")


def computed(page, selector: str, prop: str, pseudo: str | None = None) -> str:
    """The computed value of `prop` on the first match of `selector`."""
    return page.eval(_style_js(selector, prop, pseudo))


def as_computed(page, prop: str, literal: str) -> str:
    """What Chrome computes for `prop: literal`, so a test compares with the ticket's own literal."""
    return page.eval(f"""(() => {{
        const probe = document.createElement('div');
        probe.style.setProperty({json.dumps(prop)}, {json.dumps(literal)});
        document.body.append(probe);
        const value = getComputedStyle(probe).getPropertyValue({json.dumps(prop)}).trim();
        probe.remove();
        return value;
    }})()""")


def wait_style(page, selector: str, prop: str, value: str) -> None:
    """Waits until a transitioned value arrives; a timeout reports the value that stayed."""
    try:
        page.wait(f"{_style_js(selector, prop)} === {json.dumps(value)}")
    except AssertionError:
        assert computed(page, selector, prop) == value
        raise


TALL = (200, 1000)


def png(colour: str, size: tuple[int, int] = (40, 60)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, format="PNG")
    return out.getvalue()


def add_claim(shop: dict, add_receipts, size: tuple[int, int] = (40, 60)) -> None:
    """The claim of ticket RCP-3: MYR 55.00 and IDR 44,000, both dated 2026-10-05. Its total is 20.40."""
    add_receipts({**shop, "amount": 55.0},
                 {**shop, "vendor": "Taxi Co", "currency": "IDR", "amount": 44000, "category": "Taxi"},
                 data=[png("white", size), png("black", size)])


def box(page, selector: str) -> dict:
    return page.eval(f"""(() => {{
        const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect();
        return {{top: r.top, bottom: r.bottom, left: r.left, right: r.right, width: r.width, height: r.height}};
    }})()""")


def test_the_harness_sets_the_viewport_and_emulates_reduced_motion(page):
    page.set_viewport(1024, 800)
    assert page.eval("[innerWidth, innerHeight]") == [1024, 800]
    page.reduce_motion()
    assert page.eval("matchMedia('(prefers-reduced-motion: reduce)').matches") is True
    page.reduce_motion(False)
    assert page.eval("matchMedia('(prefers-reduced-motion: reduce)').matches") is False


# ---- Colour ----

def test_root_holds_the_13_colour_tokens_and_the_page_is_light(page):
    assert {name: computed(page, ":root", name) for name in TOKENS} == TOKENS
    assert computed(page, ":root", "--ease") == "cubic-bezier(.16, 1, .3, 1)"
    assert computed(page, ":root", "color-scheme") == "light"
    assert computed(page, "body", "background-color") == "rgb(230, 232, 235)"
    assert computed(page, "header", "background-color") == "rgb(28, 31, 42)"


RED_RULES = r"""(() => { const RED = /var\(--red\)|#c8202f|rgb\(200, 32, 47\)/i, found = [];
  const walk = rules => { for (const rule of rules) { if (rule.cssRules) walk(rule.cssRules);
    if (!rule.style || !rule.selectorText) continue;
    if (RED.test(rule.style.cssText.replace(/--red:\s*#C8202F;?/i, ''))) found.push(rule.selectorText); } };
  for (const sheet of document.styleSheets) walk(sheet.cssRules); return found; })()"""
ALLOWED_RED = [r"#total(?![\w-])", r"#totalCur\b", r"#sheetTotal\b", r"#status\.bad\b", r"#totalNote\.bad\b",
               r'\[data-state="error"\]', r"\.line-error\b", r'\.flags\[data-kind="block"\]', r'\[aria-invalid="true"\]']


def test_red_appears_only_in_rules_for_the_total_errors_invalid_fields_and_the_excluded_note(page):
    found = page.eval(RED_RULES)
    assert found
    for part in (p for selectors in found for p in selectors.split(",")):
        assert any(re.search(allowed, part) for allowed in ALLOWED_RED), part


def test_secondary_text_is_faded_on_paper_and_faded_counter_on_the_counter_and_errors_are_red(
        page, model, shop, add_receipts):
    assert computed(page, "#status", "color") == "rgb(87, 92, 107)"
    assert computed(page, ".slip-note", "color") == "rgb(107, 112, 128)"
    assert computed(page, "#total", "color") == RED
    assert computed(page, "#totalCur", "color") == RED
    add_receipts({**shop, "vendor": "Bazaar", "currency": "INR", "amount": 500.0, "country_of_booking": "India"})
    page.expect_text("#totalNote", "Excludes 1 receipt without a Bank Indonesia rate.")
    assert page.attr("#totalNote", "class") == "bad"
    assert computed(page, "#totalNote", "color") == RED
    assert computed(page, "#lines li .line-error", "color") == RED
    model.fail("Synthetic failure.")
    page.set_files("#files", [("unreadable.png", "image/png", b"synthetic unreadable receipt")])
    page.wait("document.querySelector('#status').className === 'bad'")
    assert computed(page, "#status", "color") == RED


# ---- Type ----

FACES = ["400 15px Roboto", "500 15px Roboto", "700 15px Roboto",
         '400 13px "Roboto Mono"', '500 13px "Roboto Mono"', '700 40px "Roboto Mono"']
UI_STACK = 'Roboto, system-ui, -apple-system, "Segoe UI", sans-serif'
MONO_STACK = '"Roboto Mono", ui-monospace, Menlo, monospace'


def test_roboto_and_roboto_mono_load_from_the_page_itself(page):
    counts = page.eval(f"Promise.all({json.dumps(FACES)}.map(f => document.fonts.load(f).then(faces => faces.length)))")
    assert all(count >= 1 for count in counts), counts
    assert page.blocked() == []


TABULAR = {"font-variant-numeric": "tabular-nums"}


@pytest.mark.parametrize("selector, size, weight, family, extra", [
    ("#total", "40px", "700", "mono", {"line-height": "40px", **TABULAR}),
    ("#sheetTotal", "22px", "700", "mono", TABULAR),
    ("#emptyState h2", "20px", "500", "ui", {}),
    ("h1", "19px", "500", "ui", {"letter-spacing": "0.19px"}),
    (".drop strong", "16px", "500", "ui", {}),
    ("#claimPanel summary", "16px", "500", "ui", {}),
    ("body", "15px", "400", "ui", {"line-height": "22.5px"}),
    ("#status", "14px", "400", "ui", {"line-height": "21px"}),
    ("#sheet thead th", "12px", "400", "ui", {}),
    ("header label.field", "13px", "400", "ui", {}),
    ("#slipMonth", "15px", "700", "mono", {"letter-spacing": "1.2px", "text-align": "center"}),
    ("#slipWho", "12px", "400", "mono", {"letter-spacing": "0.72px"}),
    ("aside h3", "12px", "500", "mono", {"letter-spacing": "1.44px", "text-align": "center"}),
    ("#lines li", "13px", "400", "mono", {"line-height": "19.5px"}),
    ("#linesEmpty", None, None, "ui", {}),
    ("td.sgd", "15px", "500", "mono", {"text-align": "right"}),
    ('[aria-label="Amount, No. 1"]', None, None, "mono", TABULAR),
    ("#project_code", None, None, "mono", {}),
])
def test_type_roles_follow_the_ticket(page, shop, add_receipts, selector, size, weight, family, extra):
    add_receipts(shop)
    stack = as_computed(page, "font-family", UI_STACK if family == "ui" else MONO_STACK)
    expected = {"font-family": stack, **extra}
    if size:
        expected.update({"font-size": size, "font-weight": weight})
    assert {prop: computed(page, selector, prop) for prop in expected} == expected


# ---- Layout ----

def test_from_1280px_the_page_has_two_columns_and_a_slip_of_320_to_380px(page, shop, add_receipts):
    page.set_viewport(1440, 900)
    add_claim(shop, add_receipts)
    page.expect_text("#total", "20.40")
    work, slip = box(page, "main"), box(page, "aside")
    assert slip["left"] >= work["right"] and slip["top"] == work["top"]
    assert 320 <= slip["width"] <= 380
    assert not page.visible("#sheetTotal")


def test_up_to_1279px_the_slip_sits_below_the_table_and_the_header_scrolls_away(page, shop, add_receipts):
    page.set_viewport(1024, 800)
    add_claim(shop, add_receipts, size=TALL)
    page.click('[aria-label^="Photo and remarks, No. 1"]')
    slip = box(page, "aside")
    assert slip["top"] >= box(page, "#sheet")["bottom"] and slip["width"] <= 560
    assert page.eval("document.documentElement.scrollWidth <= innerWidth")
    assert page.visible("#sheetTotal")
    page.expect_text("#sheetTotal", "TOTAL SGD 20.40")
    assert [computed(page, "#sheetTotal", p) for p in ("font-size", "font-weight")] == ["22px", "700"]
    assert computed(page, "#sheetTotal", "font-family").startswith('"Roboto Mono"')
    page.eval("window.scrollTo(0, 400)")
    assert page.eval("scrollY") == 400
    assert computed(page, "header", "position") == "static"
    assert box(page, "header")["bottom"] <= 0



def test_from_1280px_the_table_fits_its_column_and_never_runs_under_the_slip(page, shop, add_receipts):
    add_receipts(shop, {**shop, "vendor": "Bazaar", "currency": "INR", "amount": 500.0, "country_of_booking": "India"})
    page.expect_text('#rows tr.receipt[data-no="2"] .flags', "No Bank Indonesia rate for INR")
    table, slip = box(page, "#sheet table"), box(page, "aside")
    assert table["right"] <= box(page, "#sheet")["right"] and table["right"] <= slip["left"]


def test_table_columns_follow_the_ticket(page, shop, add_receipts):
    page.set_viewport(1440, 900)
    add_receipts(shop)
    assert computed(page, "#sheet table", "table-layout") == "fixed"
    widths = page.eval("[...document.querySelectorAll('#sheet thead th')].map(th => th.getBoundingClientRect().width)")
    for width, expected in zip(widths, [36, 46, 128, 120, None, 60, 92, 88, 120]):
        if expected is not None:
            assert width == pytest.approx(expected, abs=0.5), widths


PANEL_SHADOW = "0 1px 2px rgb(28 31 42 / .08), 0 6px 20px rgb(28 31 42 / .06)"
SLIP_SHADOW = "drop-shadow(0 2px 2px rgb(28 31 42 / .10)) drop-shadow(0 12px 22px rgb(28 31 42 / .10))"


def test_panels_rest_on_the_counter_the_band_is_flat_and_only_the_slip_floats(page):
    shadow = as_computed(page, "box-shadow", PANEL_SHADOW)
    for panel in ("#claimPanel", "#emptyState", "#sheet"):
        assert (computed(page, panel, "box-shadow"), computed(page, panel, "border-radius")) == (shadow, "8px"), panel
    assert computed(page, "aside", "filter") == as_computed(page, "filter", SLIP_SHADOW)
    assert computed(page, ".slip-paper", "border-radius") == "0px"
    assert computed(page, ".slip-paper", "padding") == "26px 24px 44px"
    assert computed(page, ".slip-paper", "mask-image") != "none"
    assert computed(page, "header", "box-shadow") == "none" and computed(page, ".drop", "box-shadow") == "none"
    assert [computed(page, "header .head-row", p) for p in ("height", "padding")] == ["64px", "10px 32px"]
    assert computed(page, "header fieldset", "border-top") == as_computed(
        page, "border-top", "1px solid rgb(255 255 255 / .14)")



def bar_h(page) -> float:
    return float(computed(page, ":root", "--bar-h").removesuffix("px"))


def open_details(page, *numbers: int) -> None:
    for no in numbers:
        page.click(f'[aria-label^="Photo and remarks, No. {no}"]')


def test_at_1440_the_band_and_the_slip_stay_in_view_after_a_600px_scroll(page, shop, add_receipts):
    page.set_viewport(1440, 900)
    add_claim(shop, add_receipts, size=TALL)
    page.expect_text("#total", "20.40")
    open_details(page, 1, 2)
    page.eval("window.scrollTo(0, 600)")
    assert page.eval("scrollY") == 600
    band, slip, th = box(page, "header"), box(page, "aside"), box(page, "#sheet thead th")
    assert computed(page, "header", "position") == "sticky" and band["top"] == 0
    assert bar_h(page) == pytest.approx(band["height"]) and bar_h(page) <= 132
    assert slip["top"] == pytest.approx(bar_h(page) + 28, abs=0.5) and slip["bottom"] <= 900
    assert th["top"] == pytest.approx(bar_h(page), abs=0.5)
    assert 320 <= slip["width"] <= 380 and slip["left"] >= box(page, "main")["right"]
    assert [computed(page, "#total", p) for p in ("font-size", "font-weight", "color")] == ["40px", "700", RED]
    assert computed(page, "#total", "font-family").startswith('"Roboto Mono"')


def test_a_band_taller_than_132px_stops_sticking_and_bar_h_becomes_0px(page):
    page.set_viewport(1440, 900)
    page.eval("document.querySelector('header fieldset').style.paddingBottom = '60px'")
    wait_style(page, "header", "position", "static")
    assert computed(page, ":root", "--bar-h") == "0px"
    page.eval("document.querySelector('header fieldset').style.paddingBottom = ''")
    wait_style(page, "header", "position", "sticky")
    assert bar_h(page) == pytest.approx(box(page, "header")["height"])


def test_a_focused_cell_under_the_sticky_column_header_scrolls_clear_of_it(page, shop, add_receipts):
    page.set_viewport(1440, 900)
    add_claim(shop, add_receipts, size=TALL)
    open_details(page, 1, 2)
    amount = '[aria-label="Amount, No. 1"]'
    target = page.eval(f"Math.round(scrollY + {json.dumps(box(page, amount)['top'])} - {bar_h(page)} - 10)")
    page.eval(f"document.activeElement.blur(); window.scrollTo(0, {target})")
    assert page.eval("scrollY") == target
    assert box(page, amount)["top"] < box(page, "#sheet thead th")["bottom"]
    page.eval(f"document.querySelector({json.dumps(amount)}).focus()")
    assert box(page, amount)["top"] >= box(page, "#sheet thead th")["bottom"] - 0.5


def test_from_1280px_the_slip_is_capped_and_only_its_lines_and_rates_scroll(page, shop, add_receipts):
    page.set_viewport(1440, 900)
    add_receipts(*({**shop, "amount": 10.0 + n} for n in range(10)))
    page.wait("document.querySelectorAll('#lines li').length === 10")
    scroll = page.eval("""(() => { const s = document.querySelector('.slip-scroll');
        return {scrollHeight: s.scrollHeight, clientHeight: s.clientHeight}; })()""")
    assert scroll["scrollHeight"] > scroll["clientHeight"] >= 96
    assert computed(page, ".slip-scroll", "overflow-y") == "auto"
    slip = box(page, "aside")
    for part in ("#slipMonth", "#total", "#totalNote"):
        inner = box(page, part)
        assert slip["top"] <= inner["top"] and inner["bottom"] <= slip["bottom"], part
    assert slip["bottom"] <= 900


def content_box(page, selector: str) -> dict:
    """The element's box without its left and right padding."""
    outer = box(page, selector)
    left, right = (float(computed(page, selector, f"padding-{side}").removesuffix("px")) for side in ("left", "right"))
    return {"left": outer["left"] + left, "right": outer["right"] - right, "padding": (left, right)}


def test_up_to_860px_the_table_scrolls_in_its_panel_and_a_detail_row_stacks(page, shop, add_receipts):
    page.set_viewport(800, 800)
    add_claim(shop, add_receipts)
    assert computed(page, "#sheet", "overflow-x") == "auto"
    assert box(page, "#sheet table")["width"] >= 860
    assert page.eval("(s => s.scrollWidth > s.clientWidth)(document.querySelector('#sheet'))")
    assert page.eval("document.documentElement.scrollWidth <= innerWidth")
    open_details(page, 1)
    photo, fields = box(page, ".detail-photo"), box(page, ".detail-fields")
    assert photo["bottom"] <= fields["top"] and photo["width"] <= 420
    page.click("#claimPanel summary")
    tops = page.eval("[...document.querySelectorAll('#claimPanel label.field')].map(l => l.getBoundingClientRect().top)")
    assert tops[0] == tops[1] and tops[2] > tops[0]



@pytest.mark.parametrize("width", [1024, 1280, 1440])
def test_download_stays_at_the_right_of_the_band_when_its_row_wraps(page, shop, add_receipts, width):
    page.set_viewport(width, 800)
    add_claim(shop, add_receipts)
    page.expect_text("#downloadLabel", "2 to check")
    row = content_box(page, "header > .head-row")
    assert box(page, "#downloadBtn")["right"] == pytest.approx(row["right"], abs=1)

def test_up_to_560px_download_spans_the_header_and_the_page_fits(page, shop, add_receipts):
    page.set_viewport(480, 800)
    page.fill("#employee_name", "Test Person With A Very Long Synthetic Name")
    add_claim(shop, add_receipts)
    page.expect_text("#total", "20.40")
    row = content_box(page, "header > .head-row")
    assert row["padding"] == (16, 16)
    button = box(page, "#downloadBtn")
    assert button["left"] == pytest.approx(row["left"], abs=1) and button["right"] == pytest.approx(row["right"], abs=1)
    assert box(page, "main")["left"] == 16
    assert page.eval("document.documentElement.scrollWidth") <= 480
    label, field = box(page, 'header label[for="employee_name"]'), box(page, "#employee_name")
    assert label["left"] == pytest.approx(row["left"], abs=1) and label["right"] == pytest.approx(row["right"], abs=1)
    assert field["left"] > label["left"]
    page.click("#claimPanel summary")
    lefts = page.eval("[...document.querySelectorAll('#claimPanel label.field')].map(l => l.getBoundingClientRect().left)")
    assert len(set(lefts)) == 1
    assert box(page, "#chooseBtn")["top"] >= box(page, "#drop span")["bottom"]
    assert computed(page, "#total", "font-size") == "40px"
    one_line = """(e => { const range = document.createRange(); range.selectNodeContents(e);
        return new Set([...range.getClientRects()].map(r => Math.round(r.top))).size; })"""
    assert page.eval(f"{one_line}(document.getElementById('sheetTotal'))") == 1


# ---- Controls ----

PAPER_RGB, INK_RGB, ON_INK_MUTED_RGB = "rgb(252, 252, 250)", "rgb(28, 31, 42)", "rgb(185, 189, 200)"


def test_buttons_follow_the_ink_paper_and_ghost_styles(page, shop, add_receipts):
    choose = {p: computed(page, "#chooseBtn", p) for p in (
        "height", "padding", "border-radius", "font-weight", "font-size", "background-color", "color")}
    assert choose == {"height": "40px", "padding": "0px 18px", "border-radius": "6px", "font-weight": "500",
                      "font-size": "14px", "background-color": INK_RGB, "color": PAPER_RGB}
    assert "0.15s" in computed(page, "#chooseBtn", "transition-duration")
    assert computed(page, "#downloadBtn", "background-color") == as_computed(
        page, "background-color", "rgb(255 255 255 / .16)")
    assert computed(page, "#downloadBtn", "color") == ON_INK_MUTED_RGB
    add_receipts({**shop, "country_of_booking": None}, {**shop, "amount": 20.0})
    accept = '[aria-label="Accept, No. 1"]'
    assert [computed(page, accept, p) for p in ("height", "padding", "font-size")] == ["32px", "0px 10px", "13px"]
    page.click("#acceptAllBtn")
    page.click(accept)
    wait_style(page, "#downloadBtn", "background-color", PAPER_RGB)
    wait_style(page, "#downloadBtn", "color", INK_RGB)
    open_details(page, 1)
    close = "tr.detail .detail-fields > button"
    assert page.text(close) == "Close"
    assert computed(page, close, "background-color") == "rgba(0, 0, 0, 0)"
    assert computed(page, close, "border") == "1px solid rgb(138, 144, 155)"
    page.eval("document.getElementById('downloadBtn').setAttribute('aria-busy', 'true')")
    assert computed(page, "#downloadBtn", "cursor") == "progress"
    page.eval("document.getElementById('chooseBtn').disabled = true")
    assert computed(page, "#chooseBtn", "opacity") == "0.45"


def test_fields_have_an_underline_that_turns_ink_on_focus_and_red_when_invalid(page, shop, add_receipts):
    page.click("#claimPanel summary")
    field = "#validated_by"
    assert [computed(page, field, p) for p in ("border-top-style", "padding", "font-size")] == [
        "none", "10px 0px 8px", "15px"]
    assert computed(page, field, "box-shadow") == as_computed(page, "box-shadow", "inset 0 -1px 0 #D3D6DB")
    page.eval(f"document.querySelector('{field}').focus()")
    wait_style(page, field, "box-shadow", as_computed(page, "box-shadow", "inset 0 -2px 0 #1C1F2A"))
    assert [computed(page, "#claimPanel label.field", p) for p in ("font-size", "color")] == [
        "12px", "rgb(107, 112, 128)"]
    add_receipts(shop)
    open_details(page, 1)
    page.fill('[aria-label="Claim description, No. 1"]', "  ")
    wait_style(page, '[aria-label="Claim description, No. 1"]', "box-shadow",
               as_computed(page, "box-shadow", "inset 0 -2px 0 #C8202F"))
    header_field = {p: computed(page, "#employee_name", p) for p in (
        "height", "border-radius", "border-top-color", "background-color", "color")}
    assert header_field == {"height": "34px", "border-radius": "6px",
                            "border-top-color": as_computed(page, "border-top-color", "rgb(255 255 255 / .2)"),
                            "background-color": as_computed(page, "background-color", "rgb(255 255 255 / .08)"),
                            "color": PAPER_RGB}
    assert computed(page, "#office", "appearance") == "none"
    assert computed(page, "#office", "background-image") != "none"


def test_the_drop_zone_status_line_sign_off_and_empty_state_carry_their_states(page, model, shop):
    drop = {p: computed(page, ".drop", p) for p in ("border", "border-radius", "min-height", "padding")}
    assert drop == {"border": as_computed(page, "border", "1.5px dashed #8A909B"), "border-radius": "8px",
                    "min-height": "76px", "padding": "14px 22px"}
    fire = "document.getElementById('drop').dispatchEvent(new Event('{}', {{bubbles: true, cancelable: true}}))"
    page.eval(fire.format("dragover"))
    wait_style(page, ".drop", "border-top-color", INK_RGB)
    wait_style(page, ".drop", "background-color", "rgb(255, 255, 255)")
    page.eval(fire.format("dragleave"))
    page.eval("document.getElementById('chooseBtn').focus()")
    assert [computed(page, ".drop", p) for p in ("outline", "outline-offset")] == [
        as_computed(page, "outline", "2px solid #1C1F2A"), "2px"]
    assert computed(page, "#claimPanel summary", "rotate", "::after") == "none"
    page.click("#claimPanel summary")
    page.wait("getComputedStyle(document.querySelector('#claimPanel summary'), '::after').rotate === '180deg'")
    assert computed(page, "#emptyState", "padding") == "36px 40px"
    assert computed(page, "#emptyState h2", "color") == INK_RGB
    assert computed(page, "#emptyState p", "color") == "rgb(107, 112, 128)"
    model.reply(shop)
    page.hold(r"/api/extract$")
    page.set_files("#files", [("held.png", "image/png", png("white"))])
    page.wait("document.querySelector('#status progress') !== null")
    sweep = {p: computed(page, "#status progress", p) for p in (
        "width", "height", "animation-name", "animation-duration", "animation-iteration-count")}
    assert sweep == {"width": "120px", "height": "3px", "animation-name": "progress-sweep",
                     "animation-duration": "1.1s", "animation-iteration-count": "infinite"}
    page.release(r"/api/extract$")


# ---- Table ----

def test_an_invalid_amount_shows_a_red_underline_and_a_focused_cell_an_ink_border(page, shop, add_receipts):
    add_receipts({**shop, "amount": None}, {**shop, "amount": 20.0})
    first, second = '[aria-label="Amount, No. 1"]', '[aria-label="Amount, No. 2"]'
    assert page.attr(first, "aria-invalid") == "true"
    wait_style(page, first, "box-shadow", as_computed(page, "box-shadow", "inset 0 -2px 0 #C8202F"))
    page.eval(f"document.querySelector({json.dumps(second)}).focus()")
    wait_style(page, second, "border-top-color", INK_RGB)
    wait_style(page, second, "box-shadow", as_computed(page, "box-shadow", "0 0 0 1px #1C1F2A"))


def test_a_focused_invalid_cell_shows_its_ink_ring_and_its_red_underline(page, shop, add_receipts):
    add_receipts({**shop, "amount": None})
    cell = '[aria-label="Amount, No. 1"]'
    page.eval(f"document.querySelector({json.dumps(cell)}).focus()")
    wait_style(page, cell, "box-shadow", as_computed(page, "box-shadow", "0 0 0 1px #1C1F2A, inset 0 -2px 0 #C8202F"))
    assert [computed(page, cell, p) for p in ("height", "border-radius")] == ["34px", "4px"]


def test_the_converted_cell_is_dotted_while_its_rate_loads_and_red_without_one(page, shop, add_receipts):
    page.hold(r"/api/rates\?")
    add_receipts(shop)
    sgd = 'tr.receipt[data-no="1"] td.sgd'
    assert page.attr(sgd, "data-state") == "pending"
    assert [computed(page, sgd, p) for p in ("text-decoration-line", "text-decoration-style")] == ["underline", "dotted"]
    page.release(r"/api/rates\?")
    page.wait(f"document.querySelector({json.dumps(sgd)}).dataset.state === 'ok'")
    assert computed(page, sgd, "text-decoration-line") == "none"
    add_receipts({**shop, "vendor": "Bazaar", "currency": "INR", "amount": 500.0, "country_of_booking": "India"})
    inr = 'tr.receipt[data-no="2"] td.sgd'
    page.wait(f"document.querySelector({json.dumps(inr)}).dataset.state === 'error'")
    assert computed(page, inr, "color") == RED


def test_table_header_and_group_rows_follow_the_ticket(page, shop, add_receipts):
    page.set_viewport(1440, 900)
    add_receipts({**shop, "country_of_booking": None}, {**shop, "amount": 20.0})
    page.wait("document.querySelector('tr.group-head[data-group=\"ok\"]') !== null")
    assert [computed(page, "#sheet thead th", p) for p in ("height", "border-bottom-color")] == [
        "36px", "rgb(138, 144, 155)"]
    assert computed(page, 'tr.group-head[data-group="ok"] th', "border-top") == as_computed(
        page, "border-top", "1.5px dashed #9EA3AD")
    assert [computed(page, ".group-hint", p) for p in ("font-size", "color")] == ["13px", "rgb(107, 112, 128)"]


def test_flags_checked_cell_and_thumbnails_follow_the_ticket(page, shop, add_receipts):
    add_receipts(shop, shop)
    flags = 'tr.receipt[data-no="2"] .flags'
    page.expect_text(flags, "Same date and amount as No. 1")
    assert [computed(page, flags, p) for p in ("font-size", "font-weight", "color")] == ["12px", "500", INK_RGB]
    keep, remove = box(page, '[aria-label="Keep both, No. 2"]'), box(page, '[aria-label="Remove No. 2, Shop"]')
    check = box(page, 'tr.receipt[data-no="2"] td.check')
    assert keep["right"] <= remove["left"] and remove["right"] <= check["right"]
    assert (remove["width"], remove["height"]) == (28, 28)
    assert computed(page, '[aria-label="Remove No. 2, Shop"]', "border-radius") == "4px"
    assert page.eval("document.querySelector('[aria-label=\"Remove No. 2, Shop\"]').textContent") == "Remove"
    tick = box(page, '[aria-label^="Checked, No. 1"]')
    assert (tick["width"], tick["height"]) == (18, 18)
    photo = 'tr.receipt[data-no="1"] .photo'
    assert (box(page, photo)["width"], box(page, photo)["height"]) == (34, 44)
    page.click(photo)
    wait_style(page, photo, "box-shadow", as_computed(page, "box-shadow", "0 0 0 2px #1C1F2A"))
    add_receipts({**shop, "amount": None, "date": "2026-10-06"})
    page.wait("document.querySelector('tr.receipt[data-no=\"3\"] .flags').dataset.kind === 'block'")
    assert computed(page, 'tr.receipt[data-no="3"] .flags', "color") == RED
    add_receipts({**shop, "date": "2026-10-07"}, data=[b"not a pdf"], names=["scan.pdf"])
    icon = box(page, 'tr.receipt[data-no="4"] .photo .doc-icon')
    assert (icon["width"], icon["height"]) == (34, 44)


def test_a_detail_row_shows_the_photo_well_beside_the_fields(page, shop, add_receipts):
    page.set_viewport(1440, 900)
    add_receipts(shop, data=[png("white", TALL)])
    open_details(page, 1)
    assert computed(page, "tr.detail td", "background-color") == as_computed(
        page, "background-color", "rgb(28 31 42 / .03)")
    well = {p: computed(page, ".detail-photo", p) for p in (
        "background-color", "max-height", "overflow-y", "border-radius")}
    assert well == {"background-color": "rgb(230, 232, 235)", "max-height": "560px", "overflow-y": "auto",
                    "border-radius": "4px"}
    photo, fields = box(page, ".detail-photo"), box(page, ".detail-fields")
    assert photo["right"] <= fields["left"]
    assert box(page, "tr.detail .detail-fields > button")["right"] == pytest.approx(fields["right"], abs=0.5)


# ---- Slip ----

RATES = r"/api/rates\?"
FADED_RGB = "rgb(107, 112, 128)"


def test_slip_lines_show_pending_ok_and_error_states(page, shop, add_receipts):
    page.hold(RATES)
    add_receipts(shop, data=[png("white")])
    value = "#lines li:nth-child(1) .line-value"
    assert page.attr("#lines li:nth-child(1)", "data-state") == "pending"
    assert [computed(page, value, p) for p in ("color", "text-decoration-style", "text-decoration-thickness")] == [
        FADED_RGB, "dotted", "1.5px"]
    page.release(RATES)
    page.expect_text(value, "3.94")
    assert [computed(page, value, p) for p in ("color", "text-decoration-line")] == [INK_RGB, "none"]
    add_receipts({**shop, "vendor": "Bazaar", "currency": "INR", "amount": 500.0, "country_of_booking": "India"})
    page.expect_text("#lines li:nth-child(2) .line-value", "no rate")
    assert computed(page, "#lines li:nth-child(2) .line-value", "color") == RED
    assert computed(page, "#lines li:nth-child(2) .line-error", "color") == RED
    assert computed(page, "#lines li", "display") == "grid"
    assert box(page, "#lines li .line-no")["width"] == 22
    assert computed(page, "#lines li .line-no", "color") == FADED_RGB
    picture = box(page, "#lines li:nth-child(1) img")
    assert (picture["width"], picture["height"]) == (30, 38)
    assert [computed(page, "#lines li:nth-child(1) img", p) for p in ("border-radius", "object-fit")] == ["2px", "cover"]
    add_receipts({**shop, "date": "2026-10-07"}, data=[b"not a pdf"], names=["scan.pdf"])
    icon = box(page, "#lines li:nth-child(3) .doc-icon")
    assert (icon["width"], icon["height"]) == (30, 38)


def test_rates_rows_are_dotted_while_loading_and_red_with_an_underlined_try_again(
        page, shop, add_receipts, bank_indonesia):
    bank_indonesia.fail("MYR")
    page.hold(RATES)
    add_receipts(shop)
    myr = "#rates dt:nth-of-type(3)"
    page.expect_text(myr, "MYR Oct 2026")
    # SGD and MYR wait for Bank Indonesia; IDR, the base currency, needs no rate.
    assert page.eval("[...document.querySelectorAll('#rates > *')].map(n => n.dataset.state)") == [
        "pending", "pending", "ok", "ok", "pending", "pending"]
    assert computed(page, "#rates dd:nth-of-type(3) .rate-main", "text-decoration-style") == "dotted"
    page.release(RATES)
    page.wait("document.querySelector('#rates dd:nth-of-type(3)').dataset.state === 'error'")
    assert page.attr(myr, "data-state") == "error"
    assert computed(page, "#rates dd:nth-of-type(3) .rate-main", "color") == RED
    assert computed(page, "#rates dd:nth-of-type(3) button", "text-decoration-line") == "underline"
    assert page.attr("#rates dd:nth-of-type(1)", "data-state") == "ok"
    lines_of_terms = """[...document.querySelectorAll('#rates dt')].map(dt => {
        const range = document.createRange(); range.selectNodeContents(dt);
        return new Set([...range.getClientRects()].map(r => Math.round(r.top))).size; })"""
    assert page.eval(lines_of_terms) == [1, 1, 1]
    bank_indonesia.heal("MYR")
    page.click("#rates dd:nth-of-type(3) button")
    page.wait("document.querySelector('#rates dd:nth-of-type(3)').dataset.state === 'ok'")


def test_the_slip_closes_with_a_double_rule_and_the_red_total(page, shop, add_receipts):
    add_claim(shop, add_receipts)
    page.expect_text("#total", "20.40")
    assert computed(page, "p.total-line:not(#payTotal)", "border-top") == "3px double rgb(28, 31, 42)"
    size = float(computed(page, "#totalCur", "font-size").removesuffix("px"))
    assert computed(page, "#totalCur", "font-weight") == "700"
    assert computed(page, "#totalCur", "font-family").startswith('"Roboto Mono"')
    assert float(computed(page, "#totalCur", "letter-spacing").removesuffix("px")) == pytest.approx(0.06 * size)
    assert computed(page, "#totalCur", "color") == RED
    assert computed(page, "#totalNote", "text-align") == "center"
    perforation = as_computed(page, "border-top", "1.5px dashed #9EA3AD")
    assert computed(page, ".slip-scroll", "border-top") == perforation
    assert computed(page, "aside h3", "border-top") == perforation


def test_the_reimbursed_line_is_ink_and_dotted_while_its_rate_loads(page, shop, add_receipts):
    add_claim(shop, add_receipts)
    page.wait("document.getElementById('payTotal').dataset.state === 'ok'")
    assert [computed(page, "#payLabel", p) for p in ("font-size", "font-weight", "color")] == ["13px", "500", INK_RGB]
    assert computed(page, "#payLabel", "font-family").startswith('"Roboto Mono"')
    assert [computed(page, "#payValue", p) for p in ("font-size", "color")] == ["15px", INK_RGB]
    page.hold(RATES)
    page.select("#payout_currency", "USD")
    assert page.attr("#payTotal", "data-state") == "pending"
    assert computed(page, "#payValue", "text-decoration-style") == "dotted"
    page.release(RATES)
    page.wait("document.getElementById('payTotal').dataset.state === 'error'")
    assert computed(page, "#payValue", "color") == INK_RGB


# ---- Motion ----

WATCH = """(() => { window.joined = []; new MutationObserver(records => { for (const r of records)
  for (const n of r.addedNodes) if (n.nodeType === 1 && n.matches('#rows > tr.receipt, #lines > li')) {
    const s = getComputedStyle(n); joined.push([n.tagName, s.animationName, s.animationDuration]); } })
  .observe(document.body, {childList: true, subtree: true}); return 0; })()"""


def test_a_new_receipt_feeds_its_slip_line_and_fades_in_its_row(page, shop, add_receipts):
    page.eval(WATCH)
    add_receipts(shop)
    joined = page.eval("joined")
    assert next(entry for entry in joined if entry[0] == "TR") == ["TR", "row-join", "0.6s"]
    assert next(entry for entry in joined if entry[0] == "LI") == ["LI", "line-feed", "0.46s"]


def test_with_reduced_motion_a_new_line_and_row_appear_without_animation(page, model, shop, add_receipts):
    page.reduce_motion()
    page.eval(WATCH)
    add_claim(shop, add_receipts)
    joined = page.eval("joined")
    assert joined and all(entry[1] == "none" for entry in joined), joined
    page.click("#acceptAllBtn")
    page.expect_text("#downloadLabel", "Download · 2 receipts")
    page.expect("#downloadBtn", "enabled")
    model.reply(shop)
    page.hold(r"/api/extract$")
    page.set_files("#files", [("held.png", "image/png", png("gray"))])
    page.wait("document.querySelector('#status progress') !== null")
    assert computed(page, "#status progress", "animation-name") == "none"
    page.release(r"/api/extract$")


def test_a_reorder_does_not_replay_the_row_fade_or_the_line_feed(page, shop, add_receipts):
    add_receipts({**shop, "country_of_booking": None}, {**shop, "amount": 20.0})
    page.wait("!document.querySelector('[data-new]')")
    page.eval(WATCH)
    page.click('[aria-label="Accept, No. 1"]')
    page.click('[aria-label="Remove No. 2, Shop"]')
    joined = page.eval("joined")
    assert joined and all(entry[1] == "none" for entry in joined), joined


def test_a_new_line_scrolls_into_view_inside_the_slip_and_the_window_stays_put(page, shop, add_receipts):
    page.set_viewport(1440, 900)
    add_receipts(*({**shop, "amount": 10.0 + n} for n in range(10)))
    page.wait("!document.querySelector('#lines [data-new]')")
    assert page.eval("(s => s.scrollHeight > s.clientHeight)(document.querySelector('.slip-scroll'))")
    line, scroll = box(page, "#lines li:last-child"), box(page, ".slip-scroll")
    assert line["top"] >= scroll["top"] - 0.5 and line["bottom"] <= scroll["bottom"] + 0.5
    assert page.eval("scrollY") == 0
