"""Drives the real app in Chrome: every page, every control, three screen sizes, and an accessibility check."""
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import expect, sync_playwright

from app import main

SIZES = {"desktop": (1366, 900), "tablet": (820, 1100), "phone": (375, 780)}
AXE = (Path(__file__).parent / "vendor/axe.min.js").read_text("utf-8")


@pytest.fixture(scope="module")
def chrome():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(main.app, port=port, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(.05)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        yield b, f"http://127.0.0.1:{port}/"
        b.close()
    server.should_exit = True


@pytest.fixture
def page(chrome, desk, monkeypatch):
    monkeypatch.setattr(main, "desk", desk)
    ctx = chrome[0].new_context(viewport={"width": 1366, "height": 900}, base_url=chrome[1], reduced_motion="reduce")
    ctx.set_default_timeout(6000)
    pg = ctx.new_page()
    pg.problems = []
    pg.on("console", lambda m: m.type in ("error", "warning") and pg.problems.append(m.text))
    pg.on("pageerror", lambda e: pg.problems.append(str(e)))
    yield pg
    ctx.close()


def go(page, path):
    page.goto("#/" + path)
    page.wait_for_selector("main h1")
    page.wait_for_load_state("networkidle")


def who(desk, status, season=None):
    return next(a["id"] for a in desk.listed() if a["status"] == status and (season is None or bool(desk.season[a["id"] - 1]) is season))


def test_from_the_list_to_a_loan_to_the_next_year(page, desk):
    go(page, "")
    expect(page.locator(".people a")).to_have_count(24)
    page.locator(f'a[href="#/applicant/{who(desk, "full", True)}"]').click()
    page.get_by_role("button", name="Lend ₹").click()
    expect(page.locator("h1")).to_contain_text("You lent ₹")
    expect(page.locator(".letter")).to_contain_text("smaller in your weak months")
    page.get_by_role("button", name="A normal year").click()
    expect(page.get_by_text("What really happened")).to_be_visible()
    page.get_by_role("link", name="Log").click()
    expect(page.locator("tr")).to_have_count(2)
    assert page.problems == []


def test_moving_the_loan_changes_the_water(page, desk):
    go(page, f"applicant/{who(desk, 'decline')}")
    before = page.locator(".wave").first.get_attribute("d")
    expect(page.locator(".facts")).to_contain_text("Outside our limits")
    page.locator("#loan").fill("10000")
    expect(page.locator("output")).to_have_text("₹10,000")
    assert page.locator(".wave").first.get_attribute("d") != before
    expect(page.get_by_role("button", name="Lend ₹10,000")).to_be_visible()


def test_the_late_season_check(page, desk):
    go(page, f"applicant/{who(desk, 'full', True)}")
    page.get_by_label("Season 2 months late").check()
    expect(page.locator(".facts")).to_contain_text("If the season is late")
    page.get_by_label("Equal instalments").check()
    expect(page.locator(".terms")).to_contain_text("equal instalments")
    page.locator(".hit").nth(4).hover()
    expect(page.locator(".tip")).to_contain_text("If the season is late")


def test_a_shop_without_a_season_cannot_get_a_seasonal_plan(page, desk):
    go(page, f"applicant/{who(desk, 'full', False)}")
    expect(page.get_by_label("Seasonal instalments")).to_be_disabled()


def test_a_suspicious_applicant_needs_a_note_and_shows_proof(page, desk):
    go(page, f"applicant/{who(desk, 'check')}")
    page.get_by_role("button", name="Show the bank entries").first.click()
    expect(page.locator(".proof")).to_contain_text("went back")
    page.get_by_role("button", name="Lend ₹").click()
    expect(page.locator(".error")).to_contain_text("Write what you checked")
    page.get_by_label("Note").fill("Spoke to the other firm, it is a real supplier")
    page.get_by_role("button", name="Lend ₹").click()
    expect(page.locator("h1")).to_contain_text("You lent")


def test_declining_and_starting_again(page, desk):
    go(page, f"applicant/{who(desk, 'decline')}")
    page.get_by_role("button", name="Decline").click()
    expect(page.locator(".letter")).to_contain_text("The main reasons are")
    page.get_by_role("button", name="Season 2 months late").click()
    expect(page.locator(".next")).not_to_contain_text("A real lender")
    go(page, "log")
    page.get_by_text("Start the practice again").click()
    page.get_by_role("button", name="Clear everything").click()
    expect(page.locator("h1")).to_have_text("24 businesses are waiting for an answer")


def test_a_stopped_server_is_explained(page):
    go(page, "log")
    page.route("**/api/**", lambda r: r.abort())
    page.goto("#/results")
    expect(page.get_by_text("Lehar isn't running")).to_be_visible()


@pytest.mark.parametrize("size", SIZES)
def test_every_page_fits_and_is_accessible(page, desk, size):
    page.set_viewport_size(dict(zip(("width", "height"), SIZES[size])))
    done = who(desk, "decline")
    desk.decide(done, "decline", 0, False, "")
    for path in ("", f"applicant/{who(desk, 'smaller')}", f"applicant/{who(desk, 'check')}", f"applicant/{done}", "log", "results"):
        go(page, path)
        page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{path} is wider than a {size}"
        page.evaluate(AXE)
        found = page.evaluate("axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice']}).then(r => r.violations.map(v => v.id + ': ' + v.nodes[0].html.slice(0, 200)))")
        assert found == [], f"{path} on {size}: {found}"
    assert page.problems == []
