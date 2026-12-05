"""The dashboard over the human and organisation analyst: who it said matters to each name, what it judged they
would decide, what one decision leads to, and what became of each judgment.

The seat's words are those of the desk itself, run on the synthetic market as its own tests run it. Everything
is read: the journal is left exactly as it was.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import sqlite3
from datetime import datetime

import pytest

from dashboard import reader as reader_module
from dashboard.reader import Reader
from models.people import PeopleDraft
from models.signals import ProposalSetDraft
from tests.desk_fakes import ARM, hold, ny
from tests.pipeline_fakes import judgment_said, make_pipeline, people_said, person_said, proposals
from tests.test_dashboard import browser, get
from tests.test_people_desk import LEFT, SEARCH, a_desk

FIRST = people_said(
    [person_said("Dana Reed", cited=(1,), situation="She has told the company she is leaving.")],
    [judgment_said("A successor is named", 0.3, 1, cited=(1, 2)),
     judgment_said("The search runs on past the quarter", 0.4, 15, cited=(2,), follows=1, sign="none",
                   sign_text="Nothing public would show it."),
     judgment_said("The new chief buys shares", 0.2, 2, cited=(1,), follows=1, sign="insider_purchase",
                   sign_text="An officer reports a purchase in the market.")],
    remark="The finance chief is on her way out, and the board has only begun to look.",
)
SECOND = people_said(
    [person_said("The board", cited=(1,), situation="It has named its choice.")],
    [judgment_said("A regulator asks about the handover", 0.4, 5, cited=(1,), sign="headline", keywords=("subpoena",),
                   sign_text="A headline about a subpoena.")],
    remark="A successor is in.",
)
THIRD = people_said(
    judgments=[judgment_said("Holders vote on the board", 0.5, 3, cited=(1,), sign="holder_vote", sign_text="The company reports the vote."),
               judgment_said("An insider sells", 1.5, 3, cited=(1,), sign="insider_sale", sign_text="An officer reports a sale.")],
    remark="A vote is coming.",
)
FOURTH = people_said(judgments=[judgment_said("The seat stays empty", 0.3, 4, cited=(1,), sign="none",
                                              sign_text="Nothing public would show it.")], remark="Nobody is in a hurry.")


def by_name(replies: dict):
    """An answer of the seat's that depends on which name it was asked about."""
    def reply(system_prompt: str, user_message: str):
        return replies[re.search(r"Say who matters at (\S+) and", user_message).group(1)]
    return reply


def nothing(arm: str) -> dict:
    return {"arm": arm, "meetings": 0, "tally": None, "give_up_days": 30, "names": []}


def digest(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def name_of(answer, ticker="UPA"):
    return next(item for item in answer["names"] if item["ticker"] == ticker)


def moment(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def filed(desk, ticker, accession, when, excerpt):
    desk.filings_source.add(ticker, accession, LEFT, when, excerpt=excerpt, detail={"items": ["5.02"]})


@pytest.fixture(scope="module")
def spoken(tmp_path_factory):
    """Four close meetings at which the seat spoke. Friday: three judgments about UPA. Tuesday: UPA again, after
    the successor was named on Monday evening. Wednesday: UPB. Thursday: both, UPA for the third time.

    The answer for the page is read after each, and the journal's own record of what was said is kept beside it.
    """
    folder = tmp_path_factory.mktemp("spoken")
    desk = a_desk(folder, reply=FIRST)
    reader = Reader(folder / "journal.sqlite3")
    seen, held = {}, {}

    def meet(name, when, reply=None):
        if reply is not None:
            desk.llm.replies[PeopleDraft] = reply
        held[name] = hold(desk, when)
        assert held[name].status == "ok", held[name].message
        seen[name] = reader.people(ARM)

    meet("friday", ny(13, 18, 30))
    desk.llm.replies[ProposalSetDraft] = proposals(("UPA", "hold", 0.6), ("UPB", "hold", 0.6))
    meet("monday", ny(16, 18, 30))
    filed(desk, "UPA", "E-2", ny(16, 20, 0), "Item 5.02 A successor was appointed.")
    meet("tuesday", ny(17, 18, 30), SECOND)
    filed(desk, "UPB", "E-9", ny(18, 9, 0), "Item 5.02 A director has resigned.")
    meet("wednesday", ny(18, 18, 30), people_said(remark="One director fewer."))
    filed(desk, "UPA", "E-3", ny(19, 9, 0), "Item 5.02 A director was elected.")
    filed(desk, "UPB", "E-10", ny(19, 9, 30), "Item 5.02 The seat is still open.")
    meet("thursday", ny(19, 18, 30), by_name({"UPA": THIRD, "UPB": FOURTH}))
    kept = {found.session_date.isoformat(): found for found in desk.journal.people_sets(ARM)}
    desk.journal.close()
    return folder, seen, held, kept


# ── What the seat said of a name ─────────────────────────────────────────────

def test_what_the_seat_said_of_a_name_is_shown_with_every_field_the_page_needs(spoken):
    _, seen, held, kept = spoken
    answer = seen["friday"]
    assert (answer["arm"], answer["meetings"], answer["give_up_days"]) == (ARM, 1, 30)
    [upa] = answer["names"]
    assert set(upa) == {"ticker", "notes", "notes_total"} and (upa["ticker"], upa["notes_total"]) == ("UPA", 1)
    [note] = upa["notes"]
    assert set(note) == {"session_date", "run_id", "asked_at", "model", "remark", "shown", "people", "refused", "judgments"}
    assert (note["session_date"], note["run_id"], note["model"]) == ("2026-11-13", held["friday"].run_id, "fake/scripted")
    assert moment(note["asked_at"]) == kept["2026-11-13"].asked_at
    assert note["remark"] == "The finance chief is on her way out, and the board has only begun to look."
    assert note["refused"] == []

    # The entries it was shown, under the numbers it was shown them by: the filing first, then the headline.
    assert [(entry["number"], entry["kind"], entry["title"], entry["source"], entry["new"]) for entry in note["shown"]] == [
        (1, "filing", LEFT, "SEC filing (8-K)", True), (2, "headline", SEARCH, "Wire", True)]
    assert set(note["shown"][0]) == {"number", "entry_id", "kind", "title", "source", "dated", "first_seen", "new"}
    assert (note["shown"][0]["entry_id"], moment(note["shown"][0]["dated"])) == ("E-1", ny(13, 16, 30))

    assert note["people"] == [{
        "who": "Dana Reed", "situation": "She has told the company she is leaving.", "wants": "A quiet handover.",
        "limits": "The time a search takes.", "cited": ["E-1"], "cited_numbers": [1], "unsupported": []}]


def test_each_judgment_is_what_the_journal_holds_with_where_it_stands(spoken):
    _, seen, _, kept = spoken
    judgments = name_of(seen["friday"])["notes"][0]["judgments"]
    recorded = kept["2026-11-13"].notes[0].judgments
    waiting = {"status": "pending", "happened": None, "judged_by": "", "brier": None, "scored_on": None}
    assert judgments[0] == {**recorded[0].model_dump(mode="json"), **waiting}
    assert judgments[2] == {**recorded[2].model_dump(mode="json"), **waiting}
    # One that names no sign is settled at once: it is never scored.
    assert judgments[1] == {**recorded[1].model_dump(mode="json"), **waiting, "status": "cannot_be_judged",
                            "judged_by": "It names no sign code can look for."}
    # The figures a reader goes by, as they were given.
    assert [(row["key"], row["label"], row["follows"], row["probability"], row["within_sessions"], row["last_on"], row["sign"])
            for row in judgments] == [
        ("1", "A successor is named", None, 0.3, 1, "2026-11-16", "officer_change"),
        ("2", "The search runs on past the quarter", "1", 0.4, 15, "2026-12-07", "none"),
        ("3", "The new chief buys shares", "1", 0.2, 2, "2026-11-17", "insider_purchase")]
    assert (judgments[0]["basis"], judgments[0]["sign_text"], judgments[0]["cited_numbers"]) == (
        "The filing says the post is open.", "An 8-K naming the successor.", [1, 2])
    assert seen["friday"]["tally"] == {
        "judgments": 3, "scored": 0, "happened": 0, "brier": None, "waiting": 2, "unread": 0, "cannot_be_judged": 1,
        "not_reached": 0}


def test_a_meeting_at_which_the_seat_said_nothing_changes_nothing_on_the_page(spoken):
    _, seen, _, _ = spoken
    assert seen["monday"] == seen["friday"]


def test_a_judgment_borne_out_is_found_in_the_meeting_before_the_one_the_name_was_last_spoken_of_at(spoken):
    """The filing that bears a judgment out is news about the name, so the seat speaks of the name again at the
    meeting that settles it. The earlier meeting is sent whole, its own people and entries with it."""
    _, seen, held, _ = spoken
    answer = seen["tuesday"]
    assert answer["meetings"] == 2
    [upa] = answer["names"]
    assert upa["notes_total"] == 2
    latest, before = upa["notes"]
    assert (latest["session_date"], latest["run_id"], latest["remark"]) == ("2026-11-17", held["tuesday"].run_id, "A successor is in.")
    assert [person["who"] for person in latest["people"]] == ["The board"]
    assert [(entry["number"], entry["entry_id"], entry["new"]) for entry in latest["shown"]][:2] == [(1, "E-2", True), (2, "E-1", False)]
    [now] = latest["judgments"]
    assert (now["label"], now["sign"], now["sign_keywords"], now["status"]) == (
        "A regulator asks about the handover", "headline", ["subpoena"], "pending")

    assert (before["session_date"], before["run_id"]) == ("2026-11-13", held["friday"].run_id)
    assert before["remark"] == "The finance chief is on her way out, and the board has only begun to look."
    assert [person["who"] for person in before["people"]] == ["Dana Reed"]
    assert [(entry["number"], entry["entry_id"], entry["new"]) for entry in before["shown"]][0] == (1, "E-1", True)
    assert [(row["key"], row["status"]) for row in before["judgments"]] == [
        ("1", "scored"), ("2", "cannot_be_judged"), ("3", "pending")]
    named = before["judgments"][0]
    assert (named["happened"], named["judged_by"], named["brier"], named["scored_on"]) == (
        True, f"A filing: {LEFT}", 0.49, "2026-11-17")
    assert (named["label"], named["probability"], named["last_on"], named["follows"]) == (
        "A successor is named", 0.3, "2026-11-16", None)
    assert answer["tally"] == {
        "judgments": 4, "scored": 1, "happened": 1, "brier": 0.49, "waiting": 2, "unread": 0, "cannot_be_judged": 1,
        "not_reached": 0}


def test_the_names_are_listed_by_the_meeting_they_were_last_spoken_of_at_the_newest_first(spoken):
    _, seen, held, _ = spoken

    def listed(answer):
        return [(item["ticker"], item["notes"][0]["session_date"]) for item in answer["names"]]

    assert listed(seen["wednesday"]) == [("UPB", "2026-11-18"), ("UPA", "2026-11-17")]
    [said] = name_of(seen["wednesday"], "UPB")["notes"]
    assert (said["remark"], said["people"], said["judgments"]) == ("One director fewer.", [], [])
    assert [entry["entry_id"] for entry in said["shown"]] == ["E-9"] and said["run_id"] == held["wednesday"].run_id
    # Two names spoken of at one meeting stand in the order it spoke of them.
    assert listed(seen["thursday"]) == [("UPA", "2026-11-19"), ("UPB", "2026-11-19")]


def test_two_names_judged_at_one_meeting_each_have_their_own_judgments_and_what_became_of_them(spoken):
    """Both names have a judgment numbered 1 from Thursday's meeting: one waits, the other can never be scored."""
    _, seen, held, _ = spoken
    upa, upb = name_of(seen["thursday"]), name_of(seen["thursday"], "UPB")
    assert upa["notes"][0]["run_id"] == upb["notes"][0]["run_id"] == held["thursday"].run_id
    assert [(row["key"], row["ticker"], row["label"], row["status"]) for row in upa["notes"][0]["judgments"]] == [
        ("1", "UPA", "Holders vote on the board", "pending")]
    assert [(row["key"], row["ticker"], row["label"], row["status"], row["judged_by"]) for row in upb["notes"][0]["judgments"]] == [
        ("1", "UPB", "The seat stays empty", "cannot_be_judged", "It names no sign code can look for.")]
    assert (upb["notes_total"], [note["session_date"] for note in upb["notes"]]) == (2, ["2026-11-19", "2026-11-18"])


def test_a_judgment_that_did_not_happen_is_shown_as_scored_against_it(spoken):
    _, seen, _, _ = spoken
    bought = name_of(seen["wednesday"])["notes"][1]["judgments"][2]
    assert (bought["label"], bought["status"], bought["happened"], bought["brier"], bought["scored_on"]) == (
        "The new chief buys shares", "scored", False, 0.04, "2026-11-18")
    assert bought["judged_by"] == "No filing in which an officer or director reports buying shares in the market."


def test_a_names_meetings_are_the_newest_first_and_no_more_than_the_page_shows(spoken, monkeypatch):
    folder, seen, held, _ = spoken
    upa = name_of(seen["thursday"])
    assert [(note["session_date"], note["run_id"]) for note in upa["notes"]] == [
        ("2026-11-19", held["thursday"].run_id), ("2026-11-17", held["tuesday"].run_id), ("2026-11-13", held["friday"].run_id)]
    assert [[row["label"] for row in note["judgments"]] for note in upa["notes"]] == [
        ["Holders vote on the board"], ["A regulator asks about the handover"],
        ["A successor is named", "The search runs on past the quarter", "The new chief buys shares"]]
    assert upa["notes_total"] == 3 and seen["thursday"]["meetings"] == 4
    # What the checks turned back is passed on as they wrote it, with the meeting it was turned back at.
    assert [note["refused"] for note in upa["notes"]] == [
        ["UPA, 'An insider sells': its probability, 1.5, is not above 0 and below 1."], [], []]
    assert seen["thursday"]["tally"] == {
        "judgments": 6, "scored": 2, "happened": 1, "brier": 0.265, "waiting": 2, "unread": 0, "cannot_be_judged": 2,
        "not_reached": 0}

    monkeypatch.setattr(reader_module, "NOTES_SHOWN", 2)
    fewer = Reader(folder / "journal.sqlite3").people(ARM)
    assert [note["session_date"] for note in name_of(fewer)["notes"]] == ["2026-11-19", "2026-11-17"]
    assert name_of(fewer)["notes_total"] == 3                       # the page says how many there are in all
    assert fewer["tally"] == seen["thursday"]["tally"]              # and the count is of every judgment on record


def test_the_page_is_given_the_same_answer_at_its_own_address(spoken):
    folder, seen, _, _ = spoken
    client = browser(folder / "journal.sqlite3", folder / "evaluation")
    assert get(client, "/api/people", arm=ARM) == (200, seen["thursday"])


def test_each_group_is_shown_what_its_own_seat_said_and_nothing_of_anothers(spoken, tmp_path):
    """A second desk in the same journal, which heard its seat on Friday only and has had none of it settled."""
    folder, seen, held, _ = spoken
    copy = tmp_path / "journal.sqlite3"
    shutil.copy(folder / "journal.sqlite3", copy)
    db = sqlite3.connect(copy)
    mine, other = f'"arm":"{ARM}"', '"arm":"desk/other"'
    assert mine in db.execute("SELECT set_json FROM people_sets").fetchone()[0]
    db.execute("INSERT INTO people_sets SELECT 'desk/other', session_date, run_id, REPLACE(set_json, ?, ?) FROM people_sets "
               "WHERE session_date = '2026-11-13'", (mine, other))
    db.execute("INSERT INTO judgment_scores SELECT 'desk/other', session_date, ticker, key, last_on, 'pending', "
               "REPLACE(REPLACE(score_json, ?, ?), '\"status\":\"scored\"', '\"status\":\"pending\"') FROM judgment_scores "
               "WHERE session_date = '2026-11-13' AND key = '1'", (mine, other))
    db.commit()
    db.close()
    reader = Reader(copy)
    assert reader.people(ARM) == seen["thursday"]
    theirs = reader.people("desk/other")
    assert (theirs["meetings"], theirs["tally"]["judgments"], theirs["tally"]["scored"]) == (1, 1, 0)
    [upa] = theirs["names"]
    [note] = upa["notes"]
    assert (note["session_date"], note["run_id"], upa["notes_total"]) == ("2026-11-13", held["friday"].run_id, 1)
    assert [row["status"] for row in note["judgments"]] == ["pending", None, None]


# ── Where there is nothing, or nothing that can be read ──────────────────────

def test_the_baseline_and_a_journal_from_before_the_seat_have_nothing_and_nothing_is_written(spoken, tmp_path):
    folder, _, _, _ = spoken
    assert Reader(folder / "journal.sqlite3").people("fake/a") == nothing("fake/a")

    pipeline = make_pipeline(tmp_path)
    assert pipeline.run()[0].status == "ok"
    pipeline.journal.close()
    client = browser(tmp_path / "journal.sqlite3", tmp_path / "evaluation")
    assert get(client, "/api/people", arm="fake/a") == (200, nothing("fake/a"))
    old = sqlite3.connect(tmp_path / "journal.sqlite3")
    old.execute("DROP TABLE people_sets")
    old.execute("DROP TABLE judgment_scores")
    old.commit()
    old.close()
    before = digest(tmp_path / "journal.sqlite3")
    assert get(client, "/api/people", arm="fake/a") == (200, nothing("fake/a"))
    assert digest(tmp_path / "journal.sqlite3") == before                  # the tables it did not find are not added


@pytest.mark.parametrize("table, column", [("people_sets", "set_json"), ("judgment_scores", "score_json")])
def test_a_record_written_by_another_version_is_left_unshown(spoken, tmp_path, table, column):
    folder, _, _, _ = spoken
    copy = tmp_path / "journal.sqlite3"
    shutil.copy(folder / "journal.sqlite3", copy)
    db = sqlite3.connect(copy)
    db.execute(f"UPDATE {table} SET {column} = '{{\"layout\": \"another\"}}'")
    db.commit()
    db.close()
    assert Reader(copy).people(ARM) == nothing(ARM)


def test_a_judgment_with_no_row_of_its_own_is_shown_as_having_none_and_is_not_made_up(spoken, tmp_path):
    folder, _, _, _ = spoken
    copy = tmp_path / "journal.sqlite3"
    shutil.copy(folder / "journal.sqlite3", copy)
    db = sqlite3.connect(copy)
    db.execute("DELETE FROM judgment_scores")
    db.commit()
    db.close()
    answer = Reader(copy).people(ARM)
    latest, _, first = name_of(answer)["notes"]
    [vote] = latest["judgments"]
    assert (vote["label"], vote["status"], vote["happened"], vote["judged_by"], vote["brier"], vote["scored_on"]) == (
        "Holders vote on the board", None, None, "", None, None)
    assert {row["status"] for row in first["judgments"]} == {None}
    assert answer["tally"]["judgments"] == 0 and answer["meetings"] == 4


def test_a_journal_that_has_lost_the_table_of_scores_still_shows_what_was_said(spoken, tmp_path):
    folder, _, _, _ = spoken
    copy = tmp_path / "journal.sqlite3"
    shutil.copy(folder / "journal.sqlite3", copy)
    db = sqlite3.connect(copy)
    db.execute("DROP TABLE judgment_scores")
    db.commit()
    db.close()
    answer = Reader(copy).people(ARM)
    assert [item["ticker"] for item in answer["names"]] == ["UPA", "UPB"]
    assert name_of(answer)["notes"][0]["judgments"][0]["status"] is None


def test_reading_what_the_seat_said_leaves_the_journal_exactly_as_it_was(spoken):
    folder, _, _, _ = spoken
    before = digest(folder / "journal.sqlite3")
    client = browser(folder / "journal.sqlite3", folder / "evaluation")
    for _ in range(2):
        assert get(client, "/api/people", arm=ARM)[0] == 200
    assert digest(folder / "journal.sqlite3") == before
    for method in ("post", "put", "patch", "delete"):
        assert getattr(client, method)("/api/people").status_code == 405
