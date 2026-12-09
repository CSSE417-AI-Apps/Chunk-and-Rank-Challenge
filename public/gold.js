// The gold-standard page: who has submitted, and each question's pooled picks.
"use strict";

document.getElementById("doc-link").href = STUDENT_DOC_URL;
load();

async function load() {
  try {
    const data = await getJson("/api/gold");
    renderGrid(data);
    renderQueries(data);
  } catch (e) {
    showError(e.message);
  }
}

function renderGrid(data) {
  const table = clear(document.getElementById("grid"));
  table.append(el("thead", {}, el("tr", {}, el("th", {}, "Team"),
    data.queries.map((q) => el("th", { title: q.label }, shortId(q.id))))));
  const symbols = { valid: "✓", invalid: "✗" };
  table.append(el("tbody", {}, data.grid.map((row) => el("tr", {},
    el("td", {}, teamLabel(row.team)),
    data.queries.map((q) => el("td", { class: "center " + (row.files[q.id] || "dim") },
      symbols[row.files[q.id]] || "—"))))));
  if (data.grid.length === 0) {
    table.append(el("tbody", {}, el("tr", {}, el("td", { class: "empty" }, "No submissions yet."))));
  }
}

function renderQueries(data) {
  const box = clear(document.getElementById("queries"));
  for (const q of data.queries) {
    const section = el("section", { class: "gold-query" });
    section.append(el("h2", {}, `${shortId(q.id)} · ${q.label}`, q.surprise ? el("span", { class: "tag" }, "surprise") : null));
    section.append(el("blockquote", {}, q.text));
    const judged = `${q.judges.length} team${q.judges.length === 1 ? "" : "s"} judged`;
    const status = q.open ? "open: counts on the leaderboard" : `not open yet: needs ${data.min_judges} teams`;
    const lines = [judged, status, `${q.distinct} distinct episodes picked`];
    if (q.agreement !== null) {
      lines.push(`on average, two teams share ${(q.agreement * data.gold_size).toFixed(1)} of their ${data.gold_size} picks`);
    }
    section.append(el("p", { class: "dim" }, lines.join(" · ")));
    if (q.pool.length) section.append(poolTable(q));
    box.append(section);
  }
}

function poolTable(q) {
  const most = Math.max(...q.pool.map((r) => r.points));
  return el("table", { class: "episodes" },
    el("thead", {}, el("tr", {}, el("th", {}, "Points"), el("th", {}, "Votes"), el("th", {}, "Episode"),
      el("th", {}, "Date"), el("th", {}, "Picks"))),
    el("tbody", {}, q.pool.map((r) => el("tr", {},
      el("td", { class: "points" },
        el("span", { class: "bar", style: `width:${Math.round(60 * r.points / most)}px` }), " ", r.points),
      el("td", { class: "votes" }, `${r.votes} of ${q.judges.length}`),
      el("td", {}, safeLink(r.audio_url, r.title)),
      el("td", { class: "date" }, r.date || ""),
      el("td", { class: "picks" }, r.picks.map((p) => `${p.team} #${p.rank}`).join(" · "))))));
}
