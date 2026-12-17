"""One test per validation rule (see the table in CLAUDE.md)."""

from conftest import GUIDS, episode, run_of


def messages(subs, level="error"):
    return [str(p) for p in subs.problems if p.level == level]


def only_error(subs):
    errors = messages(subs)
    assert len(errors) == 1, errors
    return errors[0]


GOOD_GOLD = ["A", "B", "C", "D", "E"]


def test_valid_files_have_no_problems(repo):
    repo.gold("Team05", "query1", GOOD_GOLD)
    repo.run("Team05", "query1", run_of("A"))
    repo.about("Team05", team_name="Night Owls")
    subs = repo.check()
    assert subs.problems == []
    assert subs.gold["Team05"].lists["query1"] == GOOD_GOLD
    assert subs.runs["Team05"].about["team_name"] == "Night Owls"


def test_missing_files_are_not_problems(repo):
    repo.gold("Team05", "query1", GOOD_GOLD)      # query2 missing
    assert repo.check().problems == []


def test_unexpected_team_folder(repo):
    repo.gold("team5", "query1", GOOD_GOLD)
    error = only_error(repo.check())
    assert "GoldStandard/team5" in error and "Did you mean Team05?" in error


def test_misnamed_file_gets_did_you_mean(repo):
    repo.write_json("RunSubmission/Team05/run_q1.json", run_of())
    repo.write_json("RunSubmission/Team05/run_query_1.json", run_of())
    errors = messages(repo.check())
    assert any("run_query_1.json" in e and "Did you mean run_query1.json?" in e for e in errors)
    assert any("run_q1.json: unexpected file" in e for e in errors)


def test_gold_file_in_run_folder(repo):
    repo.write_json("RunSubmission/Team05/gs_query1.json", GOOD_GOLD)
    assert "go in GoldStandard/" in only_error(repo.check())


def test_subfolders_are_errors(repo):
    repo.write_json("RunSubmission/Team05/experiments/run_query1.json", run_of())
    assert "unexpected folder" in only_error(repo.check())


def test_os_clutter_and_extra_files_are_ignored(repo):
    repo.write_text("GoldStandard/Team05/.DS_Store", "junk")
    repo.write_text("GoldStandard/Team05/notes.md", "# why")
    repo.write_text("GoldStandard/Team05/.gitkeep", "")
    repo.write_text("GoldStandard/.DS_Store", "junk")
    assert repo.check().problems == []


def test_bom_is_accepted(repo):
    repo.write_text("GoldStandard/Team05/gs_query1.json", '﻿["A", "B", "C", "D", "E"]\n')
    subs = repo.check()
    assert subs.problems == [] and subs.gold["Team05"].lists["query1"] == GOOD_GOLD


def test_trailing_comma_is_explained(repo):
    """On Python 3.10-3.12 the message is "Expecting value"; on 3.13+ it names the comma. Both get the hint."""
    repo.write_text("GoldStandard/Team05/gs_query1.json", '[\n  "A",\n  "B",\n  "C",\n  "D",\n  "E",\n]\n')
    error = only_error(repo.check())
    assert "line " in error and "comma after the last guid" in error


def test_empty_file(repo):
    repo.write_text("GoldStandard/Team05/gs_query1.json", "\n")
    assert "the file is empty" in only_error(repo.check())


def test_curly_quotes(repo):
    repo.write_text("GoldStandard/Team05/gs_query1.json", "[“A”]")
    assert "curly quotes" in only_error(repo.check())


def test_not_utf8(repo):
    repo.write_text("GoldStandard/Team05/gs_query1.json", '["é"]', encoding="latin-1")
    assert "UTF-8" in only_error(repo.check())


def test_top_level_must_be_a_list(repo):
    repo.write_json("GoldStandard/Team05/gs_query1.json", {"guids": GOOD_GOLD})
    assert "expected a JSON list" in only_error(repo.check())


def test_wrong_count(repo):
    repo.run("Team05", "query2", run_of()[:9])
    assert "expected exactly 10 guids, found 9" in only_error(repo.check())


def test_items_must_be_strings(repo):
    repo.write_json("GoldStandard/Team05/gs_query1.json", ["A", "B", 3, "D", "E"])
    assert "item 3 is a number" in only_error(repo.check())


def test_whitespace_around_guid(repo):
    repo.write_json("GoldStandard/Team05/gs_query1.json", ["A", "B", "C", " D ", "E"])
    assert 'item 4 has spaces around it: " D "' in only_error(repo.check())


def test_duplicates(repo):
    repo.write_json("GoldStandard/Team05/gs_query1.json", ["A", "B", "C", "D", "A"])
    assert '"A" appears twice (positions 1 and 5)' in only_error(repo.check())


def test_unknown_guid(repo):
    repo.write_json("GoldStandard/Team05/gs_query1.json", ["A", "B", "C", "D", "NOPE"])
    assert '"NOPE" is not an episode in corpus/episodes.json.' in only_error(repo.check())


def test_excluded_duplicate_hint(repo):
    repo.write_json("GoldStandard/Team05/gs_query1.json", ["DUP-A", "B", "C", "D", "E"])
    error = only_error(repo.check())
    assert "is a duplicate left out of the corpus" in error and 'Use "A" (Episode A) instead' in error


def test_excluded_non_duplicate_hint(repo):
    repo.write_json("corpus/excluded.json", [{
        "guid": "PROMO", "title": "Special Preview", "date": "2025-06-01",
        "duplicate_of": None, "duplicate_of_title": None, "duplicate_of_date": None,
        "reason": "A book promotion."}])
    repo.write_json("GoldStandard/Team05/gs_query1.json", ["PROMO", "B", "C", "D", "E"])
    error = only_error(repo.check())
    assert '"PROMO" (Special Preview) is left out of the corpus: A book promotion.' in error


def test_filename_hash_hint(repo):
    repo.write_json("GoldStandard/Team05/gs_query1.json", [episode("A")["filename"], "B", "C", "D", "E"])
    assert "filename hash, not its guid" in only_error(repo.check())


def test_case_hint(repo):
    repo.write_json("GoldStandard/Team05/gs_query1.json", ["buzzsprout-100", "B", "C", "D", "E"])
    assert 'case-sensitive. Did you mean "Buzzsprout-100"?' in only_error(repo.check())


def test_title_hint(repo):
    repo.write_json("GoldStandard/Team05/gs_query1.json", ["Episode B", "A", "C", "D", "E"])
    assert '"Episode B" is "B"' in only_error(repo.check())


def test_url_hint(repo):
    repo.write_json("GoldStandard/Team05/gs_query1.json", ["https://example.com/B.mp3", "A", "C", "D", "E"])
    error = only_error(repo.check())
    assert "not a URL" in error and 'That URL is "B"' in error


def test_after_cutoff_hint(repo):
    repo.write_json("GoldStandard/Team05/gs_query1.json", ["Buzzsprout-999", "A", "C", "D", "E"])
    assert "after the corpus cutoff" in only_error(repo.check())


def test_invalid_file_is_not_used(repo):
    repo.run("Team05", "query1", run_of()[:9])
    folder = repo.check().runs["Team05"]
    assert "query1" in folder.invalid and "query1" not in folder.lists


def test_about_missing_method(repo):
    repo.write_json("RunSubmission/Team05/about.json", {"code": "https://github.com/CSSE417-AI-Apps/x"})
    assert '"method" is missing' in only_error(repo.check())


def test_about_method_too_long(repo):
    repo.about("Team05", method="x" * 201)
    assert "Keep it to 200" in only_error(repo.check())


def test_about_code_must_be_github(repo):
    repo.about("Team05", code="http://example.com/code")
    assert "https://github.com/" in only_error(repo.check())


def test_about_code_outside_org_and_unknown_keys_are_warnings(repo):
    repo.about("Team05", code="https://github.com/someone/code", score=1.0)
    subs = repo.check()
    assert messages(subs) == []
    warnings = messages(subs, "warning")
    assert len(warnings) == 2 and any('unknown key "score"' in w for w in warnings)
    assert subs.runs["Team05"].about is not None


def test_about_team_name_too_long(repo):
    repo.about("Team05", team_name="n" * 31)
    assert '"team_name"' in only_error(repo.check())


def test_about_must_be_an_object(repo):
    repo.write_json("RunSubmission/Team05/about.json", ["method"])
    assert "expected a JSON object" in only_error(repo.check())


def test_run_without_about_is_fine(repo):
    repo.run("Team05", "query1", run_of())
    subs = repo.check()
    assert messages(subs) == []
    assert messages(subs, "warning") == []


def test_file_names_follow_queries_json(repo):
    repo.add_query("query3", surprise=True)
    repo.gold("Team05", "query3", GOOD_GOLD)
    subs = repo.check()
    assert subs.problems == [] and "query3" in subs.gold["Team05"].lists


def test_guid_list_constant_is_consistent():
    assert len(GUIDS) == len(set(GUIDS))
