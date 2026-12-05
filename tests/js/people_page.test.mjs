// The 人物 page: what the human and organisation analyst said of each name, its judgments drawn as chains (one
// link leading to the next), which links public information has borne out, the earlier meetings it spoke of
// the name at, and the lines shown when there is nothing. Run with `node --test`. There is no browser and no
// server here: both are stand-ins.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { all, everything, install, wearing, words } from "./fake_dom.mjs";
import { JUDGMENTS, LEFT, NO_CHANGE, PAST, PEOPLE, UNREAD } from "./people_fixture.mjs";

install();
const {
  alive, chains, lagText, linkState, nyDay, oddsCaption, pastSummary, peopleSection, signText, stateBadge, stateText,
} = await import("../../dashboard/static/js/people.js");
const { peoplePage } = await import("../../dashboard/static/js/pages.js");

const settled = async () => { for (let turn = 0; turn < 5; turn += 1) await new Promise((done) => setImmediate(done)); };
const shape = (node) => [node.judgment.key, node.next.map(shape)];
const summaryOf = (node) => words(all(node, (item) => item.tag === "summary")[0]);
const [UPA, UPB] = PEOPLE.names;
const [TUESDAY, FRIDAY] = UPA.notes;

test("judgments are set out as chains: each one under the one it follows, in the order they were given", () => {
  assert.deepEqual(chains(JUDGMENTS).map(shape), [["1", [["2", [["3", []]]], ["5", []]]], ["4", []]]);
  assert.deepEqual(chains([]), []);
  // One that is said to follow a judgment the list does not have, or one that comes after it, stands by itself:
  // the page draws no link the record does not hold, and never goes round in a circle.
  const loose = [{ key: "1", follows: "2" }, { key: "2", follows: "1" }, { key: "3", follows: "7" }];
  assert.deepEqual(chains(loose).map(shape), [["1", [["2", []]]], ["3", []]]);
});

test("where a judgment stands: seven states, each with its own words, and only one of them lit", () => {
  const states = [...JUDGMENTS, ...PAST, UPB.notes[0].judgments[0]].map(linkState);
  assert.deepEqual(states, ["happened", "pending", "pending", "cannot_be_judged", "unread", "missed", "not_reached", "none"]);
  const names = ["happened", "missed", "pending", "unread", "cannot_be_judged", "not_reached", "none"];
  assert.deepEqual(names.map(stateText), [
    "已被公开信息证实", "到期没有发生", "还在等", "到期了，台账还没读全", "无法判定，不计成绩", "前一环没发生，没有轮到", "没有判定记录"]);
  assert.equal(new Set(names.map(stateText)).size, names.length);
  assert.deepEqual(names.map((name) => stateBadge(name).attributes.class), [
    "state state-good", "state state-critical", "state state-info", "state state-warning", "state state-idle",
    "state state-idle", "state state-idle"]);
  // A status this page does not know yet is shown as it was recorded.
  assert.equal(linkState({ status: "something_new" }), "something_new");
  assert.equal(stateText("something_new"), "something_new");
  assert.equal(stateBadge("something_new").attributes.class, "state state-idle");
});

test("the public sign of a judgment is put into words from its recorded kind", () => {
  assert.deepEqual(JUDGMENTS.map(signText), [
    "证监会公告：董事或高管离任、当选或任命", "之后的新闻标题里出现 subpoena / probe", "证监会公告：持股超过 5% 的股东第一次申报 13D",
    "没有代码能去找的信号，不打分", "证监会公告：更换审计师"]);
  const filings = ["officer_change", "material_agreement", "agreement_ended", "deal_completed", "restructuring", "impairment",
    "debt_called", "bankruptcy", "cyber_incident", "delisting_notice", "auditor_change", "non_reliance", "control_change",
    "holder_vote", "insider_sale", "insider_purchase", "large_holder"];
  const said = filings.map((sign) => signText({ sign, sign_keywords: [] }));
  assert.ok(said.every((text) => text.startsWith("证监会公告：") && text.length > "证监会公告：".length));
  assert.equal(new Set(said).size, filings.length);
  assert.equal(signText({ sign: "insider_sale" }), "证监会公告：高管或董事在市场上卖出（不是按事先定好的计划）");
  assert.equal(signText({ sign: "something_new" }), "something_new");
  // A headline sign with no word on record is said to have none: the sentence is never left hanging.
  assert.equal(signText({ sign: "headline", sign_keywords: [] }), "之后的新闻标题，但记录里没有要找的词");
  assert.equal(signText({ sign: "headline" }), "之后的新闻标题，但记录里没有要找的词");
});

test("a probability says whose it is and what it is given, and a time says by when", () => {
  assert.equal(oddsCaption(JUDGMENTS[0]), "它自己判断的概率");
  assert.equal(oddsCaption(JUDGMENTS[1]), "前提是第 (1) 环发生");
  assert.equal(lagText(JUDGMENTS[1]), "15 个交易日之内，最晚 2026-12-08");
});

test("an entry's day is the day it was in New York, and a dash when it has none", () => {
  assert.deepEqual(["2026-11-13T21:30:00Z", "2026-11-14T03:30:00Z", null, "not a date"].map(nyDay),
    ["2026-11-13", "2026-11-13", "—", "—"]);
});

test("a name: when it was last spoken of, the people, and what was said of each word for word", () => {
  const section = peopleSection(PEOPLE);
  const [upa, upb] = wearing(section, "people-name");
  assert.equal(words(wearing(upa, "people-head")[0]), "UPA2026-11-17 收盘会fake/scripted回放这场会 →");
  assert.equal(all(wearing(upa, "people-head")[0], (node) => node.tag === "a")[0].attributes.href, "#replay/2026-11-17/run%2Ftue");
  assert.ok(everything(upa).includes("The finance chief is on her way out, and the board has only begun to look."));
  // The latest meeting's three headings, then the earlier meeting's two.
  assert.deepEqual(all(upa, (node) => node.tag === "h3").map(words),
    ["关键的人和机构", "可能的决定和连锁反应", "被退回的（原文）", "关键的人和机构", "可能的决定和连锁反应"]);
  assert.deepEqual(wearing(upa, "who").map(words), [
    "Dana Reed处境She has told the company she is leaving.想要什么A clean exit.受什么限制Her notice period.依据的条目[2]",
    "The board处境It has a seat to fill.想要什么A quiet handover.受什么限制The time a search takes.依据的条目[2][3]"
      + "记录里没有依据（原文）Names Whitfield, found in none of the entries it cites.",
    "Dana Reed处境She has told the company she is leaving.想要什么A clean exit.受什么限制Her notice period.依据的条目[1]",
  ]);
  assert.ok(everything(upa).includes("UPA, 'The auditor resigns': its probability, 1.2, is not above 0 and below 1."));

  assert.equal(words(wearing(upb, "people-head")[0]), "UPB2026-11-13 收盘会fake/scripted回放这场会 →");
  assert.equal(wearing(upb, "who").length, 0);
  assert.ok(words(upb).includes("这一次它没有说到具体的人或机构。"));
  assert.deepEqual(all(upb, (node) => node.tag === "h3").map(words), ["关键的人和机构", "可能的决定和连锁反应"]);
  const quiet = peopleSection({ ...PEOPLE, names: [{ ...UPB, notes: [{ ...UPB.notes[0], judgments: [] }] }] });
  assert.ok(words(quiet).includes("这一次它没有给出判断。"));
  assert.equal(wearing(quiet, "link").length, 0);
});

test("the judgments are drawn as chains, every link with its chance, its time, its sign and where it stands", () => {
  const [upa, upb] = wearing(peopleSection(PEOPLE), "people-name");
  assert.equal(wearing(upa, "chains")[0].children.length, 2);              // two chains: one from (1), one that is (4) alone
  const links = wearing(upa, "link");
  assert.deepEqual(links.map((link) => link.dataset.state),
    ["happened", "pending", "pending", "unread", "cannot_be_judged", "missed", "not_reached"]);
  assert.equal(words(links[0]), "(1)已被公开信息证实A successor is named30%它自己判断的概率10 个交易日之内，最晚 2026-12-01"
    + `公开信号证监会公告：董事或高管离任、当选或任命Sign of 1.依据（原话）Basis of 1.[2][3]判定（原文）A filing: ${LEFT}判定日 2026-11-20Brier 0.490`);
  assert.equal(words(links[1]), "(2)还在等A regulator asks about the handover40%前提是第 (1) 环发生15 个交易日之内，最晚 2026-12-08"
    + "公开信号之后的新闻标题里出现 subpoena / probeSign of 2.依据（原话）Basis of 2.[2]");
  assert.equal(words(links[2]), "(3)还在等An activist takes a stake20%前提是第 (2) 环发生20 个交易日之内，最晚 2026-12-15"
    + "公开信号证监会公告：持股超过 5% 的股东第一次申报 13DSign of 3.依据（原话）Basis of 3.[2]记录里没有依据（原文）12 is in none of the entries shown.");
  assert.equal(words(links[3]), "(5)到期了，台账还没读全The auditor is changed10%前提是第 (1) 环发生12 个交易日之内，最晚 2026-12-03"
    + `公开信号证监会公告：更换审计师Sign of 5.依据（原话）Basis of 5.[2]判定（原文）${UNREAD}`);
  assert.equal(words(links[4]), "(4)无法判定，不计成绩The search runs on past the quarter60%它自己判断的概率15 个交易日之内，最晚 2026-12-08"
    + "公开信号没有代码能去找的信号，不打分Sign of 4.依据（原话）Basis of 4.[2]判定（原文）It names no sign code can look for.");
  assert.equal(words(links[5]), "(1)到期没有发生The finance chief leaves within the month70%它自己判断的概率5 个交易日之内，最晚 2026-11-20"
    + `公开信号证监会公告：董事或高管离任、当选或任命Sign of 1.依据（原话）Basis of 1.[1]判定（原文）${NO_CHANGE}判定日 2026-11-23Brier 0.490`);

  // Only a link public information has borne out is lit, and only the way on from such a link is open.
  assert.deepEqual(wearing(upa, "lit").map((link) => words(link).slice(0, 11)), ["(1)已被公开信息证实"]);
  const arrows = wearing(upa, "chain-arrow");
  assert.deepEqual(arrows.map(words), ["若发生→", "若发生→", "若发生→", "若发生→"]);
  assert.deepEqual(arrows.map((arrow) => String(arrow.attributes.class).split(" ").includes("open")), [true, false, true, false]);

  // A judgment with no row of its own is said to have none, and is not lit.
  const [alone] = wearing(upb, "link");
  assert.equal(alone.dataset.state, "none");
  assert.ok(words(alone).startsWith("(1)没有判定记录A director is elected30%它自己判断的概率"));
  assert.equal(wearing(upb, "lit").length + wearing(upb, "chain-arrow").length, 0);
});

test("the entries it was shown are folded away, each under its number, and their words stay words", () => {
  const [upa] = wearing(peopleSection(PEOPLE), "people-name");
  const [shown, before] = wearing(upa, "people-shown");
  assert.equal(shown.tag, "details");
  assert.equal("open" in shown.attributes, false);
  assert.equal(summaryOf(shown), "给它看的条目（4 条，其中 1 条是这一次新看到的）");
  assert.deepEqual(all(shown, (node) => node.tag === "li").map(words), [
    "[1]新2026-11-17公告SEC filing (8-K)8-K: Other Events",
    `[2]2026-11-13公告SEC filing (8-K)${LEFT}`,
    "[3]2026-11-13新闻WireUPA board names search committee for new CFO",
    "[4]—新闻UPA is sued over <b>pay</b>",
  ]);
  assert.equal(all(shown, (node) => node.tag === "b").length, 0);            // a headline's markup is never made into markup
  // The earlier meeting has its own entries under its own numbers: its [1] is not the latest meeting's [1].
  assert.deepEqual(all(before, (node) => node.tag === "li").map(words), [`[1]新2026-11-13公告SEC filing (8-K)${LEFT}`]);
});

test("an earlier meeting stays open while a link of it is borne out or still waited on, and is folded once it is over", () => {
  assert.deepEqual([TUESDAY, FRIDAY, UPB.notes[0], { judgments: [] }].map(alive), [true, false, false, false]);
  assert.deepEqual([[JUDGMENTS[0]], [JUDGMENTS[1]], [JUDGMENTS[4]], [JUDGMENTS[3]], PAST].map((judgments) => alive({ judgments })),
    [true, true, true, false, false]);
  assert.equal(pastSummary(FRIDAY), "2026-11-13 收盘会：判断 2 条");
  assert.equal(pastSummary({ ...TUESDAY, session_date: "2026-11-10" }), "2026-11-10 收盘会：判断 5 条，1 条已被证实，3 条还在等");
  assert.equal(pastSummary({ session_date: "2026-11-09", judgments: [JUDGMENTS[1]] }), "2026-11-09 收盘会：判断 1 条，1 条还在等");

  const [upa, upb] = wearing(peopleSection(PEOPLE), "people-name");
  const [past] = wearing(upa, "people-past");
  assert.equal(past.tag, "details");
  assert.equal("open" in past.attributes, false);
  assert.equal(summaryOf(past), "2026-11-13 收盘会：判断 2 条");
  assert.ok(everything(past).includes("She may be gone before the month is out."));
  assert.equal(all(past, (node) => node.tag === "a")[0].attributes.href, "#replay/2026-11-13/run%2Ffri");
  assert.deepEqual(wearing(past, "link").map((link) => link.dataset.state), ["missed", "not_reached"]);
  // The server sent two of the four meetings it was spoken of at, and the page says so.
  assert.ok(words(upa).includes("更早还有 2 场收盘会说过这只股票，这里不再列出，在回放里可以看到。"));
  assert.equal(wearing(upb, "people-past").length, 0);
  assert.equal(words(upb).includes("更早还有"), false);

  // Friday's meeting with a link borne out: it is drawn open, lit, under the latest.
  const lit = { ...FRIDAY, judgments: [JUDGMENTS[0], JUDGMENTS[3]] };
  const [again] = wearing(peopleSection({ ...PEOPLE, names: [{ ...UPA, notes: [TUESDAY, lit], notes_total: 2 }] }), "people-past");
  assert.equal("open" in again.attributes, true);
  assert.equal(summaryOf(again), "2026-11-13 收盘会：判断 2 条，1 条已被证实");
  assert.equal(wearing(again, "lit").length, 1);
});

test("the head of the page counts what is on record, and says what a probability here is", () => {
  const section = peopleSection(PEOPLE);
  assert.equal(all(section, (node) => node.tag === "h2")[0].textContent, "人物和连锁反应");
  assert.deepEqual(wearing(section, "tile").map(words), [
    "它发过言的收盘会5只在台账里有新的、有分量的信息时发言", "判断7还在等 3 条，其中 1 条到期了但台账还没读全", "已判定2发生 1 条，没发生 1 条",
    "Brier 分数0.490越低越准：全对是 0，一律说 50% 是 0.25", "不计成绩2无法判定 1 条，没轮到 1 条",
  ]);
  assert.ok(words(section).includes("概率是它自己的判断，没有人量过"));
  assert.ok(words(section).includes("最后一天过去 30 天"));
  const early = peopleSection({ ...PEOPLE, tally: { ...PEOPLE.tally, scored: 0, happened: 0, brier: null, unread: 0 } });
  assert.deepEqual(wearing(early, "tile").map(words).slice(1, 4), [
    "判断7还在等 3 条", "已判定0发生 0 条，没发生 0 条", "Brier 分数—越低越准：全对是 0，一律说 50% 是 0.25"]);
});

test("with nothing on record, each group says why in one line", () => {
  const none = { meetings: 0, tally: null, give_up_days: 30, names: [] };
  assert.equal(words(wearing(peopleSection({ arm: "fake/a", ...none }), "empty")[0]), "这一组没有这个席位。只有会议室一组有。");
  const waiting = peopleSection({ arm: "desk/fake/a", ...none });
  assert.equal(words(wearing(waiting, "empty")[0]), "这个席位还没有发过言。它在收盘会上发言，而且只在台账里有它没见过的、有分量的新信息时。");
  assert.equal(wearing(waiting, "tile").length + wearing(waiting, "people-name").length, 0);
});

test("the 人物 page has its tab, reads what the seat said, and reads it again on every refresh", async () => {
  const asked = [];
  let answer = PEOPLE;
  globalThis.fetch = async (address) => {
    asked.push(address);
    return { ok: true, status: 200, json: async () => answer };
  };
  const page = peoplePage({ arm: "desk/fake/a" });
  await settled();
  assert.deepEqual(asked, ["/api/people?arm=desk%2Ffake%2Fa"]);
  assert.equal(wearing(page.node, "people-name").length, 2);
  answer = { ...PEOPLE, names: PEOPLE.names.slice(0, 1) };
  await page.refresh();
  assert.equal(asked.length, 2);
  assert.equal(wearing(page.node, "people-name").length, 1);
  // The frame of the page cannot be loaded here; its list of tabs is read as written.
  const frame = readFileSync(new URL("../../dashboard/static/js/app.js", import.meta.url), "utf8");
  assert.match(frame, /\["book", t\("持仓和订单"\), bookPage\], \["people", t\("人物"\), peoplePage\]/);
});
