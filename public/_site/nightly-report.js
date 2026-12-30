// app.put.gd/nightly-report: puts the times in the visitor's time zone and shows when results are
// waiting, late or old. The page itself is finished HTML from tools/nightly_report.py.
(function () {
  'use strict';

  var MINUTE = 60000, HOUR = 60 * MINUTE, DAY = 24 * HOUR;
  // The lab starts its daily run at 12:30 UTC. Results take about half an hour, sometimes more,
  // and the site picks them up at 13:20 and 14:35 UTC (.github/workflows/deploy.yml).
  var START = 12 * HOUR + 30 * MINUTE;
  var ALLOWED = 2 * HOUR + 30 * MINUTE;
  var REFRESH = 8 * HOUR; // The site refreshes at least every six hours.

  function startBefore(time) {
    return Math.floor((time - START) / DAY) * DAY + START;
  }

  // facts: when the tested run started, when the first newer nightly came out, and when this page was built.
  function freshness(facts, now) {
    var due = startBefore(now - ALLOWED); // The last run whose results should be here.
    if (now - facts.built > REFRESH || facts.built < due) return 'stale';
    if (!facts.waiting) return 'current';
    return facts.waiting <= due && !(facts.ran >= due) ? 'late' : 'waiting';
  }

  function nextStart(now) {
    return startBefore(now) + DAY;
  }

  function daysAgo(then, now) {
    var a = new Date(then), b = new Date(now);
    return Math.round((Date.UTC(b.getFullYear(), b.getMonth(), b.getDate()) - Date.UTC(a.getFullYear(), a.getMonth(), a.getDate())) / DAY);
  }

  function ago(then, now) {
    var days = daysAgo(then, now);
    return days <= 0 ? 'today' : days === 1 ? 'yesterday' : days + ' days ago';
  }

  function show(time, kind, zone) {
    var options = { month: 'long', day: 'numeric', year: 'numeric' };
    if (kind !== 'day') { options.hour = 'numeric'; options.minute = '2-digit'; options.hour12 = true; }
    if (kind === 'clock') options = { hour: 'numeric', minute: '2-digit', hour12: true };
    if (zone) options.timeZone = zone;
    return new Date(time).toLocaleString('en-US', options);
  }

  function start(document, now) {
    var root = document.querySelector('[data-report]');
    if (!root) return;
    var facts = {};
    ['built', 'ran', 'waiting'].forEach(function (name) { facts[name] = Date.parse(root.getAttribute('data-' + name)) || 0; });
    root.querySelectorAll('time').forEach(function (node) {
      var time = Date.parse(node.getAttribute('datetime'));
      if (time) node.textContent = show(time, node.getAttribute('data-show'));
    });
    root.querySelectorAll('[data-ago]').forEach(function (node) {
      node.textContent = ', ' + ago(Date.parse(node.getAttribute('data-ago')), now);
    });
    var state = freshness(facts, now);
    root.querySelectorAll('[data-notice]').forEach(function (node) {
      node.hidden = node.getAttribute('data-notice') !== state;
    });
    root.querySelectorAll('[data-next]').forEach(function (node) {
      node.textContent = now - startBefore(now) < ALLOWED && facts.ran < startBefore(now)
        ? 'The daily test run was due to start at ' + show(startBefore(now), 'clock') + '; results usually follow within the hour.'
        : 'The next daily test run starts ' + (daysAgo(now, nextStart(now)) > 0 ? 'tomorrow' : 'today') + ' at ' + show(nextStart(now), 'clock') + '.';
    });
    root.classList.toggle('is-old', state === 'late' || state === 'stale');
  }

  if (typeof module !== 'undefined') {
    module.exports = { freshness: freshness, nextStart: nextStart, ago: ago, show: show };
  } else {
    var run = function () { start(document, Date.now()); };
    run();
    // A tab left open overnight must not keep saying "today".
    setInterval(run, 5 * MINUTE);
    document.addEventListener('visibilitychange', run);
  }
})();
