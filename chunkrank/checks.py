"""Validation: one set of rules, used by validate.py (and CI), score.py and the app.

A file with any error is not used for scoring: an invalid gold file doesn't count,
and an invalid run file scores 0. Messages are written for students: they say what's
wrong, where, and how to fix it.
"""

import difflib
import json
import re
from dataclasses import dataclass, field

from chunkrank import config
from chunkrank.data import normalize_team


@dataclass
class Problem:
    """One error or warning about one file or folder."""
    level: str      # "error" or "warning"
    path: str       # repo-relative, with forward slashes
    message: str

    def to_dict(self):
        return {"level": self.level, "path": self.path, "message": self.message}

    def __str__(self):
        return f"{self.path}: {self.message}"


@dataclass
class Folder:
    """One checked folder of gold-standard or run files."""
    lists: dict = field(default_factory=dict)    # query id -> list of guids (valid files only)
    invalid: set = field(default_factory=set)    # query ids whose file has errors
    about: dict = None                           # about.json, if present and valid
    problems: list = field(default_factory=list)

    @property
    def has_files(self):
        """True if the folder has at least one gold or run file, valid or not."""
        return bool(self.lists or self.invalid)


@dataclass
class Submissions:
    """Every team's checked folders, and every problem found."""
    gold: dict      # team -> Folder
    runs: dict      # team -> Folder
    problems: list


def check_submissions(root, queries, corpus, excluded):
    """Check GoldStandard/ and RunSubmission/ for every team. Missing files are not problems."""
    index = CorpusIndex(corpus, excluded)
    problems = []
    gold, runs = {}, {}
    for top, kind, result in ((config.GOLD_DIR, "gold", gold), (config.RUN_DIR, "run", runs)):
        problems += check_top_folder(root / top, top)
        for team in config.TEAMS:
            folder = check_folder(root / top / team, f"{top}/{team}", kind, queries, index)
            problems += folder.problems
            result[team] = folder
    return Submissions(gold=gold, runs=runs, problems=problems)


def check_folder(path, label, kind, queries, index, want_about=True):
    """Check one folder in gold ("gold") or run ("run") format. A missing folder is an empty one."""
    folder = Folder()
    if not path.is_dir():
        return folder
    prefix = "gs_" if kind == "gold" else "run_"
    size = config.GOLD_SIZE if kind == "gold" else config.RUN_SIZE
    expected = {f"{prefix}{q['id']}.json": q["id"] for q in queries}
    allowed = set(expected) | config.EXTRA_FILES | ({"about.json"} if kind == "run" else set())

    for item in sorted(path.iterdir()):
        item_label = f"{label}/{item.name}"
        if item.name in config.IGNORED_FILES:
            continue
        if item.is_dir():
            folder.problems.append(Problem("error", item_label, "unexpected folder. Put your files directly in "
                                                                f"{label}/, with no subfolders."))
        elif item.name not in allowed:
            folder.problems.append(Problem("error", item_label, unexpected_file_message(item.name, kind, allowed)))
        elif item.name in expected:
            qid = expected[item.name]
            data, problems = read_json_file(item, item_label)
            if data is not None:
                guids, problems = check_guid_list(data, item_label, size, index)
            folder.problems += problems
            if any(p.level == "error" for p in problems):
                folder.invalid.add(qid)
            else:
                folder.lists[qid] = guids
        elif item.name == "about.json":
            data, problems = read_json_file(item, item_label)
            if data is not None:
                folder.about, problems = check_about(data, item_label)
            folder.problems += problems

    if kind == "run" and want_about and folder.has_files and not (path / "about.json").exists():
        folder.problems.append(Problem("warning", label, "no about.json, so the leaderboard can't show your method."))
    return folder


def check_top_folder(path, label):
    """GoldStandard/ and RunSubmission/ hold only the Team01 … Team09 folders."""
    problems = []
    if not path.is_dir():
        return problems
    for item in sorted(path.iterdir()):
        if item.name in config.TEAMS or item.name in config.IGNORED_FILES or item.name in config.EXTRA_FILES:
            continue
        message = f"unexpected {'folder' if item.is_dir() else 'file'}. Team folders are named Team01 … Team09."
        team = normalize_team(item.name)
        if team:
            message += f" Did you mean {team}?"
        problems.append(Problem("error", f"{label}/{item.name}", message))
    return problems


def unexpected_file_message(name, kind, allowed):
    """Explain an unexpected file name, with a "did you mean" when one is close."""
    if kind == "run" and name.startswith("gs_"):
        return "unexpected file. Gold-standard files go in GoldStandard/, not RunSubmission/."
    if kind == "gold" and (name.startswith("run_") or name == "about.json"):
        return "unexpected file. Run files and about.json go in RunSubmission/, not GoldStandard/."
    message = "unexpected file."
    close = difflib.get_close_matches(name, sorted(allowed), n=1, cutoff=0.6)
    if close:
        message += f" Did you mean {close[0]}?"
    else:
        message += " Allowed here: " + ", ".join(sorted(n for n in allowed if n != ".gitkeep")) + "."
    return message


def read_json_file(path, label):
    """Parse a JSON file. Returns (data, problems); data is None if it can't be read."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return None, [Problem("error", label, "this isn't UTF-8 text. Save it as plain UTF-8 JSON.")]
    if not text.strip():
        return None, [Problem("error", label, "the file is empty. It should hold a JSON list of guids.")]
    try:
        return json.loads(text), []
    except json.JSONDecodeError as e:
        return None, [Problem("error", label, json_error_message(text, e))]


def json_error_message(text, error):
    """Turn a JSONDecodeError into a message with its line, column and a hint for common mistakes."""
    message = f"line {error.lineno}, column {error.colno}: {error.msg}."
    # Python 3.13+ says "Illegal trailing comma"; 3.10-3.12 say "Expecting value" at the ] or }.
    trailing_comma = "trailing comma" in error.msg or (
        error.msg.startswith("Expecting value")
        and text[error.pos:error.pos + 1] in ("]", "}")
        and text[:error.pos].rstrip().endswith(","))
    if trailing_comma:
        message += " Is there a comma after the last guid? JSON doesn't allow one: delete it."
    if "“" in text or "”" in text:
        message += ' The file has curly quotes (“ ”). Use plain straight quotes (") instead.'
    return message


def check_guid_list(data, label, size, index):
    """Check a parsed gold or run file: a list of `size` distinct corpus guids. Returns (guids, problems)."""
    problems = []

    def error(message):
        problems.append(Problem("error", label, message))

    if not isinstance(data, list):
        error(f'expected a JSON list of guids like ["…", "…"], found {type_name(data)}.')
        return None, problems
    if len(data) != size:
        error(f"expected exactly {size} guids, found {len(data)}.")
    positions = {}
    for number, item in enumerate(data, start=1):
        if not isinstance(item, str):
            error(f"item {number} is {type_name(item)}, not a guid string.")
        elif not item.strip():
            error(f"item {number} is an empty string.")
        elif item != item.strip():
            error(f'item {number} has spaces around it: "{item}".')
        else:
            positions.setdefault(item, []).append(number)
            if item not in index.corpus:
                error(f"item {number}: {index.explain_unknown(item)}")
    for guid, where in positions.items():
        if len(where) > 1:
            times = "twice" if len(where) == 2 else f"{len(where)} times"
            places = ", ".join(map(str, where[:-1])) + f" and {where[-1]}"
            error(f'"{guid}" appears {times} (positions {places}).')
    return (None if problems else data), problems


def check_about(data, label):
    """Check about.json. Returns (about or None, problems)."""
    problems = []

    def add(level, message):
        problems.append(Problem(level, label, message))

    if not isinstance(data, dict):
        add("error", f'expected a JSON object like {{"method": "…", "code": "https://github.com/…"}}, '
                     f"found {type_name(data)}.")
        return None, problems
    method = data.get("method")
    if method is None:
        add("error", '"method" is missing. Add a one-line summary of your system.')
    elif not isinstance(method, str) or not method.strip():
        add("error", '"method" must be a non-empty string: a one-line summary of your system.')
    elif len(method) > config.METHOD_MAX:
        add("error", f'"method" is {len(method)} characters. Keep it to {config.METHOD_MAX}.')
    code = data.get("code")
    if code is None:
        add("error", '"code" is missing. Add a link to the code that produced this run.')
    elif not isinstance(code, str) or not code.startswith("https://github.com/"):
        add("error", '"code" must be a link that starts with https://github.com/.')
    elif not code.startswith(config.COURSE_ORG_URL):
        add("warning", f'"code" isn\'t in the course org ({config.COURSE_ORG_URL}). Is that the right link?')
    name = data.get("team_name")
    if name is not None and (not isinstance(name, str) or len(name) > config.TEAM_NAME_MAX):
        add("error", f'"team_name" must be a string of at most {config.TEAM_NAME_MAX} characters.')
    for key in sorted(set(data) - {"method", "code", "team_name"}):
        add("warning", f'unknown key "{key}" (ignored).')
    has_error = any(p.level == "error" for p in problems)
    return (None if has_error else data), problems


class CorpusIndex:
    """The corpus, plus lookups that explain why a string isn't a corpus guid."""

    def __init__(self, corpus, excluded):
        self.corpus = corpus
        self.excluded = excluded
        self.by_filename = {e["filename"]: e for e in corpus.values()}
        self.by_lower_guid = {g.lower(): e for g, e in corpus.items()}
        self.by_title = {e["title"].strip().casefold(): e for e in corpus.values()}
        self.by_url = {}
        for episode in corpus.values():
            for key in ("audio_url", "vtt_url"):
                if episode.get(key):
                    self.by_url[episode[key]] = episode
        numbers = [buzzsprout_number(g) for g in corpus]
        self.max_buzzsprout = max((n for n in numbers if n is not None), default=None)

    def explain_unknown(self, text):
        """Say that text isn't a corpus guid, with the most helpful hint that applies."""
        if text in self.excluded:
            entry = self.excluded[text]
            return (f'"{text}" ({entry["title"]}) is a duplicate left out of the corpus. '
                    f'Use "{entry["duplicate_of"]}" ({entry["duplicate_of_title"]}) instead.')
        message = f'"{text}" is not an episode in corpus/episodes.json.'
        if text in self.by_filename:
            episode = self.by_filename[text]
            return message + (f" That's an episode's filename hash, not its guid. "
                              f'Use "{episode["guid"]}" ({episode["title"]}).')
        if text.lower() in self.by_lower_guid:
            return message + f' Guids are case-sensitive. Did you mean "{self.by_lower_guid[text.lower()]["guid"]}"?'
        if text.strip().casefold() in self.by_title:
            episode = self.by_title[text.strip().casefold()]
            return message + f' Use the episode\'s guid, not its title: "{episode["title"]}" is "{episode["guid"]}".'
        if text.startswith(("http://", "https://")):
            message += " Use the episode's guid, not a URL."
            if text in self.by_url:
                message += f' That URL is "{self.by_url[text]["guid"]}" ({self.by_url[text]["title"]}).'
            return message
        number = buzzsprout_number(text)
        if number is not None and self.max_buzzsprout is not None and number > self.max_buzzsprout:
            return message + " It may be an episode published after the corpus cutoff (see corpus/meta.json)."
        return message


def buzzsprout_number(guid):
    """Return the number in a "Buzzsprout-NNNN" guid, or None."""
    match = re.fullmatch(r"Buzzsprout-(\d+)", guid)
    return int(match.group(1)) if match else None


def type_name(value):
    """Describe a JSON value's type in plain words."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true/false"
    if isinstance(value, (int, float)):
        return "a number"
    if isinstance(value, str):
        return "a string"
    if isinstance(value, list):
        return "a list"
    return "an object"
