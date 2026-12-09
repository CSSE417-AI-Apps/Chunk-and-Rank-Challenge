"""Shared test fixtures: a tiny fake challenge repo with fake guids (never real gold data)."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # so "import chunkrank" works

from chunkrank import checks, data  # noqa: E402

# A..H and X1..X5 match the worked examples in CLAUDE.md. The Buzzsprout ones test guid hints.
GUIDS = list("ABCDEFGH") + [f"X{i}" for i in range(1, 6)] + ["Buzzsprout-100", "Buzzsprout-200"]


def episode(guid):
    """A fake corpus episode in the same format as corpus/episodes.json."""
    return {
        "guid": guid,
        "filename": hashlib.blake2b(guid.encode("utf-8"), digest_size=8).hexdigest(),
        "title": f"Episode {guid}",
        "date": "2025-01-01",
        "description": f"About {guid}.",
        "audio_url": f"https://example.com/{guid}.mp3",
        "audio_type": "audio/mpeg",
        "duration_seconds": 60,
        "vtt_url": None,
    }


class FakeRepo:
    """Writes queries, corpus and team files under a temporary folder."""

    def __init__(self, root):
        self.root = root
        self.queries = [{"id": "query1", "label": "First", "text": "first question"},
                        {"id": "query2", "label": "Second", "text": "second question"}]
        self.write_json("queries.json", self.queries)
        self.write_json("corpus/episodes.json", [episode(g) for g in GUIDS])
        self.write_json("corpus/excluded.json", [{
            "guid": "DUP-A", "title": "Episode A [Replay]", "date": "2025-06-01",
            "duplicate_of": "A", "duplicate_of_title": "Episode A", "duplicate_of_date": "2025-01-01",
            "reason": "re-release"}])
        self.write_json("corpus/meta.json", {"cutoff_date": "2025-12-31"})

    def add_query(self, qid, surprise=False):
        query = {"id": qid, "label": qid, "text": f"{qid} text"}
        if surprise:
            query["surprise"] = True
        self.queries.append(query)
        self.write_json("queries.json", self.queries)

    def write_json(self, relative, value):
        self.write_text(relative, json.dumps(value, indent=2) + "\n")

    def write_text(self, relative, text, encoding="utf-8"):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding=encoding)
        return path

    def gold(self, team, qid, guids):
        self.write_json(f"GoldStandard/{team}/gs_{qid}.json", guids)

    def run(self, team, qid, guids):
        self.write_json(f"RunSubmission/{team}/run_{qid}.json", guids)

    def about(self, team, **fields):
        fields.setdefault("method", "test method")
        fields.setdefault("code", "https://github.com/CSSE417-AI-Apps/test/tree/abc123")
        self.write_json(f"RunSubmission/{team}/about.json", fields)

    def check(self):
        """Run the full validation, as validate.py does."""
        return checks.check_submissions(self.root, data.load_queries(self.root), data.load_corpus(self.root),
                                        data.load_excluded(self.root))


@pytest.fixture
def repo(tmp_path):
    return FakeRepo(tmp_path)


def run_of(*guids):
    """Pad a list of guids to 10 with unused fake guids (misses), for run files."""
    fillers = [g for g in GUIDS if g not in guids]
    return list(guids) + fillers[:10 - len(guids)]
