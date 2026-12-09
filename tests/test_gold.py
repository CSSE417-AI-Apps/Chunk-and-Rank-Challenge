"""Gold standards: pooling, leave-one-out, when a question opens, and agreement."""

import pytest

from chunkrank import config, gold
from test_scoring import GOLD


def test_points_pool_across_judges():
    assert gold.build_qrels({"Team02": ["A", "B", "C", "D", "E"], "Team03": ["A", "X1", "X2", "X3", "X4"]}) == {
        "A": 10, "B": 4, "C": 3, "D": 2, "E": 1, "X1": 4, "X2": 3, "X3": 2, "X4": 1}


def test_relevance_values_are_ints():
    assert all(type(v) is int for v in gold.build_qrels(GOLD).values())


def test_leave_one_out_skips_own_team(repo):
    for team, guids in GOLD.items():
        repo.gold(team, "query1", guids)
    subs = repo.check()
    assert sorted(gold.judges_for_team(subs, "query1", "Team03")) == ["Team02", "Team04"]
    assert sorted(gold.judges_for_team(subs, "query1", "Team05")) == ["Team02", "Team03", "Team04"]


def test_invalid_gold_files_are_ignored(repo):
    repo.gold("Team02", "query1", GOLD["Team02"])
    repo.gold("Team03", "query1", ["A", "B", "C", "D"])          # only 4
    subs = repo.check()
    assert list(gold.gold_for_query(subs, "query1")) == ["Team02"]
    assert not gold.is_open(subs, "query1")


def test_min_judges_opens_a_question(repo):
    repo.gold("Team02", "query1", GOLD["Team02"])
    assert not gold.is_open(repo.check(), "query1")
    repo.gold("Team03", "query1", GOLD["Team03"])
    assert gold.is_open(repo.check(), "query1")
    assert not gold.is_open(repo.check(), "query2")


def test_agreement():
    # Pairs share 3, 4 and 3 of their 5 picks.
    assert gold.agreement(GOLD) == pytest.approx((0.6 + 0.8 + 0.6) / 3)
    assert gold.agreement({"Team02": GOLD["Team02"]}) is None


def test_pool_is_sorted_by_points_with_votes_and_picks():
    rows = gold.pool(GOLD, {})
    assert [r["guid"] for r in rows[:3]] == ["A", "B", "C"]
    assert rows[0]["votes"] == 3
    assert rows[0]["picks"][0] == {"team": "Team02", "rank": 1}
    assert sum(r["points"] for r in rows) == 3 * sum(config.POINTS_BY_RANK)
