// The AI reader every agent uses (port of ibc/reader.py): the model PROPOSES facts with a quote, code VERIFIES them.
// A fact is kept only if its quote is word for word on the stated page, the value is well formed, and the quote supports the value.
// Anything else is dropped, so the agent sees the field as "not stated" (UNKNOWN). The model never decides a verdict.
import type { Case } from "./agents.ts";
export const MODEL = "gemini-3.5-flash-lite";
type Spec = [kind: string, words: any, hint: string];
const LENDER = { bank: ["bank"], nbfc: ["nbfc", "non-banking", "non banking", "finance", "finserv"], arc: ["asset reconstruction"], supplier: ["supplier", "supply", "supplied"],
  employee: ["employee", "salary", "wages"], debtor: ["corporate debtor", "corporate applicant"] };
const DEBT = { financial: ["loan", "facility", "advance", "credit", "debenture"], operational: ["invoice", "goods", "supplied", "services", "salary", "wages"] };
const OWED = ["outstanding", "owed", "due", "default", "claim", "overdue", "payable", "recall"]; // a sanctioned amount is never the amount owed
const DEFAULT_WORDS = ["default", "not paid", "unpaid", "missed", "overdue", "not received"], NPA_WORDS = ["npa", "non-performing", "non performing"];
const CITY: Spec = ["text", null, "city of the Corporate Debtor's registered office, only if a document says so"];
const BENCH: Spec = ["text", null, "the NCLT bench the Bank names for the filing, e.g. Ahmedabad Bench"];
const SHARED: Record<string, Spec> = {
  date_of_default: ["date", DEFAULT_WORDS, "the Date of Default as the document states it"],
  npa_date: ["date", NPA_WORDS, "the date the account was classified a non-performing asset (NPA)"],
  first_missed_instalment: ["date", DEFAULT_WORDS, "first date an instalment went unpaid"],
};
export const FIELDS: Record<string, Record<string, Spec>> = {
  route: { lender_type: ["enum", LENDER, "who is filing: bank, nbfc, arc, supplier, employee or debtor (the lender or supplier named)"],
    debt_kind: ["enum", DEBT, "kind of debt: financial (a loan or credit) or operational (goods, services, wages)"], registered_office_city: CITY, bench_named: BENCH,
    lender_name: ["text", null, "name of the lender or creditor"] },
  consistency: { debtor_name: ["text", null, "the borrower company's full name (written as Borrower, Corporate Debtor or Applicant), copied exactly, one Fact per document that names it"],
    amount_owed: ["amount", OWED, "the amount owed or outstanding in rupees (digits only, not the sanctioned amount)"], due_since: ["date", ["due since"], "the date after 'due since' in a recall notice"],
    registered_office_city: CITY, bench_named: BENCH, ...SHARED },
  limitation: { acknowledgement: ["date", ["acknowledge", "admit", "confirm"], "date of a written acknowledgement of the debt by the borrower"], ...SHARED },
};
const CORE: Record<string, string[]> = { route: ["lender_type", "debt_kind"], consistency: ["debtor_name", "amount_owed"] }; // without these the agent can say nothing
const SYSTEM = `You read the documents of a bank's loan case and propose Facts for the fields listed.
Rules:
- Return only what the documents state. If a field is not stated, omit it. Never guess or calculate.
- Copy each quote exactly as written, on the page you name. Pages count from 1.
- Return one Fact for EVERY document that states the field, even when documents agree or disagree. Do not merge documents.
- Go through every document and every field in the list. Do not stop after the first document.
- Dates are YYYY-MM-DD. Text values copy the document's words. Apply no legal rules.
Fields:
`;
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
export type Item = { field: string; value: string; document: string; page: number; quote: string };
export type Pages = Record<string, string[]>;
const words = (s: unknown) => String(s).split(/\s+/).filter(Boolean).join(" ");
// an amount may come back as 41,85,00,000, so commas and spaces are dropped (the quote is still checked)
const valueOf = (i: Item) => i.field === "amount_owed" ? String(i.value ?? "").replace(/[,\s]/g, "") : String(i.value ?? "").trim();

export function verify(agent: string, item: Item, pages: Pages): boolean {
  const spec = FIELDS[agent][item?.field];
  if (!spec) return false;
  const [kind, w] = spec, text = pages[item.document]?.[item.page - 1], value = valueOf(item);
  if (!Number.isInteger(item.page) || item.page < 1 || typeof text !== "string" || !value || !item.quote || !words(text).includes(words(item.quote))) return false;
  const q = words(item.quote).toLowerCase();
  if (kind === "enum") return Object.hasOwn(w, value) && w[value].some((x: string) => q.includes(x));
  if (kind === "text") return q.includes(value.toLowerCase());
  if (kind === "amount") return /^[0-9]+$/.test(value) && q.replace(/(?<=\d),(?=\d)/g, "").includes(value) && w.some((x: string) => q.includes(x));
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value); // date: well formed, written out in the quote, and the quote says what kind of date it is
  if (!m) return false;
  const [y, mo, d] = [+m[1], +m[2], +m[3]], real = new Date(Date.UTC(y, mo - 1, d));
  if (real.getUTCFullYear() !== y || real.getUTCMonth() !== mo - 1 || real.getUTCDate() !== d) return false;
  return [String(d).padStart(2, "0"), String(d)].some((day) => q.includes(`${day} ${MONTHS[mo - 1]} ${y}`.toLowerCase())) && w.some((x: string) => q.includes(x));
}
export type Verified = { field: string; value: string; source_doc: string; page: number; quote: string };
// Put the verified facts into the case sheet. Returns how many were kept and dropped.
export function addToCase(agent: string, proposed: Item[], pages: Pages, c: Case, keyOf: (file: string) => string, facts: Verified[] = []) {
  let kept = 0;
  for (const item of proposed) {
    if (!verify(agent, item, pages)) continue;
    kept++;
    const doc = keyOf(item.document), v = valueOf(item);
    if (item.field === "acknowledgement") (c.acknowledgements ||= []).push({ doc, date: item.value, quote: item.quote });
    else (c.docs[doc] ||= {})[item.field] = item.field === "amount_owed" ? Number(v) : v;
    if (!facts.some((f) => f.field === item.field && f.source_doc === item.document && f.page === item.page && f.quote === item.quote)) facts.push({ field: item.field, value: v, source_doc: item.document, page: item.page, quote: words(item.quote) });
  }
  return { kept, dropped: proposed.length - kept };
}

// ---- Gemini adapter: the key comes from the Edge secret, goes in a header, and is never logged or stored
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
export async function geminiPost(key: string, body: object, request: typeof fetch = fetch): Promise<any> {
  const keys = key.split(",").map((k) => k.trim()).filter(Boolean); // several keys, comma separated: the next one is used when one is out of quota or rejected
  for (let attempt = 0, k = 0; ; attempt++) {
    const r = await request(`https://generativelanguage.googleapis.com/v1beta/models/${MODEL}:generateContent`,
      { method: "POST", headers: { "Content-Type": "application/json", "x-goog-api-key": keys[k] }, body: JSON.stringify(body), signal: AbortSignal.timeout(45000), redirect: "error" });
    if (r.ok) return r.json();
    if ([429, 401, 403].includes(r.status) && k < keys.length - 1) { k++; attempt = -1; continue; }
    if ([429, 500, 503].includes(r.status) && attempt < 2) { await sleep(3000 * (attempt + 1)); continue; } // busy or rate limited: wait and try again
    throw new Error("Gemini returned HTTP " + r.status);
  }
}
async function generate(key: string, system: string, text: string, config: object, request?: typeof fetch): Promise<string> {
  const reply = await geminiPost(key, { systemInstruction: { parts: [{ text: system }] }, contents: [{ role: "user", parts: [{ text }] }], generationConfig: { temperature: 0, maxOutputTokens: 8192, ...config } }, request);
  const out = reply?.candidates?.[0]?.content?.parts?.filter((p: any) => !p.thought && typeof p.text === "string").map((p: any) => p.text).join("");
  if (!out) throw new Error("Gemini gave no usable answer");
  return out;
}
const caseText = (pages: Pages) => Object.entries(pages).flatMap(([doc, ps]) => ps.map((t, i) => `=== ${doc} page ${i + 1} ===\n${t}`)).join("\n\n");
const schema = (agent: string) => ({ type: "OBJECT", required: ["facts"], properties: { facts: { type: "ARRAY", items: { type: "OBJECT", required: ["field", "value", "document", "page", "quote"],
  properties: { field: { type: "STRING", enum: Object.keys(FIELDS[agent]) }, value: { type: "STRING" }, document: { type: "STRING" }, page: { type: "INTEGER" }, quote: { type: "STRING" } } } } } });
export const proposeWith = (key: string, request?: typeof fetch) => async (agent: string, pages: Pages): Promise<Item[]> => {
  const system = SYSTEM + Object.entries(FIELDS[agent]).map(([f, s]) => `- ${f}: ${s[2]}`).join("\n");
  const facts = JSON.parse(await generate(key, system, caseText(pages), { responseMimeType: "application/json", responseSchema: schema(agent) }, request)).facts;
  return Array.isArray(facts) ? facts : [];
};
export const explainWith = (key: string, request?: typeof fetch) => async (_verdict: string, facts: string) => (await generate(key,
  "You write for a bank officer. In 3 to 5 plain sentences say whether the case can be filed and, if not, why, using only the findings given. Add no facts, numbers, dates or law. End with the sentence: People decide and file.", facts, {}, request)).trim();

// The `read(agent, case)` hook the pipeline calls before each agent.
export function makeReader(pages: Pages, propose: (agent: string, pages: Pages) => Promise<Item[]>, keyOf: (file: string) => string, facts: Verified[] = [], log: Record<string, { kept: number; dropped: number }> = {}) {
  return async (agent: string, c: Case) => {
    if (!(agent in FIELDS)) return;
    const sent = c.sends?.[agent], mine = Object.fromEntries(Object.entries(pages).filter(([n]) => !sent || sent.includes(keyOf(n))));
    let { kept, dropped } = addToCase(agent, await propose(agent, mine), mine, c, keyOf, facts);
    if ((CORE[agent] || []).some((f) => !Object.values(c.docs).some((d) => f in d))) { // a model can miss a field: ask once more
      const k = addToCase(agent, await propose(agent, mine), mine, c, keyOf, facts); kept += k.kept; dropped += k.dropped;
    }
    log[agent] = { kept, dropped };
  };
}
