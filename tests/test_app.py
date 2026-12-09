"""The Flask app, through its test client."""

from unittest import mock

import pytest

import app as app_module
from test_scoring import GOLD, RUN


@pytest.fixture
def client(repo):
    for team, guids in GOLD.items():
        repo.gold(team, "query1", guids)
    repo.run("Team05", "query1", RUN)
    return app_module.create_app(repo.root).test_client()


def test_root_redirects_to_the_page(client):
    response = client.get("/")
    assert response.status_code == 302 and response.headers["Location"].endswith("/index.html")


def test_pages_are_served(client):
    for page in ("/index.html", "/gold.html", "/corpus.html", "/style.css", "/common.js"):
        assert client.get(page).status_code == 200, page


def test_leaderboard_json(client):
    board = client.get("/api/leaderboard").get_json()
    assert {"generated_at", "settings", "corpus", "queries", "teams", "problems"} <= set(board)
    assert board["teams"][0]["team"] == "Team05"
    assert list(board["settings"]["metrics"])[0] == "ndcg_cut_10"      # order kept


def test_refresh_rescores_without_git(client, repo):
    repo.run("Team06", "query1", RUN)
    with mock.patch("subprocess.run") as run:
        data = client.post("/api/refresh").get_json()
    run.assert_not_called()
    assert data["pull"]["ran"] is False
    assert "Team06" in [t["team"] for t in data["leaderboard"]["teams"]]


def test_refresh_with_git_pull(repo):
    client = app_module.create_app(repo.root, git_pull=True).test_client()
    done = mock.Mock(returncode=0, stdout="Already up to date.\n", stderr="")
    with mock.patch("subprocess.run", return_value=done) as run:
        data = client.post("/api/refresh").get_json()
    assert run.call_args.args[0] == ["git", "pull", "--ff-only"]
    assert data["pull"] == {"ran": True, "ok": True, "output": "Already up to date."}


def test_team_details(client):
    data = client.get("/api/team/5").get_json()
    assert data["team"] == "Team05" and data["queries"][0]["results"][0]["guid"] == "B"
    assert client.get("/api/team/Team99").status_code == 404
    assert client.get("/api/team/nobody").status_code == 404


def test_gold_and_corpus(client):
    gold = client.get("/api/gold").get_json()
    assert gold["queries"][0]["pool"][0]["guid"] == "A"
    corpus = client.get("/api/corpus").get_json()
    assert len(corpus["episodes"]) == 15 and corpus["excluded"][0]["guid"] == "DUP-A"


def test_broken_repo_gives_a_clear_error(tmp_path):
    client = app_module.create_app(tmp_path).test_client()
    response = client.get("/api/leaderboard")
    assert response.status_code == 500 and "queries.json not found" in response.get_json()["error"]
