/**
 * MasterCI failure monitor — Google Apps Script web app.
 *
 * Port of branch_matrix.py (Steps 1-4): resolves the last N MasterCI runs for a
 * release branch (GitHub API), then builds two failure matrices straight from the
 * Altinity CI database (public host, valid TLS — reachable from Google servers):
 *   Table 1: Stateless/Integration test x run.
 *   Table 2: Regression (TestFlows) scenario x run.
 * Plus a CONSISTENT / RECENT REGRESSION / FLAKY / ISOLATED verdict.
 *
 * Secrets live in Script Properties (Project Settings > Script Properties):
 *   CH_CI_PASSWORD  — CI database password for user `robot`
 *   GITHUB_TOKEN    — GitHub token with repo/actions:read on Altinity/ClickHouse
 */

var DB_HOST = 'https://github-checks.internal.tenant-a.staging.altinity.cloud:8443';
var REPO = 'Altinity/ClickHouse';
var WORKFLOW = 'master.yml';
// The `checks` table has NO run_id — it is keyed by commit_sha, and a commit can be
// built/tested by several workflows (MasterCI, ReleaseBranchCI, ...) sharing the same
// head SHA. The workflow name lives in report_url as `name_0=<workflow>`, so we scope
// to MasterCI to avoid pulling e.g. ReleaseBranchCI's darwin build failures into a run.
var MASTERCI_FILTER = "report_url LIKE '%name_0=MasterCI%'";

// ------------------------------------------------------------------ web entry
// No `branch` param -> Home (multi-branch health summary).
// With `branch` param -> Detail (the full tables for that branch).
function doGet(e) {
  var params = (e && e.parameter) || {};
  var appUrl = ScriptApp.getService().getUrl();
  if (params.branch) {
    var d = HtmlService.createTemplateFromFile('Index');
    d.initBranch = params.branch;
    d.initLast = params.last || '6';
    d.appUrl = appUrl;
    return d.evaluate().setTitle('MasterCI — ' + params.branch)
      .addMetaTag('viewport', 'width=device-width, initial-scale=1');
  }
  var h = HtmlService.createTemplateFromFile('Home');
  return h.evaluate()
    .setTitle('CI Health — release branches')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

/** Inlines another project file (Styles.html) into a template: <?!= include('Styles') ?>. */
function include(name) {
  return HtmlService.createHtmlOutputFromFile(name).getContent();
}

/** Called from the client. params = {branch, last, exclude}. Returns {ok, html|error}. */
function getReport(params) {
  try {
    var branch = (params.branch || 'stable-25.8').trim();
    var last = parseInt(params.last, 10) || 6;
    var exclude = {};
    (params.exclude || '').split(',').forEach(function (x) {
      x = x.trim();
      if (x) exclude[parseInt(x, 10)] = true;
    });

    var d = loadBranches([{ branch: branch, last: last, exclude: exclude }])[0];
    if (d.error) return { ok: false, error: d.error };
    return { ok: true, html: buildReportHtml(branch, d.runs, d.checks, d.reg) };
  } catch (e) {
    return { ok: false, error: String(e) };
  }
}

// ============================================================ HOME (summary)
var DEFAULT_BRANCHES = ['antalya-26.6', 'antalya-26.3', 'antalya-25.8', 'stable-26.3', 'stable-25.8', 'antalya-26.8'];

/** Branches shown on the home page, in card order. Script Property BRANCHES (CSV) overrides. */
function branchList() {
  var p = propOpt('BRANCHES');
  if (p) return p.split(',').map(function (s) { return s.trim(); }).filter(Boolean);
  return DEFAULT_BRANCHES.slice();
}

var STORED_LAST = 6;            // N used by the trigger and the stored Home summaries
var STORE_PREFIX = 'home:';     // Script Property key prefix of a stored branch summary

/** Called from the Home client. params = {last, force}. Returns {ok, html|error}. */
function getHome(params) {
  try {
    var last = parseInt(params.last, 10) || STORED_LAST;
    var force = String(params.force) === 'true';
    var appUrl = ScriptApp.getService().getUrl();
    var stored = last === STORED_LAST;
    var summaries = stored ? storedSummaries(branchList(), force) : liveSummaries(branchList(), last);
    return { ok: true, html: buildHomeHtml(summaries, last, appUrl, stored) };
  } catch (e) {
    return { ok: false, error: String(e) };
  }
}

/**
 * Home summaries for the last STORED_LAST runs, kept in Script Properties (no expiry, unlike
 * CacheService's 6 h maximum). The refreshHome trigger rewrites them every 6 h; force (the
 * Refresh button) rewrites them now. A branch with nothing stored yet is computed on the spot.
 * Returns [{branch, counts, health, runs, last, updated, refreshError} | {branch, error}] in order.
 */
function storedSummaries(branches, force) {
  var props = PropertiesService.getScriptProperties();
  var recs = {};
  branches.forEach(function (b) {
    var v = props.getProperty(STORE_PREFIX + b);
    recs[b] = v ? JSON.parse(v) : null;
  });
  var todo = force ? branches : branches.filter(function (b) { return !recs[b]; });
  if (todo.length) refreshBranches(todo, recs);
  return branches.map(function (b) { return viewOf(b, recs[b]); });
}

/**
 * Recomputes `branches` in parallel (loadBranches) and stores one record per branch:
 * {s: last good summary, at: when it was computed, err/errAt: last failed refresh, if any}.
 * A failed refresh keeps the previous good summary. recs (branch -> record) is updated in place.
 */
function refreshBranches(branches, recs) {
  var loaded = loadBranches(branches.map(function (b) { return { branch: b, last: STORED_LAST, exclude: {} }; }));
  var now = new Date().toISOString();
  var put = {};
  branches.forEach(function (b, i) {
    var prev = recs[b] || { s: null, at: null };
    var err = loaded[i].error, s = null;
    if (!err) {
      try {
        s = summarize(b, loaded[i]);
      } catch (e) {
        err = String(e);
      }
    }
    recs[b] = s ? { s: s, at: now, err: null, errAt: null }
      : { s: prev.s, at: prev.at, err: String(err).slice(0, 500), errAt: now };
    put[STORE_PREFIX + b] = JSON.stringify(recs[b]);
  });
  PropertiesService.getScriptProperties().setProperties(put); // merges; other properties untouched
}

/** Stored record -> what buildHomeHtml renders. */
function viewOf(branch, rec) {
  if (!rec || !rec.s) return { branch: branch, error: rec ? rec.err : 'not computed yet', errAt: rec && rec.errAt };
  var v = JSON.parse(JSON.stringify(rec.s));
  v.updated = rec.at;
  if (rec.err) v.refreshError = { msg: rec.err, at: rec.errAt };
  return v;
}

/** Home for a non-default N: computed on the spot, not stored. */
function liveSummaries(branches, last) {
  var loaded = loadBranches(branches.map(function (b) { return { branch: b, last: last, exclude: {} }; }));
  return branches.map(function (b, i) {
    if (loaded[i].error) return { branch: b, error: loaded[i].error };
    try {
      return summarize(b, loaded[i]);
    } catch (e) {
      return { branch: b, error: String(e) };
    }
  });
}

// ------------------------------------------------------------ trigger
/** Time-driven trigger handler: refreshes every Home branch and drops records of removed branches. */
function refreshHome() {
  var branches = branchList();
  storedSummaries(branches, true);
  var props = PropertiesService.getScriptProperties();
  props.getKeys().forEach(function (k) {
    if (k.indexOf(STORE_PREFIX) === 0 && branches.indexOf(k.slice(STORE_PREFIX.length)) < 0) props.deleteProperty(k);
  });
}

/** Run once from the editor (Run > installTrigger): (re)creates the 6-hourly refreshHome trigger. */
function installTrigger() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'refreshHome') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('refreshHome').timeBased().everyHours(6).create();
}

/** ISO timestamp -> 'yyyy-MM-dd HH:mm' in the script's time zone. */
function fmtTime(iso) {
  return iso ? Utilities.formatDate(new Date(iso), Session.getScriptTimeZone(), 'yyyy-MM-dd HH:mm') : '—';
}

/**
 * Health counts + per-run heatmap for one loaded branch ({runs, checks, reg}).
 * Returns {branch, counts, health, runs:[{number,id,conclusion,fail,date}], last}.
 */
function summarize(branch, d) {
  var runs = d.runs, checks = d.checks, reg = d.reg;
  var real = checks.tests.filter(isRealTest);

  var counts = { 'CONSISTENT': 0, 'RECENT REGRESSION': 0, 'FLAKY': 0, 'ISOLATED': 0 };
  real.forEach(function (t) {
    var c = classify(runs.map(function (r) {
      var x = checks.cell[r.sha + '\t' + t]; return x ? stateOf(x[0], x[1]) : 'N';
    }));
    if (c) counts[c]++;
  });
  reg.rows.forEach(function (k) {
    var c = classify(regStates(runs, reg, k[0], k[1], k[2]));
    if (c) counts[c]++;
  });

  // Per-run "had a real failure" for the heatmap: real test, regression leaf, or job-level fail.
  var runFail = runs.map(function (r) {
    var bad = real.some(function (t) { var x = checks.cell[r.sha + '\t' + t]; return x && x[0] > 0; });
    if (!bad) bad = reg.rows.some(function (k) { return !!reg.failingLeaf[r.id + '\t' + k.join('\t')]; });
    if (!bad) bad = checks.jobs.some(function (j) { return !!checks.jobFail[r.sha + '\t' + j]; });
    return bad;
  });

  var health = (counts['CONSISTENT'] > 0 || counts['RECENT REGRESSION'] > 0) ? 'BLOCK'
    : (counts['FLAKY'] > 0 ? 'WARN' : 'OK');

  return {
    branch: branch, counts: counts, health: health,
    runs: runs.map(function (r, i) {
      return { number: r.number, id: r.id, conclusion: r.conclusion, fail: runFail[i], date: r.created_at.slice(0, 10) };
    }),
    last: { number: runs[0].number, id: runs[0].id, date: runs[0].created_at.slice(0, 10), conclusion: runs[0].conclusion }
  };
}

var HEALTH_LABEL = { BLOCK: 'Block', WARN: 'Warn', OK: 'OK', ERR: 'Error' };

function buildHomeHtml(summaries, last, appUrl, stored) {
  var tally = { BLOCK: 0, WARN: 0, OK: 0, ERR: 0 };
  summaries.forEach(function (s) { tally[s.error ? 'ERR' : s.health]++; });
  var out = '<div class="overview">' +
    '<div class="ov"><b>' + summaries.length + '</b> branches</div>' +
    '<div class="ov ov-BLOCK"><b>' + tally.BLOCK + '</b> blocked</div>' +
    '<div class="ov ov-WARN"><b>' + tally.WARN + '</b> warning</div>' +
    '<div class="ov ov-OK"><b>' + tally.OK + '</b> healthy</div>' +
    (tally.ERR ? '<div class="ov"><b>' + tally.ERR + '</b> error</div>' : '') +
    '</div>';
  // Oldest stored timestamp = how stale the page can be; each card shows its own.
  var times = summaries.map(function (s) { return s.updated; }).filter(Boolean).sort();
  out += '<div class="updated">' + (stored
    ? 'Updated <b>' + fmtTime(times[0]) + '</b> · refreshes automatically every 6 h · Refresh recomputes now'
    : 'Live for the last ' + last + ' runs (not stored; the stored view uses ' + STORED_LAST + ')') + '</div>';
  out += '<div class="cards">';

  summaries.forEach(function (s) {
    var link = appUrl + '?branch=' + encodeURIComponent(s.branch) + '&last=' + last;
    var title = '<a class="card-title" href="' + esc(link) + '" target="_top">' + esc(s.branch) + '</a>';
    if (s.error) {
      out += '<div class="card h-ERR"><div class="card-head">' + title + pill('ERR', 'Error') + '</div>' +
        '<p class="err">' + esc(s.error) + '</p>' +
        (s.errAt ? '<div class="card-upd">Failed ' + fmtTime(s.errAt) + '</div>' : '') + '</div>';
      return;
    }
    var c = s.counts;
    var stat = function (n, label, cls) {
      return '<div class="stat ' + (n > 0 ? cls : 'zero') + '"><div class="stat-n">' + n + '</div><div class="stat-l">' + label + '</div></div>';
    };
    // Heatmap: newest on the RIGHT (like the run timeline), so reverse the newest-first array.
    var cells = s.runs.slice().reverse().map(function (r) {
      return '<i class="' + (r.fail ? 'F' : 'P') + '" title="#' + r.number + (r.date ? ' · ' + r.date : '') +
        ' · ' + esc(r.conclusion) + (r.fail ? ' · real failure' : ' · clean') + '"></i>';
    }).join('');
    out += '<div class="card h-' + s.health + '">' +
      '<div class="card-head">' + title + pill(s.health, HEALTH_LABEL[s.health]) + '</div>' +
      '<div class="stats">' +
        stat(c['CONSISTENT'], 'Consistent', 'hot') + stat(c['RECENT REGRESSION'], 'Recent reg', 'hot') +
        stat(c['FLAKY'], 'Flaky', 'warm') + stat(c['ISOLATED'], 'Isolated', '') +
      '</div>' +
      '<div class="heat-row"><span class="heat-l">Last ' + s.runs.length + ' runs</span><div class="heat">' + cells + '</div></div>' +
      '<div class="card-foot"><span>Last run <a href="https://github.com/' + REPO + '/actions/runs/' + s.last.id +
        '" target="_blank">#' + s.last.number + '</a> · ' + s.last.date + '</span><span>' + esc(s.last.conclusion) + '</span></div>' +
      (s.updated ? '<div class="card-upd">Updated ' + fmtTime(s.updated) + '</div>' : '') +
      (s.refreshError ? '<div class="card-warn" title="' + esc(s.refreshError.msg) + '">⚠ Refresh failed ' +
        fmtTime(s.refreshError.at) + ' — showing the last good data</div>' : '') +
      '</div>';
  });
  return out + '</div>';
}

// ------------------------------------------------------------- helpers / IO
function prop(name) {
  var v = PropertiesService.getScriptProperties().getProperty(name);
  if (!v) throw new Error('Missing Script Property: ' + name);
  return v;
}

/** Optional property: returns null instead of throwing when absent. */
function propOpt(name) {
  return PropertiesService.getScriptProperties().getProperty(name) || null;
}

function sqlIn(vals) {
  return vals.map(function (v) { return "'" + String(v).replace(/'/g, '') + "'"; }).join(', ');
}

/** Request for one query over the CI DB HTTP API (sent through UrlFetchApp.fetchAll). */
function dbRequest(sql) {
  return {
    url: DB_HOST + '/?user=robot&password=' + encodeURIComponent(prop('CH_CI_PASSWORD')),
    method: 'post',
    contentType: 'text/plain',
    payload: sql + '\nFORMAT TabSeparated',
    muteHttpExceptions: true
  };
}

/** Parses a dbRequest response; returns rows as arrays of string cells. */
function parseDb(res) {
  if (res.getResponseCode() !== 200) {
    throw new Error('DB HTTP ' + res.getResponseCode() + ': ' + res.getContentText().slice(0, 300));
  }
  return res.getContentText().split('\n').filter(function (l) { return l.length; })
    .map(function (l) { return l.split('\t'); });
}

// ------------------------------------------------------- parallel loading
/**
 * Loads runs + both matrices for several branches at once. Each stage sends every branch's
 * requests in a single UrlFetchApp.fetchAll, so N branches take about as long as one:
 *   1. GitHub runs  ->  2. checks (2 queries) + regression failures  ->  3. regression counts.
 * items = [{branch, last, exclude}]. Returns [{runs, checks, reg} | {error}] in the same order;
 * an error in one branch only marks that branch.
 */
function loadBranches(items) {
  var res = items.map(function () { return {}; });
  var live = function () {
    return items.map(function (_, i) { return i; }).filter(function (i) { return !res[i].error; });
  };

  // build(i) -> requests for branch i; handle(i, responses) consumes them in the same order.
  function stage(idx, build, handle) {
    var reqs = [], owner = [];
    idx.forEach(function (i) {
      try {
        build(i).forEach(function (r) { reqs.push(r); owner.push(i); });
      } catch (e) {
        res[i].error = String(e);
      }
    });
    if (!reqs.length) return;
    var resp;
    try {
      resp = UrlFetchApp.fetchAll(reqs);
    } catch (e) { // network-level failure (DNS, timeout) aborts the whole batch
      owner.forEach(function (i) { res[i].error = String(e); });
      return;
    }
    var by = {};
    resp.forEach(function (r, k) { (by[owner[k]] = by[owner[k]] || []).push(r); });
    Object.keys(by).forEach(function (i) {
      try {
        handle(+i, by[i]);
      } catch (e) {
        res[+i].error = String(e);
      }
    });
  }

  stage(live(), function (i) {
    return [githubRequest(items[i].branch, items[i].last)];
  }, function (i, r) {
    var runs = parseRuns(r[0], items[i].last, items[i].exclude);
    if (!runs.length) throw new Error('No completed runs found for ' + items[i].branch);
    res[i].runs = runs;
  });

  stage(live(), function (i) {
    var q = checksSql(res[i].runs);
    return [dbRequest(q.tests), dbRequest(q.jobs), dbRequest(regFailSql(res[i].runs))];
  }, function (i, r) {
    res[i].checks = checksFrom(parseDb(r[0]), parseDb(r[1]));
    res[i].reg = regFrom(parseDb(r[2]));
  });

  stage(live().filter(function (i) { return res[i].reg.leafList.length; }), function (i) {
    return [dbRequest(regCountSql(res[i].runs, res[i].reg.leafList))];
  }, function (i, r) {
    regAddCounts(res[i].reg, parseDb(r[0]));
  });

  return res.map(function (r) { return r.error ? { error: r.error } : r; });
}

// ---------------------------------------------------------- Step 1: runs
function githubRequest(branch, last) {
  var perPage = Math.max(last + 10, 20);
  // Token is OPTIONAL (repo is public). With it: 5000 req/h on your own token;
  // without it: 60 req/h shared across Google's egress IPs (may hit 403 sometimes).
  var headers = { Accept: 'application/vnd.github+json' };
  var token = propOpt('GITHUB_TOKEN');
  if (token) headers.Authorization = 'Bearer ' + token;
  return {
    url: 'https://api.github.com/repos/' + REPO + '/actions/workflows/' + WORKFLOW +
      '/runs?branch=' + encodeURIComponent(branch) + '&per_page=' + perPage,
    headers: headers,
    muteHttpExceptions: true
  };
}

/** Completed runs from a githubRequest response, newest first, at most `last`, minus excluded numbers. */
function parseRuns(res, last, exclude) {
  if (res.getResponseCode() !== 200) {
    var hint = res.getResponseCode() === 403 ? ' (rate limit? set GITHUB_TOKEN in Script Properties)' : '';
    throw new Error('GitHub HTTP ' + res.getResponseCode() + hint + ': ' + res.getContentText().slice(0, 300));
  }
  var data = JSON.parse(res.getContentText());
  var runs = (data.workflow_runs || []).map(function (r) {
    return {
      number: r.run_number, id: String(r.id), sha: r.head_sha, created_at: r.created_at,
      status: r.status, conclusion: r.conclusion || 'in_progress', title: r.display_title
    };
  });
  runs.sort(function (a, b) { return a.created_at < b.created_at ? 1 : -1; }); // newest first
  var completed = runs.filter(function (r) { return r.status === 'completed'; });
  return completed.slice(0, last).filter(function (r) { return !exclude[r.number]; });
}

// -------------------------------------------------- Step 2: checks matrix
function stateOf(fails, oks) { return fails > 0 ? 'F' : (oks > 0 ? 'P' : 'N'); }

function isRealTest(name) {
  return /^\d{5}_/.test(name) || name.indexOf('test.py::') >= 0 || name.indexOf('test_') === 0;
}

// Both tables are sorted by time (checks: check_start_time, regression: start_time) and are
// otherwise scanned whole (~445M rows for regression, 40-80 s per query). No job of a run starts
// before the run is created, so bounding by the oldest run's created_at lets the sort key prune.
// The 1-day slack also absorbs any server-timezone offset in toDateTime().
function sinceOf(runs) {
  var t = new Date(runs[runs.length - 1].created_at).getTime() - 86400000;
  return "toDateTime('" + new Date(t).toISOString().slice(0, 19).replace('T', ' ') + "')";
}

/** The two checks queries: {tests: failing tests x run, jobs: job-level failures with no failing test}. */
function checksSql(runs) {
  var since = ' AND check_start_time >= ' + sinceOf(runs) + ' ';
  var inShas = sqlIn(runs.map(function (r) { return r.sha; }));
  return {
    tests:
      "SELECT commit_sha, test_name, sum(test_status='FAIL') AS fails, sum(test_status='OK') AS oks, " +
      "anyIf(report_url, test_status='FAIL') AS url " +
      "FROM `gh-data`.checks WHERE commit_sha IN (" + inShas + ") AND " + MASTERCI_FILTER + since +
      "AND test_name IN (SELECT test_name FROM `gh-data`.checks WHERE commit_sha IN (" + inShas +
      ") AND " + MASTERCI_FILTER + since + " AND test_status='FAIL' AND test_name != '') " +
      "GROUP BY commit_sha, test_name",
    jobs:
      "SELECT commit_sha, check_name, any(report_url) FROM `gh-data`.checks " +
      "WHERE commit_sha IN (" + inShas + ") AND " + MASTERCI_FILTER + since + " AND check_status IN ('failure','error') " +
      "GROUP BY commit_sha, check_name HAVING sum(test_status='FAIL') = 0"
  };
}

function checksFrom(rows, jobRows) {
  var cell = {}, tests = {};
  rows.forEach(function (r) {
    cell[r[0] + '\t' + r[1]] = [parseInt(r[2], 10), parseInt(r[3], 10), r[4] || ''];
    tests[r[1]] = true;
  });

  var jobFail = {}, jobUrl = {}, jobs = {};
  jobRows.forEach(function (r) {
    jobFail[r[0] + '\t' + r[1]] = true; jobUrl[r[0] + '\t' + r[1]] = r[2] || ''; jobs[r[1]] = true;
  });

  return { cell: cell, tests: Object.keys(tests), jobFail: jobFail, jobUrl: jobUrl, jobs: Object.keys(jobs) };
}

// --------------------------------------------- Step 3: regression matrix
function leaves(paths) {
  return paths.filter(function (p) {
    return !paths.some(function (q) { return q !== p && q.indexOf(p + '/') === 0; });
  });
}

/** Shared pieces of the regression queries: run_id extraction, time bound, last-attempt filter. */
function regParts(runs) {
  var inIds = sqlIn(runs.map(function (r) { return r.id; }));
  var ex = "extract(job_url, 'runs/([0-9]+)')";
  var since = 'start_time >= ' + sinceOf(runs) + ' AND ';
  var lastAttempt = '(' + ex + ", architecture, job_name, job_retry) IN (SELECT " + ex +
    ", architecture, job_name, max(job_retry) FROM `gh-data`.clickhouse_regression_results WHERE " + since +
    ex + ' IN (' + inIds + ') GROUP BY ' + ex + ', architecture, job_name)';
  return { inIds: inIds, ex: ex, since: since, lastAttempt: lastAttempt };
}

function regFailSql(runs) {
  var p = regParts(runs);
  return 'SELECT ' + p.ex + " AS run_id, architecture, job_name, test_name, any(job_url) " +
    "FROM `gh-data`.clickhouse_regression_results WHERE " + p.since + p.ex + ' IN (' + p.inIds +
    ") AND result IN ('Fail','Error') AND test_name != '' AND " + p.lastAttempt +
    ' GROUP BY run_id, architecture, job_name, test_name';
}

/** Failing leaves from regFailSql rows; cell stays empty until regAddCounts. */
function regFrom(failRows) {
  var groups = {}, jobUrl = {};
  failRows.forEach(function (r) {
    var k = r[0] + '\t' + r[1] + '\t' + r[2];
    (groups[k] = groups[k] || []).push(r[3]);
    if (r[4]) jobUrl[k] = r[4];
  });
  var failingLeaf = {}, rowsSet = {}, leafPaths = {};
  Object.keys(groups).forEach(function (k) {
    var parts = k.split('\t'); // run_id, arch, job
    leaves(groups[k]).forEach(function (leaf) {
      failingLeaf[k + '\t' + leaf] = true;
      rowsSet[parts[1] + '\t' + parts[2] + '\t' + leaf] = true;
      leafPaths[leaf] = true;
    });
  });
  return { cell: {}, rows: Object.keys(rowsSet).map(function (k) { return k.split('\t'); }),
           failingLeaf: failingLeaf, jobUrl: jobUrl, leafList: Object.keys(leafPaths) };
}

/** Pass/fail counts of the failing leaves in every run (tells "passed" from "not run"). */
function regCountSql(runs, leafList) {
  var p = regParts(runs);
  return 'SELECT ' + p.ex + " AS run_id, architecture, job_name, test_name, " +
    "sum(result IN ('Fail','Error')) AS fails, sum(result='OK') AS oks " +
    "FROM `gh-data`.clickhouse_regression_results WHERE " + p.since + p.ex + ' IN (' + p.inIds +
    ') AND test_name IN (' + sqlIn(leafList) + ') AND ' + p.lastAttempt +
    ' GROUP BY run_id, architecture, job_name, test_name';
}

function regAddCounts(reg, cntRows) {
  cntRows.forEach(function (r) {
    reg.cell[r[0] + '\t' + r[1] + '\t' + r[2] + '\t' + r[3]] = [parseInt(r[4], 10), parseInt(r[5], 10)];
  });
}

function regStates(runs, reg, arch, job, leaf) {
  return runs.map(function (r) {
    var k = r.id + '\t' + arch + '\t' + job + '\t' + leaf;
    if (reg.failingLeaf[k]) return 'F';
    var c = reg.cell[k];
    return c ? stateOf(c[0], c[1]) : 'N';
  });
}

// -------------------------------------------------- Step 4: classify
function classify(states) {
  var nn = states.filter(function (s) { return s !== 'N'; });
  var fails = nn.filter(function (s) { return s === 'F'; }).length;
  if (fails === 0) return null;
  if (fails === nn.length) return 'CONSISTENT';
  var firstOk = nn.indexOf('P');
  if (fails >= 2 && nn[0] === 'F' && firstOk >= 0 &&
      nn.slice(firstOk).every(function (s) { return s === 'P'; })) return 'RECENT REGRESSION';
  if (fails >= 2) return 'FLAKY';
  return 'ISOLATED';
}

// ---------------------------------------------------------- render HTML
function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
var SYM = { F: '✗', P: '✓', N: '·' };
var VERDICTS = [
  ['CONSISTENT', 'Consistent', 'Failed in every run — fix before release'],
  ['RECENT REGRESSION', 'Recent regression', 'Fails in recent runs, passed in older ones — find the commit'],
  ['FLAKY', 'Flaky', 'Intermittent — monitor / xfail candidate'],
  ['ISOLATED', 'Isolated', 'Failed once — record and compare on the next run']
];
function vkey(v) { return v ? v.replace(/[^A-Z]/g, '') : ''; }
function vlabel(v) {
  for (var i = 0; i < VERDICTS.length; i++) if (VERDICTS[i][0] === v) return VERDICTS[i][1];
  return v;
}
function pill(cls, label) { return '<span class="pill pill-' + cls + '">' + esc(label) + '</span>'; }

/**
 * rows: [{id, labels:[..], states:[F|P|N], urls:[..], verdict}]. withVerdict adds a Verdict column.
 * Failed cells link to the job report/log when the DB gave us a URL.
 */
function gridHtml(labelHeaders, runHeaders, rows, withVerdict) {
  if (!rows.length) return '<div class="tbl-wrap"><div class="empty">No failures 🎉</div></div>';
  var h = '<div class="tbl-wrap"><table class="grid"><thead><tr>';
  labelHeaders.forEach(function (l, i) {
    h += '<th class="lbl' + (i === labelHeaders.length - 1 ? ' name' : '') + '">' + esc(l) + '</th>';
  });
  if (withVerdict) h += '<th class="lbl">Verdict</th>';
  runHeaders.forEach(function (c) { h += '<th>' + c + '</th>'; });
  h += '</tr></thead><tbody>';
  rows.forEach(function (row) {
    h += '<tr id="' + row.id + '" data-name="' + esc(row.labels.join(' ').toLowerCase()) + '" data-verdict="' + vkey(row.verdict) + '">';
    row.labels.forEach(function (l, i) {
      var last = i === row.labels.length - 1;
      h += '<td class="lbl' + (last ? ' name' : '') + '">' + (last ? '<code>' + esc(l) + '</code>' : esc(l)) + '</td>';
    });
    if (withVerdict) h += '<td class="v">' + (row.verdict ? pill(vkey(row.verdict), vlabel(row.verdict)) : '') + '</td>';
    row.states.forEach(function (s, i) {
      var url = row.urls && row.urls[i];
      h += '<td>' + (s === 'F' && url
        ? '<a class="st st-F" href="' + esc(url) + '" target="_blank" title="Failed — open the job report">' + SYM.F + '</a>'
        : '<span class="st st-' + s + '" title="' + ({ F: 'Failed', P: 'Passed', N: 'Not run' })[s] + '">' + SYM[s] + '</span>') + '</td>';
    });
    h += '</tr>';
  });
  return h + '</tbody></table></div><div class="nomatch">No rows match the current filter.</div>';
}

function byFails(a, b) { return b.fc - a.fc || (a.labels.join() < b.labels.join() ? -1 : 1); }
function countF(states) { return states.filter(function (s) { return s === 'F'; }).length; }

function buildReportHtml(branch, runs, checks, reg) {
  var runUrl = function (r) { return 'https://github.com/' + REPO + '/actions/runs/' + r.id; };
  var runHeaders = runs.map(function (r) {
    return '<a href="' + runUrl(r) + '" target="_blank">#' + r.number + '</a><span class="d">' + r.created_at.slice(5, 10) + '</span>';
  });

  // Table 1 rows (Stateless / Integration).
  function checkRows(names, prefix, withVerdict) {
    return names.map(function (t) {
      var states = runs.map(function (r) {
        var c = checks.cell[r.sha + '\t' + t]; return c ? stateOf(c[0], c[1]) : 'N';
      });
      var urls = runs.map(function (r) { var c = checks.cell[r.sha + '\t' + t]; return c ? c[2] : ''; });
      return { labels: [t], states: states, urls: urls, fc: countF(states), verdict: withVerdict ? classify(states) : null };
    }).sort(byFails).map(function (row, i) { row.id = prefix + i; return row; });
  }
  var real = checkRows(checks.tests.filter(isRealTest), 'c-', true);
  var pseudo = checkRows(checks.tests.filter(function (t) { return !isRealTest(t); }), 'p-', false);
  var jobRows = checks.jobs.sort().map(function (j, i) {
    return {
      id: 'j-' + i, labels: [j],
      states: runs.map(function (r) { return checks.jobFail[r.sha + '\t' + j] ? 'F' : 'N'; }),
      urls: runs.map(function (r) { return checks.jobUrl[r.sha + '\t' + j] || ''; })
    };
  });

  // Table 2 rows (Regression / TestFlows).
  var regRows = reg.rows.map(function (k) {
    var states = regStates(runs, reg, k[0], k[1], k[2]);
    var urls = runs.map(function (r) { return reg.jobUrl[r.id + '\t' + k[0] + '\t' + k[1]] || ''; });
    return { labels: [k[0], k[2]], states: states, urls: urls, fc: countF(states), verdict: classify(states) };
  }).sort(byFails).map(function (row, i) { row.id = 'r-' + i; return row; });

  // Verdict buckets.
  var buckets = { 'CONSISTENT': [], 'RECENT REGRESSION': [], 'FLAKY': [], 'ISOLATED': [] };
  real.forEach(function (row) { if (row.verdict) buckets[row.verdict].push({ kind: 'test', name: row.labels[0], id: row.id }); });
  regRows.forEach(function (row) {
    if (row.verdict) buckets[row.verdict].push({ kind: 'regression · ' + row.labels[0], name: row.labels[1], id: row.id });
  });
  var n = function (v) { return buckets[v].length; };
  var health = (n('CONSISTENT') || n('RECENT REGRESSION')) ? 'BLOCK' : (n('FLAKY') ? 'WARN' : 'OK');

  // Meta line (copied into the page header by the client).
  var out = '<div data-meta hidden>' + pill(health, HEALTH_LABEL[health]) + ' &nbsp;' + runs.length + ' runs · ' +
    '<a href="' + runUrl(runs[0]) + '" target="_blank">#' + runs[0].number + '</a> ' + runs[0].created_at.slice(0, 10) +
    ' → <a href="' + runUrl(runs[runs.length - 1]) + '" target="_blank">#' + runs[runs.length - 1].number + '</a> ' +
    runs[runs.length - 1].created_at.slice(0, 10) + '</div>';

  // Verdict stat cards (click = filter).
  out += '<div class="vstats">';
  VERDICTS.forEach(function (v) {
    var cls = n(v[0]) ? (v[0] === 'FLAKY' ? 'warm' : (v[0] === 'ISOLATED' ? '' : 'hot')) : 'zero';
    out += '<button class="vstat stat ' + cls + '" data-filter="' + vkey(v[0]) + '"><div class="stat-n">' + n(v[0]) +
      '</div><div class="stat-l">' + v[1] + '</div><div class="hint">' + v[2] + '</div></button>';
  });
  out += '</div>';

  // Tabs.
  var tab = function (id, label, count) {
    return '<button class="tab" data-tab="' + id + '">' + label + (count !== null ? '<span class="count">' + count + '</span>' : '') + '</button>';
  };
  out += '<div class="tabs">' + tab('summary', 'Summary', null) +
    tab('checks', 'Stateless / Integration', real.length + pseudo.length + jobRows.length) +
    tab('regression', 'Regression', regRows.length) + tab('runs', 'Runs', runs.length) + '</div>';

  // Toolbar (search + verdict chips), shared by every panel except Runs.
  out += '<div class="toolbar"><input id="q" type="search" placeholder="Filter by test or scenario name…">' +
    '<button class="chip" data-filter="">All</button>';
  VERDICTS.forEach(function (v) { out += '<button class="chip" data-filter="' + vkey(v[0]) + '">' + v[1] + '</button>'; });
  out += '</div>';

  // Summary panel.
  out += '<section class="panel" data-panel="summary">';
  VERDICTS.forEach(function (v) {
    var items = buckets[v[0]].sort(function (a, b) { return a.name < b.name ? -1 : 1; });
    out += '<div class="vgroup" data-group="' + vkey(v[0]) + '"><div class="vgroup-h">' + pill(vkey(v[0]), v[1]) +
      '<b>' + items.length + '</b><span class="dim">' + v[2] + '</span></div>';
    out += items.length ? '<ul>' + items.map(function (it) {
      return '<li data-name="' + esc(it.name.toLowerCase()) + '" data-verdict="' + vkey(v[0]) + '"><span class="kind">' + esc(it.kind) +
        '</span><a class="vlink mono" href="#" data-target="' + it.id + '">' + esc(it.name) + '</a></li>';
    }).join('') + '</ul>' : '<div class="none">None</div>';
    out += '</div>';
  });
  out += '</section>';

  // Stateless / Integration panel.
  out += '<section class="panel" data-panel="checks" hidden>' + gridHtml(['Test'], runHeaders, real, true);
  if (pseudo.length) out += '<h3 class="sec">Run instability <span class="dim">— server died / hung / signals</span></h3>' + gridHtml(['Test'], runHeaders, pseudo, false);
  if (jobRows.length) out += '<h3 class="sec">Job-level failures <span class="dim">— job failed without a failing test</span></h3>' + gridHtml(['Job'], runHeaders, jobRows, false);
  out += '</section>';

  // Regression panel.
  out += '<section class="panel" data-panel="regression" hidden>' +
    '<p class="dim" style="margin:0 0 10px;font-size:12.5px">Leaf scenarios only, last attempt of each job.</p>' +
    gridHtml(['Arch', 'Scenario'], runHeaders, regRows, true) + '</section>';

  // Runs panel.
  out += '<section class="panel" data-panel="runs" hidden><div class="tbl-wrap"><table class="grid"><thead><tr>' +
    '<th class="lbl">Run</th><th class="lbl">Commit</th><th class="lbl">Date</th><th class="lbl">Conclusion</th><th class="lbl">Title</th></tr></thead><tbody>';
  runs.forEach(function (r) {
    var concl = r.conclusion === 'success' ? 'OK' : (r.conclusion === 'failure' ? 'BLOCK' : 'none');
    out += '<tr><td class="lbl"><a href="' + runUrl(r) + '" target="_blank">#' + r.number + '</a></td>' +
      '<td class="lbl"><a class="mono" href="https://github.com/' + REPO + '/commit/' + r.sha + '" target="_blank">' + r.sha.slice(0, 9) + '</a></td>' +
      '<td class="lbl">' + r.created_at.slice(0, 16).replace('T', ' ') + '</td>' +
      '<td class="lbl">' + pill(concl, r.conclusion) + '</td>' +
      '<td class="lbl dim">' + esc(r.title || '') + '</td></tr>';
  });
  out += '</tbody></table></div></section>';

  return out;
}
