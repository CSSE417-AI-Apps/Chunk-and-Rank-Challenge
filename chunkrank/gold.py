"""Gold standards -> relevance judgments (qrels), plus the consensus and agreement views.

Each judging team ranks its 5 best episodes. Its pick at rank r earns POINTS_BY_RANK[r-1]
points (5, 4, 3, 2, 1). An episode's relevance is the sum of its points over the judges.
"""

from itertools import combinations

from chunkrank import config


def build_qrels(gold_by_team, exclude_team=None):
    """{team: [5 guids, best first]} -> {guid: points}. Leave-one-out skips exclude_team."""
    qrels = {}
    for team, guids in gold_by_team.items():
        if team == exclude_team:
            continue
        for rank, guid in enumerate(guids, start=1):
            qrels[guid] = qrels.get(guid, 0) + config.POINTS_BY_RANK[rank - 1]
    return qrels


def gold_for_query(submissions, qid):
    """Return {team: [guids]} for every team with a valid gold file for this query."""
    return {team: folder.lists[qid] for team, folder in submissions.gold.items() if qid in folder.lists}


def is_open(submissions, qid):
    """A query counts once at least MIN_JUDGES teams have a valid gold file for it."""
    return len(gold_for_query(submissions, qid)) >= config.MIN_JUDGES


def judges_for_team(submissions, qid, team):
    """The gold standards used to score `team`: everyone's but its own (when LEAVE_ONE_OUT)."""
    gold = gold_for_query(submissions, qid)
    if config.LEAVE_ONE_OUT:
        gold.pop(team, None)
    return gold


def picks_by_guid(gold_by_team):
    """{team: [guids]} -> {guid: [(team, rank), ...]}, in team order."""
    picks = {}
    for team in sorted(gold_by_team):
        for rank, guid in enumerate(gold_by_team[team], start=1):
            picks.setdefault(guid, []).append((team, rank))
    return picks


def pool(gold_by_team, corpus):
    """Every picked episode with its points, votes and picks, most points first."""
    qrels = build_qrels(gold_by_team)
    picks = picks_by_guid(gold_by_team)
    rows = []
    for guid, points in qrels.items():
        episode = corpus.get(guid, {})
        rows.append({
            "guid": guid,
            "title": episode.get("title", guid),
            "date": episode.get("date"),
            "audio_url": episode.get("audio_url"),
            "points": points,
            "votes": len(picks[guid]),
            "picks": [{"team": team, "rank": rank} for team, rank in sorted(picks[guid], key=lambda p: (p[1], p[0]))],
        })
    rows.sort(key=lambda r: (-r["points"], -r["votes"], r["title"]))
    return rows


def agreement(gold_by_team):
    """Mean share of picks that two judging teams have in common, over all pairs. None if < 2 teams."""
    lists = [set(guids) for guids in gold_by_team.values()]
    pairs = list(combinations(lists, 2))
    if not pairs:
        return None
    return sum(len(a & b) / config.GOLD_SIZE for a, b in pairs) / len(pairs)
