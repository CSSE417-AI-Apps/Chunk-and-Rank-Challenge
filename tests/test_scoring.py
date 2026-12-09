"""The worked examples from CLAUDE.md, and the pytrec_eval behavior the scorer depends on."""

import pytest
import pytrec_eval

from chunkrank import checks, scoring
from chunkrank.gold import build_qrels

GOLD = {
    "Team02": ["A", "B", "C", "D", "E"],
    "Team03": ["B", "A", "F", "C", "G"],
    "Team04": ["A", "C", "B", "H", "D"],
}
RUN = ["B", "X1", "A", "F", "X2", "C", "X3", "E", "X4", "X5"]


def test_example1_all_judges():
    qrels = build_qrels(GOLD)
    assert qrels == {"A": 14, "B": 12, "C": 9, "D": 3, "F": 3, "H": 2, "E": 1, "G": 1}
    m = scoring.score_query(qrels, RUN)
    assert m["ndcg_cut_10"] == pytest.approx(0.796834, abs=1e-6)
    assert m["ndcg_cut_5"] == pytest.approx(0.711408, abs=1e-6)
    assert m["P_10"] == pytest.approx(0.5)
    assert m["recall_10"] == pytest.approx(0.625)
    assert m["recip_rank"] == pytest.approx(1.0)
    assert m["map_cut_10"] == pytest.approx(0.463542, abs=1e-6)


def test_example2_leave_one_out():
    own_run = ["B", "A", "F", "C", "G", "X1", "X2", "X3", "X4", "X5"]
    qrels = build_qrels(GOLD, exclude_team="Team03")
    assert qrels == {"A": 10, "B": 7, "C": 7, "D": 3, "H": 2, "E": 1}
    assert scoring.score_query(qrels, own_run)["ndcg_cut_10"] == pytest.approx(0.802619, abs=1e-6)
    assert scoring.score_query(build_qrels(GOLD), own_run)["ndcg_cut_10"] == pytest.approx(0.889945, abs=1e-6)


def test_example3_perfect_run_and_tied_orders():
    qrels = build_qrels(GOLD)
    for run in (["A", "B", "C", "D", "F", "H", "E", "G", "X1", "X2"],
                ["A", "B", "C", "F", "D", "H", "G", "E", "X1", "X2"]):
        assert scoring.score_query(qrels, run)["ndcg_cut_10"] == pytest.approx(1.0)


def test_example4_missing_run_scores_zero(repo):
    for team in ("Team02", "Team03"):
        repo.gold(team, "query1", GOLD[team])
    subs = repo.check()
    cell = scoring.score_cell(subs, "query1", "Team05", checks.Folder())
    assert cell["status"] == "missing"
    assert all(value == 0.0 for value in cell["metrics"].values())


def test_example5_order_matters():
    assert scoring.score_query(build_qrels(GOLD), RUN[::-1])["ndcg_cut_10"] == pytest.approx(0.430550, abs=1e-6)


def test_example6_mean_counts_missing_as_zero():
    cells = {f"q{i}": {"status": "scored", "metrics": {m: v for m in scoring.config.METRIC_LABELS}}
             for i, v in enumerate([0.5, 0.25, 1.0, 0.0, 0.75])}
    cells["q3"]["status"] = "missing"
    assert scoring.mean_metrics(cells, list(cells))["ndcg_cut_10"] == pytest.approx(0.5)


def test_not_scored_cells_are_left_out_of_the_mean():
    cells = {"q1": {"status": "scored", "metrics": dict.fromkeys(scoring.config.METRIC_LABELS, 0.8)},
             "q2": {"status": "not_scored", "reason": "x"}}
    assert scoring.mean_metrics(cells, ["q1", "q2"])["ndcg_cut_10"] == pytest.approx(0.8)
    assert scoring.mean_metrics(cells, ["q2"]) is None


def test_weaviate_example():
    qrel = {"q": {"bagel": 2, "croissant": 2, "roll": 2, "scone": 1, "muffin": 1, "donut": 1}}
    run = {"q": {"pretzel": 0.9, "bagel": 0.85, "muffin": 0.7, "donut": 0.6}}
    result = pytrec_eval.RelevanceEvaluator(qrel, {"ndcg_cut.4"}).evaluate(run)
    assert result["q"]["ndcg_cut_4"] == pytest.approx(0.4672390440360399, abs=1e-12)


def test_ranks_to_scores_is_strictly_decreasing():
    scores = list(scoring.ranks_to_scores(RUN).values())
    assert scores == sorted(scores, reverse=True) and len(set(scores)) == len(scores)


def test_pytrec_eval_reorders_equal_scores_by_doc_id():
    """Why ranks_to_scores exists: with equal scores, "a" (listed first) ends up last."""
    result = pytrec_eval.RelevanceEvaluator({"q": {"a": 1}}, {"ndcg_cut.10"}).evaluate(
        {"q": {"a": 1.0, "b": 1.0, "c": 1.0}})
    assert result["q"]["ndcg_cut_10"] == pytest.approx(0.5)   # a is ranked 3rd: 1/log2(4)


def test_float_relevance_is_rejected():
    with pytest.raises(TypeError):
        pytrec_eval.RelevanceEvaluator({"q": {"a": 1.5}}, {"ndcg_cut.10"})
