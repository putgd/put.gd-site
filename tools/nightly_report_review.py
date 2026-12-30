#!/usr/bin/env python3
"""Check the nightly test report in a real browser and take its pictures. The Check workflow runs this.

    python3 tools/nightly_report_review.py --out DIR

Needs public/nightly-report.html from tools/nightly_report.py, Playwright and the system Chrome.
"""
import argparse
import datetime as dt
import pathlib
import sys

from playwright.sync_api import sync_playwright

import nightly_report as report
import season_review
import test_nightly_report as fixtures

SIZES = {"desktop": (1280, 900), "phone": (390, 844), "small": (320, 640)}
FACTS = """() => ({
  overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  notices: [...document.querySelectorAll('[data-notice]')].filter((n) => !n.hidden).map((n) => n.dataset.notice),
  old: document.querySelector('[data-report]').classList.contains('is-old'),
  tested: (document.querySelector('.report-facts') || {}).textContent,
  broken: [...document.images].filter((i) => i.loading !== 'lazy' && !i.naturalWidth).length,
  small: [...document.querySelectorAll('.report-body summary, .report-scroll')].filter((n) => n.getBoundingClientRect().height < 24).length,
})"""


def scenes():
    """Pages the published records can't show on demand, each with the clock it's seen at."""
    good, bad = fixtures.parse(), fixtures.parse(
        checks=[*fixtures.CHECKS, fixtures.HOSTILE], marks={("mint (ubuntu24.04)", "Region"): "⚪", ("aurora (appimage)", "Region"): "➖",
                                                           ("mint (ubuntu24.04)", fixtures.HOSTILE): "🟡", ("S3", None): "🔴"},
        notes=["aurora (appimage) · Tray menu · 🔴 → 🟢", f"S3 · {fixtures.HOSTILE}"])
    both = [fixtures.NEWER, fixtures.TESTED]
    return {"passed": (fixtures.page(good), "2026-12-29T15:10:00Z", []),
            "waiting": (fixtures.page(good, releases=both, built="2026-12-30T04:00:00Z"), "2026-12-30T04:30:00Z", ["waiting"]),
            "destination-problem": (fixtures.page(good, destination_day="2026-12-30", built="2026-12-30T13:21:00Z"), "2026-12-30T14:10:00Z", []),
            "late": (fixtures.page(good, releases=both, built="2026-12-30T14:36:00Z"), "2026-12-30T15:10:00Z", ["late"]),
            "out-of-date": (fixtures.page(good, releases=both, built="2026-12-30T12:17:00Z"), "2026-12-30T15:10:00Z", ["stale"]),
            "hostile-and-unknown": (fixtures.page(bad, good), "2026-12-29T15:10:00Z", []),
            "unreadable": (fixtures.page(report.Run(good.folder, good.version, readable=False)), "2026-12-29T15:10:00Z", [])}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=pathlib.Path, required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    live = (season_review.PUBLIC / "nightly-report.html").read_text()
    pages = {"live": (live, None, None), **scenes()}
    results = []
    server, base = season_review.serve()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        for name, (source, clock, notices) in pages.items():
            for scheme in ("dark", "light"):
                for size, (width, height) in SIZES.items():
                    tag = f"{name} {scheme} {size}"
                    context = browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme,
                                                  timezone_id="America/Chicago", reduced_motion="reduce")
                    view = context.new_page()
                    if clock:
                        view.clock.set_fixed_time(dt.datetime.fromisoformat(clock))
                    errors, foreign = [], []
                    view.on("pageerror", lambda error: errors.append(str(error)))
                    view.on("dialog", lambda dialog: (errors.append("dialog"), dialog.dismiss()))
                    view.on("request", lambda request: None if request.url.startswith(base) else foreign.append(request.url))
                    view.route("**/nightly-report", lambda route: route.fulfill(content_type="text/html; charset=utf-8", body=source))
                    view.goto(f"{base}/nightly-report", wait_until="networkidle")
                    facts = view.evaluate(FACTS)
                    expect = lambda what, ok, detail="": season_review.expect(results, f"{tag}: {what}", ok, detail)
                    expect("no sideways scrolling", facts["overflow"] <= 0, facts["overflow"])
                    expect("no script errors", not errors, errors)
                    expect("no requests to other sites", not foreign, foreign)
                    expect("pictures load", not facts["broken"])
                    expect("controls are big enough", not facts["small"])
                    if name != "unreadable":
                        expect("local 12-hour time", "AM" in facts["tested"] and "UTC" not in facts["tested"], facts["tested"])
                    if notices is not None:
                        expect(f"notices {notices}", facts["notices"] == notices, facts["notices"])
                        expect("an old result looks old", facts["old"] == bool({"late", "stale"} & set(notices)))
                    if size != "small" and (name == "live" or scheme == "dark"):
                        for picture in view.locator(".report-pictures img").all():
                            picture.scroll_into_view_if_needed()
                        view.wait_for_load_state("networkidle")
                        expect("record pictures load", view.evaluate("[...document.images].every((i) => i.naturalWidth)"))
                        view.evaluate("scrollTo(0, 0)")
                        view.screenshot(path=out / f"{name}-{scheme}-{size}.png")
                        view.screenshot(path=out / f"{name}-{scheme}-{size}-full.png", full_page=True)
                    context.close()

        # The keyboard alone reaches the grid and opens an earlier nightly.
        view = browser.new_page(viewport={"width": 390, "height": 844})
        view.route("**/nightly-report", lambda route: route.fulfill(content_type="text/html; charset=utf-8", body=live))
        view.goto(f"{base}/nightly-report")
        reached = set()
        for _ in range(60):
            view.keyboard.press("Tab")
            reached.add(view.evaluate("document.activeElement.className || document.activeElement.tagName"))
            if view.evaluate("document.activeElement.tagName") == "SUMMARY":
                break
        view.keyboard.press("Enter")
        season_review.expect(results, "keyboard: grid can be reached", "report-scroll" in reached, reached)
        season_review.expect(results, "keyboard: an earlier nightly opens", view.locator("details[open]").count() == 1)
        view.screenshot(path=out / "earlier-nightly-open-phone.png")

        # Without JavaScript the finished page still names the result, its time and the waiting nightly.
        context = browser.new_context(java_script_enabled=False)
        view = context.new_page()
        waiting = pages["waiting"][0]
        view.route("**/nightly-report", lambda route: route.fulfill(content_type="text/html; charset=utf-8", body=waiting))
        view.goto(f"{base}/nightly-report")
        season_review.expect(results, "no JavaScript: time and waiting nightly", "12:30 PM UTC" in view.inner_text(".report-facts")
                             and view.locator('[data-notice="waiting"]').is_visible())
        browser.close()
    server.shutdown()
    failed = [name for name, ok, _ in results if not ok]
    print(f"{len(results) - len(failed)} of {len(results)} browser checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
