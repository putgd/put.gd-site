// Offline tests for public/_site/nightly-report.js. test_nightly_report.py runs them in several time zones.
"use strict";
const assert = require("node:assert/strict");
const { test } = require("node:test");
const { freshness, nextStart, ago, show } = require("../public/_site/nightly-report.js");

const at = (text) => Date.parse(text);
const RAN = at("2026-12-29T12:30:34Z");
const NEWER = at("2026-12-30T03:52:57Z");

test("today's result with nothing newer is current", () => {
  assert.equal(freshness({ ran: RAN, waiting: 0, built: at("2026-12-29T13:20:00Z") }, at("2026-12-29T16:00:00Z")), "current");
});

test("a newer nightly waits until its run should be done, then it's late", () => {
  const seen = (built, now) => freshness({ ran: RAN, waiting: NEWER, built: at(built) }, at(now));
  assert.equal(seen("2026-12-30T04:00:00Z", "2026-12-30T04:30:00Z"), "waiting");
  assert.equal(seen("2026-12-30T12:17:00Z", "2026-12-30T14:59:00Z"), "waiting");
  assert.equal(seen("2026-12-30T14:35:00Z", "2026-12-30T15:01:00Z"), "late");
  assert.equal(seen("2027-01-02T00:17:00Z", "2027-01-02T01:00:00Z"), "late");
});

test("a page built before the run it should show is out of date, even if no deploy follows", () => {
  const facts = { ran: RAN, waiting: NEWER, built: at("2026-12-30T12:17:00Z") };
  assert.equal(freshness(facts, at("2026-12-30T15:01:00Z")), "stale");
  assert.equal(freshness({ ...facts, waiting: 0 }, at("2026-12-30T15:01:00Z")), "stale");
  assert.equal(freshness({ ran: RAN, waiting: 0, built: at("2026-12-29T18:17:00Z") }, at("2026-12-30T02:30:00Z")), "stale");
});

test("a nightly published after the last run isn't late", () => {
  const facts = { ran: RAN, waiting: at("2026-12-29T20:21:00Z"), built: at("2026-12-29T20:22:00Z") };
  assert.equal(freshness(facts, at("2026-12-29T21:00:00Z")), "waiting");
});

test("a record without a readable time never counts as today's run", () => {
  assert.equal(freshness({ ran: 0, waiting: NEWER, built: at("2026-12-30T14:35:00Z") }, at("2026-12-30T15:30:00Z")), "late");
});

test("the next run starts at 12:30 UTC", () => {
  assert.equal(nextStart(at("2026-12-30T04:00:00Z")), at("2026-12-30T12:30:00Z"));
  assert.equal(nextStart(at("2026-12-30T12:30:00Z")), at("2026-12-31T12:30:00Z"));
});

test("days are the visitor's own calendar days", () => {
  const noon = (day) => new Date(2026, 11, day, 12).getTime();
  assert.equal(ago(noon(29), new Date(2026, 11, 29, 23, 59).getTime()), "today");
  assert.equal(ago(noon(29), new Date(2026, 11, 30, 0, 1).getTime()), "yesterday");
  assert.equal(ago(noon(25), noon(29)), "4 days ago");
});

test("times use the 12-hour clock", () => {
  assert.match(show(RAN, "full", "America/Chicago"), /^December 29, 2026.* 6:30\sAM$/);
  assert.equal(show(RAN, "day", "America/Chicago"), "December 29, 2026");
});
