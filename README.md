# Chunk and Rank Challenge

Submissions, scoring and leaderboard for the CSSE 417 **Chunk and Rank Challenge**. Every team searches the *Tech Won't Save Us* podcast for the same questions. The humans on each team pick the best episodes (the **gold standard**), and each team's system ranks its own top 10 (the **run**), scored with **NDCG@10** against the other teams' picks.

**Read the instructions first: [ChunkAndRankChallenge.md](https://github.com/CSSE417-AI-Apps/documents/blob/main/LargerAssignments/ChunkAndRankChallenge.md).**

## Run the leaderboard on your computer

Clone this repo (GitHub Desktop: **File → Clone repository**), then in its folder:

```text
python3 -m venv .venv          # Windows: python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                  # then open http://127.0.0.1:8417
```

- **Leaderboard:** each team's mean NDCG@10 and its score on each question. Click a team for its ranked episodes, their points, and what it missed. `index.html#Team05` opens Team 05's details directly.
- **Gold standard:** every team's picks, pooled, and how much the teams agreed.
- **Corpus:** search the episodes and copy guids for your gold files.
- **Update** re-scores the files in your folder. To see other teams' new submissions, **Fetch** and **Pull** in GitHub Desktop first.

## Command line

```text
python validate.py --team 05       # check your team's files before you open a PR
python validate.py --run PATH      # check an experiment folder
python score.py                    # the leaderboard
python score.py --details 05       # every metric per question, each episode's points
python score.py --team 05 --run PATH [PATH ...]   # score your experiment folders, side by side
```

`--run` is your experiment loop: it scores run folders from your Lab 1 repo (`chunk_and_rank_challenge/runs/...`) exactly as your official run would be scored, without submitting anything.

## Files

```text
queries.json                          the questions; use each "text" exactly as written
corpus/episodes.json                  the episodes (same format as your Lab 1 episodes.json)
corpus/excluded.json                  duplicates left out of the corpus
GoldStandard/TeamNN/gs_query1.json    your humans' 5 best episodes, best first
RunSubmission/TeamNN/run_query1.json  your system's 10 best episodes, best first
RunSubmission/TeamNN/about.json       {"method": "...", "code": "https://github.com/...", "team_name": "..."}
```

Gold and run files are JSON lists of episode **guids** (no comma after the last one):

```json
["Buzzsprout-10000001", "Buzzsprout-10000002", "Buzzsprout-10000003", "Buzzsprout-10000004", "Buzzsprout-10000005"]
```

(Those are fake guids.)

## Submitting

1. Switch this repo to `main`, then **Fetch** and **Pull**.
2. Make a branch, such as `team05-gold`.
3. Add or change files **only in your team's two folders**.
4. Run `python validate.py --team NN` and fix every error.
5. Commit, push, and open a pull request. GitHub checks your files automatically.
6. A teammate approves it, then **Squash and merge**.

## FAQ

- **"…is not an episode in corpus/episodes.json"**: use the episode's `guid`, not its title, URL or filename hash. The error message usually names the right guid. Copy guids from the Corpus page.
- **"Address already in use" / port 8417 is busy**: `python app.py --port 8500`.
- **Why don't my own gold picks count toward my score?** So nobody can raise their own score by voting for their own results. Your run is scored against the other teams' picks only.
- **My question shows "—"**: a question counts once at least 2 teams have merged gold standards for it.

Instructors: see [CLAUDE.md](CLAUDE.md) for the full design.
