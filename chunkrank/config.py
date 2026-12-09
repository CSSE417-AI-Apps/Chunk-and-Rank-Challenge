"""Every setting for the Chunk and Rank Challenge, in one place.

Nothing else in the code hard-codes teams, sizes, points or metrics.
The questions themselves live in queries.json.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent   # the repo root

TEAMS = [f"Team{n:02d}" for n in range(1, 10)]   # Team01 … Team09
BASELINE_TEAM = "Team01"                          # the instructors: Lab 1 Phase 0, unchanged

GOLD_DIR = "GoldStandard"
RUN_DIR = "RunSubmission"
GOLD_SIZE = 5      # episodes in each gold-standard file
RUN_SIZE = 10      # episodes in each run file

POINTS_BY_RANK = (5, 4, 3, 2, 1)   # a judge's #1 pick earns 5 points … #5 earns 1
MIN_JUDGES = 2                     # gold standards needed before a question counts
LEAVE_ONE_OUT = True               # a team's own picks never count toward its own score

# pytrec_eval measure names. Results come back with "." replaced by "_" (ndcg_cut.10 -> ndcg_cut_10).
MEASURES = {"ndcg_cut.10", "ndcg_cut.5", "P.10", "recall.10", "recip_rank", "map_cut.10"}
PRIMARY = "ndcg_cut_10"
METRIC_LABELS = {          # display order and names
    "ndcg_cut_10": "NDCG@10",
    "ndcg_cut_5": "NDCG@5",
    "P_10": "P@10",
    "recall_10": "Recall@10",
    "recip_rank": "MRR",
    "map_cut_10": "MAP@10",
}

EXTRA_FILES = {"notes.md", "README.md", ".gitkeep"}       # allowed in any team folder, never parsed
IGNORED_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}  # OS clutter: skipped silently
METHOD_MAX = 200          # characters in about.json "method"
TEAM_NAME_MAX = 30        # characters in about.json "team_name"
COURSE_ORG_URL = "https://github.com/CSSE417-AI-Apps/"

PORT = 8417               # CSSE 417; avoids 5000 (macOS AirPlay) and 8080 (Lab 1's app)
STUDENT_DOC_URL = "https://github.com/CSSE417-AI-Apps/documents/blob/main/LargerAssignments/ChunkAndRankChallenge.md"

assert len(POINTS_BY_RANK) == GOLD_SIZE
