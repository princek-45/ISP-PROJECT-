import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { consistency, inr, runAgents } from "../functions/prefile-api/agents.ts";
import { geminiPost, makeReader, verify } from "../functions/prefile-api/reader.ts";
import { analyzePages } from "../functions/prefile-api/pipeline.ts";
import { customerLines, problemsOf } from "../functions/prefile-api/reports.ts";

// parity.json was produced by the Python agents (ibc/pipeline.py) on ibc/cases/*.json; the TypeScript port must give the same answers.
const scenarios = JSON.parse(readFileSync(new URL("./parity.json", import.meta.url), "utf8"));
for (const s of scenarios) test("same answers as the Python agents: " + s.name, async () => {
  const res = await runAgents(structuredClone(s.case), s.today, async () => {});
  assert.deepEqual({ route: res.route.verdict, consistency: res.consistency.verdict, limitation: res.limitation.verdict, report: res.report.verdict }, s.expect.verdicts);
  assert.deepEqual(Object.fromEntries(Object.entries({ route: res.route, consistency: res.consistency, limitation: res.limitation, report: res.report }).map(([k, r]: any) => [k, [r.blockers, r.warnings]])), s.expect.counts);
  const key = (x: any) => JSON.stringify(x), got = res.report.merged.map((e: any) => [e.level, e.key, e.defect, e.fix, [...e.agents].sort()]);
  assert.deepEqual(got.map(key).sort(), s.expect.merged.map(key).sort());
  assert.equal(res.report.filing_package, s.expect.package);
});

test("amounts are written the Indian way", () => { assert.equal(inr(418500000), "Rs 41,85,00,000"); assert.equal(inr(25000), "Rs 25,000"); assert.equal(inr(999), "Rs 999"); });
test("names ignore capital letters and extra spaces, but a spelling difference is flagged", () => {
  const docs: any = { a: { debtor_name: "Moonrise Exports Pvt Ltd" }, b: { debtor_name: "MOONRISE  EXPORTS  PVT LTD" } };
  assert.equal(consistency({ docs }).checks[0].status, "PASS");
  docs.c = { debtor_name: "Moonrise Export Pvt Ltd" };
  const k = consistency({ docs }).checks[0];
  assert.equal(k.status, "BLOCKER"); assert.match(k.defect!, /Moonrise Export Pvt Ltd/);
});

const pages = { "recall notice.pdf": ["Amount due since 15 August 2026: Rs. 41,85,00,000", "Corporate Debtor: Asterion Fabrication Private Limited"] };
const fact = (o: any) => ({ field: "amount_owed", value: "418500000", document: "recall notice.pdf", page: 1, quote: "Amount due since 15 August 2026: Rs. 41,85,00,000", ...o });
test("a fact is kept only when its quote is on the page and supports the value", () => {
  assert.ok(verify("consistency", fact({}), pages));
  assert.ok(verify("consistency", fact({ value: "41,85,00,000" }), pages)); // commas in the value are dropped
  assert.ok(!verify("consistency", fact({ page: 2 }), pages), "quote is not on page 2");
  assert.ok(!verify("consistency", fact({ quote: "Amount due: Rs. 41,85,00,000" }), pages), "quote is not word for word");
  assert.ok(!verify("consistency", fact({ value: "418500001" }), pages), "value is not in the quote");
  assert.ok(!verify("consistency", fact({ quote: "Rs. 41,85,00,000", }), pages), "quote must say it is owed, not just a number");
  assert.ok(!verify("consistency", fact({ field: "date_of_default", value: "2026-08-15" }), pages), "a date needs the word default or similar");
  assert.ok(!verify("route", fact({ field: "lender_type", value: "constructor" }), pages), "not a lender type");
});
test("the reader asks once more when a core field is missing, and drops facts that fail the check", async () => {
  let calls = 0;
  const propose = async () => (++calls === 1 ? [fact({ quote: "made up quote" })] : [fact({})]);
  const c: any = { docs: { "recall-notice": {} } }, log: any = {};
  await makeReader(pages, propose, () => "recall-notice", [], log)("consistency", c);
  assert.equal(calls, 2); assert.equal(c.docs["recall-notice"].amount_owed, 418500000); assert.deepEqual(log.consistency, { kept: 1, dropped: 1 });
});

const reply = (facts: any[]) => async () => new Response(JSON.stringify({ candidates: [{ content: { parts: [{ text: JSON.stringify({ facts }) }] } }] }), { status: 200 });
const docs = [{ doc_type: "loan", file_name: "loan agreement.pdf" }, { doc_type: "recall", file_name: "recall notice.pdf" }];
test("without a Gemini key the agents refuse to run instead of guessing", async () => { await assert.rejects(analyzePages(pages, docs, [], undefined), /GEMINI_API_KEY/); });
test("the hosted result keeps the shape the API and database expect", async () => {
  const p = { "loan agreement.pdf": ["Lender: Meridian Crest Bank grants a term loan facility."], "recall notice.pdf": pages["recall notice.pdf"] };
  const route = [{ field: "lender_type", value: "bank", document: "loan agreement.pdf", page: 1, quote: "Lender: Meridian Crest Bank grants a term loan facility." },
    { field: "debt_kind", value: "financial", document: "loan agreement.pdf", page: 1, quote: "Lender: Meridian Crest Bank grants a term loan facility." }];
  const out = await analyzePages(p, docs, ["scan.png"], "fake-key", "2026-12-20", reply(route) as typeof fetch);
  assert.ok(["READY", "WARNING", "BLOCKER"].includes(out.results.overall));
  assert.deepEqual(out.results.agents.map((a: any) => a.agent), ["Intake", "Routing (Eligibility)", "Consistency", "Limitation", "Report"]);
  assert.equal(out.results.agents[1].result, "READY");
  assert.equal(out.results.overall, "BLOCKER"); // a scanned file, missing documents and unstated facts all stop the case
  assert.ok(out.facts.some((f: any) => f.field === "lender_type" && f.status === "verified" && f.quote));
  assert.ok(out.facts.every((f: any) => f.status !== "verified" || (f.source_doc && f.page && f.quote && f.value)));
  assert.ok(out.problems.every((x: any) => ["BLOCKER", "WARNING"].includes(x.severity) && x.what));
  assert.ok(out.problems.some((x: any) => /scan\.png/.test(x.what)));
  assert.match(out.results.reader, /Gemini/);
  const report = out.results.agents[4]; // the staff portal rows are in plain words, not counts and reader statistics
  assert.doesNotMatch(report.reason, /distinct Blockers/); assert.match(report.reason, /^CANNOT BE FILED\. /); assert.doesNotMatch(report.status, /kept|dropped|\d+\/\d+/i);
});
test("the customer report lists only why and what to do, in plain words", () => {
  const items: any = [{ level: "BLOCKER", defect: "Bank names Mumbai in recall-notice", fix: "Correct recall-notice", fix_by: "intake" }, { level: "WARNING", defect: "demo", fix: "", fix_by: "advocate" }];
  const text = customerLines("PF-00001", { state: "stopped", problems: problemsOf(items), reupload: ["Recall notice"] }, "2026-12-20").map((l) => l[1]).join("\n");
  assert.match(text, /recall notice/); assert.doesNotMatch(text, /recall-notice|demo|R8|Consistency/); assert.match(text, /Upload these files again: Recall notice/);
  assert.match(customerLines("x", { state: "ready", files: ["a.pdf"] }, "d").map((l) => l[1]).join("\n"), /Ready to file[\s\S]*final decision/);
});

test("a bench named without the word Bench is the same bench; a real difference is still flagged", () => {
  const docs: any = { a: { registered_office_city: "Ahmedabad", bench_named: "Ahmedabad" }, b: { bench_named: "AHMEDABAD  Bench" } };
  assert.equal(consistency({ docs }).checks[4].status, "PASS");
  docs.b.bench_named = "Mumbai Bench"; assert.equal(consistency({ docs }).checks[4].status, "UNKNOWN");
  docs.a.bench_named = docs.b.bench_named = "Mumbai"; assert.equal(consistency({ docs }).checks[4].status, "BLOCKER");
});

test("the order the documents come out of the database does not change which one is flagged", async () => {
  const p = { "nesl record.pdf": ["Lender: Meridian Bank grants a term loan facility.\nDate of default: 13 November 2026"], "account statement.pdf": ["Date of default: 15 August 2026"] };
  const f = (field: string, value: string, document: string, quote: string) => ({ field, value, document, page: 1, quote });
  const facts = [f("lender_type", "bank", "nesl record.pdf", "Lender: Meridian Bank grants a term loan facility."), f("debt_kind", "financial", "nesl record.pdf", "Lender: Meridian Bank grants a term loan facility."),
    f("date_of_default", "2026-11-13", "nesl record.pdf", "Date of default: 13 November 2026"), f("date_of_default", "2026-08-15", "account statement.pdf", "Date of default: 15 August 2026")];
  const a = { doc_type: "nesl", file_name: "nesl record.pdf" }, b = { doc_type: "statement", file_name: "account statement.pdf" };
  const run = async (docs: any[]) => (await analyzePages(structuredClone(p), docs, [], "k", "2026-12-20", reply(facts) as typeof fetch)).problems.find((x: any) => x.field === "R8:Date of Default").what;
  assert.equal(await run([a, b]), await run([b, a]));
  assert.match(await run([a, b]), /2026-11-13 in NeSL record/);
});

test("the findings sent to the AI summary use document names people know, not internal keys", async () => {
  let sent = "";
  const c: any = { docs: { "iu-record": { lender_type: "bank", debt_kind: "financial", date_of_default: "2026-11-13" }, "account-statement": { date_of_default: "2026-08-15" } } };
  await runAgents(c, "2026-12-20", async () => {}, async (_v: string, facts: string) => { sent = facts; return null; });
  assert.match(sent, /NeSL record \(Form D\)|account statement/); assert.doesNotMatch(sent, /iu-record|account-statement/);
});

test("the report PDF is drawn with the tag, coloured box and tables (skipped where pdf-lib is not installed)", async (t) => {
  const lib = await import("pdf-lib").catch(() => null);
  if (!lib) return t.skip("pdf-lib is not installed here; the function loads it from npm: at run time");
  const { renderPdf } = await import("../functions/prefile-api/pdf.ts"), { staffLines } = await import("../functions/prefile-api/reports.ts");
  const r = { verdict: "CANNOT BE FILED", items: [{ level: "BLOCKER", defect: "x in iu-record", fix: "fix it", fix_by: "intake" }], sections: { route: { headline: "h", checks: [{ name: "n", status: "PASS", found: "f", rule: "R9" }] } }, filing_package: "a\nb" };
  const bytes = await renderPdf(lib as any, staffLines("PF-1", "u", r, [{ label: "Loan", file: null, required: true }], [], "2026-12-20"));
  assert.equal(new TextDecoder().decode(bytes.slice(0, 5)), "%PDF-");
});

test("OCR fills only the blank pages of a scanned PDF, and refuses an answer with the wrong number of pages", async () => {
  const { fillBlankPages } = await import("../functions/prefile-api/ocr.ts");
  const answer = (pages: string[]) => (async () => new Response(JSON.stringify({ candidates: [{ content: { parts: [{ text: JSON.stringify(pages) }] } }] }), { status: 200 })) as typeof fetch;
  assert.deepEqual(await fillBlankPages(["typed page", "  "], new Uint8Array([1]), "k", answer(["ignored", "scanned page"])), ["typed page", "scanned page"]);
  assert.deepEqual(await fillBlankPages(["a", "b"], new Uint8Array([1]), undefined), ["a", "b"]); // nothing blank: no call, no key needed
  await assert.rejects(fillBlankPages(["", ""], new Uint8Array([1]), "k", answer(["only one"])), /unusable/);
  await assert.rejects(fillBlankPages([""], new Uint8Array([1]), undefined), /not possible/);
  await assert.rejects(fillBlankPages(Array(11).fill(""), new Uint8Array([1]), "k", answer([])), /not possible/);
});

test("Gemini falls back to the second key when the first is out of quota", async () => {
  const used: string[] = [];
  const request = (async (_u: string, o: any) => { const k = o.headers["x-goog-api-key"]; used.push(k); return k === "one" ? new Response("{}", { status: 429 }) : new Response('{"ok":1}'); }) as any;
  assert.deepEqual(await geminiPost("one, two", {}, request), { ok: 1 });
  assert.deepEqual(used, ["one", "two"]);
});
