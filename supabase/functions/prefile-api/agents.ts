// Route, Consistency, Limitation and Report: a port of ibc/agents.py and ibc/rules.py. Same rules, same plain-words messages.
// RULES are DEMO values, not verified by a real advocate. Checkpoint 1 is always approved here (the API runs this only after Check 1).
// shortcut: Report uses the agents' results as they are; the Python Report re-runs them in the same process, which can never differ. Upgrade if results ever come from storage.
import { plain } from "./reports.ts"; // reports.ts only imports a type from here, so there is no import cycle
export type Doc = Record<string, string | number>;
export type Case = { docs: Record<string, Doc>; acknowledgements?: { doc: string; date: string; quote: string }[]; sends?: Record<string, string[]> };
export const RULES = { last_verified: "2026-12-14", R1: 10_000_000, years: 3,
  bench: { Ahmedabad: "Ahmedabad Bench", Mumbai: "Mumbai Bench", Delhi: "New Delhi Bench" } as Record<string, string> };
const STALE_DAYS = 90, SOON_DAYS = 90;
export const ANNEXURES: Record<string, [string, string]> = {
  "loan-agreement": ["Loan agreement", "R6"], "account-statement": ["Account statement", "R6"], "recall-notice": ["Recall notice", "R6"],
  "iu-record": ["Information utility record", "R6, R3"], "rp-consent": ["Form 2 consent (resolution professional)", "R6, R4"],
  "fee-receipt": ["Fee receipt (Rs 25,000)", "R6, R7"], "authority-letter": ["Authority letter for signatory", "R6"],
};
const R9: Record<string, [number, string, boolean, string | null]> = {
  bank: [7, "Financial Creditor", true, "financial"], nbfc: [7, "Financial Creditor", true, "financial"], arc: [7, "Financial Creditor", true, "financial"],
  supplier: [9, "Operational Creditor", false, "operational"], employee: [9, "Operational Creditor", false, "operational"], debtor: [10, "Corporate Applicant", false, null],
};
const FILING = "filing-details", LIMIT_SKIP = ["fee-receipt", "authority-letter", "rp-consent"];

export type Check = { n: number; name: string; status: string; found: string; rule: string; source: string; defect: string | null; key: string | null; fix: string | null; fix_by: string };
export type Defect = { level: string; rule: string; defect: string; source: string; key: string; fix: string; fix_by: string; agent: string; agents?: string[] };
export type Result = { agent: string; verdict: string; blockers: number; warnings: number; checks: Check[]; defects: Defect[]; headline: string; [k: string]: any };

export function inr(n: number | string) {
  const s = String(Math.trunc(Number(n)));
  if (s.length <= 3) return "Rs " + s;
  let head = s.slice(0, -3); const tail = s.slice(-3), parts: string[] = [];
  while (head.length > 2) { parts.unshift(head.slice(-2)); head = head.slice(0, -2); }
  return "Rs " + [...(head ? [head] : []), ...parts, tail].join(",");
}
const sortVals = (a: (string | number)[]) => [...new Set(a)].sort((x, y) => typeof x === "number" && typeof y === "number" ? x - y : String(x) < String(y) ? -1 : String(x) > String(y) ? 1 : 0);
const mostCommon = (a: (string | number)[]) => { const c = new Map<string | number, number>(); a.forEach((v) => c.set(v, (c.get(v) || 0) + 1)); let best = a[0]; for (const [v, n] of c) if (n > c.get(best)!) best = v; return best; };
export const stated = (c: Case, fields: string[], skip: string[] = []): [string, string | number][] =>
  Object.entries(c.docs).filter(([d]) => !skip.includes(d)).flatMap(([d, v]) => fields.filter((f) => v[f] !== undefined && v[f] !== null && v[f] !== "").map((f) => [d, v[f]] as [string, string | number]));
const check = (n: number, name: string, status: string, found: string, rule: string, source: string, defect: string | null = null, key: string | null = null, fix: string | null = null, fix_by = "intake"): Check =>
  ({ n, name, status, found, rule, source, defect, key, fix, fix_by });
function finish(agent: string, c: Case, checks: Check[], verdict: string, headline?: string, extra: object = {}): Result {
  const defects: Defect[] = checks.filter((k) => k.defect).map((k) => ({ level: k.status === "WARNING" ? "WARNING" : "BLOCKER", rule: k.rule, defect: k.defect!, source: k.source, key: k.key!, fix: k.fix!, fix_by: k.fix_by, agent }));
  const b = defects.filter((d) => d.level === "BLOCKER").length;
  return { agent, verdict, blockers: b, warnings: defects.length - b, checks, defects, headline: headline || defects[0]?.defect || "No Blockers or Warnings.", read: Object.keys(c.docs).sort(), ...extra };
}
const verdictOf = (checks: Check[], ok: string) => checks.some((c) => c.status === "BLOCKER") ? "BLOCKED" : checks.some((c) => c.status === "UNKNOWN") ? "BLOCKED (UNKNOWN)" : ok;

function one(c: Case, field: string, n: number, name: string): [string | number | null, string, Check | null] {
  const vals = stated(c, [field]), distinct = sortVals(vals.map(([, v]) => v)), src = vals.map(([d]) => d).join(", ");
  if (distinct.length === 1) return [distinct[0], src, null];
  const why = !distinct.length ? "not found in any document" : "the documents disagree: " + distinct.join(" vs ");
  return [null, src || "not found", check(n, name, "UNKNOWN", why, "R9", src || "not found")];
}
// 'Ahmedabad' and 'Ahmedabad Bench' name the same bench; capital letters and extra spaces do not matter
const nb = (s: string) => s.toLowerCase().split(/\s+/).filter(Boolean).join(" ").replace(/\s*bench$/, "");
export function benchCheck(c: Case, n = 5): Check {
  const cities = sortVals(stated(c, ["registered_office_city"]).map(([, v]) => v)) as string[];
  const src = stated(c, ["registered_office_city"]).map(([d]) => d).join(", ") || "not found";
  const unk = (why: string) => check(n, "Bench", "UNKNOWN", why, "R5", src, `We cannot tell which bench applies: ${why}.`, "R5", "Add a document that states the company's registered office city and the bench the Bank will file before.");
  if (cities.length !== 1) return unk(!cities.length ? "we could not find the company's registered office city" : "the documents give different registered office cities (" + cities.join(", ") + ")");
  const city = cities[0], right = RULES.bench[city];
  if (!right) return unk(`the registered office city ${city} is not on the bench list, and the nearest bench is never used`);
  const named = sortVals(stated(c, ["bench_named"]).map(([, v]) => v)) as string[];
  if (new Set(named.map(nb)).size !== 1) return unk(!named.length ? "no document says which bench the Bank will file before" : "the documents name different benches (" + named.join(", ") + ")");
  if (nb(named[0]) !== nb(right)) return check(n, "Bench", "BLOCKER", `Registered office ${city}, so ${right}; the Bank names ${named[0]}.`, "R5", src + ", " + stated(c, ["bench_named"]).map(([d]) => d).join(", "),
    `The Bank names the ${named[0]}, but the company's registered office is in ${city}, so the case belongs to the ${right}.`, "R5", `Change the bench in the filing to the ${right}.`);
  return check(n, "Bench", "PASS", `Registered office ${city}; ${right} is correct and the Bank named it.`, "R5", src);
}
export function amountCheck(c: Case, n = 4): Check {
  const amts = stated(c, ["amount_owed"]).map(([d, v]) => [d, Number(v)] as [string, number]), mn = RULES.R1, src = amts.map(([d]) => d).join(", ") || "not found";
  if (!amts.length) return check(n, "Minimum amount", "UNKNOWN", "no Amount in Default found", "R1", src, "We could not check the minimum amount because no document states the amount owed.", "R1", "Add a document that states the amount owed.");
  const above = amts.map(([, v]) => v >= mn), listing = amts.map(([d, v]) => `${inr(v)} (${d})`).join("; ");
  if (above.every(Boolean)) return check(n, "Minimum amount", "PASS", `Every amount owed is at or above ${inr(mn)}: ${listing}.`, "R1", src);
  if (!above.some(Boolean)) return check(n, "Minimum amount", "BLOCKER", `Every amount owed is below ${inr(mn)}: ${listing}.`, "R1", src,
    `The amount owed is below the ${inr(mn)} minimum for a Section 7 case (${listing}).`, "R1", "Paperwork cannot fix this. An Advocate must decide whether to go ahead.", "advocate");
  return check(n, "Minimum amount", "UNKNOWN", `Amounts fall on both sides of ${inr(mn)}: ${listing}.`, "R1", src,
    `The documents give different amounts owed, some above and some below the ${inr(mn)} minimum (${listing}).`, "R1", "The Bank must confirm the one amount owed.");
}
function routeSection(c: Case): [number | null, string | null, Check[]] {
  const [who, wsrc, c1] = one(c, "lender_type", 1, "Who is filing"), [kind, ksrc, c2] = one(c, "debt_kind", 2, "Kind of debt");
  const checks = [c1 || check(1, "Who is filing", "PASS", `${who} (the filer lends or supplies).`, "R9", wsrc), c2 || check(2, "Kind of debt", "PASS", `${kind} debt.`, "R9", ksrc)];
  if (c1 || c2) return [null, null, [...checks, check(3, "Route and rules loaded", "UNKNOWN", "Route cannot be decided; no guess was made.", "R9", "rules file",
    "We could not tell who is filing or what kind of debt this is, so we cannot say which section applies", "R9", "Add a document that says who is lending or supplying and what kind of debt it is.")]];
  const row = R9[who as string];
  if (!row || (row[3] && row[3] !== kind)) return [null, null, [...checks, check(3, "Route and rules loaded", "UNKNOWN", `${who} with a ${kind} debt matches no R9 row.`, "R9", "rules file",
    `The filer (${who}) and the kind of debt (${kind}) do not fit any filing route`, "R9", "An Advocate must decide the route.")]];
  const [sec, creditor, loaded] = row;
  if (!loaded) return [sec, creditor, [...checks, check(3, "Route and rules loaded", "BLOCKER", `R9 gives Section ${sec} (${creditor}); rules loaded: No.`, "R9", "rules file",
    `This is a Section ${sec} case (${creditor}). PreFile only checks Section 7 cases`, "R9", "An Advocate must decide how to proceed.", "advocate")]];
  return [sec, creditor, [...checks, check(3, "Route and rules loaded", "PASS", `R9 gives Section ${sec} (${creditor}); rules loaded: Yes.`, "R9", "rules file")]];
}
export function route(c: Case): Result {
  const [sec, creditor, checks] = routeSection(c);
  const v = sec && sec !== 7 ? "NOT ELIGIBLE" : verdictOf(checks, "PASSED"), keys = Object.keys(c.docs).sort();
  const sends = v === "PASSED" ? { consistency: keys, limitation: keys.filter((k) => !LIMIT_SKIP.includes(k)) } : {};
  return finish("ibc-route", c, checks, v, v === "PASSED" ? `Section 7 case (${creditor}). Files passed to Consistency and Limitation.` : undefined, { section: sec, creditor, sends });
}
export function consistency(c: Case): Result {
  const compare = (n: number, name: string, vals: [string, string | number][], fmt: (v: any) => string, label: string, same: (v: any) => any = (v) => v): Check => {
    const src = vals.map(([d]) => d).join(", ") || "not found";
    if (!vals.length) return check(n, name, "UNKNOWN", `${label} not found in any document`, "R8", src, `We could not find the ${label} in any document.`, `R8:${name}`, "Add a document that states it.");
    const group = mostCommon(vals.map(([, v]) => same(v))), top = mostCommon(vals.filter(([, v]) => same(v) === group).map(([, v]) => v));
    const bad = sortVals(vals.filter(([, v]) => same(v) !== group).map(([, v]) => v));
    if (!bad.length) return check(n, name, "PASS", `${fmt(top)} in every document that states it.`, "R8", src);
    const odd = vals.filter(([, v]) => same(v) !== group).map(([d]) => d).join(", ");
    return check(n, name, "BLOCKER", vals.map(([d, v]) => `${d}: ${fmt(v)}`).join("; "), "R8", src,
      `The ${label} is not the same in every document: ${fmt(bad[0])} in ${odd}, but ${fmt(top)} in the others.`, `R8:${name}`, `Correct ${odd} to ${fmt(top)}, or the Bank confirms which is right.`);
  };
  const checks = [compare(1, "Debtor name", stated(c, ["debtor_name"]), String, "company name", (v) => String(v).toLowerCase().split(/\s+/).filter(Boolean).join(" ")),
    compare(2, "Amount in Default", stated(c, ["amount_owed"]), inr, "amount owed")];
  const fnp = stated(c, ["first_missed_instalment", "date_of_default"], [FILING]), filedDate = c.docs[FILING]?.date_of_default, filed: [string, string | number][] = filedDate ? [[FILING, filedDate]] : [];
  const k = compare(3, "Date of Default", [...fnp, ...filed], String, "Date of Default");
  if (k.status === "BLOCKER" && filed.length) {
    const f = filed[0][1], has = (field: string) => stated(c, [field]).some(([, v]) => v === f);
    const which = has("npa_date") ? "the NPA date" : has("due_since") ? "the recall notice due date" : null;
    if (which && fnp.length) { const first = fnp.map(([, v]) => String(v)).sort()[0]; k.defect = `The filing gives ${f} as the Date of Default, but that is ${which}. The first missed payment was ${first}.`; k.fix = `State the Date of Default as ${first} in ${FILING}.`; }
  }
  checks.push(k, amountCheck(c, 4), benchCheck(c, 5));
  return finish("ibc-consistency", c, checks, verdictOf(checks, "CONSISTENT"));
}
const iso = (d: Date) => d.toISOString().slice(0, 10), utc = (s: string) => { const [y, m, d] = s.split("-").map(Number); return Date.UTC(y, m - 1, d); };
function addYears(s: string, years: number): [string, boolean] {
  const [y, m, d] = s.split("-").map(Number), ny = y + years, leapYear = (ny % 4 === 0 && ny % 100 !== 0) || ny % 400 === 0, leap = m === 2 && d === 29 && !leapYear;
  return [iso(new Date(Date.UTC(ny, m - 1, leap ? 28 : d))), leap];
}
const daysTo = (last: string, today: string) => Math.round((utc(last) - utc(today)) / 86400000);
const statusOf = (last: string, today: string): [number, string] => { const d = daysTo(last, today); return [d, d < 0 ? "EXPIRED" : d <= SOON_DAYS ? "EXPIRING SOON" : "WITHIN TIME"]; };
export function limitation(c: Case, today: string): Result {
  const years = RULES.years, acks = (c.acknowledgements || []).map((a) => a.date).sort(), dated = stated(c, ["first_missed_instalment", "date_of_default"], [FILING]);
  const cands = sortVals(dated.map(([, v]) => v)) as string[], src = dated.map(([d]) => d).join(", ") || "not found", unknown = cands.length !== 1;
  const c1 = unknown ? check(1, "Date of Default", "UNKNOWN", !cands.length ? "no first non-payment date found" : "documents give different first non-payment dates: " + cands.join(", "), "R2", src,
    "We could not tell which date the time limit starts from", "R2:date", "State one first non-payment date in a document.") : check(1, "Date of Default", "PASS", `${cands[0]}, the first non-payment date.`, "R2", src);
  const warns: string[] = [], ends = new Map<string, string>();
  for (let start of cands) {
    let [end, leap] = addYears(start, years);
    if (leap) warns.push("The start date is 29 February, so the day before was used to count the time limit. An Advocate should confirm.");
    for (const a of acks) if (start <= a && a < end) { start = a; end = addYears(a, years)[0]; }
    ends.set(start, end);
  }
  const last = ends.size ? [...ends.values()].sort()[0] : null, working = [...ends].map(([s, e]) => `${s} + ${years} years = ${e}`).join("; ") || "no date to count from";
  const c2 = ends.size ? check(2, "Limitation period (R2)", "PASS", `${years} years. ${working}.`, "R2", "rules file") : check(2, "Limitation period (R2)", "NOT CHECKED", working, "R2", "rules file");
  if (warns.length) Object.assign(c2, { status: "WARNING", defect: warns[0], key: "R2:leap" });
  const c3 = check(3, "Acknowledgement", "PASS", !acks.length ? "no acknowledgement found" : "acknowledgement(s) dated " + acks.join(", ") + " considered", "R2", "all documents");
  let v: string, c4: Check;
  if (!ends.size || !last) { v = "BLOCKED (UNKNOWN)"; c4 = check(4, "Result against today's date", "UNKNOWN", "nothing to count from", "R2", "rules file"); }
  else {
    const [days, st] = statusOf(last, today), outcomes = new Set([...ends.values()].map((e) => statusOf(e, today)[1]));
    v = outcomes.size === 1 && outcomes.has("EXPIRED") ? "EXPIRED" : unknown ? "BLOCKED (UNKNOWN)" : st;
    c4 = check(4, "Result against today's date", v === "EXPIRED" ? "BLOCKER" : v === "EXPIRING SOON" ? "WARNING" : unknown ? "UNKNOWN" : "PASS",
      `Date used: ${today}. Last day ${last}: ` + (days < 0 ? `${-days} days past` : `${days} days left`) + `. ${v}.`, "R2", "rules file; account statement",
      v === "EXPIRED" ? `The time limit for filing has passed. The last day was ${last} and today is ${today}. No written acknowledgement of the debt was found.` : v === "EXPIRING SOON" ? `The time limit for filing ends soon: the last day is ${last}, ${days} days left.` : null,
      v === "EXPIRED" || v === "EXPIRING SOON" ? "R2" : null, v === "EXPIRED" ? "Paperwork cannot fix this. An Advocate must decide whether to go ahead." : null, "advocate");
  }
  return finish("ibc-limitation", c, [c1, c2, c3, c4], v, undefined, { last_day: last });
}
export const notChecked = (agent: string, c: Case, r: Result) => finish(agent, c, [], "NOT CHECKED", `Route says the case cannot go under Section 7 yet (${r.verdict}), so no documents were passed on.`);

// extra = problems found outside the agents (for example a file whose text could not be read)
export function report(c: Case, res: { route: Result; consistency: Result; limitation: Result }, today: string, extra: Defect[] = [], explanation: string | null = null): Result {
  const own: Defect[] = [...extra], age = -daysTo(RULES.last_verified, today);
  if (age > STALE_DAYS) own.push({ level: "BLOCKER", rule: "Rules File", key: "rules-stale", source: "rules.md", agent: "ibc-report", fix_by: "advocate", defect: `Rules File last verified ${age} days ago (more than ${STALE_DAYS})`, fix: "An Advocate must re-verify the rules." });
  own.push({ level: "WARNING", rule: "Rules File", key: "rules-demo", source: "rules.md", agent: "ibc-report", fix_by: "advocate", defect: "Rules File holds DEMO values, not verified by a real advocate", fix: "Replace before real use." });
  const annex: { item: string; rule: string; status: string; document: string }[] = [];
  if (res.route.section === 7) for (const [k, [label, rule]] of Object.entries(ANNEXURES)) {
    const ok = k in c.docs; annex.push({ item: label, rule, status: ok ? "Present" : "MISSING", document: ok ? k : "not found" });
    if (!ok) own.push({ level: "BLOCKER", rule: rule === "R6" ? "R6" : rule.split(", ").pop()!, key: `annex:${k}`, agent: "ibc-report", fix_by: "intake", source: "not found", defect: `${label} missing`, fix: `Upload the ${label}.` });
  }
  const merged = new Map<string, Defect>();
  for (const d of [...Object.values(res).flatMap((r) => r.defects), ...own]) { const e = merged.get(d.key) || merged.set(d.key, { ...d, agents: [] }).get(d.key)!; if (!e.agents!.includes(d.agent)) e.agents!.push(d.agent); }
  const items = [...merged.values()];
  for (const e of items) if (e.level === "BLOCKER" && !e.agents!.includes("ibc-report")) e.agents!.push("ibc-report");
  const blockers = items.filter((e) => e.level === "BLOCKER"), warnings = items.filter((e) => e.level === "WARNING"), v = blockers.length ? "CANNOT BE FILED" : "CAN BE FILED";
  const one = (f: string) => [...new Set(stated(c, [f]).map(([, x]) => x))][0] ?? "not found";
  const pkg = blockers.length ? null : ["# Filing Package (Section 7 application summary)", "", "DRAFT - NOT FILED", "", `Drafted ${today}.`, "", `- Financial Creditor (lender): ${one("lender_name")}`, `- Corporate Debtor: ${one("debtor_name")}`,
    `- Amount in Default: ${one("amount_owed") === "not found" ? "not found" : inr(one("amount_owed"))}`, `- Date of Default: ${one("first_missed_instalment")}`, `- Bench: ${one("bench_named")}`, `- Limitation: last day to file ${res.limitation.last_day}`, "", "## Annexure index",
    ...annex.map((a) => `- ${a.item}: ${a.document}`)].join("\n");
  return { agent: "ibc-report", verdict: v, blockers: blockers.length, warnings: warnings.length, annexures: annex, merged: items, today, explanation, read: Object.keys(c.docs).sort(), defects: [], checks: [],
    headline: `${v}: ${blockers.length} distinct Blockers and ${warnings.length} Warnings.` + (blockers.length ? "" : " Filing Package drafted. People still decide and file."), filing_package: pkg };
}

// Route decides first. Only a PASSED Route passes the documents on. read(agent, case) adds that agent's verified facts just before it runs.
export async function runAgents(c: Case, today: string, read: (agent: string, c: Case) => Promise<void>, explain?: (verdict: string, facts: string) => Promise<string | null>, extra: Defect[] = []) {
  await read("route", c);
  const r = route(c); c.sends = r.sends;
  let cons: Result, lim: Result;
  if (r.verdict === "PASSED") { await read("consistency", c); cons = consistency(c); await read("limitation", c); lim = limitation(c, today); }
  else [cons, lim] = [notChecked("ibc-consistency", c, r), notChecked("ibc-limitation", c, r)];
  const res = { route: r, consistency: cons, limitation: lim }, draft = report(c, res, today, extra);
  const facts = `Section 7 filing check. ${draft.verdict}.\n` + draft.merged.map((e: Defect) => `${e.level} ${e.rule}: ${plain(e.defect)}`).join("\n");
  let text: string | null = null;
  if (explain) try { // the wording may be AI's; every number in it must already be in the findings, else it is dropped
    const t = await explain(draft.verdict, facts), nums = (x: string) => new Set(x.match(/\d[\d,.\-]*\d|\d/g) || []);
    text = t && [...nums(t)].every((n) => nums(facts + today).has(n)) ? t : null;
  } catch { text = null; }
  return { ...res, report: { ...draft, explanation: text } };
}
