"""Scoring: pytrec_eval on each (team, query), the means, the leaderboard, and its detail views.

compute() reads everything from disk and scores it. The *_view() functions turn the
result into the JSON that the app serves and the command-line tools print.
"""

import datetime
from dataclasses import dataclass

import pytrec_eval

from chunkrank import checks, config, data, gold


@dataclass
class Results:
    """Everything read from disk, checked and scored."""
    queries: list
    corpus: dict
    excluded: dict
    meta: dict
    submissions: checks.Submissions
    generated_at: str


def compute(root=config.ROOT):
    """Read and check every file, ready to score. Raises data.SetupError if the repo is broken."""
    queries = data.load_queries(root)
    corpus = data.load_corpus(root)
    excluded = data.load_excluded(root)
    submissions = checks.check_submissions(root, queries, corpus, excluded)
    return Results(queries=queries, corpus=corpus, excluded=excluded, meta=data.load_meta(root),
                   submissions=submissions,
                   generated_at=datetime.datetime.now().isoformat(timespec="seconds"))


# ---- The core ----

def ranks_to_scores(guids):
    """pytrec_eval ranks by score and breaks ties by doc id, so give every position its own score."""
    n = len(guids)
    return {guid: float(n - i) for i, guid in enumerate(guids)}


def score_query(qrels, ranked_guids):
    """Score one ranked list against one query's qrels: {"ndcg_cut_10": …, "P_10": …, …}."""
    evaluator = pytrec_eval.RelevanceEvaluator({"q": qrels}, config.MEASURES)
    return evaluator.evaluate({"q": ranks_to_scores(ranked_guids)})["q"]


def zero_metrics():
    """The metrics of a missing or invalid run: 0 on everything."""
    return {metric: 0.0 for metric in config.METRIC_LABELS}


# ---- Cells and means ----

def score_cell(submissions, qid, team, run_folder):
    """Score one team's run for one query. Returns {"status", "metrics", "judges"} or a not_scored cell."""
    if not gold.is_open(submissions, qid):
        return {"status": "not_scored",
                "reason": f"Needs gold standards from at least {config.MIN_JUDGES} teams."}
    judges = gold.judges_for_team(submissions, qid, team)
    if not judges:
        return {"status": "not_scored", "reason": "No other team has judged this question yet."}
    cell = {"judges": sorted(judges)}
    if qid in run_folder.lists:
        qrels = gold.build_qrels(judges)
        cell.update(status="scored", metrics=score_query(qrels, run_folder.lists[qid]))
    else:
        cell.update(status="invalid" if qid in run_folder.invalid else "missing", metrics=zero_metrics())
    return cell


def score_folder(submissions, queries, team, run_folder):
    """Score a run folder as `team`. Returns (cells by query id, public mean, surprise mean)."""
    cells = {q["id"]: score_cell(submissions, q["id"], team, run_folder) for q in queries}
    public = [q["id"] for q in queries if not q["surprise"]]
    surprise = [q["id"] for q in queries if q["surprise"]]
    return cells, mean_metrics(cells, public), mean_metrics(cells, surprise)


def mean_metrics(cells, qids):
    """Mean of every metric over the counted cells (scored, missing, invalid). None if none count."""
    counted = [cells[qid]["metrics"] for qid in qids if cells[qid]["status"] != "not_scored"]
    if not counted:
        return None
    return {metric: sum(m[metric] for m in counted) / len(counted) for metric in config.METRIC_LABELS}


# ---- Views ----

def leaderboard_view(results):
    """The leaderboard, as served by GET /api/leaderboard."""
    subs = results.submissions
    teams = []
    for team in config.TEAMS:
        run_folder, gold_folder = subs.runs[team], subs.gold[team]
        if not (run_folder.has_files or gold_folder.has_files or run_folder.about):
            continue   # a team with no files at all isn't shown
        cells, mean, mean_surprise = score_folder(subs, results.queries, team, run_folder)
        about = run_folder.about or {}
        teams.append({
            "team": team,
            "team_name": about.get("team_name"),
            "method": about.get("method"),
            "code": about.get("code"),
            "baseline": team == config.BASELINE_TEAM,
            "rank": None,
            "has_run": run_folder.has_files,
            "mean": mean if run_folder.has_files else None,
            "mean_surprise": mean_surprise if run_folder.has_files else None,
            "cells": cells,
            "gold_files": sorted(gold_folder.lists, key=query_order(results.queries)),
        })
    rank_teams(teams)
    return {
        "generated_at": results.generated_at,
        "settings": {"primary": config.PRIMARY, "leave_one_out": config.LEAVE_ONE_OUT,
                     "min_judges": config.MIN_JUDGES, "gold_size": config.GOLD_SIZE, "run_size": config.RUN_SIZE,
                     "metrics": config.METRIC_LABELS},
        "corpus": {"episodes": len(results.corpus), "cutoff_date": results.meta.get("cutoff_date")},
        "queries": [{"id": q["id"], "label": q["label"], "text": q["text"], "surprise": q["surprise"],
                     "judges": sorted(gold.gold_for_query(subs, q["id"])),
                     "open": gold.is_open(subs, q["id"])} for q in results.queries],
        "counts": {"runs": sum(1 for f in subs.runs.values() if f.has_files),
                   "gold": sum(1 for f in subs.gold.values() if f.has_files)},
        "teams": teams,
        "problems": [p.to_dict() for p in subs.problems],
    }


def rank_teams(teams):
    """Sort teams by mean NDCG@10 and number the student teams. Ties share a rank (1, 1, 3).

    The baseline keeps its place in the order but gets no rank. Teams without a score go last.
    """
    def sort_key(t):
        scored = t["mean"] is not None
        return (0 if scored else 1 if t["has_run"] else 2, -t["mean"][config.PRIMARY] if scored else 0, t["team"])

    teams.sort(key=sort_key)
    position, previous_score, previous_rank = 0, None, None
    for t in teams:
        if t["mean"] is None or t["baseline"]:
            continue
        position += 1
        score = round(t["mean"][config.PRIMARY], 12)   # ignore float noise when looking for ties
        t["rank"] = previous_rank if score == previous_score else position
        previous_score, previous_rank = score, t["rank"]


def team_view(results, team):
    """One team's details: per query, its ranked episodes with points and picks, and what it missed."""
    subs = results.submissions
    run_folder = subs.runs[team]
    cells, mean, mean_surprise = score_folder(subs, results.queries, team, run_folder)
    queries = []
    for query in results.queries:
        qid = query["id"]
        judges = gold.judges_for_team(subs, qid, team)
        qrels = gold.build_qrels(judges)
        picks = gold.picks_by_guid(judges)
        ranked = run_folder.lists.get(qid, [])
        queries.append({
            "id": qid, "label": query["label"], "text": query["text"], "surprise": query["surprise"],
            **cells[qid],
            "results": [episode_row(results.corpus, guid, qrels, picks, rank)
                        for rank, guid in enumerate(ranked, start=1)],
            "missed": [episode_row(results.corpus, guid, qrels, picks)
                       for guid in sorted(qrels, key=lambda g: (-qrels[g], g)) if guid not in ranked][:5],
        })
    about = run_folder.about or {}
    return {"team": team, "team_name": about.get("team_name"), "method": about.get("method"),
            "code": about.get("code"), "baseline": team == config.BASELINE_TEAM,
            "mean": mean, "mean_surprise": mean_surprise, "queries": queries}


def episode_row(corpus, guid, qrels, picks, rank=None):
    """One episode in a team's details: title, link, its points from the other judges, and who picked it."""
    episode = corpus.get(guid, {})
    row = {"guid": guid, "title": episode.get("title", guid), "date": episode.get("date"),
           "audio_url": episode.get("audio_url"), "points": qrels.get(guid, 0),
           "picked_by": [f"{team} #{r}" for team, r in picks.get(guid, [])]}
    if rank is not None:
        row["rank"] = rank
    return row


def gold_view(results):
    """The consensus view: each query's pooled picks (all judges), agreement, and who has submitted."""
    subs = results.submissions
    queries = []
    for query in results.queries:
        gold_by_team = gold.gold_for_query(subs, query["id"])
        rows = gold.pool(gold_by_team, results.corpus)
        queries.append({"id": query["id"], "label": query["label"], "text": query["text"],
                        "surprise": query["surprise"], "judges": sorted(gold_by_team),
                        "open": gold.is_open(subs, query["id"]), "pool": rows,
                        "distinct": len(rows), "agreement": gold.agreement(gold_by_team)})
    grid = []
    for team in config.TEAMS:
        folder = subs.gold[team]
        if folder.has_files or subs.runs[team].has_files:
            grid.append({"team": team, "files": {
                q["id"]: "valid" if q["id"] in folder.lists else "invalid" if q["id"] in folder.invalid else None
                for q in results.queries}})
    return {"generated_at": results.generated_at, "min_judges": config.MIN_JUDGES,
            "gold_size": config.GOLD_SIZE, "queries": queries, "grid": grid}


def corpus_view(results):
    """The corpus browser's data: every episode, the meta info, and the excluded duplicates."""
    episodes = [{key: e.get(key) for key in ("guid", "title", "date", "duration_seconds", "audio_url", "description")}
                for e in results.corpus.values()]
    return {"meta": results.meta, "episodes": episodes, "excluded": list(results.excluded.values())}


def experiment_view(results, team, paths):
    """Score experiment folders (run format, outside this repo) as if they were `team`'s run."""
    index = checks.CorpusIndex(results.corpus, results.excluded)
    rows, problems = [], []
    for path in paths:
        if not path.is_dir():
            problems.append(checks.Problem("error", str(path), "folder not found."))
            continue
        folder = checks.check_folder(path, path.as_posix(), "run", results.queries, index, want_about=False)
        problems += folder.problems
        cells, mean, mean_surprise = score_folder(results.submissions, results.queries, team, folder)
        rows.append({"name": path.name, "path": str(path), "cells": cells, "mean": mean,
                     "mean_surprise": mean_surprise})
    return rows, problems


def query_order(queries):
    """A sort key that puts query ids in queries.json order."""
    order = {q["id"]: i for i, q in enumerate(queries)}
    return lambda qid: order.get(qid, len(order))
