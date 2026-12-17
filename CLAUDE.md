# Chunk and Rank Challenge (CSSE 417)

The scoring code, submissions, and leaderboard for the **Chunk and Rank Challenge** in CSSE 417 (Designing and Building AI Systems) at Rose-Hulman, taught by Dr. Fisher.

Teams build a search system over the *Tech Won't Save Us* podcast and rank episodes for 5 fixed questions. The humans on each team also hand-pick the best episodes for each question, and those picks, pooled across teams, become the **gold standard**. Each team's ranking is scored with **NDCG@10** (using `pytrec_eval`) against the gold standards of the *other* teams. A local Flask app shows a leaderboard.

The student instructions are [ChunkAndRankChallenge.md](https://github.com/CSSE417-AI-Apps/documents/blob/main/LargerAssignments/ChunkAndRankChallenge.md) in the course `documents` repo. This file is the implementation side of the same design. **Keep the two consistent**: if you change a file format, a command, a rule or the scoring, tell Dr. Fisher so the student doc changes too.

## Read this first

- **Status (Dec 9, 2026): built, not yet committed.** Every step of the [Build order](#build-order) is done, including a dry run with fake data for 8 teams (outside the repo). **The corpus is frozen** at the 2026-12-17 cutoff (rebuilt Dec 17, 2026: 367 episodes). Never rebuild it. Since Dec 17, the required PR approvals on `main` are 0, so students merge their own PRs once the `validate` check passes. Run `python -m pytest -q` after any change.
- **This repo is public, and every student clones it.** Never commit student names, rosters, grades, or secrets. Teams appear only as team numbers (and optional team names such as "Night Owls").
- **Two kinds of people use this repo:**
  - **Instructors** (Dr. Fisher; the org team `W2627 Team 01 Jarvis`) build and run the scoring code. Work with them as a capable colleague. Skip the tutoring. Ask before design decisions (scoring, formats, rules), and just do the mechanics (boilerplate, config, renames). After a change, say in a few lines what changed and how to test it.
  - **Students** (Teams 02–09) clone it to add their team's files, validate them, and run the leaderboard on their own laptops.
- **Students will read this code** to understand how they're scored. Keep it short, plain and well commented. Clarity beats cleverness.

### If you're helping a student

Students write their challenge code in a `chunk_and_rank_challenge/` folder of their team's Lab 1 repo (`W2627-Search-Podcast-Transcripts-Team-NN`), next to the in-class `phase_0_command_line_search/`, and come here only to add their team's files and score them.

- **Do:** run `python validate.py --team NN` and explain the errors; fix formatting in *their own team's* JSON files when they ask (a trailing comma, a missing quote, a filename hash instead of a guid); run the leaderboard; explain how a score was computed; compare their experiment folders with `python score.py --team NN --run ...`.
- **Don't pick the gold standard.** It must be the team's own human judgment. Don't choose, rank, or recommend episodes for it, and don't summarize episodes to tell them which ones are most relevant. They may use search tools to *find* candidates (their own search engine, grep, the show's website). The humans decide, after reading or listening to the relevant parts.
- **Don't edit run files by hand.** A run must be exactly what their team's code produced. Fix the code and rerun it instead.
- **Don't feed the gold standard into their system:** no boosting picked episodes, no training on the gold picks, no gold episodes as examples in a prompt. Comparing experiments with `score.py` is fine: that's what it's for.
- **Don't change anything outside their own team's two folders:** scoring code, `queries.json`, `corpus/`, or another team's files. If they think the scorer has a bug, help them write it up as a GitHub issue for Dr. Fisher.
- **Git:** students branch, commit, push and open PRs themselves in GitHub Desktop. Don't run `git commit` or `git push`, and don't create, approve or merge PRs. Read-only git (`status`, `diff`, `log`, `fetch`) is fine, and so is resolving a merge conflict in their own team's files.

## The challenge in one minute

- **Corpus:** every *Tech Won't Save Us* episode published up to the cutoff (one week before the gold-standard deadline), minus 9 left-out episodes (8 duplicate copies, re-releases and previews, plus 1 book promotion): **367 episodes, about 339 hours** with the final 2026-12-17 cutoff. Listed in `corpus/episodes.json`. Every episode but one has a VTT transcript in the RSS feed, so teams get the text in minutes with their Lab 1 Phase 0 pipeline.
- **Queries:** 5 long, conversational questions in `queries.json` (`query1` … `query5`). They're deliberately messy, the way real users type: personal context, analogies, and words like "Claude" and "pull requests" that no episode is about.
- **Surprise questions:** 2 more, held back until after the final run deadline, to show overfitting. See [Surprise questions](#surprise-questions).
- **Teams:** `Team01` … `Team09`. **Team 01 is the instructors.** Its gold standard counts like any other team's, and its run is the **baseline** (the Lab 1 Phase 0 search, unchanged). Teams 02–09 are students.
- **Gold standard (humans):** for each query, each team submits its **top 5 episodes, best first** (`GoldStandard/TeamNN/gs_queryK.json`).
- **Run (their system):** for each query, each team submits its system's **top 10 episodes, best first** (`RunSubmission/TeamNN/run_queryK.json`), plus `about.json` (method summary and a link to their code).
- **Scoring:** pool the gold picks into graded relevance with rank points (#1 = 5 points … #5 = 1), leaving out the scored team's own picks, then score the run with NDCG@10 and average over the queries.
- **Submitting:** a PR to this repo that touches only the team's own folders. CI validates it, and a teammate approves it (CODEOWNERS).

## Repo layout

The layout as built.

```text
Chunk-and-Rank-Challenge/
  CLAUDE.md                     this file
  README.md                     student quick start: what this is, install, run, submit
  LICENSE                       MIT
  .gitignore                    GitHub's Python template, plus OS clutter and Claude Code personal files
  requirements.txt              flask, pytrec-eval-terrier, pytest (pinned)
  queries.json                  the 5 public queries (2 surprise ones are added later)
  corpus/
    episodes.json               the official corpus: one dict per episode, same schema as Lab 1's episodes.json
    excluded.json               the 9 episodes left out (8 duplicates + 1 book promotion), and why
    meta.json                   cutoff date, feed URL, build time, counts
    feed.xml                    the RSS feed exactly as downloaded when the corpus was built
  GoldStandard/Team01..Team09/  gs_query1.json … gs_query5.json (+ optional notes.md); empty folders hold a .gitkeep
  RunSubmission/Team01..Team09/ run_query1.json … run_query5.json, about.json
  chunkrank/                    the business logic (a package; no Flask in here)
    __init__.py
    config.py                   every constant: paths, teams, sizes, points, metrics, MIN_JUDGES, LEAVE_ONE_OUT
    data.py                     load queries, corpus, excluded list
    checks.py                   validation: one set of rules, used by validate.py, score.py and the app
    gold.py                     gold standards → qrels (pooled points, leave-one-out), consensus, agreement
    scoring.py                  pytrec_eval wrapper, per-team results, the leaderboard
  app.py                        Flask: static pages from public/ + JSON at /api/*
  public/                       index.html (leaderboard), gold.html, corpus.html, *.js, style.css
  score.py                      CLI: print the leaderboard; score experiment folders
  validate.py                   CLI: check submissions; exit 1 on any error (CI runs it)
  tools/build_corpus.py         rebuild corpus/episodes.json from the RSS feed
  tests/                        pytest (conftest.py builds a fake repo); synthetic fixtures only (fake guids, never real gold data)
  .github/
    workflows/validate.yml      CI on every PR and push to main
    CODEOWNERS                  each team owns its own two folders; instructors own the rest
    pull_request_template.md    submission checklist
```

## Data formats

All JSON is UTF-8. Read it with `encoding="utf-8-sig"`, so a byte-order mark (Windows Notepad adds one) doesn't break parsing. Write it with `encoding="utf-8"`, `indent=2`, `ensure_ascii=False` and a trailing newline.

### `queries.json`

A list, in display order. `id` is used in the file names (`gs_query1.json`, `run_query1.json`) and as the pytrec_eval query id. `label` is the short name for column headers. `text` is the exact input every team's system must use, unchanged.

```json
[
  {"id": "query1", "label": "AI and the environment", "text": "How big of a concern is AI usage to the environment? ..."}
]
```

Code must not assume there are exactly 5 queries, or these ids. Read `queries.json` and derive the expected file names from it.

### Surprise questions

Two more questions are held back and added only **after the final run deadline**, to show how well each system works beyond the 5 public questions it was tuned on. Until then their text stays private with Dr. Fisher, drafted Dec 9, 2026 in the private `notes` repo (`ChunkAndRankChallenge/W2627_surprise_questions.md`, with the release checklist). **Never commit it early**: not in a branch, a test, a comment or a commit message (this repo is public).

- **Release** = append them to `queries.json` as `query6` and `query7` with `"surprise": true`. The public questions have no `surprise` key (read it as `false`). Nothing else changes: file names, validation and scoring all follow `queries.json`.
- **Teams** run their final system, unchanged (the commit their `about.json` links to), submit `run_query6.json` and `run_query7.json`, and then judge the two questions as usual (`gs_query6.json`, `gs_query7.json`). Leave-one-out means judging after seeing your own run gives no advantage.
- **Scoring:** the main score and the ranking stay the mean over the **public** questions. Once a surprise question is open, the leaderboard adds a **Surprise** mean (the same calculation over the surprise questions) and its change from the public mean.

### `corpus/episodes.json`

The official corpus, oldest first. It uses **exactly the same schema as the `episodes.json` that Lab 1's `s1_discover.py` writes**, so teams can use it directly in their pipelines:

```json
{"guid": "Buzzsprout-3471391",
 "filename": "725db087adba0a47",
 "title": "Transit is the Future w/ James Wilt",
 "date": "2020-04-23",
 "description": "Paris Marx is joined by James Wilt to talk about how COVID-19 is affec…",
 "audio_url": "https://pscrb.fm/rss/p/www.buzzsprout.com/1004689/episodes/19218530-transit-is-the-future-w-james-wilt.mp3",
 "audio_type": "audio/mpeg",
 "duration_seconds": 3272,
 "vtt_url": "https://www.buzzsprout.com/1004689/19218530/transcript.vtt"}
```

- `guid`: the RSS `<guid>` text, stripped. **This is the episode id everywhere in the challenge.** Two formats occur in this feed: `Buzzsprout-NNNNNNNN` (most episodes) and UUIDs such as `0a804580-82d1-11f0-…` (about 40 episodes from Aug 2025 to May 2026). Treat guids as opaque, case-sensitive strings.
- `filename`: `hashlib.blake2b(guid.encode("utf-8"), digest_size=8).hexdigest()`, the Lab 1 convention for naming each episode's files. It's included so teams can map their transcript files to guids.
- `date`: `email.utils.parsedate_to_datetime(pubDate).date().isoformat()`, the publication date in the feed's own UTC offset (as Lab 1 does). Episodes are sorted by the full timestamp. Trailers (`<itunes:episodeType>trailer`) are skipped, as in Lab 1; this feed has none.
- `description`: HTML unescaped, tags removed, whitespace tidied (as in Lab 1).
- `duration_seconds`: from `itunes:duration`, which may be `3463`, `14:57` or `01:03:52`. `null` if missing.
- `vtt_url`: the `url` of the `<podcast:transcript type="text/vtt">` element. `null` if the episode has none.

### `corpus/excluded.json`

The 9 episodes left out of the corpus. Eight repeat another episode's content, and the corpus keeps the **full, first-published version**. Each entry has `guid`, `title`, `date`, `duplicate_of` (the kept episode's guid), `duplicate_of_title`, `duplicate_of_date`, and `reason`. An episode left out for another reason has `null` in the three `duplicate_of` fields. Validation then quotes its `reason`, and the corpus page shows "Nothing" in place of a replacement. The one such entry is the Dec 1, 2026 **Special Preview: The AI Boom and Backlash to Hyperscale Data Centers**, a 20-minute reading of the audiobook introduction of Paris Marx's book *Hyperscale*. Dr. Fisher left it out on Dec 9, 2026 because it's a book promotion, not a regular episode.

| Left out | Kept | Transcript overlap |
|---|---|---|
| Data Vampires **Redux** Episodes 1–4 (Sep 2026) | Data Vampires Episodes 1–4 (Oct 2024) | 90–96% |
| How Spotify Remade the Music Industry **[Replay]** | the Feb 2025 original | 90% |
| We All Suffer from OpenAI's Pursuit of Scale **[Replay]** | the Jun 2025 original | 92% |
| **Patreon Preview:** Maybe We Should Destroy AI (4 min) | the full episode (Dec 2024) | 81% of the preview |
| **Patreon Preview:** How Cloud Giants Cement Their Power (6 min) | the full episode (Jan 2025) | 83% of the preview |
| **Special Preview:** The AI Boom and Backlash to Hyperscale Data Centers (Dec 2026) | nothing (a book promotion) | n/a |

Overlap was measured on the Lab 1 transcripts as the share of the shorter transcript's 6-word shingles that also appear in the other one. A full scan of all pairs found no other pair above 31%. **Why exclude them:** with two copies of one conversation in the corpus, the teams' gold votes would split between the copies, and a run could get credit twice for the same conversation. Other Patreon previews have no full public episode, so they stay in the corpus.

**Don't reveal relevance.** This repo is public. Never write down which episodes the instructors think are relevant to a query: not here, not in code comments, tests or commit messages. That would bias the human gold standards. Tests use fake guids.

### `corpus/meta.json`

```json
{"podcast": "Tech Won't Save Us", "feed_url": "https://rss.buzzsprout.com/1004689.rss",
 "cutoff_date": "2026-12-03", "built_at": "…ISO 8601…", "episodes": 365, "excluded": 9}
```

### Gold standard: `GoldStandard/TeamNN/gs_queryK.json`

A JSON array of **exactly 5 distinct corpus guids, best first**. Nothing else. (Fake guids below. Real examples anywhere in this repo would hint at answers.)

```json
[
  "Buzzsprout-10000001",
  "Buzzsprout-10000002",
  "Buzzsprout-10000003",
  "00000000-0000-0000-0000-000000000004",
  "Buzzsprout-10000005"
]
```

Allowed extra files in a gold folder: `notes.md` and `README.md` (optional, not parsed), and `.gitkeep`.

### Run: `RunSubmission/TeamNN/run_queryK.json`

A JSON array of **exactly 10 distinct corpus guids, best first**, as produced by the team's code. No scores: the order is the ranking.

### Run info: `RunSubmission/TeamNN/about.json`

```json
{
  "team_name": "Night Owls",
  "method": "500-character chunks; BM25 + bge-small fused with RRF; best chunk per episode",
  "code": "https://github.com/CSSE417-AI-Apps/W2627-Search-Podcast-Transcripts-Team-05/tree/3f2c1ab/chunk_and_rank_challenge"
}
```

- `method` (required): a one-line summary, at most 200 characters. The leaderboard shows it, so the class can see what worked.
- `code` (required): a link to the code that produced the run, ideally pinned to a commit. Must start with `https://github.com/`. If it isn't under `https://github.com/CSSE417-AI-Apps/`, that's a warning, not an error.
- `team_name` (optional): at most 30 characters.

Allowed extra files in a run folder: `README.md`, `notes.md` and `.gitkeep`.

## Validation rules

**One** set of checks in `chunkrank/checks.py`, used everywhere: `validate.py` (CI and students), `score.py`, and the app's "Problems" panel. A file with any **error** is not used for scoring (an invalid gold file doesn't count, and an invalid run file scores 0 for that query). The leaderboard shows the error. CI blocks errors from reaching `main`, so in practice only local, unmerged files have errors.

Each problem is `(level, path, message)`: `level` is `"error"` or `"warning"`, and `path` is repo-relative with forward slashes. Messages are written for a student who has never seen this code: say what's wrong, where, and how to fix it.

| Check | Level | Example message |
|---|---|---|
| `GoldStandard/` and `RunSubmission/` contain only `Team01` … `Team09` | error | `RunSubmission/team5: unexpected folder. Team folders are named Team01 … Team09.` |
| A team folder holds only allowed names: `gs_<id>.json` in gold folders; `run_<id>.json` and `about.json` in run folders (each `<id>` from `queries.json`); `notes.md`, `README.md` and `.gitkeep` in either. No subfolders. | error | `RunSubmission/Team05/run_q1.json: unexpected file. Did you mean run_query1.json?` (use `difflib.get_close_matches`) |
| OS clutter (`.DS_Store`, `Thumbs.db`, `desktop.ini`) | ignored | (silently skipped; also add these to `.gitignore`) |
| Parses as JSON | error | `…/run_query1.json line 12, column 1: Expecting value. Is there a comma after the last guid?` Include the line and column from `JSONDecodeError`, and add a hint for the usual hand-editing mistakes: a **trailing comma** (Python 3.13+ already says `Illegal trailing comma before end of array`, but 3.10–3.12, including CI's 3.12, say `Expecting value` at the `]`, so check whether the last non-space character before the error is a comma), an **empty file**, and **curly quotes** (“ ”) that an editor put in place of `"`. |
| Top level is an array | error | `…: expected a JSON array of guids like ["…", "…"], found an object.` |
| Exactly 5 items (gold) or 10 items (run) | error | `…/run_query2.json: expected exactly 10 guids, found 9.` |
| Every item is a non-empty string | error | `…: item 3 is a number, not a guid string.` |
| No leading or trailing whitespace | error | `…: item 4 has spaces around it: " Buzzsprout-123 ".` |
| No duplicates | error | `…: "Buzzsprout-123" appears twice (positions 2 and 7).` |
| Every item is a corpus guid | error | Plain case: `…: "Buzzsprout-999" is not an episode in corpus/episodes.json.` Then add the most helpful hint that applies, in this order: |
| … it's in `excluded.json` | (hint) | `"Buzzsprout-19740170" (Data Vampires Redux: Going Hyperscale (Episode 1)) is a duplicate left out of the corpus. Use "Buzzsprout-15879101" (Data Vampires: Going Hyperscale (Episode 1)) instead.` |
| … it equals a corpus `filename` hash | (hint) | `that's the episode's filename hash, not its guid. Use "Buzzsprout-…" (title).` |
| … it matches a guid when compared case-insensitively | (hint) | `guids are case-sensitive. Did you mean "Buzzsprout-…"?` |
| … it equals a corpus `title`, or is a URL | (hint) | `use the episode's guid, not its title/URL. "<title>" is "Buzzsprout-…".` |
| … it looks like an episode published after the cutoff | (hint) | Only if cheaply detectable (a Buzzsprout id larger than any in the corpus): `this may be an episode published after the corpus cutoff (see corpus/meta.json).` |
| `about.json` is an object with a valid `method` and `code` | error | `RunSubmission/Team05/about.json: "method" is missing. Add a one-line summary of your system.` |
| `about.json` has unknown keys, or `code` isn't in the course org | warning | `…: unknown key "score" (ignored).` |
| Missing `gs_`/`run_` files | none | Not a problem. Teams may submit in pieces. Missing files show as "missing" on the leaderboard. |

Also check, once at startup, that `queries.json` (unique ids that are safe in file names, non-empty text) and `corpus/episodes.json` (unique guids) are sane. If either is missing or broken, fail with a clear message, for example `corpus/episodes.json not found: run python tools/build_corpus.py`.

## Scoring

### Algorithm (exact)

For each query `q`, with the settings in `chunkrank/config.py`:

1. **Judges.** `judges(q)` = the teams with a *valid* `gs_q.json`.
2. **Open queries.** Query `q` is **open** (it counts) when `len(judges(q)) >= MIN_JUDGES` (default **2**). A query that isn't open is shown as "not scored yet" for every team and left out of every mean.
3. **Leave-one-out.** When scoring team `T` on `q`, its judges are `judges(q) - {T}` (if `LEAVE_ONE_OUT`, the default). If that set is empty, which can only happen when `MIN_JUDGES` is 1, the cell is "not scored" for `T` alone and is left out of `T`'s mean, with a warning.
4. **Qrels.** For each judge, its pick at rank `r` (1–5) earns `POINTS_BY_RANK[r-1]` with `POINTS_BY_RANK = (5, 4, 3, 2, 1)`. An episode's relevance is the **sum of its points over the judges**, an `int`. Episodes nobody picked are absent (relevance 0).
5. **Run → scores.** Turn the ranked list into strictly decreasing float scores: `{guid: float(n - i) for i, guid in enumerate(ranked)}` (10.0, 9.0, … 1.0).
6. **Evaluate** with `pytrec_eval.RelevanceEvaluator({q: qrels}, MEASURES)`, then `.evaluate({q: scores})`. Build a new evaluator for each (team, query): the qrels differ per team because of leave-one-out. It's cheap (9 × 5 = 45 evaluators).
7. **Cell status:**
   - `scored`: a valid run file was evaluated
   - `missing`: no run file, scores **0** on every metric
   - `invalid`: the run file has errors, scores **0**
   - `not_scored`: the query isn't open, or leave-one-out left no judges; not counted
8. **Team score** = the mean of `ndcg_cut_10` over the team's counted cells (`scored`, `missing`, `invalid`) for the **public** questions. Compute every other metric's mean the same way, and the surprise mean the same way over the surprise questions. If nothing counts, the mean is `null`.
9. **Ranking:** by mean NDCG@10, descending. Ties share a rank (1, 1, 3), listed by team number. Teams with gold files but no run files are listed last as "no run yet", without a rank. Teams with no files at all are left off the leaderboard (Team 02 is unused at the moment). **Team 01 is the baseline.** Show it in its score position with a "Baseline" badge, but give it no rank number and no medal. Student teams are ranked among themselves, 1–8.

```python
# chunkrank/config.py (values)
TEAMS = [f"Team{n:02d}" for n in range(1, 10)]   # Team01 … Team09
BASELINE_TEAM = "Team01"                          # the instructors
GOLD_SIZE, RUN_SIZE = 5, 10
POINTS_BY_RANK = (5, 4, 3, 2, 1)
MIN_JUDGES = 2
LEAVE_ONE_OUT = True
MEASURES = {"ndcg_cut.10", "ndcg_cut.5", "P.10", "recall.10", "recip_rank", "map_cut.10"}
PRIMARY = "ndcg_cut_10"
METRIC_LABELS = {"ndcg_cut_10": "NDCG@10", "ndcg_cut_5": "NDCG@5", "P_10": "P@10",
                 "recall_10": "Recall@10", "recip_rank": "MRR", "map_cut_10": "MAP@10"}
PORT = 8417                                       # CSSE 417; avoids 5000 (macOS AirPlay) and 8080 (Lab 1's app)
```

The core, for reference. Keep the real code this small.

```python
import pytrec_eval

def build_qrels(gold_by_team, exclude_team=None):
    """{team: [5 guids, best first]} -> {guid: points}. Leave-one-out skips exclude_team."""
    qrels = {}
    for team, guids in gold_by_team.items():
        if team == exclude_team:
            continue
        for rank, guid in enumerate(guids, start=1):
            qrels[guid] = qrels.get(guid, 0) + POINTS_BY_RANK[rank - 1]
    return qrels

def ranks_to_scores(guids):
    """pytrec_eval ranks by score and breaks ties by doc id, so give every position its own score."""
    n = len(guids)
    return {guid: float(n - i) for i, guid in enumerate(guids)}

def score_query(qrels, ranked_guids):
    evaluator = pytrec_eval.RelevanceEvaluator({"q": qrels}, MEASURES)
    return evaluator.evaluate({"q": ranks_to_scores(ranked_guids)})["q"]   # {"ndcg_cut_10": …, …}
```

### pytrec_eval facts (verified Dec 9, 2026, with pytrec-eval-terrier 0.5.11)

- **Install `pytrec-eval-terrier`, not `pytrec_eval`.** Both are imported as `import pytrec_eval`. The original `pytrec_eval` (0.5, 2020) is source-only and needs a C compiler on every laptop. `pytrec-eval-terrier` 0.5.11 (Oct 2026) has wheels for macOS (universal2, so Apple silicon too) and Windows amd64 for CPython 3.10–3.14 (also 3.15), plus manylinux for CI. pip pulls in numpy and scipy. Never install both packages: they fight over the same import name.
- **Gain is linear:** DCG@k = Σ rel_i / log2(i + 1), not 2^rel − 1. That's why summed points work directly as graded relevance. Verified by hand (see the worked examples).
- **Relevance must be `int`.** A float raises `TypeError: Expected relevance to be integer.` Run scores may be int or float.
- **Ties are broken by doc id, descending, not by list order.** With all scores equal, `{"a", "b", "c"}` is ranked `c, b, a`. That's why step 5 gives every position its own score.
- **Queries are silently dropped:** a query in the qrels but not the run, or in the run but not the qrels, is simply missing from the results. An **empty** run dict (`{q: {}}`) does come back, with 0.0 for every measure. Our code handles missing runs itself (status `missing`), so it never depends on this.
- **Results are per query.** pytrec_eval doesn't average across queries. Do it yourself.
- Measure strings vs. result keys: `"ndcg_cut.10"` → `"ndcg_cut_10"`, `"P.10"` → `"P_10"`, `"recall.10"` → `"recall_10"`, `"map_cut.10"` → `"map_cut_10"`, `"recip_rank"` → `"recip_rank"`. (The Weaviate article says MRR isn't in pytrec_eval. It is: `recip_rank`.)
- Binary measures (P, recall, MAP, MRR) count any relevance ≥ `relevance_level` (default 1) as relevant, so any episode at least one judge picked. NDCG ignores `relevance_level`.
- `recip_rank` isn't cut off, but runs have at most 10 items, so it's MRR@10.
- `Recall@10` can't reach 1 when the pool has more than 10 episodes (8 judges × 5 picks can pool up to 40). Show it only in the details view, with that caveat.
- The Weaviate example reproduces exactly: qrel `bagel 2, croissant 2, roll 2, scone 1, muffin 1, donut 1`, run `pretzel .9, bagel .85, muffin .7, donut .6` → `ndcg_cut_4 = 0.4672390440360399`. Make this a test.

### Worked examples (use these as unit tests, tolerance 1e-6)

Gold standards for one query (`A` … `H` and `X1` … `X5` are fake guids):

| Team | #1 (5) | #2 (4) | #3 (3) | #4 (2) | #5 (1) |
|---|---|---|---|---|---|
| Team02 | A | B | C | D | E |
| Team03 | B | A | F | C | G |
| Team04 | A | C | B | H | D |

1. **All three judges** (scoring a team that isn't a judge, such as Team05). Qrels: `A 14, B 12, C 9, D 3, F 3, H 2, E 1, G 1`. Run `[B, X1, A, F, X2, C, X3, E, X4, X5]` has gains `[12, 0, 14, 3, 0, 9, 0, 1, 0, 0]`. The ideal gains are `[14, 12, 9, 3, 3, 2, 1, 1]`. DCG@10 = 23.813359, IDCG@10 = 29.884958, **NDCG@10 = 0.796834**, NDCG@5 = 0.711408, P@10 = 0.5, Recall@10 = 0.625, MRR = 1.0, MAP@10 = 0.463542.
2. **Leave-one-out.** Team03's own run is its gold list followed by misses: `[B, A, F, C, G, X1, X2, X3, X4, X5]`. Scored against Team02 + Team04 only (qrels `A 10, B 7, C 7, D 3, H 2, E 1`), **NDCG@10 = 0.802619**. If its own picks counted, it would get 0.889945. That gap is why leave-one-out exists.
3. **Perfect run.** The consensus order `[A, B, C, D, F, H, E, G, X1, X2]` → NDCG@10 = **1.0**. Any order among tied items (D/F, E/G) also gives 1.0.
4. **Missing run** → 0.0 on every metric.
5. **Order matters.** Example 1's run reversed → NDCG@10 = **0.430550**.
6. **Mean.** Per-query NDCG@10 of `[0.5, 0.25, 1.0, missing, 0.75]` → mean **0.5** (missing counts as 0 over 5 queries).

The student doc walks through example 1 by hand and shows example 2's 0.890 vs 0.803. Keep the code consistent with those numbers.

### Consensus view and agreement (the Gold page)

The consensus for display uses **all** judges (no leave-one-out). For each query, list every pooled episode with:

- its points
- its votes (how many teams picked it, "k of n")
- who picked it at which rank (`Team02 #1 · Team04 #1 · Team03 #2`)
- title, date and an audio link

Also show the **agreement** between teams: the mean over all judge pairs of |picks_i ∩ picks_j| / 5 ("on average, two teams share 1.8 of their 5 picks"), and the number of distinct episodes picked. Disagreement between human judges is one of the lessons of the challenge.

## Command-line tools

Every script runs from the repo root (`python score.py`), like Lab 1. Accept team ids in any of these forms: `5`, `05`, `Team05`, `team05`, `Team 05` → `Team05`.

### `validate.py`

```text
python validate.py                  # every team folder, plus repo structure; exit 1 if any error
python validate.py --team 05        # just Team05's two folders
python validate.py --run PATH       # a folder in run format (an experiment); no team needed
```

Print the problems grouped by file, errors first, then a one-line summary: `OK: 0 errors, 1 warning` or `FAILED: 3 errors, 0 warnings`. The exit code is 1 if there are any errors, otherwise 0.

### `score.py`

```text
python score.py                     # leaderboard table in the terminal
python score.py --details 05        # Team05: every metric per query, and each ranked episode's points and judges
python score.py --team 05 --run PATH [PATH ...]   # score experiment folder(s) as if they were Team05's run
python score.py --markdown          # GitHub-flavored Markdown table (CI writes it to $GITHUB_STEP_SUMMARY)
python score.py --json              # the same JSON as GET /api/leaderboard
```

`--run` is the students' main experiment loop: keep variants in their Lab 1 repo (`chunk_and_rank_challenge/runs/bm25_500/`, `…/runs/hybrid_rrf/` …) and compare them in one table. It uses the same leave-one-out qrels as the official score for that team, and validates each folder first. A summary line at the top says how many queries are open and how many judges each has.

### `tools/build_corpus.py`

```text
python tools/build_corpus.py --cutoff 2026-12-03 [--feed URL_OR_PATH]
```

- `--feed` defaults to `https://rss.buzzsprout.com/1004689.rss`. Download with `urllib` and a generic User-Agent (`chunk-and-rank-challenge`), and save the exact bytes to `corpus/feed.xml`. Download to `feed.xml.part` and rename it only when complete. A local path is read as-is (and copied to `corpus/feed.xml`). On a Mac with Python from python.org, `urllib` may fail with `CERTIFICATE_VERIFY_FAILED` until *Install Certificates.command* has been run; the script then prints how to download the feed with `curl` and pass it with `--feed`.
- Parse with `xml.etree.ElementTree` (namespaces: `itunes` = `http://www.itunes.com/dtds/podcast-1.0.dtd`, `podcast` = `https://podcastindex.org/namespace/1.0`). Build each episode dict as in [`corpus/episodes.json`](#corpusepisodesjson).
- Skip items with a missing or duplicate guid, with a warning. Keep items whose `date <= cutoff` and whose guid is not in `excluded.json`. Warn if any `guid` or `duplicate_of` in `excluded.json` isn't in the feed.
- Sort oldest first. Write `corpus/episodes.json` and `corpus/meta.json`, then print the counts.
- **Expected with `--cutoff 2026-12-03`: 374 feed items dated on or before the cutoff → 365 corpus episodes, about 336.2 hours.** The live feed keeps growing, so its total is larger. If the corpus count differs, find out why before committing.
- **The cutoff is one week before the gold-standard deadline** (the date is on the course calendar). Until then, Dr. Fisher may rebuild with a later cutoff to add new episodes, and tells students to pull and index them. Rebuilds only add episodes. After the cutoff, **the corpus is frozen**: never rebuild it.
- New episodes can bring new duplicates. Among episodes that weren't in the previous `corpus/episodes.json`, print a warning for any title containing `Replay`, `Redux`, `Rerun`, `Encore` or `Preview` (case-insensitive), so Dr. Fisher can decide whether to add it to `excluded.json`.

## The leaderboard app

`python app.py` → `http://127.0.0.1:8417`. Options: `--port N`, `--git-pull` (see Update), `--debug` (Flask reloader).

It follows the same conventions as Lab 1 Phase 1:

- `static_folder="public"`, `static_url_path=""`, and `/` redirects to `/index.html`
- Flask only answers `/api/*`, with JSON; route functions are named `handle_*`
- **always binds to 127.0.0.1**
- no templates, no CDN, and no external JS or fonts, so it works offline in class and tracks nobody

### State and Update

- Compute the leaderboard once at startup and keep it in memory (guarded by a `threading.Lock`).
- **Update** (`POST /api/refresh`) re-reads every file from disk and recomputes. That's the default, safe for students: their own unmerged files are scored, and nothing touches git.
- With `--git-pull` (projector mode for the instructor), Update first runs `git pull --ff-only` in the repo root (`subprocess.run`, list arguments, 60 s timeout), then recomputes either way. Return the git output so the page can show it ("Already up to date." or the error). If git refuses because of local changes, show the message and still recompute from disk. Students' Windows machines may not have `git` on PATH (GitHub Desktop bundles its own copy), which is why this mode is off by default.
- Optional `?refresh=N` (N ≥ 30 seconds) on the page: auto-click Update every N seconds, for the projector.

### API

| Route | Returns |
|---|---|
| `GET /api/leaderboard` | the current leaderboard (below) |
| `POST /api/refresh` | recompute (and `git pull` with `--git-pull`); returns `{"leaderboard": …, "pull": {"ran": bool, "ok": bool, "output": str}}` |
| `GET /api/team/<team>` | one team's details: for each query, its metrics, its ranked list with each episode's title, date, audio link, **leave-one-out points** and who picked it, and its **missed** episodes (the 5 highest-point pooled episodes not in its top 10). 404 for an unknown team. |
| `GET /api/gold` | the consensus view: per query, pooled episodes with points, votes and picks; agreement; which teams have submitted which gold files |
| `GET /api/corpus` | `corpus/episodes.json` plus `meta.json`, for the corpus browser |

`GET /api/leaderboard`:

```json
{
  "generated_at": "2027-01-12T14:03:22",
  "settings": {"primary": "ndcg_cut_10", "leave_one_out": true, "min_judges": 2, "gold_size": 5, "run_size": 10},
  "corpus": {"episodes": 365, "cutoff_date": "2026-12-03"},
  "queries": [{"id": "query1", "label": "AI and the environment", "text": "…", "judges": ["Team03", "Team04"], "open": true, "surprise": false}],
  "teams": [
    {"team": "Team05", "team_name": "Night Owls", "method": "…", "code": "https://github.com/…",
     "baseline": false, "rank": 1, "has_run": true,
     "mean": {"ndcg_cut_10": 0.612, "ndcg_cut_5": 0.58, "P_10": 0.46, "recall_10": 0.31, "recip_rank": 0.8, "map_cut_10": 0.29},
     "mean_surprise": null,
     "cells": {"query1": {"status": "scored", "metrics": {"ndcg_cut_10": 0.71}, "judges": ["Team02", "Team03"]},
               "query2": {"status": "invalid", "metrics": {"ndcg_cut_10": 0.0}},
               "query3": {"status": "missing", "metrics": {"ndcg_cut_10": 0.0}},
               "query4": {"status": "not_scored", "reason": "Needs gold standards from at least 2 teams."}},
     "gold_files": ["query1", "query2"]}
  ],
  "problems": [{"level": "error", "path": "RunSubmission/Team05/run_query2.json", "message": "expected exactly 10 guids, found 9."}]
}
```

(Abbreviated: real cells carry every metric.) Floats are stored at full precision and rounded only for display.

### Pages

Plain HTML, CSS and JavaScript (no framework, no build step): `index.html`, `gold.html`, `corpus.html`, one small JS file per page, a shared `common.js`, and `style.css`. Every page has the same header nav (Leaderboard · Gold standard · Corpus) and a link to the student instructions.

- **Leaderboard (`index.html`):**
  - A table: rank (🥇🥈🥉 for the top three student teams), team (`Team 05 · Night Owls`), mean NDCG@10, one NDCG@10 column per query (headers `Q1`, `Q2`, …, with each query's label and full text as a tooltip), and the method. Once a surprise question is open, add a Surprise mean column with its change from the public mean (for example `0.512 (−0.100)`), and put the surprise questions' columns after the public ones.
  - Per-query cells form a heat map, with the number always shown (never color alone). Cell status is visible: "missing", "invalid" (red outline; hover for the error), "—" for not scored.
  - The Team 01 row has a "Baseline: Lab 1 Phase 0" badge and no rank.
  - Click a row to expand that team's details from `/api/team/<team>`: per query, its ranked 10 with points (and 0-point rows dimmed), the metrics, and the "missed" list. Links open the episode's mp3. `index.html#Team05` opens Team 05's details on load (shareable).
  - The **Update** button sits at the top, with a status line: `Updated 2:14 PM · 7 runs · 9 gold standards · 5 of 5 questions open · 365 episodes · git: Already up to date.` Once the surprise questions are released, it adds `2 of 2 surprise questions open`.
  - **Rank movement:** the client keeps the last ranks in `localStorage` and shows ▲2 / ▼1 / NEW after each Update. Rows that moved flash briefly.
  - A collapsible **Problems** panel lists every error and warning, grouped by team.
  - A short "How scoring works" note, linking to the student doc.
- **Gold standard (`gold.html`):**
  - A submission grid: teams × queries, ✓ or —.
  - Per query, the consensus pool sorted by points: a points bar, votes "k of n", picks, title (linked to the audio), date.
  - The agreement line.
- **Corpus (`corpus.html`):** all corpus episodes (date, title, length, guid), filtered on the client as you type (title + description). Each row has a **Copy guid** button. This is how humans turn titles into guids for their gold files. Show the excluded duplicates in a small section at the bottom.

**Security:** `about.json` and every other team file is untrusted input. Build the DOM with `createElement` and `textContent`, never `innerHTML` with data. Render `code` and `audio_url` as links only if they start with `https://` (otherwise as plain text), with `rel="noopener noreferrer"`.

## Tests

`python -m pytest -q`, with synthetic fixtures only (a tiny fake corpus with fake guids, built under `tmp_path`). Every loader takes a `root: Path` argument (default: the repo root), so tests can point it at a temporary tree. Cover at least:

- `test_scoring.py`: worked examples 1–6 exactly; the Weaviate example; `ranks_to_scores` strictly decreasing; a test proving pytrec_eval reorders equal scores by doc id (so nobody "simplifies" step 5 away); a float qrel raises `TypeError`.
- `test_gold.py`: points pooling; leave-one-out; invalid gold files ignored; `MIN_JUDGES` opens and closes queries; the agreement number.
- `test_checks.py`: one test per row of the validation table, including a BOM-prefixed file (accepted), a trailing comma (the error mentions the comma on Python 3.12 and on 3.13+), the excluded-duplicate hint, the filename-hash hint, a misnamed file with its "did you mean", `.DS_Store` ignored, and each `about.json` rule.
- `test_leaderboard.py`: an end-to-end fixture tree of several teams: ranks, shared ranks on ties, the baseline unranked, missing = 0, not-open queries left out of means, teams with no run listed last, teams with no files hidden, and surprise questions (`"surprise": true`) kept out of the public mean and averaged separately.
- `test_app.py`: Flask test client: `/` redirects; `/api/leaderboard` returns JSON with the right shape; `POST /api/refresh` works without `--git-pull` and never calls git; `/api/team/Team99` → 404.

## GitHub setup

### CI: `.github/workflows/validate.yml`

On `pull_request` and on `push` to `main`, `ubuntu-latest`, Python 3.12, `permissions: contents: read`:

```yaml
- uses: actions/checkout@v7          # the current majors as of Dec 2026
- uses: actions/setup-python@v7
  with: {python-version: "3.12", cache: pip}
- run: pip install -r requirements.txt
- run: python validate.py
- run: python -m pytest -q
- run: python score.py --markdown >> "$GITHUB_STEP_SUMMARY"
```

Name the job `validate`: the ruleset below requires it. Public repos get Actions minutes for free.

### `.github/CODEOWNERS`

```text
# Instructors (W2627 Team 01 Jarvis) own everything by default
*                          @CSSE417-AI-Apps/w2627-team-01-jarvis
# Each team owns its own two folders
/GoldStandard/Team02/      @CSSE417-AI-Apps/w2627-team-02
/RunSubmission/Team02/     @CSSE417-AI-Apps/w2627-team-02
/GoldStandard/Team03/      @CSSE417-AI-Apps/w2627-team-03-sponge
/RunSubmission/Team03/     @CSSE417-AI-Apps/w2627-team-03-sponge
/GoldStandard/Team04/      @CSSE417-AI-Apps/w2627-team-04
/RunSubmission/Team04/     @CSSE417-AI-Apps/w2627-team-04
/GoldStandard/Team05/      @CSSE417-AI-Apps/w2627-team-05-yad
/RunSubmission/Team05/     @CSSE417-AI-Apps/w2627-team-05-yad
/GoldStandard/Team06/      @CSSE417-AI-Apps/w2627-team-06
/RunSubmission/Team06/     @CSSE417-AI-Apps/w2627-team-06
/GoldStandard/Team07/      @CSSE417-AI-Apps/w2627-team-07
/RunSubmission/Team07/     @CSSE417-AI-Apps/w2627-team-07
/GoldStandard/Team08/      @CSSE417-AI-Apps/w2627-team-08-anton
/RunSubmission/Team08/     @CSSE417-AI-Apps/w2627-team-08-anton
/GoldStandard/Team09/      @CSSE417-AI-Apps/w2627-team-09
/RunSubmission/Team09/     @CSSE417-AI-Apps/w2627-team-09
```

Later lines win, so the team lines override `*`. The slugs above come from the org's team names as of Dec 9, 2026 (lowercase, spaces → hyphens: `W2627 Team 03 Sponge` → `w2627-team-03-sponge`). **A team that renames itself gets a new slug**, so open each team's page (`https://github.com/orgs/CSSE417-AI-Apps/teams/<slug>`) before committing, and fix the line if a team renames later. Team 02 is unused at the moment; its lines are harmless. Code-owner teams must have **write** access to the repo, or GitHub ignores them. The CODEOWNERS file view on github.com flags invalid lines.

### `.github/pull_request_template.md`

```markdown
**Team:** Team NN

**This PR adds or updates:**
- [ ] our gold standard (`GoldStandard/TeamNN/`)
- [ ] our run (`RunSubmission/TeamNN/`)

**Checklist**
- [ ] `python validate.py --team NN` reports no errors
- [ ] This PR changes only our team's two folders
- [ ] Gold standard: chosen by the humans on our team, after reading or listening to each pick
- [ ] Run: produced by our code, unedited; `about.json` links to the commit that made it
```

### Repo settings (Dr. Fisher does these by hand on github.com)

1. **Collaborators and teams:** give each `W2627 Team 01 Jarvis` … `W2627 Team 09` **Write** access (needed for branches, and for CODEOWNERS).
2. **Ruleset on `main`:** require a pull request, 1 approval, **review from Code Owners**, conversation resolution, and the `validate` status check; block force pushes and deletion. Bypass list: **Organization admin**, so Dr. Fisher can still push directly. Stale approvals are *not* dismissed, matching the rest of the course.
3. **General → Pull Requests:** allow squash merging only.
4. After the **gold deadline**, freeze the gold standards: change the `/GoldStandard/TeamNN/` lines in CODEOWNERS to `@CSSE417-AI-Apps/w2627-team-01-jarvis`, so any further gold change needs an instructor's approval. (In the surprise round, an instructor approves the PRs that add `gs_query6.json` and `gs_query7.json`.)

## Running the challenge (instructor checklist)

1. **Before launch:** build the corpus; finish the code, tests and CI; do the repo settings; dry-run with fake team data on a branch that is never merged; Team 01 commits its baseline run (and its gold standard, if instructors judge).
2. **Gold phase:** teams submit gold standards by PR. Students can't see a score yet unless at least 2 teams have judged a query.
3. **Gold deadline → freeze** (step 4 above). Announce that the leaderboard is live.
4. **Run phase:** teams submit and resubmit runs until the deadline. Run the leaderboard in class with `python app.py --git-pull` on the projector.
5. **Surprise round:** after the run deadline, append the 2 surprise questions to `queries.json` (see [Surprise questions](#surprise-questions)). Teams submit runs from their unchanged final code, then judge the 2 questions. Approve the gold PRs yourself, since the gold folders are frozen.
6. **Final:** tag the repo (`w2627-final`) and discuss the results in class: which methods won, where humans disagreed, and how the scores moved on the surprise questions.
7. **Next term:** archive this term's `GoldStandard/` and `RunSubmission/` (for example, under `archive/W2627/`), empty the team folders, pick new public and surprise questions (and possibly a new corpus snapshot), and update the CODEOWNERS team slugs (`w2728-team-NN…`).

## Build order

Each step ends with something Dr. Fisher can run. **All six steps were done on Dec 9, 2026.** The corpus checks are in step 1's acceptance list; steps 2–4 are covered by `tests/` (71 tests).

1. **Corpus.** `tools/build_corpus.py` → `corpus/episodes.json`, `meta.json`, `feed.xml`. Accept: 365 episodes for the 2026-12-03 cutoff; no excluded guid present; every non-null `duplicate_of` present; guids unique; every `filename` equals the blake2b hash of its guid.
2. **Core + tests.** `chunkrank/` (config, data, checks, gold, scoring) and the tests above. Accept: `pytest` green, including every worked example.
3. **CLIs.** `validate.py` and `score.py`. Accept: on an empty repo, `validate.py` exits 0 and `score.py` says no queries are open yet; on a fixture tree, the numbers match the tests.
4. **App.** `app.py` + `public/`. Accept: three pages work offline; Update re-scores after a file changes on disk; details expand; problems show; no `innerHTML` with data.
5. **GitHub.** CI workflow, CODEOWNERS, PR template, `.gitignore` additions (`.DS_Store`, `Thumbs.db`, `desktop.ini`, `CLAUDE.local.md`, `.claude/settings.local.json`), and `README.md`. Accept: a test PR with a bad file fails CI with a readable message.
6. **Dry run.** Fill fake data for several teams on a throwaway branch (never merged) and walk through the whole thing on the projector.

### `README.md` (student-facing; write it in step 5)

Keep it short. It should cover:

- what this repo is, with a link to the student instructions
- setup:

  ```text
  python3 -m venv .venv          # Windows: python -m venv .venv
  source .venv/bin/activate      # Windows: .venv\Scripts\activate
  pip install -r requirements.txt
  python app.py                  # then open http://127.0.0.1:8417
  ```

- `validate.py` and `score.py`, with the commands above
- the folder layout and the file formats, with one example of each
- how to submit: a branch, only your team's folders, `validate.py`, a PR, a teammate's approval, then merge (squash)
- a short FAQ:
  - "my guid isn't in the corpus"
  - "port 8417 is in use" (use `--port`)
  - "why don't my own gold picks count toward my score?"

## Conventions

- **Python 3.10+.** Works the same on macOS and Windows: `pathlib` everywhere, no shell-specific commands, explicit `encoding=`.
- **Dependencies:** one `requirements.txt`, pinned: `flask==3.1.3`, `pytrec-eval-terrier==0.5.11`, `pytest==9.2.0` (the latest versions as of Dec 2026). No pandas, no numpy in our code (pytrec_eval brings its own), no web framework beyond Flask.
- **Code style (the course's):** the main function first, then helpers, each with a short docstring, then `if __name__ == "__main__":` at the bottom. Small modules. Comments explain *why*.
- **`chunkrank/` never imports Flask.** The app and the CLIs are thin layers over the same functions, so they always agree.
- **Never hard-code** team lists, query ids, sizes or points outside `config.py` and `queries.json`.
- Display metrics with 3 decimals (all of them are "higher is better", from 0 to 1); store full precision.

## Decisions and why (Dec 9, 2026)

- **Episode-level judgments, not chunk-level.** Humans can judge "is this episode a good answer?" Pooling chunk-level judgments across teams would be much harder. The chunking is still the heart of the challenge: it's how a team's system finds the right episodes.
- **An ordered top 5 → rank points (Borda), summed across teams.** Every team gets equal voting power (15 points per query), order matters, the result is the integer relevance pytrec_eval needs, and there's no threshold to tune.
- **Leave-one-out.** A team can't raise its own score by voting for its own results (0.890 vs 0.803 in example 2). It's the same idea as not testing on your training data.
- **NDCG@10 as the main metric.** It uses graded relevance and position, it's the standard retrieval metric (MTEB and BEIR report NDCG@10), and the class can compute it by hand.
- **Strict at the door, clear on the board.** One set of validation rules, enforced by CI before merge, and shown in the app for local files.
- **Duplicates out of the corpus** (see `excluded.json`), and **the same `episodes.json` schema as Lab 1**, so teams can use the corpus file directly.
- **Messy, conversational queries.** Measured on Lab 1 transcripts (BM25, MiniLM and bge-small, 1000-character chunks, best chunk per episode, the raw query text): keyword search gets pulled toward whatever the query's side details mention (its analogy, the word "Claude"), and small embedding models fill their top results with generic "AI" episodes, because nearly every episode is about AI. There is a lot of room for query rewriting, hybrid search and reranking to help, so the leaderboard rewards real retrieval work.

Decided with Dr. Fisher on Dec 9, 2026:

- **Team 01 (the instructors) judges like any team and submits the baseline run.** `MIN_JUDGES` is 2.
- **Teams' code lives in a `chunk_and_rank_challenge/` folder of their Lab 1 repo**, not a new repo. They reuse Lab 1's s1–s3 and its *Tech Won't Save Us* transcripts, and write their own s4–s6 equivalents, separate from the in-class Phase 0 code.
- **The cutoff is relative:** one week before the gold-standard deadline, not a fixed date, so the corpus is as fresh as possible. 2026-12-03 is just the date the build script is tested with.
- **Changed Dec 17, 2026:** the cutoff became Dec 17, 2026, the day the gold-standard work was assigned (the Day 12 assignment in the documents repo), and the corpus was frozen. Each student judges 1 or 2 questions on their own and merges their own gold file, so the ruleset requires 0 approvals. **Students aren't asked for `about.json` or `notes.md`** (Dr. Fisher dropped them as extra work): the code still accepts and parses them if present, but nothing warns when `about.json` is missing, and the leaderboard just shows no method or team name.
- **Dates live on the course calendar**, not in the docs.
- **No grade attached to the score.** The leaderboard is for fun. The docs say nothing about how rank or score affects a grade: don't add anything.
- **Two surprise questions** after the final runs, to show overfitting.

## Open decisions (ask Dr. Fisher)

- None right now. (The surprise questions were drafted Dec 9, 2026, in the private `notes` repo. Dr. Fisher can still revise them before release.)

## Git rules

- Dr. Fisher commits and pushes. Don't commit or push unless asked.
- Read-only git commands are always fine.
- Never commit real student data. Tests use synthetic fixtures only.
