// The corpus page: every episode, filtered as you type, with a Copy guid button.
"use strict";

let episodes = [];
document.getElementById("doc-link").href = STUDENT_DOC_URL;
document.getElementById("search").addEventListener("input", renderEpisodes);
load();

async function load() {
  try {
    const data = await getJson("/api/corpus");
    episodes = data.episodes.slice().reverse();   // newest first
    for (const e of episodes) e.haystack = (e.title + "\n" + (e.description || "")).toLowerCase();
    const meta = data.meta;
    document.getElementById("meta").textContent =
      `${data.episodes.length} episodes of ${meta.podcast || "the podcast"}` +
      (meta.cutoff_date ? `, published up to ${meta.cutoff_date}` : "") +
      (meta.hours ? ` (${meta.hours} hours)` : "") + ".";
    renderEpisodes();
    renderExcluded(data.excluded);
  } catch (e) {
    showError(e.message);
  }
}

function renderEpisodes() {
  const words = document.getElementById("search").value.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = episodes.filter((e) => words.every((w) => e.haystack.includes(w)));
  document.getElementById("count").textContent = `${shown.length} of ${episodes.length}`;
  const table = clear(document.getElementById("episodes"));
  table.append(el("thead", {}, el("tr", {}, el("th", {}, "Date"), el("th", {}, "Title"),
    el("th", { class: "num" }, "Length"), el("th", {}, "guid"))));
  table.append(el("tbody", {}, shown.map((e) => el("tr", {},
    el("td", { class: "date" }, e.date),
    el("td", {}, safeLink(e.audio_url, e.title)),
    el("td", { class: "num" }, duration(e.duration_seconds)),
    el("td", { class: "guid" }, el("code", {}, e.guid), " ", copyButton(e.guid))))));
}

function renderExcluded(excluded) {
  const table = clear(document.getElementById("excluded"));
  table.append(el("thead", {}, el("tr", {}, el("th", {}, "Left out"), el("th", {}, "Use instead"), el("th", {}, "guid"))));
  table.append(el("tbody", {}, excluded.map((x) => el("tr", {},
    el("td", {}, `${x.title} (${x.date})`),
    ...(x.duplicate_of
      ? [el("td", {}, `${x.duplicate_of_title} (${x.duplicate_of_date})`),
         el("td", { class: "guid" }, el("code", {}, x.duplicate_of), " ", copyButton(x.duplicate_of))]
      : [el("td", {}, `Nothing: ${x.reason}`), el("td", {}, "—")])))));
}

function copyButton(text) {
  const button = el("button", { type: "button", class: "copy" }, "Copy");
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(text);
      button.textContent = "Copied";
    } catch (e) {
      button.textContent = "Select it";
    }
    setTimeout(() => { button.textContent = "Copy"; }, 1500);
  });
  return button;
}

function duration(seconds) {
  if (!seconds) return "";
  const minutes = Math.round(seconds / 60);
  return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`;
}
