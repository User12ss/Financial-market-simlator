"""What the human and organisation analyst says of a name, and what becomes of it.

As everywhere in the pipeline, a class whose name ends in `Draft` is what the
model is asked for, and the class without the suffix is what code keeps after
checking it.

Everything in here is judgement about people: who matters, what they are
likely to decide, and what one decision leads to. A judgement carries a
probability nobody measured. It is said in the meeting, the portfolio manager
hears it, and nothing is sized by it; where it names a public sign that code
can look for, it is scored once its days have passed.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from models.signals import Draft

# How code can tell afterwards that a judgement came true. "none": in words only, never scored.
# "headline": a later headline about the name has one of its words. The rest are filings with the
# SEC of a set kind (pipeline.filings.SIGNS says which filing each one is).
Sign = Literal[
    "none", "headline",
    "officer_change", "material_agreement", "agreement_ended", "deal_completed", "restructuring", "impairment",
    "debt_called", "bankruptcy", "cyber_incident", "delisting_notice", "auditor_change", "non_reliance",
    "control_change", "holder_vote", "insider_sale", "insider_purchase", "large_holder",
]


class PersonDraft(Draft):
    who: str = Field(description="The person, body or holder, named as the entries name them, or by role (\"the board\")")
    situation: str = Field(description="Where they stand now, as the entries show it (1 sentence)")
    wants: str = Field(description="What they are after (1 sentence)")
    limits: str = Field(description="What holds them back or binds them (1 sentence)")
    cited: list[int] = Field(description="The numbers of the entries this rests on, as numbered in the list you were shown. At least one")


class JudgmentDraft(Draft):
    label: str = Field(description="What would be decided or would follow, in a few words of your own")
    follows: int = Field(
        default=0,
        description="0 when it stands by itself. Otherwise the number of an earlier judgment in your list that has "
                    "to happen first: then your probability is the chance of this one GIVEN that one happened",
    )
    probability: float = Field(description="Your probability that it happens within the sessions given, above 0 and below 1")
    within_sessions: int = Field(description="By the close of which trading day, counted from today: 1 is the next session")
    basis: str = Field(description="How it follows from the entries cited (1 sentence)")
    cited: list[int] = Field(description="The numbers of the entries it follows from. At least one")
    sign: Sign = Field(default="none", description="The public sign that would show it has happened, from the list in your instructions")
    sign_keywords: list[str] = Field(default_factory=list, description="For sign \"headline\" only: one to four words a later headline would use")
    sign_text: str = Field(default="", description="The public information that would show it has happened (1 sentence)")


class PeopleDraft(Draft):
    people: list[PersonDraft] = Field(default_factory=list, description="The people and bodies that matter here. None is a normal answer")
    judgments: list[JudgmentDraft] = Field(default_factory=list, description="What they are likely to decide, and what follows. None is a normal answer")
    remark: str = Field(description="One short sentence, in your own voice, said to the desk")


class Entry(BaseModel):
    """One thing in the ledger the seat was shown, under the number it was shown it by."""

    number: int
    entry_id: str = Field(description="The ledger's id of a headline, or the SEC's number of a filing")
    kind: Literal["filing", "headline"]
    title: str
    source: str = ""
    dated: datetime | None = None
    first_seen: datetime
    new: bool = Field(default=False, description="Whether the seat is being shown it for the first time")


class Person(BaseModel):
    who: str
    situation: str
    wants: str
    limits: str
    cited: list[str] = Field(default_factory=list, description="The ids of the entries it rests on")
    cited_numbers: list[int] = Field(default_factory=list)
    unsupported: list[str] = Field(default_factory=list, description="What in it the entries cited do not bear out")


class Judgment(BaseModel):
    """One judgement after the checks. A subjective probability, marked as such wherever it is shown."""

    key: str = Field(description="Its number among the name's judgments at this meeting")
    ticker: str
    label: str
    follows: str | None = Field(default=None, description="The key of the judgment that has to happen first, if any")
    probability: float
    within_sessions: int
    last_on: date
    basis: str
    cited: list[str] = Field(default_factory=list)
    cited_numbers: list[int] = Field(default_factory=list)
    sign: Sign = "none"
    sign_keywords: list[str] = Field(default_factory=list)
    sign_text: str = ""
    unsupported: list[str] = Field(default_factory=list)


class PeopleNote(BaseModel):
    """What the seat said of one name at one meeting, after the checks."""

    ticker: str
    company: str = Field(
        default="",
        description="The company's name as the seat was told it. A later headline has to give it, or the ticker, "
                    "to count as the sign of a judgment. Empty in a note kept before the name was.",
    )
    shown: list[Entry] = Field(default_factory=list)
    people: list[Person] = Field(default_factory=list)
    judgments: list[Judgment] = Field(default_factory=list)
    refused: list[str] = Field(default_factory=list)
    remark: str = ""


class PeopleSet(BaseModel):
    """Everything the seat said at one close meeting."""

    arm: str
    session_date: date
    run_id: str
    created_at: datetime
    asked_at: datetime = Field(
        description="The cut-off of what the seat was shown: only what the ledger first held later can show that "
                    "a judgment of this meeting came true"
    )
    model: str = Field(default="", description="The model that answered, as provider/model")
    notes: list[PeopleNote] = Field(default_factory=list)


class JudgmentScore(BaseModel):
    """A judgment once its days have passed: did it happen, as far as code can tell?"""

    arm: str
    session_date: date
    ticker: str
    key: str
    label: str
    probability: float
    last_on: date
    sign: Sign = "none"
    status: Literal["scored", "pending", "unread", "cannot_be_judged", "not_reached"] = Field(
        description="cannot_be_judged: its sign is in words only. unread: the ledger has not read the name through "
                    "its days without a gap; tried again each time. not_reached: the judgment it follows did not "
                    "happen, so its probability, given that one, was never put to the test"
    )
    happened: bool | None = None
    judged_by: str = Field(default="", description="What decided it, in words")
    brier: float | None = Field(default=None, description="(probability - happened) squared")
    scored_on: date | None = None
