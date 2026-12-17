"""Load the fixed inputs: queries.json and the corpus files.

Every loader takes the repo root, so tests can point it at a temporary folder.
"""

import json
import re

from chunkrank import config

SAFE_ID = re.compile(r"^[A-Za-z0-9_-]+$")


class SetupError(Exception):
    """The repo itself is broken or incomplete (not a team's submission)."""


def load_queries(root=config.ROOT):
    """Return the list of queries from queries.json, checked: [{id, label, text, surprise}, ...]."""
    path = root / "queries.json"
    if not path.exists():
        raise SetupError("queries.json not found. Run from the challenge repo's folder.")
    queries = read_json(path)
    if not isinstance(queries, list) or not queries:
        raise SetupError("queries.json must be a non-empty JSON list.")
    seen = set()
    for query in queries:
        qid = query.get("id") if isinstance(query, dict) else None
        if not isinstance(qid, str) or not SAFE_ID.match(qid):
            raise SetupError(f"queries.json: bad id {qid!r}. Use letters, digits, - and _ only.")
        if qid in seen:
            raise SetupError(f"queries.json: id {qid!r} appears twice.")
        if not isinstance(query.get("text"), str) or not query["text"].strip():
            raise SetupError(f"queries.json: {qid} has no text.")
        seen.add(qid)
        query.setdefault("label", qid)
        query["surprise"] = bool(query.get("surprise", False))
    return queries


def load_corpus(root=config.ROOT):
    """Return the corpus as {guid: episode}, oldest first."""
    path = root / "corpus" / "episodes.json"
    if not path.exists():
        raise SetupError("corpus/episodes.json not found: run python tools/build_corpus.py --cutoff YYYY-MM-DD")
    corpus = {}
    for episode in read_json(path):
        if episode["guid"] in corpus:
            raise SetupError(f"corpus/episodes.json: guid {episode['guid']} appears twice.")
        corpus[episode["guid"]] = episode
    return corpus


def load_excluded(root=config.ROOT):
    """Return the episodes left out of the corpus as {guid: entry} (empty if there's no file).
    Most are duplicates (`duplicate_of` names the kept episode); a few have `duplicate_of: null`."""
    path = root / "corpus" / "excluded.json"
    return {entry["guid"]: entry for entry in read_json(path)} if path.exists() else {}


def load_meta(root=config.ROOT):
    """Return corpus/meta.json (cutoff date, counts), or {} if it's missing."""
    path = root / "corpus" / "meta.json"
    return read_json(path) if path.exists() else {}


def normalize_team(text):
    """Turn "5", "05", "Team05", "team05" or "Team 05" into "Team05". Returns None if it isn't a team."""
    match = re.fullmatch(r"(?:team)?\s*0*(\d{1,2})", str(text).strip(), flags=re.IGNORECASE)
    if not match:
        return None
    team = f"Team{int(match.group(1)):02d}"
    return team if team in config.TEAMS else None


def read_json(path):
    """Read a JSON file. utf-8-sig accepts the byte-order mark that Windows Notepad adds."""
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)
