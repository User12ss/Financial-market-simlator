"""Structured outputs of the trading pipeline.

Two kinds of model live here. A class whose name ends in `Draft` is what a
language model is asked to return: loose types, nothing the code relies on.
The class without that suffix is what the code keeps after checking the draft
against the data and the rules. Nothing downstream reads a draft.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from models.trading import Account, Fill, OrderRequest, Position, RiskDecision

# The eleven sectors, named as the sector ETFs are in data.snapshot.MARKET_SERIES.
Sector = Literal[
    "Technology", "Healthcare", "Financials", "Energy", "Consumer Discretionary", "Consumer Staples",
    "Industrials", "Materials", "Utilities", "Real Estate", "Communication Services",
]
Stance = Literal["supportive", "neutral", "restrictive"]
RiskAppetite = Literal["risk_on", "neutral", "risk_off"]
Direction = Literal["bullish", "neutral", "bearish"]
Action = Literal["buy", "sell", "hold", "trim"]
Ownership = Literal["own", "do_not_own"]

# Figures of one ticker that a view may cite. Each maps to a value in the
# ticker's snapshot, so the code can compare what was cited with what was shown.
Metric = Literal[
    "close", "change_1d_pct", "return_5d_pct", "return_1mo_pct", "return_3mo_pct", "return_1y_pct",
    "high_52w", "low_52w", "sma20", "sma50", "sma200", "rsi14", "macd", "macd_signal", "atr14_pct",
    "trailing_pe", "forward_pe", "profit_margin_pct", "beta", "market_cap_billion",
]


class Draft(BaseModel):
    """Base of everything a model returns. NaN and infinity are refused when it is parsed."""

    model_config = ConfigDict(allow_inf_nan=False)


# ── Macro layer ──────────────────────────────────────────────────────────────

class SectorCall(BaseModel):
    sector: Sector
    tilt: Literal["overweight", "underweight"]


class DomainAssessmentDraft(Draft):
    """One macro agent's reading of the current state of its domain."""

    stance: Stance = Field(
        description="What the current state of your domain means for US equities over the next one to "
        "four weeks: supportive, neutral or restrictive"
    )
    summary: str = Field(description="What the current data says in your domain (2-3 sentences)")
    key_risk: str = Field(description="The one development in your domain most likely to hurt equities (1 sentence)")
    sector_tilts: list[SectorCall] = Field(
        description="Sectors your domain gives a clear reason to favour or avoid. An empty list is a normal answer."
    )
    confidence: float = Field(description="How sure you are of the stance, from 0 to 1")
    remark: str = Field(description="One short sentence, in your own voice, said to the desk")


class DomainAssessment(BaseModel):
    agent_id: str
    agent_name: str
    stance: Stance
    summary: str
    key_risk: str
    sector_tilts: list[SectorCall] = Field(default_factory=list)
    confidence: float
    remark: str
    data_warnings: list[str] = Field(default_factory=list)


class SectorTilt(BaseModel):
    sector: Sector
    tilt: Literal["overweight", "underweight"]
    supporters: list[str] = Field(description="Agents whose calls produced this tilt")


class MacroRegime(BaseModel):
    """The desk's macro view. Computed by code from the agents' assessments, not written by a model."""

    session_date: date
    risk_appetite: RiskAppetite
    confidence: float = Field(description="Share of the agents' confidence that stands behind risk_appetite")
    sector_tilts: list[SectorTilt] = Field(default_factory=list)
    key_risks: list[str] = Field(default_factory=list)
    assessments: list[DomainAssessment] = Field(default_factory=list)


# ── Ticker layer ─────────────────────────────────────────────────────────────

class Citation(Draft):
    metric: Metric
    value: float = Field(description="The value exactly as shown in the data")


class TickerViewDraft(Draft):
    direction: Direction = Field(
        description="bullish: worth owning over your horizon. bearish: should not be owned. neutral: no edge."
    )
    confidence: float = Field(description="Probability that the direction is right, from 0 to 1")
    horizon_days: int = Field(description="Trading days you expect the view to play out in")
    thesis: str = Field(description="Why, weighing price action, fundamentals and headlines (2-4 sentences)")
    catalysts: str = Field(description="What could move the price within the horizon (1-2 sentences)")
    invalidation: str = Field(description="An observable condition that would prove the view wrong (1 sentence)")
    stop_price: float | None = Field(
        description="For a bullish view: the price, below the last close, at which you would sell because the view "
                    "has failed. null when the view is not bullish, or the data shows no level to put it under"
    )
    stop_reason: str = Field(
        description="The level in the data that the stop sits just below (1 sentence). Empty when stop_price is null"
    )
    evidence: list[Citation] = Field(description="Two to five data points you relied on")
    remark: str = Field(description="One short sentence, in your own voice, said to the portfolio manager")


class CheckedCitation(Citation):
    actual: float | None = Field(description="The value in the snapshot, or None when it has none")
    matches: bool


class TickerView(BaseModel):
    ticker: str
    session_date: date
    held: bool = Field(description="Whether the desk held this ticker when the view was written")
    direction: Direction
    confidence: float
    horizon_days: int
    thesis: str
    catalysts: str
    invalidation: str
    proposed_stop: float | None = Field(
        default=None,
        description="The analyst's stop for a new position, kept only when it is within the allowed range",
    )
    stop_reason: str = ""
    evidence: list[CheckedCitation] = Field(default_factory=list)
    remark: str
    data_warnings: list[str] = Field(default_factory=list)


# ── Debate ───────────────────────────────────────────────────────────────────

class DebateArgumentDraft(Draft):
    argument: str = Field(description="Your case (3-5 sentences)")
    strongest_evidence: str = Field(description="The single data point that best supports your case (1 sentence)")
    remark: str = Field(description="One short sentence, in your own voice, said to the other side")


class DebateRulingDraft(Draft):
    stance: Ownership = Field(description="own: open or keep the position. do_not_own: do not buy, or exit.")
    confidence: float = Field(
        description="Probability, from 0 to 1, that the stance is right. 0.5 when the two cases balance."
    )
    invalidation: str = Field(description="An observable condition that would reverse the ruling (1 sentence)")
    reasoning: str = Field(description="Which arguments decided it and why (2-4 sentences)")
    remark: str = Field(description="One short sentence, in your own voice, said to the portfolio manager")


class DebateTurn(BaseModel):
    side: Literal["bull", "bear"]
    round: int
    argument: str
    strongest_evidence: str
    remark: str
    data_warnings: list[str] = Field(default_factory=list)


class DebateRecord(BaseModel):
    ticker: str
    trigger: Literal["top_candidate", "exit_signal"]
    turns: list[DebateTurn] = Field(default_factory=list)
    stance: Ownership
    confidence: float
    invalidation: str
    reasoning: str
    remark: str


# ── Proposals ────────────────────────────────────────────────────────────────

class ProposalDraft(Draft):
    ticker: str
    action: Action
    confidence: float = Field(description="How sure you are of this action, from 0 to 1")
    reason: str = Field(description="Why, naming the view or ruling it rests on (1-2 sentences)")


class ProposalSetDraft(Draft):
    proposals: list[ProposalDraft]
    summary: str = Field(description="The thinking behind today's proposals as a whole (2-3 sentences)")
    remark: str = Field(description="One short sentence, in your own voice, said to the desk")


class TradeProposal(BaseModel):
    ticker: str
    action: Action
    confidence: float
    reason: str
    # plan: put in by code because a condition of the name's plan held (the desk only; always a sell or a trim).
    source: Literal["portfolio_manager", "default", "plan"] = "portfolio_manager"
    status: Literal["accepted", "rejected"]
    note: str = Field(default="", description="Why it was rejected, or why a default was filled in")


class UsageSummary(BaseModel):
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    model_seconds: float = 0.0
    cost_usd: float | None = Field(default=None, description="None when the provider has no per-token price")


# ── Check-ins: the short meetings between two close meetings ─────────────────

Effect =Literal["unchanged", "strengthened", "weakened", "broken"]
CheckinAction = Literal["keep", "trim", "sell", "withdraw"]
# called: a check-in held because a condition of one of the desk's plans said to call a meeting.
MeetingKind = Literal["premarket", "midday", "afternoon", "called", "close"]


class ViewUpdateDraft(Draft):
    effect: Effect = Field(
        description="What the new information does to your standing view. unchanged: nothing that matters. "
        "strengthened or weakened: the case is clearly better or worse. broken: the invalidation condition "
        "has been met, or the thesis no longer holds"
    )
    reason: str = Field(description="What changed and why it matters, naming the headline or the move (1-2 sentences)")
    # The wording is as it was before filings were read: a check-in with none to show asks exactly what it asked
    # then. Where filings are shown, the text that shows them says they are cited by number in the same way.
    cited: list[int] = Field(
        description="The numbers of the NEW HEADLINES you relied on. An empty list when you relied on none"
    )
    remark: str = Field(description="One short sentence, in your own voice, said to the portfolio manager")


class ShownItem(BaseModel):
    """A headline exactly as a check-in showed it, with the number it was shown under."""

    number: int
    item_id: str
    title: str
    publisher: str = ""
    published_at: datetime | None = None
    first_seen: datetime = Field(description="When this system first had it. Never after the meeting's cut-off")


class PriceNow(BaseModel):
    """A ticker's price during the session, as the desk last fetched it."""

    session: date
    seen_at: datetime
    last: float
    previous_close: float
    change_pct: float
    usual_range_pct: float | None = Field(description="ATR(14) as a percent of the price, from the last snapshot")
    beyond_usual: bool


class TickerBriefing(BaseModel):
    """What the news desk put in front of a check-in about one ticker in the book."""

    ticker: str
    held: bool
    waiting: Literal["buy", "sell"] | None = Field(default=None, description="An order waiting to fill, if any")
    at_open: Literal["buy", "sell"] | None = Field(
        default=None,
        description="An order that was due to fill at the open of the meeting's day, which had passed. The account "
        "books it at the close meeting, so `held` does not count it yet",
    )
    new_items: list[ShownItem] = Field(default_factory=list, description="First seen since the last meeting")
    not_shown: int = Field(default=0, description="New headlines beyond the number a prompt has room for")
    new_filings: list[ShownItem] = Field(
        default_factory=list,
        description="Filings with the SEC first seen since the last meeting, numbered on after the headlines. "
        "`item_id` is the SEC's number for the filing",
    )
    filings_not_shown: int = Field(default=0, description="New filings beyond the number a prompt has room for")
    trading: PriceNow | None = Field(default=None, description="Where it is trading on the day of the meeting")
    affected: bool = Field(description="Whether there was anything to ask the analyst about")


class ViewUpdate(BaseModel):
    ticker: str
    effect: Effect
    reason: str
    cited: list[str] = Field(default_factory=list, description="Ids of the headlines it relied on")
    remark: str
    data_warnings: list[str] = Field(default_factory=list)


class CheckinDecisionDraft(Draft):
    ticker: str
    action: CheckinAction
    reason: str = Field(description="Why, naming the analyst update it rests on (1 sentence)")


class CheckinDraft(Draft):
    decisions: list[CheckinDecisionDraft]
    summary: str = Field(description="What this check-in found, as a whole (1-2 sentences)")
    remark: str = Field(description="One short sentence, in your own voice, said to the desk")


class CheckinDecision(BaseModel):
    ticker: str
    action: CheckinAction
    reason: str
    source: Literal["portfolio_manager", "default"] = "portfolio_manager"
    status: Literal["accepted", "rejected"]
    note: str = Field(default="", description="Why it was rejected, or why a default was filled in")


class CheckinRecord(BaseModel):
    """Everything one check-in saw, said and did."""

    meeting_id: str
    arm: str
    kind: MeetingKind
    day: date = Field(description="The trading day the meeting belongs to")
    session_date: date = Field(description="The last completed session, whose close meeting it builds on")
    as_of: datetime = Field(description="Cut-off: nothing first seen after this moment was shown")
    since: datetime | None = Field(default=None, description="The cut-off of the meeting before it")
    can_act: bool = Field(description="True before the open, when an order placed now fills at that open")
    book: list[TickerBriefing] = Field(default_factory=list)
    updates: list[ViewUpdate] = Field(default_factory=list)
    decisions: list[CheckinDecision] = Field(default_factory=list)
    pm_summary: str = ""
    risk: list[RiskDecision] = Field(default_factory=list)
    orders: list[OrderRequest] = Field(default_factory=list, description="Sells placed to fill at the open")
    withdrawn: list[str] = Field(default_factory=list, description="Tickers whose waiting buy was taken back")
    noted: list[CheckinDecision] = Field(
        default_factory=list, description="What a check-in during the session left for the close meeting to decide",
    )
    calls: list[str] = Field(
        default_factory=list,
        description="Conditions of the desk's plans that had held and said to meet, as they were put before this meeting",
    )
    halted: str = ""
    warnings: list[str] = Field(default_factory=list)
    usage: UsageSummary = Field(default_factory=UsageSummary)


# ── Run record ───────────────────────────────────────────────────────────────

class ScreenRow(BaseModel):
    ticker: str
    passed: bool
    reason: str = ""
    rank: int | None = None
    close: float | None = None
    avg_dollar_volume_20d: float | None = None
    sma50: float | None = None
    sma200: float | None = None
    return_3mo_pct: float | None = None


class Event(BaseModel):
    """One thing said or done during a run. The dashboard replays these in order."""

    seq: int
    ts: datetime
    stage: Literal[
        "briefing", "settle", "macro", "views", "forecast", "people", "scenario", "debate", "proposals", "checks",
        "risk", "plans", "orders",
    ]
    speaker: str
    speaker_name: str
    is_llm: bool
    addressed_to: str
    kind: str
    ticker: str | None = None
    remark: str = Field(description="For a model: its own words. For code: a plain statement of what was done.")
    payload: dict = Field(default_factory=dict)


class SignalTable(BaseModel):
    """Everything one model configuration produced for one session."""

    run_id: str
    arm: str = Field(description="The model configuration that produced these signals")
    session_date: date
    created_at: datetime
    status: Literal["ok", "degraded"]
    snapshot_id: str
    universe_size: int
    screen: list[ScreenRow] = Field(default_factory=list)
    candidates: list[str] = Field(default_factory=list)
    account: Account | None = Field(default=None, description="The paper account after it was brought up to date")
    fills: list[Fill] = Field(default_factory=list, description="Fills since the last finished run")
    holdings: list[Position] = Field(default_factory=list, description="The positions the portfolio manager saw")
    regime: MacroRegime | None = None
    regime_reused_from: date | None = None
    views: list[TickerView] = Field(default_factory=list)
    debates: list[DebateRecord] = Field(default_factory=list)
    proposals: list[TradeProposal] = Field(default_factory=list)
    pm_summary: str = ""
    risk: list[RiskDecision] = Field(default_factory=list, description="What the risk gate did with each sized order")
    orders: list[OrderRequest] = Field(default_factory=list, description="The orders that passed the gate")
    halted: str = Field(default="", description="Why no order was placed, when the kill switch was on")
    warnings: list[str] = Field(default_factory=list)
    usage: UsageSummary = Field(default_factory=UsageSummary)
