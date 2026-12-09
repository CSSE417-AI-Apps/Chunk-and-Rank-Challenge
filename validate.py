"""Check submission files before you open a PR. CI runs this on every PR.

Run from the repo root:
    python validate.py                 # every team folder; exit code 1 if there's any error
    python validate.py --team 05       # just Team05's two folders
    python validate.py --run PATH      # an experiment folder in run format (no team needed)
"""

import argparse
import sys
from pathlib import Path

from chunkrank import checks, config, data


def main():
    """Check the files, print the problems grouped by file, and exit 1 if there's any error."""
    sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    try:
        queries = data.load_queries()
        corpus = data.load_corpus()
        excluded = data.load_excluded()
    except data.SetupError as e:
        print(f"SETUP PROBLEM: {e}")
        return 1

    if args.run:
        path = Path(args.run)
        if not path.is_dir():
            print(f"FAILED: {path} is not a folder.")
            return 1
        index = checks.CorpusIndex(corpus, excluded)
        folder = checks.check_folder(path, path.as_posix(), "run", queries, index, want_about=False)
        problems = folder.problems
        print(f"{path}: {len(folder.lists)} valid run file(s) of {len(queries)}.")
    else:
        submissions = checks.check_submissions(config.ROOT, queries, corpus, excluded)
        problems = submissions.problems
        if args.team:
            team = data.normalize_team(args.team)
            if team is None:
                print(f"Unknown team {args.team!r}. Use a number from 1 to {len(config.TEAMS)}, like 05.")
                return 1
            problems = [p for p in problems if belongs_to(p.path, team)]
            print_team_summary(team, submissions, queries)

    print_problems(problems)
    errors = sum(1 for p in problems if p.level == "error")
    warnings = len(problems) - errors
    print(f"{'FAILED' if errors else 'OK'}: {errors} error{'s' * (errors != 1)}, "
          f"{warnings} warning{'s' * (warnings != 1)}")
    return 1 if errors else 0


def parse_args():
    """Read the command-line options."""
    parser = argparse.ArgumentParser(description="Check Chunk and Rank Challenge submission files.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--team", help="check only this team's folders, e.g. 05")
    group.add_argument("--run", metavar="PATH", help="check a folder of run files (an experiment)")
    return parser.parse_args()


def belongs_to(path, team):
    """True if a problem's path is inside one of the team's two folders."""
    return any(path == f"{top}/{team}" or path.startswith(f"{top}/{team}/")
               for top in (config.GOLD_DIR, config.RUN_DIR))


def print_team_summary(team, submissions, queries):
    """One line per folder: how many files are present and valid."""
    for label, folder in (("gold standard", submissions.gold[team]), ("run", submissions.runs[team])):
        present = len(folder.lists) + len(folder.invalid)
        print(f"{team} {label}: {present} of {len(queries)} files, {len(folder.lists)} valid.")
    about = "valid" if submissions.runs[team].about else "missing or invalid"
    print(f"{team} about.json: {about}.")


def print_problems(problems):
    """Print problems grouped by file: files with errors first."""
    by_path = {}
    for problem in problems:
        by_path.setdefault(problem.path, []).append(problem)
    order = sorted(by_path, key=lambda p: (not any(x.level == "error" for x in by_path[p]), p))
    for path in order:
        print(f"\n{path}")
        for problem in sorted(by_path[path], key=lambda x: x.level != "error"):
            print(f"  {problem.level.upper()}: {problem.message}")
    if problems:
        print()


if __name__ == "__main__":
    sys.exit(main())
