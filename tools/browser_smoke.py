"""Exercise the generated board in offline Chromium; no server or external assets."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

from lorevise.audit import audit
from lorevise.catalog import Catalog
from lorevise.cli import board, render_board
from lorevise.model import Decision, Finding, Link, Observation, Record
from lorevise.parse import parse_note, under
from lorevise.proposal import draft

ROOT = Path(__file__).resolve().parents[1]
DESKTOP_WINDOWS = (
    (720, 900),
    (800, 600),
    (960, 720),
    (1024, 768),
    (1120, 720),
    (1280, 720),
    (1366, 768),
    (1440, 900),
    (1920, 1080),
    (2560, 1440),
)


def navigate(page: Page, index: int) -> None:
    item = page.locator("#nav button").nth(index)
    item.click()
    expect(item).to_have_attribute("aria-current", "page")
    expect(item.locator(".liquid")).to_be_visible()
    expect(page.locator("#directory button").nth(index)).to_have_attribute("aria-current", "page")
    expect(page.locator("#menu")).not_to_be_visible()


def check_dock(page: Page) -> None:
    page.emulate_media(reduced_motion="no-preference")
    buttons = page.locator("#nav button")
    expect(buttons).to_have_count(7)
    expect(buttons.first).to_have_accessible_name("Architecture constraints")
    buttons.nth(2).hover()
    expect(buttons.nth(2).locator(".dock-label")).to_be_visible()
    page.wait_for_function("""() => {
        const sizes = [...document.querySelectorAll('#nav svg')].map(icon => icon.getBoundingClientRect().width);
        return sizes[2] > sizes[1] && sizes[2] > sizes[3] && sizes[1] > sizes[0] && sizes[3] > sizes[4];
    }""")
    assert page.locator("#nav").evaluate("""nav => {
        const drop = nav.querySelector('.liquid');
        const start = drop.getBoundingClientRect();
        nav.children[5].click();
        const [motion] = drop.getAnimations();
        motion.pause();
        motion.currentTime = motion.effect.getTiming().duration * 0.25;
        const middle = drop.getBoundingClientRect();
        const destination = nav.children[5].getBoundingClientRect();
        nav.children[1].click();
        const resumed = drop.getBoundingClientRect();
        return middle.top > start.top && middle.top < destination.top && middle.height > start.height &&
            Math.abs(resumed.top - middle.top) < 1 && Math.abs(resumed.height - middle.height) < 1;
    }""")
    page.emulate_media(reduced_motion="reduce")
    buttons.last.hover()
    buttons.nth(1).focus()
    selected = page.locator("#detailId").inner_text()
    page.keyboard.press("ArrowDown")
    expect(page.locator("#detailId")).to_have_text(selected)
    expect(buttons.nth(2)).to_be_focused()
    expect(buttons.nth(2).locator(".dock-label")).to_be_visible()
    expect(page.locator(".dock-label:visible")).to_have_count(1)
    expect(buttons.nth(1)).to_have_attribute("aria-current", "page")
    page.keyboard.press("End")
    expect(buttons.last).to_be_focused()
    page.keyboard.press("ArrowDown")
    expect(buttons.first).to_be_focused()
    page.keyboard.press("ArrowUp")
    page.keyboard.press("Enter")
    expect(page.locator("h1")).to_have_text("Decision health")
    expect(buttons.last.locator(".liquid")).to_be_visible()
    assert page.locator(".liquid").evaluate("node => !node.getAnimations().length")
    page.keyboard.press("Home")
    expect(buttons.first).to_be_focused()
    buttons.first.hover()
    expect(buttons.first.locator("svg")).to_have_css("transform", "none")
    page.locator("#toggle").click()
    expect(page.locator("#directory button")).to_have_count(7)
    expect(page.locator("#directory button").last).to_be_focused()
    page.locator("#directory button").first.click()
    expect(page.locator("#menu")).not_to_be_visible()
    expect(buttons.first).to_have_attribute("aria-current", "page")
    page.emulate_media(reduced_motion="no-preference")


def check_dock_fit(page: Page) -> None:
    assert page.locator("#nav").evaluate("""nav => {
        const bounds = nav.getBoundingClientRect();
        const content = document.getElementById('workbench').getBoundingClientRect();
        return bounds.left >= 0 && bounds.right <= content.left && bounds.width <= 54 &&
            bounds.top >= document.querySelector('.topbar').getBoundingClientRect().bottom &&
            bounds.bottom <= innerHeight && innerHeight - content.bottom <= 14 &&
            [...nav.children].every(item => {
                const target = item.getBoundingClientRect();
                const label = item.querySelector('.dock-label').getBoundingClientRect();
                return target.width >= 40 && target.height >= 40 && label.left >= bounds.right &&
                    label.right <= innerWidth && label.top >= 0 && label.bottom <= innerHeight;
            });
    }"""), page.viewport_size


def check_density(page: Page) -> None:
    navigate(page, 4)
    for width, height in ((1366, 768), (1280, 720)):
        page.set_viewport_size({"width": width, "height": height})
        check_dock_fit(page)
        expect(page.locator(".matrix-meta").first).to_be_visible()
        assert page.locator("#results").evaluate("""results => {
            const table = results.getBoundingClientRect();
            const proof = document.getElementById('proof').getBoundingClientRect();
            return table.height >= innerHeight * 0.75 && table.right <= proof.left &&
                results.scrollHeight <= results.clientHeight + 1 && results.scrollWidth <= results.clientWidth + 1;
        }"""), page.viewport_size
    row = page.locator("tr", has_text="TRAIL-02")
    row.locator('[data-target="guide"]').click()
    expect(page.locator("#proof .proof-context")).to_contain_text("round up")
    page.set_viewport_size({"width": 1366, "height": 850})
    expect(row.locator(".matrix-meta")).to_be_visible()
    expect(row.locator('[data-target="guide"] .matrix-path').last).to_contain_text("test_route.py")
    page.set_viewport_size({"width": 1366, "height": 600})
    expect(row.locator(".matrix-meta")).not_to_be_visible()
    expect(page.locator("tbody tr")).to_have_count(6)
    page.set_viewport_size({"width": 720, "height": 900})
    expect(page.locator("#proof")).to_contain_text("TRAIL-02 · guide")
    expect(page.locator("#proof .proof-context")).not_to_be_visible()
    expect(page.locator("thead")).to_be_visible()
    assert page.locator("#proof").evaluate("""proof =>
        proof.getBoundingClientRect().top >= document.getElementById('results').getBoundingClientRect().bottom
    """)
    navigate(page, 1)
    page.locator("#query").fill("route.test.mjs")
    page.locator(".result", has_text="TRAIL-02").click()
    page.locator("#tab-evidence").click()
    for width in (1440, 800):
        page.set_viewport_size({"width": width, "height": 900})
        expect(page.locator("#query")).to_have_value("route.test.mjs")
        expect(page.locator("#workbench > #reader")).to_be_visible()
        expect(page.locator("#detailId")).to_have_text("TRAIL-02")
        expect(page.locator("#tab-evidence")).to_have_attribute("aria-selected", "true")
        assert page.locator(".target-card").evaluate_all("""cards => {
            const [first, second] = cards.map(card => card.getBoundingClientRect());
            return innerWidth >= 1440 ? first.right <= second.left && first.top === second.top
                                      : first.bottom <= second.top;
        }"""), page.viewport_size
    page.set_viewport_size({"width": 1400, "height": 920})
    page.reload()


def check_widths(page: Page) -> None:
    def width(selector: str) -> float:
        return page.locator(selector).first.evaluate("node => node.getBoundingClientRect().width")

    def resize(selector: str, delta: int) -> None:
        handle = page.locator(selector).first
        expect(handle).to_be_visible()
        expect(handle).to_have_attribute("role", "separator")
        expect(handle).to_have_attribute("aria-orientation", "vertical")
        bounds = handle.bounding_box()
        assert bounds
        start = bounds["x"] + bounds["width"] / 2
        middle = bounds["y"] + bounds["height"] / 2
        page.mouse.move(start, middle)
        page.mouse.down()
        page.mouse.move(start + delta, middle, steps=4)
        page.mouse.up()

    split = "#workbench > .splitter"
    initial = width(".list-pane")
    reader = width("#reader")
    assert page.locator(split).evaluate("""handle => {
        const bounds = handle.getBoundingClientRect();
        const center = bounds.left + bounds.width / 2;
        return center >= document.querySelector('.list-pane').getBoundingClientRect().right &&
            center <= document.getElementById('reader').getBoundingClientRect().left;
    }""")
    resize(split, 110)
    assert abs(width(".list-pane") - initial - 110) < 2
    assert abs(width("#reader") - reader + 110) < 2
    page.locator(split).hover()
    page.mouse.down()
    page.mouse.move(320, 280, steps=3)
    expect(page.locator(".splitter.dragging")).to_be_visible()
    page.keyboard.press("Escape")
    page.mouse.up()
    assert abs(width(".list-pane") - initial - 110) < 2
    page.locator(split).press("ArrowLeft")
    changed = width(".list-pane")
    assert initial < changed < initial + 110
    page.locator("#expand").click()
    expect(page.locator(split)).not_to_be_visible()
    page.keyboard.press("Escape")
    page.locator("#language").click()
    expect(page.locator(split)).to_have_attribute("aria-label", "调整列表与阅读区宽度")
    assert abs(width(".list-pane") - changed) < 2
    page.locator("#language").click()
    navigate(page, 1)
    assert abs(width(".list-pane") - initial) < 2
    navigate(page, 0)
    assert abs(width(".list-pane") - changed) < 2
    page.set_viewport_size({"width": 720, "height": 800})
    expect(page.locator("#reader")).to_be_visible()
    assert width("#reader") >= 320
    page.set_viewport_size({"width": 1400, "height": 920})
    page.reload()
    assert abs(width(".list-pane") - changed) < 2
    page.locator(split).dblclick()
    assert abs(width(".list-pane") - initial) < 2
    page.locator(split).press("End")
    assert abs(width("#reader") - 320) < 2
    page.locator(split).press("Enter")
    page.set_viewport_size({"width": 1920, "height": 1080})
    notes = ".note-layout > .splitter"
    expect(page.locator(notes)).to_be_visible()
    body = width(".note-text")
    resize(notes, -80)
    assert abs(width(".note-text") - body + 80) < 2
    page.locator(notes).press("Enter")
    page.set_viewport_size({"width": 1400, "height": 920})
    expect(page.locator(notes)).not_to_be_visible()
    page.locator("#tab-evidence").click()
    card = width(".target-card")
    resize(".target-grid > .splitter", 55)
    assert abs(width(".target-card") - card - 55) < 2
    page.locator(".target-grid > .splitter").first.press("Enter")
    navigate(page, 2)
    page.locator(".result .code", has_text="TRAIL-02").click()
    version = width(".version")
    resize(".version-pair > .splitter", -65)
    assert abs(width(".version") - version + 65) < 2
    page.locator(".version-pair > .splitter").press("Enter")
    navigate(page, 5)
    page.locator(".result .code", has_text="TRAIL-02").click()
    branch = width(".upstream")
    resize(".graph > .splitter", 36)
    assert abs(width(".upstream") - branch - 36) < 2
    page.locator(".graph > .splitter").first.press("Enter")
    page.locator(".indirect summary").click()
    indirect = ".indirect-list > .splitter"
    page.locator(indirect).scroll_into_view_if_needed()
    reference = width(".indirect-list .map-node")
    resize(indirect, 48)
    assert abs(width(".indirect-list .map-node") - reference - 48) < 2
    page.locator(indirect).press("Enter")
    navigate(page, 4)
    preview = ".list-pane > .splitter"
    proof = width("#proof")
    resize(preview, -65)
    assert abs(width("#proof") - proof - 65) < 2
    before = width("thead th")
    resize("thead .splitter", 60)
    assert abs(width("thead th") - before - 60) < 2
    page.locator("tbody tr").first.locator(".target-button").first.click()
    assert abs(width("#proof") - proof - 65) < 2
    page.locator("thead .splitter").first.press("Enter")
    page.locator(preview).press("Home")
    page.wait_for_function("""() => [...document.querySelectorAll('thead th')].every(cell =>
        cell.clientWidth >= 150) && document.getElementById('results').clientWidth < 620""")
    assert page.locator("#results").evaluate("node => node.scrollWidth <= node.clientWidth + 1")
    page.locator(preview).press("Enter")
    page.locator('tbody tr:has-text("TRAIL-02") [data-target="guide"]').click()
    page.set_viewport_size({"width": 960, "height": 720})
    expect(page.locator(preview)).not_to_be_visible()
    path = width(".proof-grid > div")
    resize(".proof-grid > .splitter", 40)
    assert abs(width(".proof-grid > div") - path - 40) < 2
    page.locator(".proof-grid > .splitter").first.press("Enter")
    page.set_viewport_size({"width": 1400, "height": 920})
    expect(page.locator(preview)).to_be_visible()
    page.locator("#proof .icon-button").first.click()
    expect(page.locator(preview)).not_to_be_visible()
    assert width("#results") >= width(".list-pane") - 2
    page.reload()


def check_reader(page: Page) -> None:
    expect(page.locator("#detailId")).to_have_text("TRAIL-06")
    expect(page.locator('#tabs [role="tab"]')).to_have_count(5)
    page.locator("#viewSource").click()
    expect(page.locator("#previewText")).to_have_value(
        (ROOT / "examples/trails/decisions/06-access.md").read_text(encoding="utf-8")
    )
    page.keyboard.press("Escape")
    page.locator("#tab-overview").press("ArrowLeft")
    expect(page.locator(".life-state")).to_contain_text("Accepted")
    page.keyboard.press("ArrowRight")
    expect(page.locator("#tab-overview")).to_have_attribute("aria-selected", "true")
    page.locator(".alert-row").click()
    expect(page.locator(".finding")).to_have_count(2)
    page.locator("#next").click()
    expect(page.locator("#detailId")).to_have_text("TRAIL-02")
    expect(page.locator("#target-guide")).to_contain_text("Reported passed")
    expect(page.locator("#target-kiosk")).to_contain_text("Tests linked")
    page.locator("#copyId").click()
    expect(page.locator("#toast")).to_have_text("Copied")
    assert page.evaluate("window.copied") == "TRAIL-02"
    page.locator("#tab-evidence").focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator("#tab-relations")).to_have_attribute("aria-selected", "true")
    page.locator(".chip", has_text="TRAIL-01").first.click()
    expect(page.locator("#detailId")).to_have_text("TRAIL-01")
    page.locator("#language").click()
    expect(page.locator("#detailId")).to_have_text("TRAIL-01")
    page.locator("#language").click()
    page.locator("#back").click()
    expect(page.locator("#detailId")).to_have_text("TRAIL-02")
    expect(page.locator("#tab-relations")).to_have_attribute("aria-selected", "true")
    page.locator("#expand").click()
    expect(page.locator(".list-pane")).not_to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".list-pane")).to_be_visible()
    page.keyboard.press("ArrowDown")
    expect(page.locator("#detailId")).to_have_text("TRAIL-03")
    page.locator("#toggle").click()
    expect(page.locator("#toggle")).to_have_attribute("aria-expanded", "true")
    page.keyboard.press("Escape")
    expect(page.locator("#toggle")).to_have_attribute("aria-expanded", "false")
    page.keyboard.press("Shift+Slash")
    expect(page.locator("#help")).to_be_visible()
    page.keyboard.press("Escape")


def check_references(page: Page) -> None:
    navigate(page, 1)
    page.locator(".result .code", has_text="TRAIL-02").click()
    page.locator("#copyCitation").click()
    citation = page.evaluate("window.copied")
    assert citation.startswith("TRAIL-02 [accepted]") and "decisions/02-sum.md" in citation
    page.locator("#copyAgent").click()
    preview = page.locator("#previewText")
    first = json.loads(preview.input_value())
    assert first["kind"] == "lorevise.decision-context" and first["schema"] == 1
    assert first["requested_evidence_revision"] is None
    assert "counterexamples" in first["guidance"][0]
    (selected,) = first["records"]
    assert selected["id"] == "TRAIL-02" and selected["role"] == "accepted-intent"
    assert "alternatives" in selected["sections"] and "revisit when" in selected["sections"]
    guide = next(item for item in selected["targets"] if item["name"] == "guide")
    assert guide["root"] == "guide" and guide["observation"]["verification"] == "reported-passed"
    assert "sourceTexts" not in first and "TRAIL-06" not in preview.input_value()
    assert page.evaluate("window.copied") == citation
    page.locator("#addReference").select_option("TRAIL-01")
    page.locator("#addReference").select_option("TRAIL-05")
    expect(page.locator('#addReference option[value="TRAIL-01"]')).to_have_count(0)
    page.locator("#previewCopy").click()
    assert page.evaluate("window.copied") == preview.input_value()
    second, old, proposal = json.loads(preview.input_value())["records"]
    assert second == selected
    assert old["declared"] == "accepted" and old["effective"] == "superseded"
    assert old["role"] == proposal["role"] == "reference-only"
    page.locator(".reference-scope button", has_text="TRAIL-05").click()
    page.locator("#referenceMode").select_option("text")
    current, history = preview.input_value().splitlines()
    assert current == citation and history.startswith("TRAIL-01 [superseded]")
    page.keyboard.press("Escape")
    page.locator("#copyAgent").click()
    assert json.loads(preview.input_value()) == first
    page.keyboard.press("Escape")
    navigate(page, 0)


def check_drafts(page: Page) -> None:
    navigate(page, 1)
    page.locator(".result .code", has_text="TRAIL-02").click()
    initial = page.locator("#dataset").text_content()
    for action, key in [("newDecision", "N1"), ("reassess", "ASK"), ("replace", "NEXT")]:
        page.locator("#" + action).click()
        form = page.locator("#draftForm")
        identifier = form.locator('[name="id"]')
        expect(identifier).to_have_value("")
        identifier.fill("trail-02")
        form.locator('[name="title"]').fill("Check the new route")
        if action == "reassess":
            form.locator('[name="category"]').select_option(index=1)
        else:
            form.locator('[name="alternative"]').fill("Round each leg.")
        form.locator('[name="reason"]').fill("Requirements changed.")
        decision = form.locator('[name="decision"]')
        decision.fill("Check the threshold.\n## Decision\nUnexpected section.")
        page.locator("#draftPreview").click()
        expect(page.locator("#preview")).not_to_be_visible()
        assert identifier.evaluate("field => !field.validity.valid")
        identifier.fill(key)
        page.locator("#draftPreview").click()
        assert decision.evaluate("field => !field.validity.valid")
        decision.fill("Check the threshold.\n边界值为 500 m。")
        page.locator("#draftPreview").click()
        expect(page.locator("#preview")).to_be_visible()
        text = page.locator("#previewText").input_value()
        note = parse_note(text, key + ".md", "native", "ADR")
        assert note.id == key and note.level == "L1" and note.status == "proposed"
        assert note.sections["decision"].endswith("边界值为 500 m。")
        assert note.reassesses == ("TRAIL-02" if action == "reassess" else "")
        assert note.supersedes == (("TRAIL-02",) if action == "replace" else ())
        assert not note.targets
        page.locator("#previewCopy").click()
        assert page.evaluate("window.copied") == text
        with page.expect_download() as download:
            page.locator("#downloadDraft").click()
        assert download.value.suggested_filename == f"proposal-{key}.md"
        assert download.value.path().read_text(encoding="utf-8") == text
        page.keyboard.press("Escape")
        expect(identifier).to_have_value(key)
        page.keyboard.press("Escape")
        expect(page.locator("#draft")).not_to_be_visible()
    assert page.locator("#dataset").text_content() == initial
    for key in ("TRAIL-01", "TRAIL-04", "TRAIL-05"):
        page.locator(".result .code", has_text=key).click()
        expect(page.locator("#replace, #reassess")).to_have_count(0)


def check_filters(page: Page) -> None:
    navigate(page, 1)
    page.keyboard.press("/")
    expect(page.locator("#query")).to_be_focused()
    page.locator("#query").fill("route.test.mjs")
    expect(page.locator("#results article")).to_have_count(2)
    page.locator("#filters").click()
    page.locator("#area").select_option("Measurement")
    page.locator("#risk").select_option("high")
    page.locator("#apply").click()
    expect(page.locator("#results article")).to_have_count(1)
    expect(page.locator(".filter-chip")).to_have_count(2)
    navigate(page, 2)
    expect(page.locator("#query")).to_have_value("")
    expect(page.locator(".result").first).to_contain_text("TRAIL-06")
    navigate(page, 1)
    expect(page.locator("#query")).to_have_value("route.test.mjs")
    page.locator(".filter-chip").first.click()
    expect(page.locator(".filter-chip")).to_have_count(1)
    page.locator("#query").fill("no such decision")
    expect(page.locator(".empty")).to_be_visible()
    page.locator(".empty button").click()
    expect(page.locator("#results article")).to_have_count(6)
    page.locator("#filters").click()
    page.locator("#status").select_option("rejected")
    page.locator("#apply").click()
    expect(page.locator(".result")).to_have_count(1)
    page.locator("#filters").click()
    page.locator("#clear").click()
    page.locator("#sort").select_option("risk")
    expect(page.locator(".result").first).to_contain_text("TRAIL-06")
    page.locator("#toggle").click()
    page.locator("#areaLinks button", has_text="Measurement").click()
    expect(page.locator(".result")).to_have_count(2)
    page.keyboard.press("Control+k")
    expect(page.locator("#lookup")).to_be_focused()
    page.locator("#lookup").fill("TRAIL-0")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    expect(page.locator("#detailId")).to_have_text("TRAIL-02")
    expect(page.locator(".result")).to_have_count(6)


def check_reviews(page: Page) -> None:
    page.emulate_media(color_scheme="dark")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    navigate(page, 0)
    expect(page.locator("#intro")).to_contain_text("Rules not run")
    expect(page.locator('[data-scope="rules"]')).to_have_count(0)
    page.locator('[data-scope="risk"]').click()
    expect(page.locator(".result")).to_have_count(2)
    page.locator('[data-scope="issues"]').click()
    expect(page.locator(".result")).to_have_count(1)
    page.locator(".proof-link").last.click()
    expect(page.locator("#target-kiosk")).to_be_focused()
    page.locator('[data-scope="all"]').click()

    navigate(page, 4)
    expect(page.locator("#proof")).to_contain_text("TRAIL-02 · kiosk")
    expect(page.locator("#proof")).to_contain_text("outcome unknown")
    page.locator('[data-scope="diff"]').click()
    expect(page.locator("tbody tr")).to_have_count(3)
    page.locator('[data-scope="missing"]').click()
    expect(page.locator("tbody tr")).to_have_count(1)
    expect(page.locator("#proof")).to_contain_text("TRAIL-06")
    page.locator('[data-scope="all"]').click()
    page.locator("tbody tr").first.locator(".target-button").first.click()
    expect(page.locator("#proof")).to_contain_text("Not declared")
    page.locator("tbody tr", has_text="TRAIL-05").locator('[data-target="kiosk"]').click()
    expect(page.locator("#proof")).to_contain_text("not applicable")
    page.locator("tbody tr", has_text="TRAIL-02").locator('[data-target="guide"]').click()
    expect(page.locator("#proof")).to_contain_text("result.txt")
    page.keyboard.press("ArrowRight")
    expect(page.locator("#proof")).to_contain_text("TRAIL-02 · kiosk")
    page.keyboard.press("ArrowDown")
    expect(page.locator("#proof")).to_contain_text("TRAIL-03 · kiosk")
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowUp")
    expect(page.locator("#proof")).to_contain_text("TRAIL-02 · guide")
    page.locator("#language").click()
    expect(page.locator("#proof")).to_contain_text("报告称通过")
    page.locator("#language").click()
    page.locator("#proof .icon-button").first.click()
    expect(page.locator("#proof")).not_to_be_visible()

    navigate(page, 6)
    expect(page.locator(".diagnostic-count")).to_contain_text("3")
    expect(page.locator("#count")).to_have_text("2")
    expect(page.locator("#detailId")).to_have_text("TRAIL-06")
    page.locator(".review-queue button").last.click()
    expect(page.locator(".review-step")).to_contain_text("kiosk · no-tests")
    page.locator("#language").click()
    expect(page.locator(".review-step")).to_contain_text("kiosk · no-tests")
    page.locator("#language").click()
    page.locator(".review-step .inspect").click()
    expect(page.locator("#target-kiosk")).to_be_focused()
    page.locator('[data-scope="info"]').click()
    expect(page.locator(".result")).to_have_count(1)
    expect(page.locator(".review-step")).to_contain_text("open-proposal")
    page.locator(".review-step .inspect").click()
    expect(page.locator("#tab-overview")).to_have_attribute("aria-selected", "true")
    page.locator(".result").click()
    expect(page.locator(".review-step")).to_contain_text("open-proposal")
    page.locator('[data-scope="all"]').click()
    page.locator(".result").first.click()

    navigate(page, 5)
    page.locator(".result", has_text="TRAIL-02").click()
    expect(page.locator(".upstream .replacement")).to_contain_text("TRAIL-01")
    expect(page.locator(".downstream .branch")).to_contain_text("TRAIL-03")
    page.locator(".indirect summary").click()
    expect(page.locator(".indirect-list button")).to_have_count(2)
    page.locator(".downstream .map-node").click()
    expect(page.locator(".map-node.center")).to_contain_text("TRAIL-03")
    expect(page.locator(".downstream .map-node")).to_have_count(2)
    page.locator("#back").click()
    expect(page.locator(".map-node.center")).to_contain_text("TRAIL-02")

    navigate(page, 2)
    page.locator(".result .code", has_text="TRAIL-01").click()
    expect(page.locator(".version").first).to_contain_text("Superseded")
    expect(page.locator(".version").last).to_contain_text("TRAIL-02")
    page.locator(".version .inspect").click()
    expect(page.locator("#detailId")).to_have_text("TRAIL-02")
    page.locator("#back").click()
    expect(page.locator("#detailId")).to_have_text("TRAIL-01")

    navigate(page, 3)
    expect(page.locator(".journal > .prose")).to_contain_text("450 m")
    page.locator(".journal-choices button").last.click()
    expect(page.locator(".journal > .prose")).to_contain_text("500 metres")
    expect(page.locator(".revisit")).to_contain_text("fractional kilometres")
    page.locator("#theme").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    navigate(page, 1)


def check_lifecycle(page: Page, folder: Path) -> None:
    root = folder / "lifecycle"
    notes = root / "notes"
    notes.mkdir(parents=True)
    config = root / "lorevise.yml"
    config.write_text("version: 1\nname: Map\nsources: [{path: notes}]\ntargets: {guide: .}\n")
    original = notes / "original.md"
    original.write_text(
        "---\nid: D1\nstatus: accepted\ntargets: {guide: {state: planned}}\n---\n"
        "# Show distance\n## Decision\nShow metres.\n## Alternatives\nUse miles.\n"
        "## Revisit when\nRequirements change.\n## Appendix\nUnindexed text.\n"
    )
    before = original.read_bytes()
    for key, relation in [("Q1", {"reassesses": "D1"}), ("D2", {"supersedes": ["D1"]})]:
        note = draft(key, "Check units", "Check miles.", "New region.", None, None, relation)
        (notes / f"{key}.md").write_text(note)
    output = root / "reading.html"

    def snapshot(name: str) -> None:
        catalog = Catalog.load(config, include_source=True)
        html = board(catalog, "zh-CN", revision=name)
        output.write_text(html, encoding="utf-8")
        page.goto(output.as_uri())

    snapshot("before")
    page.set_viewport_size({"width": 960, "height": 720})
    expect(page.locator("#count")).to_have_text("1")
    expect(page.locator("#detail")).to_contain_text("1 条复核记录")
    page.locator("#query").fill("distance")
    for index in (1, 2, 3, 4, 5, 6, 0):
        page.locator("#lens").select_option(str(index))
        expect(page.locator("#nav button").nth(index)).to_have_attribute("aria-current", "page")
        if index == 2:
            expect(page.locator(".version-choices")).to_contain_text("替代提案")
            page.locator(".chip", has_text="Q1").click()
            expect(page.locator("#detail")).to_contain_text("复核对象")
            expect(page.locator('#lens option[value="0"]')).to_be_disabled()
            page.locator("#back").click()
        if index == 3:
            expect(page.locator(".journal")).to_contain_text("Use miles.")
            page.locator("#reassess").click()
            page.locator(".draft-origin summary").click()
            expect(page.locator(".draft-origin")).to_contain_text("Requirements change.")
            page.keyboard.press("Escape")
        if index == 4:
            expect(page.locator("#proof")).to_contain_text("D1 · guide")
            page.locator("#reviewTarget").click()
            expect(page.locator('#draft [name="reason"]')).to_have_value("D1 · guide — ")
            page.keyboard.press("Escape")
            page.locator("#proof .inspect").click()
            page.locator("#copyAgent").click()
            page.locator("#previewCopy").press("ArrowDown")
            expect(page.locator("#referenceMode")).to_have_value("agent")
            payload = page.locator("#previewText").input_value()
            assert json.loads(payload)["requested_evidence_revision"] == "before"
            assert "Unindexed text" not in payload and "Check miles" not in payload
            page.keyboard.press("Escape")
            expect(page.locator("#drawer")).to_be_visible()
        if index == 5:
            expect(page.locator(".downstream .branch")).to_have_count(1)
            expect(page.locator(".links")).to_contain_text("Q1")
        if index == 6:
            page.locator("#reviewFinding").click()
            expect(page.locator('#draft [name="reason"]')).to_have_value("D1 · guide · no-tests — ")
            page.keyboard.press("Escape")
        expect(page.locator("#detailId")).to_have_text("D1")
        expect(page.locator("#metadata .accepted")).to_have_count(1)
    expect(page.locator("#query")).to_have_value("distance")
    page.locator("#query").fill("no matches")
    navigate(page, 1)
    expect(page.locator('#lens option[value="0"]')).to_be_disabled()
    navigate(page, 0)
    expect(page.locator("#query")).to_have_value("no matches")
    navigate(page, 6)
    page.locator('[data-scope="info"]').click()
    page.locator(".result", has_text="Q1").click()
    expect(page.locator(".review-step")).to_contain_text("open-reassessment")
    expect(page.locator(".review-step")).to_contain_text("未分配")
    page.locator(".review-step .inspect").click()
    expect(page.locator("#detailId")).to_have_text("D1")
    for key, status in [("Q1", "archived"), ("D2", "accepted")]:
        path = notes / f"{key}.md"
        path.write_text(path.read_text().replace("status: proposed", f"status: {status}"))
    snapshot("after")
    expect(page.locator("#detailId")).to_have_text("D2")
    navigate(page, 2)
    page.locator(".result .code", has_text="D1").click()
    expect(page.locator(".life-state .superseded")).to_have_count(1)
    expect(page.locator(".links .archived")).to_have_count(1)
    expect(page.locator(".version-choices")).to_contain_text("后继决策")
    assert original.read_bytes() == before


def check_adr(page: Page, folder: Path) -> None:
    archive = folder / "archive.html"
    notes = Catalog.load(ROOT / "examples/trails/archive.yml")
    archive.write_text(board(notes, "zh-CN"), encoding="utf-8")
    page.goto(archive.as_uri())
    detail = page.locator("#detail")
    expect(detail).to_contain_text("archive/012-distance.md")
    expect(detail).to_contain_text("links/distance.yml")
    page.locator("#tab-rationale").click()
    expect(detail).to_contain_text("验证说明 · 不代表测试结果")
    expect(detail).to_contain_text("检查两段短路程")
    page.locator("#tab-evidence").click()
    expect(detail).to_contain_text("仅关联测试")
    expect(detail).not_to_contain_text("报告称通过")


def check_audit(page: Page, folder: Path) -> None:
    root = shutil.copytree(
        ROOT / "examples/trails",
        folder / "audit",
        ignore=shutil.ignore_patterns(".lorevise", ".decisionkit"),
    )
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "--", "guide/route.py", "kiosk/route.mjs"], cwd=root, check=True)
    with (root / "rules.yml").open("a", encoding="utf-8") as policy:
        policy.write("""
  - id: reject-sum
    decision: TRAIL-02
    target: guide
    files: route.py
    forbid: 'sum(legs)'
  - id: old-path
    decision: TRAIL-02
    target: kiosk
    files: removed/*.mjs
    require: round
  - id: not-accepted
    decision: TRAIL-05
    target: guide
    files: route.py
    require: legend
""")
    sample = folder / "audit.html"
    notes = Catalog.load(root / "lorevise.yml")
    sample.write_text(board(notes, "zh-CN", root=root, rules="rules.yml"), encoding="utf-8")
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(sample.as_uri())
    expect(page.locator("#nav button")).to_have_count(7)
    page.locator('[data-scope="rules"]').click()
    expect(page.locator(".result")).to_have_count(1)
    expect(page.locator("#detailId")).to_have_text("TRAIL-02")
    expect(page.locator(".rule-result")).to_have_count(4)
    expect(page.locator('[data-rule="guide-sum"]')).to_contain_text("未见违规")
    expect(page.locator('[data-rule="old-path"]')).to_contain_text("0 个文件")
    page.locator('[data-rule="kiosk-no-leg-rounding"]').click()
    expect(page.locator("#target-kiosk")).to_be_focused()
    expect(page.locator("#target-kiosk")).to_contain_text("仅关联测试")
    page.locator("#tab-overview").click()
    page.locator('[data-rule="reject-sum"]').press("Enter")
    expect(page.locator("h1")).to_have_text("决策健康度")
    task = page.locator(".review-step")
    expect(page.locator('.finding[aria-pressed="true"]')).to_be_focused()
    expect(task).to_contain_text("reject-sum · rule-violation")
    expect(task).to_contain_text("route.py:4")
    expect(task).to_contain_text("Route planning")
    expect(task).to_contain_text("1 个文件")
    page.locator("#reviewFinding").click()
    expect(page.locator('#draft [name="reason"]')).to_have_value(
        "TRAIL-02 · guide · reject-sum · rule-violation — "
    )
    page.keyboard.press("Escape")
    for scope, count in (("all", 6), ("error", 2), ("warning", 3), ("info", 1)):
        expect(page.locator(f'[data-scope="{scope}"] span')).to_have_text(str(count))
    page.locator('[data-scope="error"]').click()
    expect(page.locator(".result")).to_have_count(1)
    expect(page.locator(".review-queue button")).to_have_count(2)
    navigate(page, 0)
    page.locator('[data-rule="old-path"]').click()
    expect(task).to_contain_text("零匹配")
    expect(task).to_contain_text("removed/*.mjs")
    page.locator("#query").fill("零匹配")
    page.locator("#language").click()
    expect(page.locator("#query")).to_have_value("零匹配")
    expect(page.locator(".result")).to_have_count(1)
    expect(task).to_contain_text("old-path · unmatched-rule")
    expect(task).to_contain_text("0 files")
    page.locator("#query").clear()
    page.locator('[data-scope="all"]').click()
    page.locator("#filters").click()
    page.locator("#owner").select_option("Guide editors")
    page.locator("#apply").click()
    expect(page.locator(".result")).to_have_count(1)
    expect(page.locator(".diagnostic-count span")).to_have_text("2")
    expect(task).to_contain_text("not-accepted · inactive-rule")
    expect(task).not_to_contain_text("0 files")
    navigate(page, 0)
    expect(page.locator('[data-rule="old-path"]')).to_be_disabled()
    navigate(page, 6)
    page.locator(".filter-chip").click()
    expect(page.locator("#count")).to_have_text("3")
    page.locator("#query").fill("reject-sum")
    expect(page.locator(".result")).to_have_count(1)
    for index in (0, 6):
        navigate(page, index)
        for width in (720, 1280):
            page.set_viewport_size({"width": width, "height": 800})
            assert page.locator("#reading").evaluate(
                "node => node.scrollWidth <= node.clientWidth + 1"
            )
            assert page.locator("#scopes").evaluate(
                "node => node.scrollWidth <= node.clientWidth + 1"
            )


def check_verification(page: Page, folder: Path) -> None:
    root = folder / "audit"
    catalog = Catalog.load(root / "lorevise.yml", revision="before")
    history = audit(root, catalog, "before", None, "rules.yml")
    (root / "before.json").write_text(json.dumps(history))
    source = root / "guide/route.py"
    source.write_text(source.read_text().replace("sum(legs)", "sum(list(legs))"))
    catalog = Catalog.load(root / "lorevise.yml", revision="after")
    html = board(
        catalog, "zh-CN", revision="after", root=root, rules="rules.yml", previous=["before.json"]
    )
    sample = folder / "retest.html"
    sample.write_text(html, encoding="utf-8")
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(sample.as_uri())
    page.locator('[data-scope="rules"]').click()
    page.locator("#tab-evolution").click()
    row = page.locator("#detail .verification-log details", has_text="reject-sum")
    expect(row.locator("summary")).to_contain_text("复验通过")
    row.locator("summary").press("Enter")
    expect(row.locator(".sample").first).to_contain_text("规则违规")
    expect(row.locator(".sample").last).to_contain_text("未见违规")
    page.locator("#language").click()
    expect(row.locator("summary")).to_contain_text("Revalidated")
    navigate(page, 4)
    page.locator('tbody tr:has-text("TRAIL-02") [data-target="guide"]').click()
    expect(page.locator("#proof .verification-log")).to_contain_text("reject-sum")
    expect(page.locator("#proof .verification-log")).not_to_contain_text("kiosk-no-leg-rounding")
    for width in (720, 1280):
        page.set_viewport_size({"width": width, "height": 800})
        assert page.locator("#proof").evaluate("node => node.scrollWidth <= node.clientWidth + 1")
    stamp = {"status": "incomplete", "history": "unavailable", "generated": "UTC", "count": 0}
    report = audit(root, catalog, "after", None, "rules.yml")
    stamped = folder / "incomplete.html"
    stamped.write_text(render_board(catalog, "zh-CN", report, ci=stamp), encoding="utf-8")
    page.goto(stamped.as_uri())
    expect(page.locator("#offline")).to_contain_text("快照 · after · 验证不完整")
    expect(page.locator("#offline")).to_contain_text("历史不可用")
    expect(page.locator("#offline")).to_have_attribute("title", "after · UTC · 历史不可用")
    page.locator("#language").click()
    expect(page.locator("#offline")).to_contain_text("Snapshot · after · Incomplete")
    expect(page.locator("#offline")).to_have_attribute("title", "after · UTC · Unavailable")
    page.set_viewport_size({"width": 720, "height": 800})
    expect(page.locator("#offline")).to_be_visible()
    assert page.locator(".topbar").evaluate("node => node.scrollWidth <= node.clientWidth + 1")


def check_edge_cases(page: Page, folder: Path) -> None:
    page.add_init_script("""Object.defineProperty(window, 'localStorage', {
        get() { throw new DOMException('Storage disabled', 'SecurityError'); }
    })""")
    empty = folder / "empty.html"
    empty.write_text(board(Catalog("Empty", {}, {}), "en"), encoding="utf-8")
    page.goto(empty.as_uri())
    expect(page.locator(".empty")).to_contain_text("No decisions")
    expect(page.locator("#reader")).not_to_be_visible()
    library = folder / "library.html"
    notes = Catalog.load(ROOT / "examples/library/lorevise.yml")
    library.write_text(board(notes, "en"), encoding="utf-8")
    page.goto(library.as_uri())
    page.locator("#viewSource").click()
    expect(page.locator("#previewHint")).to_contain_text("--include-source")
    page.keyboard.press("Escape")
    page.evaluate(
        "() => { navigator.clipboard.writeText = async () => {throw new Error('denied')} }"
    )
    page.locator("#copyCitation").click()
    expect(page.locator("#preview")).to_be_visible()
    assert page.locator("#previewText").evaluate(
        "field => field.selectionEnd === field.value.length && field.selectionStart === 0"
    )
    page.keyboard.press("Escape")
    handle = page.locator("#workbench > .splitter")
    previous = handle.get_attribute("aria-valuenow")
    handle.press("Shift+ArrowRight")
    expect(handle).not_to_have_attribute("aria-valuenow", previous)
    changed_width = handle.get_attribute("aria-valuenow")
    navigate(page, 4)
    expect(page.locator(".empty")).to_contain_text("No targets")
    navigate(page, 0)
    expect(handle).to_have_attribute("aria-valuenow", changed_width)
    targets = {f"client-{index}": "." for index in range(4)}
    many = {}
    for index in range(40):
        note = Decision(f"RECORD-{index}", "Sample decision", "accepted", f"{index}.md")
        many[note.id] = Record(note, "accepted", (), {}, ())
    large = folder / "large.html"
    large.write_text(board(Catalog("Large", targets, many), "en"), encoding="utf-8")
    page.set_viewport_size({"width": 1366, "height": 768})
    page.goto(large.as_uri())
    navigate(page, 6)
    expect(page.locator(".empty")).to_contain_text("No audit tasks")
    expect(page.locator("#intro")).to_contain_text("Rules not run")
    navigate(page, 4)
    expect(page.locator("tbody tr")).to_have_count(40)
    expect(page.locator(".matrix-meta").first).not_to_be_visible()
    assert page.locator("#proof").evaluate("""proof =>
        proof.getBoundingClientRect().top >= document.getElementById('results').getBoundingClientRect().bottom
    """)
    page.locator(".target-button").last.click()
    expect(page.locator("#proof")).to_contain_text("RECORD-39 · client-3")
    page.set_viewport_size({"width": 1920, "height": 1080})
    expect(page.locator("#proof .proof-context")).to_be_visible()
    expect(page.locator("#proof")).to_contain_text("RECORD-39 · client-3")
    assert page.locator("#results").evaluate("""results =>
        results.getBoundingClientRect().right <= document.getElementById('proof').getBoundingClientRect().left &&
        results.scrollWidth <= results.clientWidth + 1
    """)
    page.set_viewport_size({"width": 800, "height": 600})
    page.locator(".target-button").last.click()
    for target in ("client-2", "client-1", "client-0"):
        page.keyboard.press("ArrowLeft")
        expect(page.locator("#proof")).to_contain_text(f"RECORD-39 · {target}")
        assert page.locator(".target-button:focus").evaluate("""button => {
            const label = button.closest('tr').querySelector('th').getBoundingClientRect();
            const bounds = button.getBoundingClientRect();
            const area = button.closest('#results').getBoundingClientRect();
            return bounds.left >= label.right && bounds.right <= area.right;
        }"""), target
    page.locator("#query").fill("RECORD-39")
    expect(page.locator("tbody tr")).to_have_count(1)
    expect(page.locator(".matrix-meta").first).to_be_visible()
    check_dock_fit(page)
    wide = folder / "wide.html"
    columns = {f"client-{index}": "." for index in range(12)}
    wide.write_text(board(Catalog("Wide", columns, many), "en"), encoding="utf-8")
    page.set_viewport_size({"width": 1366, "height": 768})
    page.goto(wide.as_uri())
    navigate(page, 4)
    handles = page.locator("thead .splitter")
    for index in reversed(range(len(columns))):
        handles.nth(index).press("End")
    page.set_viewport_size({"width": 720, "height": 720})
    page.wait_for_function("""() => document.querySelector('thead th').clientWidth + 154 <=
        document.getElementById('results').clientWidth""")
    handles.first.press("End")
    assert page.locator("thead th").first.evaluate("""cell =>
        cell.clientWidth + 154 <= cell.closest('#results').clientWidth
    """)
    base = Decision("BASE", "Current", "accepted", "base.md")
    proposal = Decision(
        "NEXT", "Plan", "proposed", "next.md", supersedes=("BASE",), depends_on=("LOST",)
    )
    mixed = Catalog(
        "Mixed",
        {"app": "."},
        {
            "BASE": Record(base, "accepted", (), {}, ()),
            "NEXT": Record(
                proposal,
                "proposed",
                (),
                {},
                (Finding("error", "broken-reference", "NEXT", "LOST"),),
            ),
        },
    )
    sample = folder / "mixed.html"
    sample.write_text(board(mixed, "en"), encoding="utf-8")
    page.set_viewport_size({"width": 1200, "height": 800})
    page.goto(sample.as_uri())
    navigate(page, 5)
    expect(page.locator(".downstream .replacement")).to_contain_text("Proposed successor")
    page.locator(".downstream .map-node").click()
    expect(page.locator(".missing-id")).to_contain_text("LOST")
    expect(page.locator(".upstream .replacement")).to_contain_text("Proposes replacing")
    navigate(page, 6)
    expect(page.locator(".diagnostic-summary")).to_contain_text("Error 1")
    expect(page.locator(".review-step")).to_contain_text("LOST")
    changed = shutil.copytree(
        ROOT / "examples/trails",
        folder / "changed",
        ignore=shutil.ignore_patterns(".lorevise", ".decisionkit"),
    )
    (changed / "guide/result.txt").write_text("A changed result", encoding="utf-8")
    stale = folder / "stale.html"
    stale.write_text(board(Catalog.load(changed / "lorevise.yml"), "en"), encoding="utf-8")
    page.goto(stale.as_uri())
    navigate(page, 4)
    expect(page.locator("#proof")).to_contain_text("Stale")
    expect(page.locator(".reported-passed")).to_have_count(0)
    page.locator("tbody tr", has_text="TRAIL-03").locator('[data-target="kiosk"]').click()
    expect(page.locator("#proof .behavior-row")).to_contain_text("missing-vs-empty")
    expect(page.locator("#proof .behavior-row")).to_contain_text("Unknown")
    navigate(page, 6)
    page.locator(".result", has_text="TRAIL-02").click()
    expect(page.locator(".review-step")).to_contain_text("Re-run and review")
    long = "Name" * 24
    payload = "</script><b>plain text</b>"
    note = Decision(
        long,
        long,
        "accepted",
        "notes/record.md",
        area=long,
        owner=long,
        sections={"decision": payload},
        targets={long: Link("located", (payload,))},
    )
    record = Record(
        note, "accepted", (), {long: Observation("review", "missing", missing=(payload,))}, ()
    )
    stress = folder / "long.html"
    stress.write_text(board(Catalog(long, {long: "."}, {long: record}), "zh-CN"), encoding="utf-8")
    for width in (720, 1120, 1920):
        page.set_viewport_size({"width": width, "height": 700})
        page.goto(stress.as_uri())
        page.locator(".result").click()
        expect(page.locator(".prose")).to_have_text(payload)
        for selector in ("main", "#results", ".reader-bar", "#reading"):
            assert page.locator(selector).evaluate(
                "node => node.scrollWidth <= node.clientWidth + 1"
            ), (width, selector)
        navigate(page, 4)
        page.locator(".target-button").click()
        expect(page.locator("#proof .missing-paths")).to_contain_text(payload)
        expect(page.locator("#proof b")).to_have_count(0)
        assert page.locator("#proof").evaluate("node => node.scrollWidth <= node.clientWidth + 1")


def check_layout(page: Page, width: int, height: int, chinese: bool) -> None:
    page.set_viewport_size({"width": width, "height": height})
    passed = "报告称通过" if chinese else "Reported passed"
    for index, count in enumerate((3, 6, 6, 3, 6, 6, 2)):
        navigate(page, index)
        expect(page.locator("#count")).to_have_text(str(count))
        check_dock_fit(page)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator("main").evaluate("node => node.scrollWidth <= node.clientWidth + 1")
        if index == 4:
            expect(page.locator("tbody tr")).to_have_count(6)
            expect(page.locator("thead")).to_be_visible()
            expect(page.locator("table")).to_have_css("display", "table")
            assert page.locator("#results").evaluate(
                "node => node.scrollWidth <= node.clientWidth + 1"
            )
            row = page.locator("tbody tr", has_text="TRAIL-02")
            row.locator('[data-target="guide"]').click()
            expect(page.locator("#proof")).to_contain_text(passed)
            expect(page.locator("#drawer")).not_to_be_visible()
            page.locator("#proof .inspect").click()
            expect(page.locator("#drawer")).to_be_visible()
            expect(page.locator("#target-guide")).to_contain_text(passed)
            page.keyboard.press("Escape")
        else:
            expect(page.locator(".result")).to_have_count(count)
            page.locator(".result").first.click()
            expect(page.locator("#workbench > #reader")).to_be_visible()
            assert page.locator(".list-pane").evaluate("""list => {
                const pane = list.getBoundingClientRect();
                const reader = document.getElementById('reader').getBoundingClientRect();
                return pane.width > 0 && pane.right <= reader.left && pane.top === reader.top;
            }"""), (width, height, index)
            assert page.locator("#reading").evaluate(
                "node => node.scrollWidth <= node.clientWidth + 1"
            )
            if index == 6:
                expect(page.locator(".finding")).to_have_count(2)
        expect(page.locator("#drawer")).not_to_be_visible()
    page.keyboard.press("Control+k")
    page.locator("#lookup").fill("TRAIL-02")
    page.keyboard.press("Enter")
    expect(page.locator("#workbench > #reader")).to_be_visible()
    expect(page.locator("#detailId")).to_have_text("TRAIL-02")
    page.locator("#tab-evidence").click()
    expect(page.locator("#target-kiosk")).to_contain_text(
        "仅关联测试" if chinese else "Tests linked"
    )


@contextmanager
def case(results: dict[str, str], name: str) -> Iterator[None]:
    results[name] = "failed"
    yield
    results[name] = "passed"


def check(executable: str | None, screenshot: bool, results: dict[str, str]) -> None:
    with tempfile.TemporaryDirectory() as work, sync_playwright() as engine:
        destination = Path(work) / "board.html"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "lorevise",
                "board",
                "--include-source",
                "-c",
                "examples/trails/lorevise.yml",
                "-o",
                str(destination),
            ],
            cwd=ROOT,
            check=True,
        )
        browser = engine.chromium.launch(executable_path=executable)
        page = browser.new_page(offline=True, viewport={"width": 1400, "height": 920})
        page.add_init_script(
            "Object.defineProperty(navigator, 'clipboard', {value: {writeText: async value => {window.copied = value}}})"
        )
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request",
            lambda request: (
                errors.append(request.url) if not request.url.startswith("file:") else None
            ),
        )
        page.set_default_timeout(4000)
        page.goto(destination.as_uri())
        expect(page.locator(".brand span")).to_have_text("Lorevise")
        assert page.title().endswith(" · Lorevise")
        expect(page.locator("h1")).to_have_text("Architecture constraints")
        if screenshot:
            page.screenshot(path=ROOT / "docs/board.png", animations="disabled")
        for probe in (
            check_dock,
            check_density,
            check_widths,
            check_reader,
            check_references,
            check_drafts,
            check_filters,
            check_reviews,
        ):
            with case(results, probe.__name__):
                probe(page)
        with case(results, "check_layout"):
            for chinese in (False, True):
                if chinese:
                    page.locator("#language").click()
                    expect(page.locator("h1")).to_have_text("决策目录")
                for width, height in DESKTOP_WINDOWS:
                    check_layout(page, width, height, chinese)
        with case(results, "check_lifecycle"):
            check_lifecycle(page, Path(work))
        with case(results, "check_adr"):
            check_adr(page, Path(work))
        with case(results, "check_audit"):
            check_audit(page, Path(work))
        with case(results, "check_verification"):
            check_verification(page, Path(work))
        with case(results, "check_edge_cases"):
            check_edge_cases(page, Path(work))
        page.goto((ROOT / "docs/adoption.zh-CN.html").as_uri())
        expect(page.locator("section")).to_have_count(6)
        expect(page.locator("#views tbody tr")).to_have_count(7)
        for width in (800, 1280, 1920):
            page.set_viewport_size({"width": width, "height": 860})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.emulate_media(media="print")
        assert page.pdf(format="A4", prefer_css_page_size=True).startswith(b"%PDF-")
        with case(results, "check_offline"):
            assert not errors, errors
        browser.close()
    print(
        f"Passed offline checks for seven views, {len(DESKTOP_WINDOWS)} desktop sizes and two languages."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable")
    parser.add_argument("--screenshot", action="store_true")
    parser.add_argument("--revision", help="write a fresh .lorevise/browser.json for this revision")
    options = parser.parse_args()
    outcomes: dict[str, str] = {}
    if options.revision:
        output = under(ROOT, ".lorevise/browser.json")
        output.parent.mkdir(exist_ok=True)
        with output.open("x", encoding="utf-8") as stream:
            try:
                check(options.executable, options.screenshot, outcomes)
            finally:
                json.dump(
                    {
                        "schema": 1,
                        "target": "board",
                        "revision": options.revision,
                        "cases": [{"id": key, "result": value} for key, value in outcomes.items()],
                    },
                    stream,
                )
    else:
        check(options.executable, options.screenshot, outcomes)
