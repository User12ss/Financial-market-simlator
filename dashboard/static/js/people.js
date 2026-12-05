// The 人物 page: what the human and organisation analyst said of each name. Who matters, where they stand, what
// they are after and what binds them; what it judged they would decide, drawn as chains in which one link leads
// to the next; and what became of each judgment once code had looked for its public sign. A link that public
// information has borne out is lit. A name is set out by meeting: the one the seat last spoke of it at, then
// the earlier ones, each whole. A probability here is the seat's own judgement: nobody measured it and nothing
// is sized by it, and the page says so. Everything the seat or the pipeline wrote is shown exactly as recorded,
// in its own language; a headline or a filing's title is outside text and stays text.
// The rules are plain functions, so they can be tested with no page in sight.

import { el, card, empty, num, rate, state, tile, DASH } from "./dom.js";
import { t } from "./i18n.js";

// Where a judgment stands, as a mark and a label: never colour alone.
const STATES = {
  happened: ["good", t("已被公开信息证实")], missed: ["critical", t("到期没有发生")], pending: ["info", t("还在等")],
  unread: ["warning", t("到期了，台账还没读全")], cannot_be_judged: ["idle", t("无法判定，不计成绩")],
  not_reached: ["idle", t("前一环没发生，没有轮到")], none: ["idle", t("没有判定记录")],
};
// The filings with the SEC a judgment can name as its sign, by the record's own names for them.
const FILINGS = {
  officer_change: t("董事或高管离任、当选或任命"), material_agreement: t("签订重大协议"), agreement_ended: t("重大协议终止"),
  deal_completed: t("完成收购或出售资产"), restructuring: t("关闭或退出业务的费用"), impairment: t("资产重大减值"),
  debt_called: t("债务被提前或加重"), bankruptcy: t("破产或被接管"), cyber_incident: t("重大网络安全事件"),
  delisting_notice: t("退市通知或不符合上市规则"), auditor_change: t("更换审计师"), non_reliance: t("已发布的财报不能再依赖"),
  control_change: t("控制权变更"), holder_vote: t("股东投票结果"), insider_sale: t("高管或董事在市场上卖出（不是按事先定好的计划）"),
  insider_purchase: t("高管或董事在市场上买入"), large_holder: t("持股超过 5% 的股东第一次申报 13D"),
};
const KINDS = { filing: t("公告"), headline: t("新闻") };

/**
 * A name's judgments as chains: each one under the judgment it follows, in the order they were given. One said
 * to follow a judgment that is not before it in the list stands by itself, so no link is drawn that the record
 * does not hold and nothing goes round in a circle.
 */
export function chains(judgments) {
  const placed = new Map();
  const first = [];
  for (const judgment of judgments || []) {
    const link = { judgment, next: [] };
    const before = judgment.follows ? placed.get(String(judgment.follows)) : null;
    (before ? before.next : first).push(link);
    placed.set(String(judgment.key), link);
  }
  return first;
}

/** Where a judgment stands, by one name. A status the page does not know is passed on as recorded. */
export function linkState(judgment) {
  if (judgment.status === "scored") return judgment.happened ? "happened" : "missed";
  return judgment.status || "none";
}
export const stateText = (name) => (STATES[name] || [null, String(name)])[1];
export function stateBadge(name) {
  const [level, label] = STATES[name] || ["idle", String(name)];
  return state(level, label);
}

/** The public sign that would show a judgment has happened, from its recorded kind. */
export function signText(judgment) {
  if (judgment.sign === "none") return t("没有代码能去找的信号，不打分");
  if (judgment.sign === "headline") {
    // The checks keep no headline sign without a word to look for. Should a record hold one, the page says so.
    const sought = (judgment.sign_keywords || []).join(" / ");
    return sought ? t`之后的新闻标题里出现 ${sought}` : t("之后的新闻标题，但记录里没有要找的词");
  }
  return FILINGS[judgment.sign] ? t`证监会公告：${FILINGS[judgment.sign]}` : String(judgment.sign);
}

/** Whose probability it is: the seat's own, and for a link that follows another, given that one happening. */
export const oddsCaption = (judgment) => (judgment.follows ? t`前提是第 (${judgment.follows}) 环发生` : t("它自己判断的概率"));
export const lagText = (judgment) => t`${judgment.within_sessions} 个交易日之内，最晚 ${judgment.last_on}`;

/** The day a recorded moment fell on in New York, where the filings and the headlines are dated. */
export function nyDay(iso) {
  const moment = iso ? new Date(iso) : null;
  if (!moment || Number.isNaN(moment.getTime())) return DASH;
  return moment.toLocaleDateString("en-CA", { timeZone: "America/New_York" });
}

const replay = (row) => `#replay/${row.session_date}/${encodeURIComponent(row.run_id)}`;
const labelled = (label, ...children) => el("div", { class: "fact-line" }, el("span", { class: "fact-label", text: label }), children);
const refs = (numbers) => el("span", { class: "refs" }, (numbers || []).map((number) => el("span", { class: "ref", text: `[${number}]` })));

/** What the checks found in a person or a judgment that the entries cited do not bear out. As written. */
function flaws(found) {
  if (!found || !found.length) return null;
  return el("div", { class: "fact-line flaw" }, el("span", { class: "fact-label", text: t("记录里没有依据（原文）") }),
    found.map((text) => el("span", { class: "said", text })));
}

function whoCard(person) {
  return el("article", { class: "who" },
    el("strong", { class: "who-name", text: person.who }),
    labelled(t("处境"), el("span", { class: "said", text: person.situation })),
    labelled(t("想要什么"), el("span", { class: "said", text: person.wants })),
    labelled(t("受什么限制"), el("span", { class: "said", text: person.limits })),
    labelled(t("依据的条目"), refs(person.cited_numbers)),
    flaws(person.unsupported));
}

/** One link of a chain: what would happen, how likely the seat holds it, by when, the sign, and where it stands. */
function linkBox(judgment) {
  const name = linkState(judgment);
  return el("div", { class: name === "happened" ? "link lit" : "link", "data-state": name },
    el("div", { class: "link-top" }, el("span", { class: "link-no", text: `(${judgment.key})` }), stateBadge(name)),
    el("p", { class: "said link-label", text: judgment.label }),
    el("div", { class: "link-odds" }, el("strong", { text: rate(judgment.probability) }), el("small", { text: oddsCaption(judgment) })),
    el("div", { class: "link-lag", text: lagText(judgment) }),
    labelled(t("公开信号"), el("span", { text: signText(judgment) }),
      judgment.sign_text ? el("span", { class: "said", text: judgment.sign_text }) : null),
    labelled(t("依据（原话）"), el("span", { class: "said", text: judgment.basis }), refs(judgment.cited_numbers)),
    flaws(judgment.unsupported),
    judgment.judged_by ? el("div", { class: "fact-line verdict" }, el("span", { class: "fact-label", text: t("判定（原文）") }),
      el("span", { class: "said", text: judgment.judged_by }),
      judgment.scored_on ? el("span", { class: "muted", text: t`判定日 ${judgment.scored_on}` }) : null,
      typeof judgment.brier === "number" ? el("span", { class: "muted", text: `Brier ${num(judgment.brier, 3)}` }) : null) : null);
}

/** A link and everything that follows from it. The way on from a link is open only once that link has happened. */
function chainOf(link) {
  const open = linkState(link.judgment) === "happened";
  return el("div", { class: "chain" }, linkBox(link.judgment),
    link.next.length ? el("div", { class: "chain-next" }, link.next.map((next) => el("div", { class: "chain-branch" },
      el("span", { class: open ? "chain-arrow open" : "chain-arrow" }, el("small", { text: t("若发生") }), el("i", { "aria-hidden": "true", text: "→" })),
      chainOf(next)))) : null);
}

/** The entries the seat was shown, under the numbers it cites them by. Their titles are outside text. */
function shownEntries(entries) {
  const fresh = entries.filter((entry) => entry.new).length;
  return el("details", { class: "people-shown" },
    el("summary", { text: t`给它看的条目（${entries.length} 条，其中 ${fresh} 条是这一次新看到的）` }),
    el("ul", { class: "entries" }, entries.map((entry) => el("li", {},
      el("span", { class: "ref", text: `[${entry.number}]` }),
      entry.new ? el("span", { class: "chip chip-quiet", text: t("新") }) : null,
      el("span", { class: "muted", text: nyDay(entry.dated) }),
      el("span", { class: "entry-kind", text: KINDS[entry.kind] || String(entry.kind) }),
      entry.source ? el("span", { class: "muted", text: entry.source }) : null,
      el("span", { class: "said", text: entry.title })))));
}

const meetingLine = (note) => [
  note.model ? el("span", { class: "chip chip-quiet", text: note.model }) : null,
  el("a", { class: "small", href: replay(note), text: t("回放这场会 →") }),
];

/** What the seat said of a name at one meeting: its remark, the people, the chains, what was turned back, the entries. */
function noteBody(note) {
  const drawn = chains(note.judgments);
  return [
    note.remark ? el("p", { class: "said people-remark", text: note.remark }) : null,
    el("h3", { text: t("关键的人和机构") }),
    note.people.length ? el("div", { class: "who-grid" }, note.people.map(whoCard))
      : el("p", { class: "small muted", text: t("这一次它没有说到具体的人或机构。") }),
    el("h3", { text: t("可能的决定和连锁反应") }),
    drawn.length ? el("div", { class: "scroll" }, el("div", { class: "chains" }, drawn.map(chainOf)))
      : el("p", { class: "small muted", text: t("这一次它没有给出判断。") }),
    note.refused.length ? [el("h3", { text: t("被退回的（原文）") }),
      el("ul", { class: "plain said" }, note.refused.map((text) => el("li", { text })))] : null,
    note.shown.length ? shownEntries(note.shown) : null,
  ];
}

const counted = (note, ...names) => note.judgments.filter((judgment) => names.includes(linkState(judgment))).length;

/** Whether a meeting still has something to show for itself: a link borne out, or one still waited on. */
export const alive = (note) => counted(note, "happened", "pending", "unread") > 0;

/** An earlier meeting in one line: its day, how many judgments, and how many of them are borne out or waited on. */
export function pastSummary(note) {
  const lit = counted(note, "happened"), waiting = counted(note, "pending", "unread");
  return t`${note.session_date} 收盘会：判断 ${note.judgments.length} 条`
    + (lit ? t`，${lit} 条已被证实` : "") + (waiting ? t`，${waiting} 条还在等` : "");
}

/**
 * An earlier meeting at which the seat spoke of the name. It is where a judgment borne out is usually found, for
 * the filing that bears one out has the seat speak of the name again. So it stays open while a link of it is lit
 * or still waited on, and is folded away once nothing in it is.
 */
function pastNote(note) {
  return el("details", { class: "people-past", open: alive(note) },
    el("summary", { text: pastSummary(note) }),
    el("div", { class: "row people-meta" }, meetingLine(note)),
    noteBody(note));
}

/** One name: the meeting the seat last spoke of it at, then the earlier ones, the newest first. */
function nameCard(name) {
  const [latest, ...earlier] = name.notes;
  const unseen = name.notes_total - name.notes.length;
  return el("section", { class: "card people-name" },
    el("div", { class: "row people-head" },
      el("strong", { class: "plan-ticker", text: name.ticker }),
      el("span", { class: "chip", text: t`${latest.session_date} 收盘会` }),
      meetingLine(latest)),
    noteBody(latest),
    earlier.map(pastNote),
    unseen > 0 ? el("p", { class: "small muted people-more", text: t`更早还有 ${unseen} 场收盘会说过这只股票，这里不再列出，在回放里可以看到。` }) : null);
}

/** The whole page. `data` is the server's answer for /api/people. */
export function peopleSection(data) {
  const title = t("人物和连锁反应");
  if (!String(data.arm || "").startsWith("desk/")) {
    return el("div", { class: "stack" }, card(title, null, empty(t("这一组没有这个席位。只有会议室一组有。"))));
  }
  const lead = t("人性与组织分析师只读台账里关于人和组织的公告和新闻，看不到任何价格。")
    + t("它说出关键的人是谁、可能做什么决定、一件事会引出哪件事。只有组合经理听到它的话，它不决定任何事。");
  if (!data.meetings) {
    return el("div", { class: "stack" },
      card(title, lead, empty(t("这个席位还没有发过言。它在收盘会上发言，而且只在台账里有它没见过的、有分量的新信息时。"))));
  }
  const tally = data.tally || {};
  const waiting = tally.unread
    ? t`还在等 ${tally.waiting} 条，其中 ${tally.unread} 条到期了但台账还没读全` : t`还在等 ${tally.waiting} 条`;
  return el("div", { class: "stack" },
    card(title, lead,
      el("div", { class: "kpis" },
        tile(t("它发过言的收盘会"), num(data.meetings), t("只在台账里有新的、有分量的信息时发言")),
        tile(t("判断"), num(tally.judgments), waiting),
        tile(t("已判定"), num(tally.scored), t`发生 ${tally.happened} 条，没发生 ${tally.scored - tally.happened} 条`),
        tile(t("Brier 分数"), num(tally.brier, 3), t("越低越准：全对是 0，一律说 50% 是 0.25")),
        tile(t("不计成绩"), num(tally.cannot_be_judged + tally.not_reached),
          t`无法判定 ${tally.cannot_be_judged} 条，没轮到 ${tally.not_reached} 条`)),
      el("p", { class: "sub", text: t("概率是它自己的判断，没有人量过，也没有哪条规则按它定仓位。")
        + t`每条判断到期后，由代码去台账里找它说的那个公开信号：找到了，这一环点亮。最后一天过去 ${data.give_up_days} 天台账还没把这只股票读全的，记为无法判定。` })),
    data.names.map(nameCard));
}
