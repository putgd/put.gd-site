"""Offline tests for the nightly test report: tools/nightly_report.py and public/_site/nightly-report.js."""
import contextlib
import html.parser
import io
import json
import os
import pathlib
import re
import subprocess
import unittest

import nightly_report as report

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = (HERE / "nightly_report.html").read_text()
CHECKS = ["Region", "Recording → upload", "Tray menu"]
DESKTOPS = ["mint (ubuntu24.04)", "aurora (appimage)"]
PLACES = ["S3", "Imgur (anonymous)"]
HOSTILE = "<img src=x onerror=alert(1)>\"'&<!--report--><script>alert(2)</script>"
BUILT = "2026-12-29T14:35:00Z"


def folder(version):
    year, day, _ = version.split(".")
    return f"20{year}-{day[:-2]:0>2}-{day[-2:]}-nightly-{version}"


def record(version="26.1229.12248", ran="2026-12-29T12:30:34Z", checks=CHECKS, desktops=DESKTOPS, places=PLACES, marks=None, notes=(), end=""):
    """A record as putgd/lab's nightly/evidence.py writes it. `marks` overrides (desktop or place, check or None)."""
    marks = marks or {}
    lines = [f"# Nightly checks for v{version}-nightly", "", "Build " + "a" * 40, "Driver " + "b" * 40, "",
             "The lab ran these checks in Kubernetes desktop containers.", "", f"Release: **v{version}-nightly** · {ran}", "",
             "### Kubernetes desktop checks", "", "| Desktop | " + " | ".join(checks) + " |", "| --- |" + " --- |" * len(checks)]
    lines += [f"| {d} | " + " | ".join(marks.get((d, c), "🟢") for c in checks) + " |" for d in desktops]
    lines += ["", f"#### {report.MONITOR}", "", f"- {marks.get(('monitor', None), '🟢')} aurora (appimage)", "",
              f"#### {report.DESTINATIONS}", "", *(f"- {marks.get((p, None), '🟢')} {p}" for p in places), "",
              "🟢 Passed · 🔴 Failed · ⚪ Not verified · ➖ Unsupported", "",
              "The recording checks use virtual displays. Provider checks use synthetic files.", "",
              *(f"- {note}" for note in notes), end]
    return "\n".join(lines) + "\n"


def parse(version="26.1229.12248", **changes):
    return report.parse(folder(version), record(version, **changes))


def release(version, published):
    return {"tag_name": f"v{version}-nightly", "published_at": published, "prerelease": True, "draft": False,
            "assets": [{"name": "SHA256SUMS"}, {"name": "release-builds.json"}]}


TESTED = release("26.1229.12248", "2026-12-29T11:50:00Z")
NEWER = release("26.1230.12439", "2026-12-30T03:52:57Z")


def page(*runs, releases=(TESTED,), destination_day=None, sizes=None, built=BUILT):
    return report.page(TEMPLATE, list(runs), list(releases), destination_day, sizes or {}, built)


def text(source):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", source))


def card(source):
    return text(re.search(r'<div class="report-card.*?</div>', source, re.S)[0])


class Verdicts(unittest.TestCase):
    def test_everything_passed(self):
        out = page(parse())
        self.assertIn("Passed All 9 checks passed. put.gd 26.1229.12248 nightly", card(out))
        self.assertIn('datetime="2026-12-29T12:30:34Z"', out)
        self.assertNotIn("What failed", out)

    def test_a_failed_run_says_what_failed_where_and_since_when(self):
        tray = {(d, "Tray menu"): "🔴" for d in DESKTOPS}
        before = parse("26.1227.11876", ran="2026-12-28T12:30:10Z", marks={(DESKTOPS[0], "Tray menu"): "🔴"})
        good = parse("26.1226.11860", ran="2026-12-27T12:30:05Z")
        out = page(parse(marks=tray, notes=[f"{d} · Tray menu · 🔴 → 🔴" for d in DESKTOPS]), before, good)
        self.assertIn("Failed 2 of 9 checks failed. Failing: Tray menu.", card(out))
        words = text(out)
        self.assertIn("Tray menu on both desktops.", words)
        self.assertIn("Failing since 26.1227.11876 for Linux Mint.", words)
        self.assertIn("New for Aurora: it worked in the nightly tested before.", words)
        self.assertIn("It was tried twice.", words)
        self.assertNotIn("report-passed report-card", out)

    def test_a_check_that_was_unsupported_before_did_not_work_before(self):
        mark = (DESKTOPS[0], "Region")
        out = page(parse(marks={mark: "🔴"}), parse("26.1227.11876", marks={mark: "➖"}))
        self.assertIn("1 of 9 checks failed", card(out))
        self.assertNotIn("it worked", out)

    def test_unverified_and_unsupported_never_pass(self):
        out = page(parse(marks={(DESKTOPS[0], "Region"): "⚪", (DESKTOPS[1], "Region"): "➖"}))
        self.assertIn("Not fully checked 1 of 9 checks has no clear result, 1 not supported.", card(out))
        self.assertRegex(out, r'<td class="is-unverified">.*?Not verified</span></td><td class="is-unsupported">.*?Unsupported</span></td>')
        self.assertIn("All 8 checks that could run passed, 1 not supported.", card(page(parse(marks={(DESKTOPS[1], "Region"): "➖"}))))

    def test_a_second_try_is_visible(self):
        run = parse(notes=["mint (ubuntu24.04) · Recording → upload · ⚪ → 🟢"])
        self.assertEqual(run.find("mint (ubuntu24.04)", "Recording → upload").status, "retried")
        run_long = parse(notes=["aurora (appimage) · Two-minute recording · 🔴 → 🟢"])
        self.assertEqual(run_long.find("aurora (appimage)", report.MONITOR).status, "retried")
        self.assertRegex(text(page(run)), r"Needed a second try .*? Linux Mint : Recording → upload")

    def test_a_long_recording_does_not_count_as_one_of_the_table_checks(self):
        tries = [f"aurora (appimage) · {name} · ⚪ → 🟢" for name in [*CHECKS, "Two-minute recording"]]
        self.assertIn("Aurora : Recording → upload, Tray menu, Long recording ", text(page(parse(notes=tries[1:]))))
        self.assertIn("Aurora : all 3 checks in the table below, Long recording ", text(page(parse(notes=tries))))

    def test_a_destination_problem_after_the_run_takes_the_pass_away(self):
        out = page(parse(), destination_day="2026-12-30")
        self.assertIn("Needs attention", card(out))
        self.assertLess(out.index("Upload destinations needed attention"), out.index("report-card"))
        # A calendar day has no time zone, so the script must not move it.
        self.assertIn("needed attention on December 30, 2026</strong>", out)


class Records(unittest.TestCase):
    def test_new_checks_desktops_and_destinations_appear_by_themselves(self):
        run = parse(checks=[*CHECKS, "Brand new check"], desktops=[*DESKTOPS, "newos (deb)"], places=[*PLACES, "Backblaze B2"],
                    marks={("Backblaze B2", None): "🔴"}, notes=["Backblaze B2 · Provider verification failed"])
        out = page(run)
        for name in ("Brand new check", "newos", "Backblaze B2"):
            self.assertIn(name, out)
        self.assertIn("Upload destinations for Backblaze B2.", text(out))
        self.assertIn("Provider verification failed.", text(out))

    def test_an_unknown_mark_is_not_a_pass(self):
        for mark in ("🟡", "✅", "", "🟢🟢"):
            with self.subTest(mark=mark):
                self.assertIn("Not fully checked", card(page(parse(marks={(DESKTOPS[0], "Region"): mark}))))
        self.assertIn("Not fully checked", card(page(parse(marks={("S3", None): "✅"}))))

    def test_a_contradicting_or_unknown_second_try_is_not_a_pass(self):
        for marks in ("🔴 → 🔴", "🔴 → 🟡", "🟡 → 🟢", "🔴 → "):
            with self.subTest(marks=marks):
                self.assertIn("Not fully checked", card(page(parse(notes=[f"mint (ubuntu24.04) · Region · {marks}"]))))

    def test_a_note_nobody_understands_is_shown_and_not_a_pass(self):
        for note in ("mint (ubuntu24.04) · Recording → upload", "newos (deb) · Region · 🔴 → 🟢", "Something else"):
            with self.subTest(note=note):
                out = page(parse(notes=[note]))
                self.assertIn("Not fully checked The record has 1 note this page doesn't understand.", card(out).replace("&#x27;", "'"))
                self.assertIn(f"<li>{note}</li>", out)

    def test_an_explained_problem_beside_a_pass_is_not_a_pass(self):
        self.assertIn("Not fully checked", card(page(parse(notes=["S3 · Cleanup unconfirmed, further uploads paused"]))))

    def test_results_missing_since_the_last_record_are_not_a_pass(self):
        out = page(parse(desktops=DESKTOPS[:1], places=PLACES[:1]), parse("26.1227.11876"))
        self.assertIn("Not fully checked 4 of 9 checks have no clear result.", card(out))
        self.assertIn("Missing from the record", out)

    def test_repeated_omissions_do_not_bring_the_pass_back(self):
        cut = [parse(v, desktops=DESKTOPS[:1]) for v in ("26.1229.12248", "26.1228.4", "26.1228.3", "26.1228.2")]
        full = parse("26.1227.11876")
        self.assertIn("Not fully checked", card(page(*cut[:2], full)))
        self.assertIn("Not fully checked", card(page(*cut[:3], full)))
        # After that the desktop counts as retired, or removing one would block every pass for a month.
        self.assertIn("Passed All 6 checks passed.", card(page(*cut, full)))

    def test_changed_or_cut_records_are_unreadable(self):
        good = record()
        broken = {"empty": "", "no table": good.replace("| Desktop |", "| Machine |"), "short row": good.replace("| 🟢 | 🟢 | 🟢 |", "| 🟢 | 🟢 |", 1),
                  "cut row": good[:good.index("| aurora") + 20], "other version": good.replace("Release: **v26.1229.12248", "Release: **v26.1229.1"),
                  "other title": good.replace("# Nightly checks", "# Some checks"), "bad date": good.replace("2026-12-29T12", "2026-13-29T12"),
                  "empty list": good.replace("- 🟢 S3\n- 🟢 Imgur (anonymous)\n", ""), "same check twice": good.replace("Tray menu", "Region"),
                  "same desktop twice": good.replace("aurora (appimage) |", "mint (ubuntu24.04) |")}
        for name, source in broken.items():
            with self.subTest(name), self.assertRaises(report.Unreadable):
                report.parse(folder("26.1229.12248"), source)

    def test_an_unreadable_newest_record_is_shown_instead_of_the_older_pass(self):
        out = page(report.Run(folder("26.1229.12248"), "26.1229.12248", readable=False), parse("26.1227.11876"))
        self.assertIn("Results can't be read", card(out))
        self.assertNotIn("Passed", card(out))
        self.assertLess(out.index("report-card"), out.index("26.1227.11876"))

    def test_no_record_at_all(self):
        self.assertIn("No nightly has been tested yet", card(page()))


class Elements(html.parser.HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.found = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.found.append((tag, tuple(sorted(name for name, _ in attrs))))


class Hostile(unittest.TestCase):
    def test_text_from_a_record_never_becomes_markup(self):
        def scene(bad):
            run = parse(checks=[*CHECKS, bad + "c"], desktops=[*DESKTOPS, bad + "d"], places=[*PLACES, bad + "p"],
                        marks={(DESKTOPS[0], bad + "c"): "🔴", (bad + "d", "Region"): "🔴", (bad + "p", None): "🔴"},
                        notes=[f"{bad}p · {bad}", f"mint (ubuntu24.04) · {bad}c · 🔴 → 🔴"], end=f"\n### Screenshots from passing checks\n\n#### x\n\n![{bad} · {bad}](mint-region.webp)")
            return page(run, parse("26.1227.11876", checks=[*CHECKS, bad + "c"]), sizes={"mint-region.webp": (9, 9)})
        hostile, plain = scene(HOSTILE), scene("harmless")
        self.assertEqual(Elements(hostile).found, Elements(plain).found)
        self.assertEqual(hostile.count("<script"), TEMPLATE.count("<script"))
        self.assertIn("&lt;script&gt;alert(2)", hostile)

    def test_only_exact_folder_and_picture_names_are_used(self):
        for name in ("2026-12-25-nightly-history", "2026-12-26-nightly-screenshots-26.1225.11794", "2026-12-29-nightly-26.1229.1/../x",
                     "2026-12-29-nightly-26.1229.12248\n", '2026-12-29-nightly-26.1229.12248"onload="x'):
            self.assertIsNone(report.FOLDER.fullmatch(name), name)
        run = parse(end="![a](https://example.com/x.webp)\n![a](../../mint-region.webp)\n![a](mint-region.svg)\n![a](mint-region.webp)")
        self.assertEqual([name for _, name in run.pictures], ["mint-region.webp"])

    def test_only_plain_webp_pictures_are_published(self):
        good = b"RIFF\x20\0\0\0WEBPVP8 \x14\0\0\0\x30\x01\0\x9d\x01\x2a\xc0\x03\x58\x02" + b"\0" * 10
        self.assertEqual(report.picture_size(good), (960, 600))
        for bad in (b"", b"<svg onload=alert(1)>" + good, good.replace(b"VP8 ", b"VP8X"), good + b"\0" * report.MAX_PICTURE):
            self.assertIsNone(report.picture_size(bad))


class Waiting(unittest.TestCase):
    def test_the_page_names_a_newer_nightly_without_results(self):
        out = page(parse(), releases=[NEWER, TESTED])
        self.assertIn('data-waiting="2026-12-30T03:52:57Z"', out)
        self.assertIn("The newest nightly hasn't been tested yet. put.gd 26.1230.12439 nightly came out", text(out))
        self.assertLess(out.index('data-notice="waiting"'), out.index("report-card"))
        self.assertIn('data-waiting=""', page(parse()))

    def test_only_complete_public_nightlies_wait(self):
        later = [dict(NEWER, draft=True), dict(NEWER, prerelease=False), dict(NEWER, assets=[]), dict(NEWER, published_at=None),
                 dict(NEWER, tag_name="v26.1230.12439"), dict(NEWER, tag_name="sources-v26.1230.12439-nightly-files")]
        self.assertEqual(report.untested([*later, TESTED], "26.1229.12248"), [])
        with self.assertRaises(RuntimeError):
            report.untested([], "26.1229.12248")

    def test_versions_sort_as_numbers(self):
        listing = [release("26.1229.9999", "2026-12-29T01:00:00Z"), TESTED, release("27.101.1", "2027-01-01T01:00:00Z")]
        self.assertEqual([v for _, v in report.untested(listing, "26.1229.12248")], ["27.101.1"])

    def test_the_visitors_clock_decides_what_is_late(self):
        for zone in ("UTC", "America/Chicago", "Pacific/Kiritimati"):
            with self.subTest(zone):
                run = subprocess.run(["node", "--test", str(HERE / "nightly_report.test.js")], capture_output=True, text=True,
                                     env={**os.environ, "TZ": zone})
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


class Reading(unittest.TestCase):
    def evidence(self, files):
        def get(url, accept=""):
            path = url.removeprefix(report.API)
            if path == "/commits/main":
                return b'{"sha": "c1"}'
            if path == "/git/trees/c1":
                return b'{"tree": [{"path": "records", "sha": "t1"}]}'
            if path == "/git/trees/t1":
                return json.dumps({"truncated": False, "tree": [{"path": name} for name in files]}).encode()
            self.assertTrue(path.endswith("/README.md?ref=c1"), path)
            return files[path.split("/")[3]].encode()
        return report.Evidence(get)

    def test_newest_version_first_and_a_broken_record_stays_in_place(self):
        names = [folder(v) for v in ("26.1226.11850", "26.1226.11860", "26.1229.12248")]
        files = {names[0]: record("26.1226.11850"), names[1]: record("26.1226.11860"), names[2]: "changed",
                 "2026-12-25-nightly-history": "", "2026-12-28-destination-checks": "", "2026-12-26-something-else": ""}
        evidence = self.evidence(files)
        with contextlib.redirect_stderr(io.StringIO()):
            runs = evidence.runs()
        self.assertEqual([(r.version, r.readable) for r in runs], [("26.1229.12248", False), ("26.1226.11860", True), ("26.1226.11850", True)])
        self.assertIsNone(evidence.later_destination_check(parse()))
        self.assertEqual(evidence.later_destination_check(parse("26.1226.11860", ran="2026-12-27T12:30:05Z")), "2026-12-28")

    def test_the_template_is_a_normal_site_page(self):
        script = TEMPLATE.index('<script src="/_site/season.js"></script>')
        self.assertLess(TEMPLATE.index('href="/_site/site.css"'), script)
        self.assertLess(script, TEMPLATE.index("<body"))
        self.assertNotRegex(TEMPLATE, r'src="(?!/_site/)')
        for status in report.WORDS:
            self.assertIn(f'id="mark-{status}"', TEMPLATE)


if __name__ == "__main__":
    unittest.main()
