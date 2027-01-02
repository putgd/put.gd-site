#!/usr/bin/env python3
"""Build app.put.gd/nightly-report from the nightly records in putgd/put.gd-evidence.

    tools/nightly_report.py --releases github-releases.json

Writes public/nightly-report.html and copies the newest record's pictures to public/nightly-report/.
Records are Markdown written by the lab (putgd/lab, nightly/evidence.py). Checks, desktops and
destinations are read from each record, never listed here; NAMES and ABOUT only make known ones
friendlier. Everything in a record is untrusted text: it reaches the page through esc() only, and
links and file names are built from names that match a strict pattern.

A record that can't be understood is shown as unreadable. It's never skipped in favour of an older pass.
The page holds facts and UTC times; public/_site/nightly-report.js works out what is late or old.
"""
import argparse
import dataclasses
import datetime as dt
import html
import json
import os
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = "putgd/put.gd-evidence"
API = f"https://api.github.com/repos/{REPO}"
KEEP = 30                 # Nightlies on the page, the newest one included.
RECENT = 3                # A result that one of this many nightlies before had is missed. Then it counts as retired.
MAX_RECORD = 64 * 1024
MAX_PICTURE = 256 * 1024

FOLDER = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}-nightly-([0-9]{2}\.[0-9]{3,4}\.[0-9]{1,9})")
DESTINATION_FOLDER = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2})-destination-checks")
NIGHTLY = re.compile(r"v([0-9]{2}\.[0-9]{3,4}\.[0-9]{1,9})-nightly")
RELEASE = re.compile(r"Release: \*\*v([0-9.]+)-nightly\*\* · ([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)")
PICTURE = re.compile(r"!\[([^\]]*)\]\(([a-z0-9-]+-[a-z_]+\.webp)\)")
RULE = re.compile(r"\|(?: *:?-+:? *\|)+")

MARKS = {"🟢": "passed", "🔴": "failed", "⚪": "unverified", "➖": "unsupported"}
WORDS = {"passed": "Passed", "retried": "Passed on the second try", "failed": "Failed",
         "unverified": "Not verified", "unsupported": "Unsupported", "unknown": "Unknown result"}
SHORT = {"retried": "2nd try", "failed": "Failed", "unverified": "Not verified",
         "unsupported": "Unsupported", "unknown": "Unknown"}
LEGEND = {"passed": "It worked.", "retried": "It failed or couldn't finish, then worked on a fresh desktop.", "failed": "It didn't work.",
          "unverified": "The test couldn't run or finish, so nobody knows.", "unsupported": "This desktop can't do it.",
          "unknown": "The record has a result this page doesn't know."}

# Friendlier names for what the lab tests today. Anything else is shown as the record names it.
NAMES = {"ubuntu": "Ubuntu 26.04", "kubuntu": "Kubuntu 26.04", "ubuntu2610": "Ubuntu 26.10", "kubuntu2610": "Kubuntu 26.10",
         "mint": "Linux Mint", "gnome44": "Fedora GNOME", "budgie": "Fedora Budgie",
         "aurora": "Aurora", "omarchy": "Omarchy", "nixos-hyprland": "NixOS Hyprland"}
PACKAGES = {"ubuntu24.04": "Ubuntu 24.04 package", "ubuntu26.04": "Ubuntu 26.04 package", "fedora44": "Fedora 44 package",
            "fedora45": "Fedora 45 package", "archlinux": "Arch package", "appimage": "AppImage"}
MONITOR = "Two-minute monitor recording under load"
MONITOR_NOTE = "Two-minute recording"  # What the lab calls it in a note about a second try.
DESTINATIONS = "Live destination tests on Mint"
GROUPS = {MONITOR: "Long recording", DESTINATIONS: "Upload destinations"}
ABOUT = {
    "Idle memory": "put.gd uses little memory while it waits.",
    "Region": "Select part of the screen and upload it.",
    "Window / desktop": "Capture one window, then the whole desktop, and upload both.",
    "Recording → upload": "Record part of the screen and upload the clip.",
    "Edit → upload": "Draw on a picture, cover part of it and upload the result.",
    "Link → browser": "Copy an upload's link from History and open it in a browser.",
    "History delete": "Delete an upload from History, so its link stops working.",
    "Auto-copy": "The link is on the clipboard once the upload is done.",
    "Upload clipboard": "Upload a picture, a file and text from the clipboard.",
    "Copy image": "Copy a picture from History to the clipboard.",
    "Survives exit": "The copied link is still there after put.gd quits.",
    "Right-click upload": "Upload files from the file manager's right-click menu.",
    "Window recording": "Record a single window.",
    "Tray menu": "Open the tray icon's menu and start a capture from it.",
    "Copy text / redact": "Copy the text in a picture and cover private details.",
    MONITOR: "Record the whole screen for two minutes while the computer is busy.",
    DESTINATIONS: "Upload a made-up file to the real service from Linux Mint.",
}


class Unreadable(ValueError):
    """The record isn't in a form this page understands."""


@dataclasses.dataclass
class Result:
    where: str          # A desktop or a destination, as the record names it.
    check: str          # A table column, or the heading of a list.
    status: str
    note: str = ""


@dataclasses.dataclass
class Run:
    folder: str
    version: str
    ran: str = ""
    checks: list = dataclasses.field(default_factory=list)
    desktops: list = dataclasses.field(default_factory=list)
    grid: dict = dataclasses.field(default_factory=dict)      # (desktop, check) -> Result
    groups: dict = dataclasses.field(default_factory=dict)    # heading -> [Result]
    pictures: list = dataclasses.field(default_factory=list)  # (caption, file name)
    strays: list = dataclasses.field(default_factory=list)    # Notes this page doesn't understand.
    readable: bool = True

    def results(self):
        return [*self.grid.values(), *(r for group in self.groups.values() for r in group)]

    def having(self, *statuses):
        return [r for r in self.results() if r.status in statuses]

    def find(self, where, check):
        return next((r for r in self.results() if (r.where, r.check) == (where, check)), None)

    def verdict(self):
        if not self.readable:
            return "unknown"
        if self.having("failed"):
            return "failed"
        return "unverified" if self.strays or self.having("unverified", "unknown") or not self.having("passed", "retried") else "passed"


def number(version):
    return tuple(int(part) for part in version.split("."))


# Reading

def cells(line):
    line = line.strip()
    if not (line.startswith("|") and line.endswith("|")):
        raise Unreadable("a table row has no end")
    return [cell.strip() for cell in line[1:-1].split("|")]


def unique(names):
    if not all(names) or len(set(names)) != len(names):
        raise Unreadable("a name is empty or used twice")
    return names


def parse(folder, text):
    """Read one record. Raises Unreadable rather than guessing."""
    version = FOLDER.fullmatch(folder)[1]
    lines = [line.rstrip() for line in text.splitlines()]
    release = [m for line in lines if (m := RELEASE.fullmatch(line))]
    if (len(release) != 1 or release[0][1] != version
            or [line for line in lines if line.startswith("# ")] != [f"# Nightly checks for v{version}-nightly"]):
        raise Unreadable("the title or the release line is missing or names another version")
    try:
        dt.datetime.strptime(release[0][2], "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as error:
        raise Unreadable("the run has no valid time") from error
    run = Run(folder, version, release[0][2])

    tables = [i for i, line in enumerate(lines) if line.startswith("| Desktop |")]
    if len(tables) != 1 or tables[0] + 1 >= len(lines) or not RULE.fullmatch(lines[tables[0] + 1]):
        raise Unreadable("the table of checks is missing")
    run.checks = unique(cells(lines[tables[0]])[1:])
    at = tables[0] + 2
    while at < len(lines) and lines[at].startswith("|"):
        desktop, *marks = cells(lines[at])
        if len(marks) != len(run.checks):
            raise Unreadable("a desktop has more or fewer results than there are checks")
        run.desktops.append(desktop)
        for check, mark in zip(run.checks, marks):
            run.grid[desktop, check] = Result(desktop, check, MARKS.get(mark, "unknown"))
        at += 1
    if not run.checks or not unique(run.desktops):
        raise Unreadable("the table of checks is empty")

    # After the table come lists of results under a heading, then loose notes, then pictures.
    group = None
    for line in lines[at:]:
        if line.startswith("### "):
            break
        if line.startswith("#### "):
            group = line[5:].strip()
            unique([*run.groups, group])
            run.groups[group] = []
        elif line.startswith("- ") and group:
            mark, _, name = line[2:].partition(" ")
            run.groups[group].append(Result(name.strip(), group, MARKS.get(mark, "unknown")))
        elif line.startswith("- "):
            remark(run, line[2:])
        elif line:
            group = None
    for results in run.groups.values():
        unique([r.where for r in results])
    if not all(run.groups.values()):
        raise Unreadable("a list of results is empty")
    run.pictures = [(m[1], m[2]) for line in lines if (m := PICTURE.fullmatch(line))]
    return run


def remark(run, text):
    """'DESKTOP · CHECK · 🔴 → 🟢' records a second try. 'DESTINATION · REASON' explains a result."""
    where, _, rest = text.partition(" · ")
    check, _, marks = rest.rpartition(" · ")
    first, arrow, final = marks.partition(" → ")
    result = run.find(where, MONITOR if check == MONITOR_NOTE else check)
    if check and arrow and result:
        if first not in MARKS or MARKS.get(final) != result.status:
            result.status = "unknown"
        elif result.status == "passed":
            result.status = "retried"
        else:
            result.note = "It was tried twice."
        return
    explained = [r for r in run.groups.get(DESTINATIONS, []) if r.where == where and rest]
    for result in explained:
        result.note = rest
        # The lab only explains results that need attention.
        if result.status == "passed":
            result.status = "unknown"
    if not explained:
        run.strays.append(text)


def fetch(url, accept="application/vnd.github+json"):
    request = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "put.gd-site"})
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read(8 << 20)


class Evidence:
    """The evidence repository at one commit."""

    def __init__(self, get=fetch):
        self.get = get
        self.commit = json.loads(get(f"{API}/commits/main"))["sha"]
        top = json.loads(get(f"{API}/git/trees/{self.commit}"))["tree"]
        tree = next(entry["sha"] for entry in top if entry["path"] == "records")
        listing = json.loads(get(f"{API}/git/trees/{tree}"))
        if listing["truncated"]:
            raise RuntimeError("GitHub returned only part of the record list")
        self.folders = [entry["path"] for entry in listing["tree"]]

    def file(self, folder, name):
        return self.get(f"{API}/contents/records/{folder}/{name}?ref={self.commit}", "application/vnd.github.raw+json")

    def runs(self):
        folders = {m[1]: folder for folder in self.folders if (m := FOLDER.fullmatch(folder))}
        out = []
        for version in sorted(folders, key=number, reverse=True)[:KEEP]:
            data = self.file(folders[version], "README.md")
            try:
                if len(data) > MAX_RECORD:
                    raise Unreadable("the record is too long")
                out.append(parse(folders[version], data.decode("utf-8")))
            except (Unreadable, UnicodeDecodeError) as problem:
                print(f"::warning::{folders[version]} can't be read: {type(problem).__name__}", file=sys.stderr)
                out.append(Run(folders[version], version, readable=False))
        return out

    def later_destination_check(self, run):
        """Between nightlies the lab only records upload destinations that need attention."""
        days = sorted(m[1] for folder in self.folders if (m := DESTINATION_FOLDER.fullmatch(folder)))
        return days[-1] if days and days[-1] > run.ran[:10] else None


def picture_size(data):
    """(width, height) of a plain WebP, the only kind the lab writes."""
    if len(data) > MAX_PICTURE or data[:4] != b"RIFF" or data[8:16] != b"WEBPVP8 " or data[23:26] != b"\x9d\x01\x2a":
        return None
    size = tuple(int.from_bytes(data[i:i + 2], "little") & 0x3FFF for i in (26, 28))
    return size if all(size) else None


def untested(listing, tested):
    """[(published, version)] of the nightlies newer than the tested one, oldest first.

    Like the lab (daily_cut.py), count only complete public prereleases: these two files name all the others.
    """
    nightlies = [(release["published_at"], m[1]) for release in listing
                 if (m := NIGHTLY.fullmatch(release["tag_name"])) and release["published_at"]
                 and release["prerelease"] and not release["draft"]
                 and {"SHA256SUMS", "release-builds.json"} <= {asset["name"] for asset in release["assets"]}]
    if not nightlies:
        raise RuntimeError("the release listing has no nightly, so nobody can tell whether one is waiting")
    return sorted(n for n in nightlies if tested is None or number(n[1]) > number(tested))


# Writing. Every value from a record or a release goes through esc().

def esc(text):
    return html.escape(str(text), quote=True)


def desktop_name(raw, package=False):
    """'mint (ubuntu24.04)' -> 'Linux Mint'; an unknown desktop keeps the record's name."""
    m = re.fullmatch(r"(\S+) \((\S+)\)", raw)
    if not m:
        return raw
    name = NAMES.get(m[1], m[1])
    return f"{name}, {PACKAGES.get(m[2], m[2])}" if package else name


def place(result):
    return result.where if result.check == DESTINATIONS else desktop_name(result.where)


def listed(names):
    names = list(dict.fromkeys(names))
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def plural(count, one, many=None):
    return f"{count} {one if count == 1 else many or one + 's'}"


def moment(iso, kind="full"):
    """A UTC time that nightly-report.js rewrites in the visitor's own time zone."""
    when = dt.datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ")
    text = f"{when:%B} {when.day}, {when.year}"
    if kind != "day":
        text += f", {when.hour % 12 or 12}:{when:%M %p} UTC"
    return f'<time datetime="{esc(iso)}" data-show="{kind}">{text}</time>'


def icon(status):
    return f'<svg class="mark mark-{status}" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><use href="#mark-{status}"/></svg>'


def record_link(run, text):
    return f'<a href="https://github.com/{REPO}/blob/main/records/{esc(run.folder)}/README.md">{text}</a>'


def missing(run, older):
    """What recent nightlies have a result for and this record doesn't mention, so a cut-off record can't pass."""
    if not run.readable:
        return []
    recent = {(r.where, r.check): r for past in [p for p in older if p.readable][:RECENT] for r in past.results()}
    return [r for key, r in recent.items() if not run.find(*key)]


def since(run, older, result):
    """(version, certain): the first nightly of the unbroken row of failures that ends with this one."""
    first = run.version
    for past in older:
        then = past.find(result.where, result.check)
        if then is not None and then.status in ("passed", "retried"):
            return first, True
        if then is None or then.status != "failed":
            return first, False
        first = past.version
    return first, False


def problems(run, statuses, older=()):
    """One line for each check with a result among `statuses`, naming where."""
    out = []
    for check in [*run.checks, *run.groups]:
        found = [r for r in run.having(*statuses) if r.check == check]
        if not found:
            continue
        total = len(run.desktops) if check in run.checks else len(run.groups[check])
        noun = "destinations" if check == DESTINATIONS else "desktops"
        where = (f"both {noun}" if total == 2 else f"all {total} {noun}") if len(found) == total > 1 else listed(place(r) for r in found)
        line = f"<strong>{esc(GROUPS.get(check, check))}</strong> {'for' if check == DESTINATIONS else 'on'} {esc(where)}."
        details = [ABOUT[check]] if check in ABOUT else []
        if statuses == ("failed",):
            starts = {}
            for r in found:
                starts.setdefault(since(run, older, r), []).append(place(r))
            for (version, certain), places in starts.items():
                who = "" if len(starts) == 1 else f" for {listed(places)}"
                if version != run.version:
                    details.append(f"Failing since {'' if certain else 'at least '}{version}{who}.")
                elif certain:
                    details.append(f"New{who}: it worked in the nightly tested before.")
        notes = list(dict.fromkeys(r.note for r in found if r.note))
        if len(notes) == 1 and all(r.note for r in found):
            details.append(notes[0].rstrip(".") + ".")
        else:
            details += [f"{place(r)}: {r.note.rstrip('.')}." for r in found if r.note]
        out.append(f"<li>{line} <span>{esc(' '.join(details))}</span></li>")
    return out


def second_tries(run):
    out = []
    for desktop in dict.fromkeys(r.where for r in run.having("retried")):
        checks = [r.check for r in run.having("retried") if r.where == desktop]
        if len(run.checks) > 1 and set(run.checks) <= set(checks):  # The whole column of the table, and maybe a long recording.
            checks = [f"all {len(run.checks)} desktop checks", *(c for c in checks if c not in run.checks)]
        what = ", ".join(GROUPS.get(c, c) for c in checks)
        out.append(f"<li><strong>{esc(desktop_name(desktop))}</strong>: {esc(what)}</li>")
    return out


def score(run, gone=()):
    total = len(run.results()) + len(gone)
    parts = [f"{len(run.having('failed'))} of {total} checks failed"] if run.having("failed") else []
    if not_known := len(run.having("unverified", "unknown")) + len(gone):
        have = "has" if not_known == 1 else "have"
        parts.append(f"{not_known} {have} no clear result" if parts else f"{not_known} of {total} checks {have} no clear result")
    if run.strays:
        parts.append(f"the record has {plural(len(run.strays), 'note')} this page doesn't understand")
    if not parts:
        parts.append(f"All {len(run.having('passed', 'retried'))} checks that could run passed" if run.having("unsupported")
                     else f"All {total} checks passed")
    if unsupported := len(run.having("unsupported")):
        parts.append(f"{unsupported} not supported")
    text = ", ".join(parts)
    return text[0].upper() + text[1:]


VERDICTS = {"passed": "Passed", "failed": "Failed", "unverified": "Not fully checked", "unknown": "Results can't be read",
            "attention": "Needs attention"}


def verdict_of(run, gone=()):
    verdict = run.verdict()
    return "unverified" if verdict == "passed" and gone else verdict


def card(run, gone, destination_day=None):
    verdict = verdict_of(run, gone)
    if verdict == "passed" and destination_day:
        verdict = "attention"
    if not run.readable:
        return (f'<div class="report-card report-unknown"><p class="label">Last tested nightly</p>'
                f'<p class="report-verdict">{icon("unknown")} {VERDICTS["unknown"]}</p>'
                f'<p>The record for put.gd {esc(run.version)} nightly isn\'t in a form this page understands. '
                f'{record_link(run, "Read the record")}.</p></div>')
    failing = dict.fromkeys(GROUPS.get(r.check, r.check) for r in run.having("failed"))
    failing = f" Failing: {listed(failing)}." if 0 < len(failing) < 4 else ""
    return (f'<div class="report-card report-{verdict}"><p class="label">Last tested nightly</p>'
            f'<p class="report-verdict">{icon("unverified" if verdict == "attention" else verdict)} {VERDICTS[verdict]}</p>'
            f'<p class="report-score">{esc(score(run, gone))}.{esc(failing)}</p>'
            f'<p class="report-facts">put.gd {esc(run.version)} nightly · tested {moment(run.ran)}<span data-ago="{esc(run.ran)}"></span></p></div>')


def cell(result):
    word = WORDS[result.status]
    short = SHORT.get(result.status)
    shown = f'<span class="report-word" aria-hidden="true">{short}</span>' if short else ""
    return f'<td class="is-{result.status}">{icon(result.status)}{shown}<span class="visually-hidden">{word}</span></td>'


def grid(run):
    head = "".join(f'<th scope="col"><span>{esc(desktop_name(d))}<small>{esc(d.partition("(")[2].rstrip(")"))}</small></span></th>'
                   for d in run.desktops)
    rows = "".join(f'<tr><th scope="row">{esc(c)}{f"<small>{esc(ABOUT[c])}</small>" if c in ABOUT else ""}</th>'
                   + "".join(cell(run.grid[d, c]) for d in run.desktops) + "</tr>" for c in run.checks)
    return (f'<div class="report-scroll" role="region" aria-labelledby="grid-heading" tabindex="0"><table class="report-grid">'
            f'<thead><tr><th scope="col">Check</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>')


def legend(run):
    used = [s for s in WORDS if s in ("passed", "failed", "unverified", "unsupported") or run.having(s)]
    return '<ul class="report-legend">' + "".join(
        f"<li>{icon(s)} <strong>{WORDS[s]}</strong> {LEGEND[s]}</li>" for s in used) + "</ul>"


def group(run, name):
    items = "".join(f'<li class="is-{r.status}">{icon(r.status)}<span>{esc(r.where if name == DESTINATIONS else desktop_name(r.where, True))}'
                    f'<small>{WORDS[r.status]}{esc(". " + r.note) if r.note else ""}</small></span></li>' for r in run.groups[name])
    about = f'<p class="versions-note">{esc(ABOUT[name])}</p>' if name in ABOUT else ""
    return f"<section><h2>{esc(GROUPS.get(name, name))}</h2>{about}<ul class=\"report-items\">{items}</ul></section>"


def section(title, items, note=""):
    if not items:
        return ""
    note = f'<p class="versions-note">{note}</p>' if note else ""
    return f'<section><h2>{title}</h2>{note}<ul class="report-problems">{"".join(items)}</ul></section>'


def latest(run, older, sizes):
    if not run.readable:
        return ""
    gone = [f"<li><strong>{esc(GROUPS.get(r.check, r.check))}</strong>: {esc(place(r))}</li>" for r in missing(run, older)]
    parts = [section("What failed", problems(run, ("failed",), older)),
             section("What has no clear result", problems(run, ("unverified", "unknown"))),
             section("Missing from the record", gone, "Recent nightlies have results for these. This one doesn't."),
             section("Notes this page doesn't understand", [f"<li>{esc(note)}</li>" for note in run.strays]),
             section("Needed a second try", second_tries(run),
                     "These failed or couldn't finish at first, then passed on a fresh desktop."),
             f'<section><h2 id="grid-heading">Every check on every desktop</h2>{legend(run)}{grid(run)}</section>',
             *(group(run, name) for name in run.groups)]
    shots = []
    for caption, name in run.pictures:
        if name in sizes:
            width, height = sizes[name]
            check = caption.partition(" · ")[2]
            title = f"{check} on {NAMES.get(name.rpartition('-')[0], name.rpartition('-')[0])}" if check else caption
            shots.append(f'<figure><img src="/nightly-report/{esc(run.folder)}/{esc(name)}" width="{width}" height="{height}" loading="lazy" '
                         f'alt="Test picture: {esc(title)}"><figcaption>{esc(title)}</figcaption></figure>')
    if shots:
        parts.append('<section><h2>Pictures from checks that passed</h2><p class="versions-note">Made-up content, cut out of the test desktops. '
                     f'{record_link(run, "See the record they come from")}.</p><div class="report-pictures">{"".join(shots)}</div></section>')
    else:
        parts.append(f'<section><p>{record_link(run, "Read the full record of this run")}.</p></section>')
    return "".join(parts)


def earlier(runs):
    rows = []
    for i, run in enumerate(runs[1:], 1):
        older = runs[i + 1:]
        gone = missing(run, older)
        verdict = verdict_of(run, gone)
        when = moment(run.ran, "day") if run.ran else ""
        body = ""
        if run.readable:
            body = "".join(f"<h3>{title}</h3><ul class=\"report-problems\">{''.join(items)}</ul>" for title, items in (
                ("Failed", problems(run, ("failed",), older)), ("No clear result", problems(run, ("unverified", "unknown"))),
                ("Passed on the second try", second_tries(run))) if items)
        summary = f"{esc(score(run, gone))}." if run.readable else "This page can't read the record."
        rows.append(f'<details class="report-{verdict}"><summary>{icon(verdict)}<span class="report-old"><strong>{VERDICTS[verdict]}</strong> '
                    f'<span class="channel-ver">{esc(run.version)}</span> {when}</span></summary>'
                    f'<div><p>{summary}</p>{body}<p>{record_link(run, "Read the record")}</p></div></details>')
    return f'<section><h2>Earlier nightlies</h2><div class="report-earlier">{"".join(rows)}</div></section>' if rows else ""


def notices(run, waiting, destination_day, built):
    """All of them are in the page; nightly-report.js shows the one that fits the visitor's clock."""
    out = []
    if destination_day:
        # A calendar day, not a moment: it must stay the same in every time zone.
        day = dt.date.fromisoformat(destination_day)
        out.append(f'<p class="report-notice report-alert">{icon("failed")}<span><strong>Upload destinations needed attention on '
                   f'{day:%B} {day.day}, {day.year}</strong>, after this nightly was tested. '
                   f'<a href="https://github.com/{REPO}/blob/main/records/{destination_day}-destination-checks/README.md">Read what happened</a>.</span></p>')
    if waiting:
        newest = f"put.gd {esc(waiting[-1][1])} nightly"
        out.append(f'<p class="report-notice report-alert" data-notice="late" hidden>{icon("unverified")}<span><strong>No results for the newest nightly.</strong> '
                   f'The daily test run should have finished by now, but {newest} had no results when this page last checked, {moment(built)}. '
                   'The result below is old.</span></p>')
        out.append(f'<p class="report-notice" data-notice="waiting">{icon("unverified")}<span><strong>The newest nightly hasn\'t been tested yet.</strong> '
                   f'{newest} came out {moment(waiting[-1][0])}. <span data-next></span></span></p>')
    out.append(f'<p class="report-notice report-alert" data-notice="stale" hidden>{icon("unverified")}<span><strong>This page is out of date.</strong> '
               f'It was last refreshed {moment(built)}, so newer results may be missing.</span></p>')
    return "".join(out)


def page(template, runs, releases, destination_day, sizes, built):
    run = runs[0] if runs else None
    waiting = untested(releases, run.version if run else None)
    facts = {"built": built, "ran": run.ran if run else "", "waiting": waiting[0][0] if waiting else ""}
    if run:
        gone = missing(run, runs[1:])
        body = (notices(run, waiting, destination_day, built) + card(run, gone, destination_day)
                + latest(run, runs[1:], sizes) + earlier(runs))
    else:
        body = '<div class="report-card report-unknown"><p class="report-verdict">No nightly has been tested yet</p></div>'
    attributes = "".join(f' data-{key}="{esc(value)}"' for key, value in facts.items())
    marks = template.count("<!--report-->")
    if marks != 1:
        raise RuntimeError(f"the template needs one <!--report--> marker, not {marks}")
    return template.replace("<!--report-->", f'<div class="wrap versions-body report-body" data-report{attributes}>{body}'
                            f'<p class="versions-note">Page refreshed {moment(built)}.</p></div>')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--releases", type=pathlib.Path, required=True, help="GitHub's release listing, from tools/releases.py --listing-out")
    parser.add_argument("--public", type=pathlib.Path, default=ROOT / "public")
    args = parser.parse_args()
    evidence = Evidence()
    runs = evidence.runs()
    releases = json.loads(args.releases.read_text())
    sizes = {}
    for _, name in runs[0].pictures if runs else []:
        data = evidence.file(runs[0].folder, name)
        if size := picture_size(data):
            path = args.public / "nightly-report" / runs[0].folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            sizes[name] = size
    text = page((ROOT / "tools/nightly_report.html").read_text(), runs, releases,
                evidence.later_destination_check(runs[0]) if runs and runs[0].ran else None,
                sizes, dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    # The deploy refuses to publish anything while the site names the codename; that must not depend on a record.
    codename = os.environ.get("CODENAME")
    if codename and codename.lower() in text.lower():
        raise RuntimeError("a record mentions the internal codename")
    # Last, so a page never exists without its pictures. tools/deploy.py publishes both or neither.
    (args.public / "nightly-report.html").write_text(text)
    print(f"nightly report: {len(runs)} nightlies, newest {runs[0].version if runs else 'none'}, {len(sizes)} pictures")


if __name__ == "__main__":
    main()
