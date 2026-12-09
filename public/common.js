// Helpers shared by every page.
// Team files are untrusted input: build the page with createElement and textContent,
// never innerHTML with data.
"use strict";

const STUDENT_DOC_URL =
  "https://github.com/CSSE417-AI-Apps/documents/blob/main/LargerAssignments/ChunkAndRankChallenge.md";

// el("a", {href: "...", class: "x"}, "text", childNode) -> a new element. Strings become text nodes.
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : String(value));
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined) continue;
    node.append(child instanceof Node ? child : String(child));
  }
  return node;
}

// A link only if the URL is https (anything else could be javascript: and friends); otherwise plain text.
function safeLink(url, text) {
  if (typeof url === "string" && url.startsWith("https://")) {
    return el("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, text);
  }
  return el("span", {}, text);
}

// Fetch JSON; throw an Error with the server's message if the request failed.
async function getJson(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `${response.status} ${response.statusText}`);
  return data;
}

function fmt(value) {
  return value === null || value === undefined ? "—" : value.toFixed(3);
}

function signed(value) {
  return (value >= 0 ? "+" : "−") + Math.abs(value).toFixed(3);
}

// query1 -> Q1
function shortId(id) {
  return /^query\d+$/.test(id) ? "Q" + id.slice(5) : id;
}

// Team05 -> "Team 05 · Night Owls"
function teamLabel(team, name) {
  return team.replace(/^Team/, "Team ") + (name ? " · " + name : "");
}

// Background for a 0..1 score: one hue, darker is better. The number is always shown too.
function heat(value) {
  return `rgba(15, 118, 110, ${(0.06 + 0.5 * value).toFixed(3)})`;
}

function showError(message) {
  const box = document.getElementById("error");
  box.textContent = message;
  box.hidden = false;
}

function hideError() {
  document.getElementById("error").hidden = true;
}

function clear(node) {
  node.replaceChildren();
  return node;
}
