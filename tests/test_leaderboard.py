"""End to end: a fake repo with several teams, scored into a leaderboard."""

import pytest

from chunkrank import scoring
from conftest import run_of
from test_scoring import GOLD, RUN


def board_of(repo):
    return scoring.leaderboard_view(scoring.compute(repo.root))


def team(board, name):
    return next(t for t in board["teams"] if t["team"] == name)


@pytest.fixture
def judged(repo):
    """Teams 02-04 judge query1 (worked example); only Team02 and Team03 judge query2."""
    for t, guids in GOLD.items():
        repo.gold(t, "query1", guids)
    repo.gold("Team02", "query2", GOLD["Team02"])
    repo.gold("Team03", "query2", GOLD["Team03"])
    return repo


def test_worked_example_through_the_whole_pipeline(judged):
    judged.run("Team05", "query1", RUN)
    t5 = team(board_of(judged), "Team05")
    assert t5["cells"]["query1"]["metrics"]["ndcg_cut_10"] == pytest.approx(0.796834, abs=1e-6)
    assert t5["cells"]["query2"]["status"] == "missing"
    assert t5["mean"]["ndcg_cut_10"] == pytest.approx(0.796834 / 2, abs=1e-6)


def test_leave_one_out_in_the_leaderboard(judged):
    judged.run("Team03", "query1", ["B", "A", "F", "C", "G", "X1", "X2", "X3", "X4", "X5"])
    cell = team(board_of(judged), "Team03")["cells"]["query1"]
    assert cell["judges"] == ["Team02", "Team04"]
    assert cell["metrics"]["ndcg_cut_10"] == pytest.approx(0.802619, abs=1e-6)


def test_ranks_ties_baseline_and_order(judged):
    perfect = ["A", "B", "C", "D", "F", "H", "E", "G", "X1", "X2"]
    for t in ("Team05", "Team06"):           # tie for first
        judged.run(t, "query1", perfect)
        judged.run(t, "query2", perfect)
    judged.run("Team07", "query1", RUN)
    judged.run("Team01", "query1", perfect)   # baseline: scored, never ranked
    judged.run("Team01", "query2", perfect)
    board = board_of(judged)
    order = [t["team"] for t in board["teams"]]
    ranks = {t["team"]: t["rank"] for t in board["teams"]}
    assert order[:3] == ["Team01", "Team05", "Team06"]
    assert ranks["Team01"] is None and team(board, "Team01")["baseline"]
    assert ranks["Team05"] == ranks["Team06"] == 1
    assert ranks["Team07"] == 3


def test_teams_without_runs_go_last_and_empty_teams_are_hidden(judged):
    judged.run("Team07", "query1", RUN)
    board = board_of(judged)
    names = [t["team"] for t in board["teams"]]
    assert names[0] == "Team07"
    assert set(names[1:]) == {"Team02", "Team03", "Team04"}   # gold only: no run yet
    assert all(team(board, n)["rank"] is None and not team(board, n)["has_run"] for n in names[1:])
    assert "Team08" not in names


def test_questions_that_are_not_open_are_left_out(repo):
    repo.gold("Team02", "query1", GOLD["Team02"])
    repo.gold("Team03", "query1", GOLD["Team03"])
    repo.gold("Team02", "query2", GOLD["Team02"])          # only one judge: not open
    repo.run("Team05", "query1", ["A", "B", "C", "D", "E", "F", "G", "X1", "X2", "X3"])
    t5 = team(board_of(repo), "Team05")
    assert t5["cells"]["query2"]["status"] == "not_scored"
    assert t5["mean"]["ndcg_cut_10"] == pytest.approx(t5["cells"]["query1"]["metrics"]["ndcg_cut_10"])


def test_invalid_run_scores_zero(judged):
    judged.run("Team05", "query1", RUN)
    judged.run("Team05", "query2", RUN[:9])
    board = board_of(judged)
    assert team(board, "Team05")["cells"]["query2"]["status"] == "invalid"
    assert any(p["path"] == "RunSubmission/Team05/run_query2.json" for p in board["problems"])


def test_surprise_questions_have_their_own_mean(judged):
    judged.add_query("query3", surprise=True)
    judged.gold("Team02", "query3", GOLD["Team02"])
    judged.gold("Team03", "query3", GOLD["Team03"])
    judged.run("Team05", "query1", RUN)
    judged.run("Team05", "query2", RUN)
    judged.run("Team05", "query3", ["X1", "X2", "X3", "X4", "X5", "A", "B", "C", "D", "E"])
    t5 = team(board_of(judged), "Team05")
    public = (t5["cells"]["query1"]["metrics"]["ndcg_cut_10"] + t5["cells"]["query2"]["metrics"]["ndcg_cut_10"]) / 2
    assert t5["mean"]["ndcg_cut_10"] == pytest.approx(public)
    assert t5["mean_surprise"]["ndcg_cut_10"] == pytest.approx(t5["cells"]["query3"]["metrics"]["ndcg_cut_10"])


def test_team_view_points_and_missed(judged):
    judged.run("Team05", "query1", RUN)
    view = scoring.team_view(scoring.compute(judged.root), "Team05")
    q1 = view["queries"][0]
    assert [r["points"] for r in q1["results"][:3]] == [12, 0, 14]
    assert q1["results"][0]["picked_by"] == ["Team02 #2", "Team03 #1", "Team04 #3"]
    assert [r["guid"] for r in q1["missed"]] == ["D", "H", "G"]


def test_experiment_folders_score_like_the_team(judged, tmp_path):
    folder = tmp_path / "experiments" / "bm25"
    for qid in ("query1", "query2"):
        judged.write_json(f"experiments/bm25/run_{qid}.json", ["B", "A", "F", "C", "G", "X1", "X2", "X3", "X4", "X5"])
    rows, problems = scoring.experiment_view(scoring.compute(judged.root), "Team03", [folder])
    assert problems == []
    assert rows[0]["cells"]["query1"]["metrics"]["ndcg_cut_10"] == pytest.approx(0.802619, abs=1e-6)


def test_empty_repo(repo):
    board = board_of(repo)
    assert board["teams"] == [] and board["problems"] == []
    assert not any(q["open"] for q in board["queries"])


def test_run_padding_helper():
    assert len(run_of("A")) == 10 and len(set(run_of("A"))) == 10
