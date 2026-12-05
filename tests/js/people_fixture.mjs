// An answer of /api/people, shaped as the server sends it. UPA was spoken of at Tuesday's close meeting: two
// people, and five judgments in two chains, one link of which public information has borne out. Before that it
// was spoken of on Friday: one person, and a chain of two that came to nothing; and at two meetings earlier
// still, which the server no longer sends. UPB was spoken of once: nobody named, and one judgment that has no
// row of its own. The recorded sentences are as the desk writes them.

export const LEFT = "8-K: Departure of Directors or Certain Officers; Election of Directors; Appointment of Certain Officers";
export const NO_CHANGE = "No filing in which the company reports that a director or a senior officer is leaving, or that one has been elected or appointed.";
export const UNREAD = "No filing in which the company reports a change of its auditor. The ledger has not read the name whole through 2026-12-03, so nothing is concluded yet.";

const entry = (number, kind, title, fields = {}) => ({
  number, entry_id: kind === "filing" ? `E-${number}` : `h-${number}`, kind, title,
  source: kind === "filing" ? "SEC filing (8-K)" : "Wire", dated: "2026-11-13T21:30:00Z", first_seen: "2026-11-13T23:00:00Z",
  new: false, ...fields,
});
const judgment = (key, label, fields = {}) => ({
  key, ticker: "UPA", label, follows: null, probability: 0.3, within_sessions: 10, last_on: "2026-12-01",
  basis: `Basis of ${key}.`, cited: ["E-2"], cited_numbers: [2], sign: "officer_change", sign_keywords: [],
  sign_text: `Sign of ${key}.`, unsupported: [], status: "pending", happened: null, judged_by: "", brier: null,
  scored_on: null, ...fields,
});
const note = (day, run, fields) => ({
  session_date: day, run_id: run, asked_at: `${day}T23:30:00Z`, model: "fake/scripted", remark: "", shown: [], people: [],
  refused: [], judgments: [], ...fields,
});
const REED = { who: "Dana Reed", situation: "She has told the company she is leaving.", wants: "A clean exit.",
  limits: "Her notice period.", cited: ["E-2"], cited_numbers: [2], unsupported: [] };

export const JUDGMENTS = [
  judgment("1", "A successor is named", {
    cited_numbers: [2, 3], status: "scored", happened: true, judged_by: `A filing: ${LEFT}`, brier: 0.49, scored_on: "2026-11-20" }),
  judgment("2", "A regulator asks about the handover", {
    follows: "1", probability: 0.4, within_sessions: 15, last_on: "2026-12-08", sign: "headline", sign_keywords: ["subpoena", "probe"] }),
  judgment("3", "An activist takes a stake", {
    follows: "2", probability: 0.2, within_sessions: 20, last_on: "2026-12-15", sign: "large_holder",
    unsupported: ["12 is in none of the entries shown."] }),
  judgment("4", "The search runs on past the quarter", {
    probability: 0.6, within_sessions: 15, last_on: "2026-12-08", sign: "none", status: "cannot_be_judged",
    judged_by: "It names no sign code can look for." }),
  judgment("5", "The auditor is changed", {
    follows: "1", probability: 0.1, within_sessions: 12, last_on: "2026-12-03", sign: "auditor_change", status: "unread", judged_by: UNREAD }),
];

// Friday's two, both over: the first did not happen, so the second was never put to the test.
export const PAST = [
  judgment("1", "The finance chief leaves within the month", {
    probability: 0.7, within_sessions: 5, last_on: "2026-11-20", cited: ["E-1"], cited_numbers: [1], status: "scored",
    happened: false, judged_by: NO_CHANGE, brier: 0.49, scored_on: "2026-11-23" }),
  judgment("2", "The board splits the role", {
    follows: "1", probability: 0.5, cited: ["E-1"], cited_numbers: [1], sign: "control_change", status: "not_reached",
    judged_by: "Judgment (1), which it follows, did not happen." }),
];

export const PEOPLE = {
  arm: "desk/fake/a", meetings: 5, give_up_days: 30,
  tally: { judgments: 7, scored: 2, happened: 1, brier: 0.49, waiting: 3, unread: 1, cannot_be_judged: 1, not_reached: 1 },
  names: [
    {
      ticker: "UPA", notes_total: 4,
      notes: [
        note("2026-11-17", "run/tue", {
          remark: "The finance chief is on her way out, and the board has only begun to look.",
          shown: [
            entry(1, "filing", "8-K: Other Events", { dated: "2026-11-17T14:00:00Z", new: true }),
            entry(2, "filing", LEFT),
            // Late in the evening in New York, and already the next day by the clock the record is kept in.
            entry(3, "headline", "UPA board names search committee for new CFO", { dated: "2026-11-14T03:30:00Z" }),
            entry(4, "headline", "UPA is sued over <b>pay</b>", { dated: null, source: "" }),
          ],
          people: [
            REED,
            { who: "The board", situation: "It has a seat to fill.", wants: "A quiet handover.", limits: "The time a search takes.",
              cited: ["E-2", "h-3"], cited_numbers: [2, 3], unsupported: ["Names Whitfield, found in none of the entries it cites."] },
          ],
          refused: ["UPA, 'The auditor resigns': its probability, 1.2, is not above 0 and below 1."],
          judgments: JUDGMENTS,
        }),
        note("2026-11-13", "run/fri", {
          remark: "She may be gone before the month is out.",
          shown: [entry(1, "filing", LEFT, { new: true })],
          people: [{ ...REED, cited: ["E-1"], cited_numbers: [1] }],
          judgments: PAST,
        }),
      ],
    },
    {
      ticker: "UPB", notes_total: 1,
      notes: [note("2026-11-13", "run/fri", {
        remark: "One director fewer.",
        shown: [entry(1, "filing", LEFT, { new: true })],
        judgments: [judgment("1", "A director is elected", { ticker: "UPB", cited: ["E-1"], cited_numbers: [1], status: null })],
      })],
    },
  ],
};
