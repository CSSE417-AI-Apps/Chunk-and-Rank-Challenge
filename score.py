"""Print the leaderboard, one team's details, or scores for your experiment folders.

Run from the repo root:
    python score.py                                  # the leaderboard
    python score.py --details 05                     # Team05: every metric, each episode's points
    python score.py --team 05 --run PATH [PATH ...]  # score experiment folders as Team05's run
    python score.py --markdown                       # a Markdown table (CI writes it to the job summary)
    python score.py --json                           # the same JSON as GET /api/leaderboard
"""

import argparse
import json
import sys
from pathlib import Path

from chunkrank import config, data, scoring

DASH = "—"


def main():
    """Score everything on disk and print what was asked for."""
    sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    try:
        results = scoring.compute()
    except data.SetupError as e:
        print(f"SETUP PROBLEM: {e}")
        return 1
    board = scoring.leaderboard_view(results)

    if args.json:
        print(json.dumps(board, indent=2, ensure_ascii=False))
    elif args.markdown:
        print_markdown(board)
    elif args.details:
        team = require_team(args.details)
        print_details(scoring.team_view(results, team))
    elif args.run:
        team = require_team(args.team)
        print_experiments(board, results, team, [Path(p) for p in args.run])
    else:
        print_summary(board)
        print_table(board)
        print_problem_count(board)
    return 0


def parse_args():
    """Read the command-line options."""
    parser = argparse.ArgumentParser(description="Score the Chunk and Rank Challenge.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--details", metavar="TEAM", help="one team's details, e.g. 05")
    group.add_argument("--run", nargs="+", metavar="PATH", help="experiment folders to score (needs --team)")
    group.add_argument("--markdown", action="store_true", help="print a Markdown table")
    group.add_argument("--json", action="store_true", help="print the leaderboard JSON")
    parser.add_argument("--team", help="score --run folders as this team (leave-one-out uses its gold)")
    args = parser.parse_args()
    if args.run and not args.team:
        parser.error("--run needs --team, e.g. --team 05, so your own gold standard is left out.")
    return args


def require_team(text):
    """Turn "05" into "Team05", or stop with a clear message."""
    team = data.normalize_team(text)
    if team is None:
        sys.exit(f"Unknown team {text!r}. Use a number from 1 to {len(config.TEAMS)}, like 05.")
    return team


# ---- The leaderboard ----

def print_summary(board):
    """One line about the corpus and one about which questions count yet."""
    corpus = board["corpus"]
    print(f"Corpus: {corpus['episodes']} episodes (cutoff {corpus['cutoff_date'] or 'unknown'}). "
          f"Runs from {board['counts']['runs']} teams, gold standards from {board['counts']['gold']}.")
    public = [q for q in board["queries"] if not q["surprise"]]
    opened = sum(1 for q in public if q["open"])
    judges = ", ".join(f"{short(q)} {len(q['judges'])}" for q in board["queries"])
    surprise = [q for q in board["queries"] if q["surprise"]]
    if surprise:
        opened = f"{opened} of {len(public)} public, {sum(1 for q in surprise if q['open'])} of {len(surprise)} surprise"
    else:
        opened = f"{opened} of {len(public)}"
    print(f"Questions open: {opened} (judges: {judges}; "
          f"a question opens at {board['settings']['min_judges']}).\n")


def print_table(board):
    """The leaderboard as a plain-text table."""
    header = ["Rank", "Team", "NDCG@10"] + surprise_header(board) + [short(q) for q in board["queries"]] + ["Method"]
    rows = []
    for t in board["teams"]:
        rows.append([rank_text(t), team_text(t), mean_text(t["mean"])] + surprise_cells(board, t)
                    + [cell_text(t["cells"][q["id"]], t["has_run"]) for q in board["queries"]]
                    + [clip(t["method"] or "", 50)])
    if not rows:
        print("No submissions yet.")
        return
    print_columns([header] + rows)


def print_markdown(board):
    """The leaderboard as a GitHub-flavored Markdown table."""
    print("## Chunk and Rank leaderboard\n")
    header = ["Rank", "Team", "NDCG@10"] + surprise_header(board) + [short(q) for q in board["queries"]] + ["Method"]
    print("| " + " | ".join(header) + " |")
    print("|" + "---|" * len(header))
    for t in board["teams"]:
        row = ([rank_text(t), team_text(t), mean_text(t["mean"])] + surprise_cells(board, t)
               + [cell_text(t["cells"][q["id"]], t["has_run"]) for q in board["queries"]]
               + [(t["method"] or "").replace("|", "\\|")])
        print("| " + " | ".join(row) + " |")
    errors = sum(1 for p in board["problems"] if p["level"] == "error")
    print(f"\n{len(board['problems'])} problems ({errors} errors). Run `python validate.py` for details.")


def print_problem_count(board):
    """Point to validate.py if any file has problems."""
    problems = board["problems"]
    if problems:
        errors = sum(1 for p in problems if p["level"] == "error")
        print(f"\n{errors} error(s) and {len(problems) - errors} warning(s) in the submissions. "
              "Run python validate.py for details.")


# ---- One team ----

def print_details(view):
    """Every metric per query, each ranked episode's points and judges, and the top missed episodes."""
    name = f" · {view['team_name']}" if view["team_name"] else ""
    print(f"{view['team']}{name}")
    if view["method"]:
        print(f"Method: {view['method']}")
    if view["mean"]:
        print("Mean:   " + metrics_text(view["mean"]))
    if view["mean_surprise"]:
        print("Surprise mean: " + metrics_text(view["mean_surprise"]))
    for q in view["queries"]:
        print(f"\n{short_id(q['id'])} {q['label']}{' (surprise)' if q['surprise'] else ''}: {q['status']}")
        if q["status"] == "not_scored":
            print(f"  {q['reason']}")
            continue
        print(f"  {metrics_text(q['metrics'])}   judges: {', '.join(q['judges'])}")
        for row in q["results"]:
            picked = f"   ({', '.join(row['picked_by'])})" if row["picked_by"] else ""
            print(f"  {row['rank']:>2}. {row['points']:>3} pts  {clip(row['title'], 60)}{picked}")
        if q["missed"]:
            print("  Missed (most points first):")
            for row in q["missed"]:
                print(f"      {row['points']:>3} pts  {clip(row['title'], 60)}   ({', '.join(row['picked_by'])})")


# ---- Experiments ----

def print_experiments(board, results, team, paths):
    """Score each experiment folder as the team's run, next to its official (merged) run."""
    rows, problems = scoring.experiment_view(results, team, paths)
    print_summary(board)
    print(f"Scored as {team}: leave-one-out, so {team}'s own gold standard doesn't count.\n")
    header = ["Run", "NDCG@10"] + [short(q) for q in board["queries"]]
    table = [header]
    official = next((t for t in board["teams"] if t["team"] == team and t["has_run"]), None)
    if official:
        table.append([f"{team} (merged)", mean_text(official["mean"])]
                     + [cell_text(official["cells"][q["id"]], True) for q in board["queries"]])
    for row in rows:
        table.append([row["name"], mean_text(row["mean"])]
                     + [cell_text(row["cells"][q["id"]], True) for q in board["queries"]])
    print_columns(table)
    if problems:
        print()
        for p in problems:
            print(f"{p.level.upper()}: {p}")


# ---- Formatting ----

def surprise_header(board):
    """A Surprise column, once any surprise question is open."""
    return ["Surprise"] if any(q["surprise"] and q["open"] for q in board["queries"]) else []


def surprise_cells(board, t):
    """The team's surprise mean and its change from the public mean, if that column is shown."""
    if not surprise_header(board):
        return []
    if not t["mean_surprise"] or not t["mean"]:
        return [DASH]
    change = t["mean_surprise"][config.PRIMARY] - t["mean"][config.PRIMARY]
    return [f"{t['mean_surprise'][config.PRIMARY]:.3f} ({change:+.3f})"]


def rank_text(t):
    if t["baseline"]:
        return "base"
    return str(t["rank"]) if t["rank"] else DASH


def team_text(t):
    return t["team"] + (f" {t['team_name']}" if t["team_name"] else "")


def mean_text(mean):
    return f"{mean[config.PRIMARY]:.3f}" if mean else DASH


def cell_text(cell, has_run):
    if not has_run:
        return DASH
    if cell["status"] == "scored":
        return f"{cell['metrics'][config.PRIMARY]:.3f}"
    return DASH if cell["status"] == "not_scored" else cell["status"]


def metrics_text(metrics):
    return "  ".join(f"{label} {metrics[key]:.3f}" for key, label in config.METRIC_LABELS.items())


def short(query):
    return short_id(query["id"])


def short_id(qid):
    """query1 -> Q1; other ids are shown as they are."""
    return "Q" + qid[5:] if qid.startswith("query") and qid[5:].isdigit() else qid


def clip(text, width):
    return text if len(text) <= width else text[:width - 1] + "…"


def print_columns(rows):
    """Print rows as left-aligned columns."""
    widths = [max(len(str(row[i])) for row in rows) for i in range(len(rows[0]))]
    for row in rows:
        print("  ".join(str(value).ljust(width) for value, width in zip(row, widths)).rstrip())


if __name__ == "__main__":
    sys.exit(main())
