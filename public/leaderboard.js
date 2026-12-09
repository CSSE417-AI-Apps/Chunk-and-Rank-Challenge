// The leaderboard page: the table, Update, rank movement, team details and the problems panel.
"use strict";

const RANKS_KEY = "chunk-and-rank-ranks";
const MEDALS = { 1: "🥇", 2: "🥈", 3: "🥉" };
const expanded = new Set();   // teams whose details are open
let board = null;

// index.html#Team05 opens Team05's details: a link you can share.
if (/^#Team\d\d$/.test(location.hash)) expanded.add(location.hash.slice(1));

document.getElementById("doc-link").href = STUDENT_DOC_URL;
document.getElementById("update").addEventListener("click", update);
load();

// ?refresh=60 clicks Update every 60 seconds (minimum 30), for the projector.
const autoRefresh = Number(new URLSearchParams(location.search).get("refresh"));
if (autoRefresh >= 30) setInterval(update, autoRefresh * 1000);

async function load() {
  try {
    render(await getJson("/api/leaderboard"), null);
  } catch (e) {
    showError(e.message);
  }
}

async function update() {
  const button = document.getElementById("update");
  button.disabled = true;
  button.textContent = "Updating…";
  try {
    const data = await getJson("/api/refresh", { method: "POST" });
    render(data.leaderboard, data.pull);
  } catch (e) {
    showError(e.message);
  } finally {
    button.disabled = false;
    button.textContent = "Update";
  }
}

function render(data, pull) {
  board = data;
  hideError();
  renderStatus(data, pull);
  renderTable(data, rankMoves(data.teams));
  renderProblems(data.problems);
}

function renderStatus(data, pull) {
  const time = new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  const publicQueries = data.queries.filter((q) => !q.surprise);
  const opened = publicQueries.filter((q) => q.open).length;
  const surpriseQueries = data.queries.filter((q) => q.surprise);
  const parts = [
    `Updated ${time}`,
    `${data.counts.runs} runs`,
    `${data.counts.gold} gold standards`,
    `${opened} of ${publicQueries.length} questions open`,
    ...(surpriseQueries.length
      ? [`${surpriseQueries.filter((q) => q.open).length} of ${surpriseQueries.length} surprise questions open`]
      : []),
    `${data.corpus.episodes} episodes`,
  ];
  const pullLine = document.getElementById("pull");
  if (pull && pull.ran !== undefined && (pull.ran || !pull.ok)) {
    parts.push("git: " + (pull.ok ? (pull.output.split("\n").pop() || "pulled") : "failed"));
    pullLine.textContent = pull.ok ? "" : "git pull: " + pull.output;
    pullLine.hidden = pull.ok;
  }
  document.getElementById("status").textContent = parts.join(" · ");
}

// Compare ranks with the last visit (kept in this browser), then remember the new ones.
function rankMoves(teams) {
  let previous = null;
  try {
    previous = JSON.parse(localStorage.getItem(RANKS_KEY));
  } catch (e) {
    previous = null;
  }
  const current = {};
  const moves = {};
  for (const t of teams) {
    if (!t.rank) continue;
    current[t.team] = t.rank;
    if (!previous) continue;
    const before = previous[t.team];
    if (before === undefined) moves[t.team] = "NEW";
    else if (before > t.rank) moves[t.team] = "▲" + (before - t.rank);
    else if (before < t.rank) moves[t.team] = "▼" + (t.rank - before);
  }
  localStorage.setItem(RANKS_KEY, JSON.stringify(current));
  return moves;
}

function showSurprise(data) {
  return data.queries.some((q) => q.surprise && q.open);
}

function renderTable(data, moves) {
  const table = clear(document.getElementById("board"));
  const queries = [...data.queries.filter((q) => !q.surprise), ...data.queries.filter((q) => q.surprise)];
  const surprise = showSurprise(data);
  const headRow = el("tr", {},
    el("th", {}, "Rank"), el("th", {}, "Team"), el("th", { class: "num" }, "NDCG@10"),
    surprise ? el("th", { class: "num", title: "Mean NDCG@10 on the surprise questions, and the change" }, "Surprise") : null,
    queries.map((q) => el("th", { class: "num", title: `${q.label}\n\n${q.text}` },
      shortId(q.id), q.surprise ? el("span", { class: "tag" }, "surprise") : null)),
    el("th", {}, "Method"));
  table.append(el("thead", {}, headRow));

  const body = el("tbody");
  const columns = 4 + (surprise ? 1 : 0) + queries.length;
  if (data.teams.length === 0) {
    body.append(el("tr", {}, el("td", { colspan: columns, class: "empty" }, "No submissions yet.")));
  }
  for (const t of data.teams) {
    const row = el("tr", { class: "team-row" + (moves[t.team] ? " moved" : "") + (t.baseline ? " baseline" : ""),
      tabindex: 0, onclick: () => toggleDetails(t.team), onkeydown: (e) => { if (e.key === "Enter") toggleDetails(t.team); } },
      el("td", { class: "rank" }, rankCell(t, moves[t.team])),
      el("td", { class: "team" }, teamLabel(t.team, t.team_name),
        t.code ? el("span", { class: "code-link", onclick: (e) => e.stopPropagation() }, " ", safeLink(t.code, "code")) : null),
      meanCell(t.has_run ? t.mean : null, true),
      surprise ? surpriseCell(t) : null,
      queries.map((q) => queryCell(t, q)),
      el("td", { class: "method" }, t.method || (t.has_run ? "" : "no run yet")));
    body.append(row);
    if (expanded.has(t.team)) {
      body.append(detailsRow(t.team, columns));
    }
  }
  table.append(body);
}

function rankCell(t, move) {
  const parts = [];
  if (t.baseline) parts.push(el("span", { class: "badge" }, "Baseline: Lab 1 Phase 0"));
  else if (t.rank) parts.push((MEDALS[t.rank] ? MEDALS[t.rank] + " " : "") + t.rank);
  else parts.push("—");
  if (move) parts.push(el("span", { class: "move " + (move.startsWith("▼") ? "down" : "up") }, move));
  return parts;
}

function meanCell(mean, strong) {
  if (!mean) return el("td", { class: "num" }, "—");
  const value = mean.ndcg_cut_10;
  return el("td", { class: "num" + (strong ? " mean" : ""), style: `background:${heat(value)}` }, fmt(value));
}

function surpriseCell(t) {
  if (!t.mean_surprise || !t.mean) return el("td", { class: "num" }, "—");
  const value = t.mean_surprise.ndcg_cut_10;
  return el("td", { class: "num", style: `background:${heat(value)}` },
    fmt(value), " ", el("span", { class: "change" }, `(${signed(value - t.mean.ndcg_cut_10)})`));
}

function queryCell(t, q) {
  const cell = t.cells[q.id];
  if (!t.has_run || cell.status === "not_scored") {
    return el("td", { class: "num dim", title: cell.reason || "No run yet" }, "—");
  }
  if (cell.status === "scored") {
    const value = cell.metrics.ndcg_cut_10;
    return el("td", { class: "num", style: `background:${heat(value)}` }, fmt(value));
  }
  const path = `RunSubmission/${t.team}/run_${q.id}.json`;
  const errors = board.problems.filter((p) => p.path === path).map((p) => p.message);
  return el("td", { class: "num " + cell.status, title: errors.join("\n") || "No run file: scores 0" }, cell.status);
}

function toggleDetails(team) {
  if (expanded.has(team)) expanded.delete(team);
  else expanded.add(team);
  renderTable(board, {});
}

function detailsRow(team, columns) {
  const box = el("div", { class: "details" }, "Loading…");
  getJson(`/api/team/${encodeURIComponent(team)}`)
    .then((view) => clear(box).append(...renderDetails(view)))
    .catch((e) => { box.textContent = e.message; });
  return el("tr", { class: "details-row" }, el("td", { colspan: columns }, box));
}

function renderDetails(view) {
  const parts = [];
  if (view.method) parts.push(el("p", { class: "method-line" }, el("strong", {}, "Method: "), view.method));
  for (const q of view.queries) {
    const section = el("section", { class: "query-details" });
    section.append(el("h3", {}, `${shortId(q.id)} · ${q.label}`, q.surprise ? el("span", { class: "tag" }, "surprise") : null));
    if (q.status === "not_scored") {
      section.append(el("p", { class: "dim" }, q.reason));
      parts.push(section);
      continue;
    }
    section.append(el("p", { class: "metrics" },
      Object.entries(board.settings.metrics).map(([key, label]) => el("span", {}, `${label} ${fmt(q.metrics[key])}`)),
      el("span", { class: "dim" }, `judges: ${q.judges.join(", ")}`)));
    if (q.status !== "scored") {
      section.append(el("p", { class: "invalid-text" }, q.status === "missing" ? "No run file: scores 0." : "Invalid run file: scores 0. See Problems below."));
    } else {
      section.append(episodeTable(q.results, true));
    }
    if (q.missed.length) {
      section.append(el("p", { class: "missed-title" }, "Picked by other teams, but not in this run:"));
      section.append(episodeTable(q.missed, false));
    }
    parts.push(section);
  }
  return parts;
}

function episodeTable(rows, ranked) {
  return el("table", { class: "episodes" },
    el("thead", {}, el("tr", {}, ranked ? el("th", { class: "num" }, "#") : null,
      el("th", { class: "num" }, "Points"), el("th", {}, "Episode"), el("th", {}, "Date"), el("th", {}, "Picked by"))),
    el("tbody", {}, rows.map((r) => el("tr", { class: r.points ? "" : "dim" },
      ranked ? el("td", { class: "num" }, r.rank) : null,
      el("td", { class: "num" }, r.points),
      el("td", {}, safeLink(r.audio_url, r.title)),
      el("td", { class: "date" }, r.date || ""),
      el("td", { class: "picks" }, r.picked_by.join(" · "))))));
}

function renderProblems(problems) {
  const panel = document.getElementById("problems");
  panel.hidden = problems.length === 0;
  const errors = problems.filter((p) => p.level === "error").length;
  panel.querySelector("summary").textContent =
    `Problems: ${errors} error${errors === 1 ? "" : "s"}, ${problems.length - errors} warning${problems.length - errors === 1 ? "" : "s"}`;
  const groups = {};
  for (const p of problems) {
    const team = (p.path.match(/Team\d\d/) || ["Other"])[0];
    (groups[team] = groups[team] || []).push(p);
  }
  const list = clear(document.getElementById("problem-list"));
  for (const team of Object.keys(groups).sort()) {
    list.append(el("h3", {}, team === "Other" ? "Other" : teamLabel(team)));
    list.append(el("ul", {}, groups[team].map((p) =>
      el("li", { class: p.level }, el("span", { class: "level" }, p.level), " ", el("code", {}, p.path), ": ", p.message))));
  }
}
