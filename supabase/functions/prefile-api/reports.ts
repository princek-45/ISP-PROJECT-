// The two reports in simple words (port of case desk/reports.py), as lines for the PDF.
// Customer report: only why the case cannot go ahead and what to do now; or the file names and "Ready to file".
// Staff report: everything the agents checked, still in plain words. Staff only.
import type { Defect } from "./agents.ts";
export type Table = { head: string[]; rows: string[][]; w: number[] };
export type Line = ["h1" | "h2" | "p" | "b" | "small" | "li" | "tag" | "bigr" | "bigg" | "pre", string] | ["table", Table];
const FRIENDLY: Record<string, string> = { "recall-notice": "recall notice", "loan-agreement": "loan agreement", "account-statement": "account statement", "iu-record": "NeSL record (Form D)",
  "filing-details": "the bank's filing details", "rp-consent": "Form 2 consent", "fee-receipt": "fee receipt", "authority-letter": "authority letter", "sanction-letter": "sanction letter" };
export const plain = (t: string) => Object.entries(FRIENDLY).reduce((s, [k, v]) => s.replaceAll(k, v), t || "");
const WORD: Record<string, string> = { PASS: "OK", BLOCKER: "Problem", WARNING: "Warning", UNKNOWN: "Could not tell", "NOT CHECKED": "Not checked" };
const AGENT: Record<string, string> = { route: "Route: which section applies and which files go to whom", consistency: "Consistency: do the documents agree, amount, bench", limitation: "Limitation: is the case still within time" };

export type Problem = { what: string; fix: string; who: string };
// The things that stop the case, plain words only.
export const problemsOf = (items: Defect[]): Problem[] => (items || []).filter((e) => e.level === "BLOCKER").map((e) => e.fix_by === "advocate"
  ? { what: plain(e.defect), fix: "The bank's legal team will decide how to go ahead.", who: "Bank's advocate" } : { what: plain(e.defect), fix: plain(e.fix), who: "Customer or bank" });

export function customerLines(name: string, rep: { state: string; files?: string[]; problems?: Problem[]; reason?: string; reupload?: string[] }, today: string): Line[] {
  const head: Line[] = [["tag", "SYNTHETIC TEST CASE. NOT A REAL BANK FILE."], ["h1", "Case report: " + name], ["small", today]];
  if (rep.state === "ready") return [...head, ["bigg", "Ready to file"], ["h2", "Documents uploaded"], ...(rep.files || []).map((f): Line => ["li", f]), ["small", "The bank makes the final decision."]];
  const probs = rep.problems || [];
  return [...head, ["bigr", "Your case cannot go ahead yet"], ["h2", "Why"], ...(probs.length ? probs.map((p): Line => ["li", p.what]) : [["li", "The bank officer sent the case back."] as Line]),
    ...(rep.reason ? [["h2", "What the bank officer said"], ["p", rep.reason]] as Line[] : []), ["h2", "What to do now"],
    ...probs.map((p): Line => ["li", p.fix]), ...(rep.reupload?.length ? [["li", "Upload these files again: " + rep.reupload.join(", ") + "."]] as Line[] : [])];
}

export function staffLines(name: string, user: string, r: any, docs: { label: string; file: string | null; required: boolean }[], decisions: string[], today: string): Line[] {
  const ok = r.verdict === "CAN BE FILED", probs = problemsOf(r.items || []), out: Line[] = [["tag", "SYNTHETIC TEST CASE. NOT A REAL BANK FILE."], ["h1", "Staff report: " + name],
    ["small", `Prepared for ${user}. Checked on ${today}. For bank staff only.`], [ok ? "bigg" : "bigr", ok ? "Can be filed" : "Cannot be filed yet"]];
  if (r.explanation) out.push(["p", r.explanation], ["small", "Worded by the AI. Code checked every number in it."]);
  out.push(["h2", "Problems to fix"]);
  if (!probs.length) out.push(["p", "None."]);
  else out.push(["table", { head: ["What is wrong", "Who fixes it", "What to do"], rows: probs.map((p) => [p.what, p.who, p.fix]), w: [0.4, 0.2, 0.4] }]);
  out.push(["h2", "Warnings"]);
  const warns = ((r.items || []) as Defect[]).filter((e) => e.level === "WARNING");
  if (!warns.length) out.push(["li", "None."]);
  for (const w of warns) out.push(["li", plain(w.defect)]);
  for (const k of ["route", "consistency", "limitation"]) {
    const s = r.sections?.[k]; out.push(["h2", AGENT[k]]);
    if (!s) { out.push(["p", "Did not run."]); continue; }
    out.push(["p", plain(s.headline)]);
    if (s.checks.length) out.push(["table", { head: ["Check", "Result", "What was found"], rows: s.checks.map((c: any) => [c.name, WORD[c.status] || c.status, `${plain(c.found)} (${c.rule})`]), w: [0.22, 0.16, 0.62] }]);
  }
  out.push(["h2", "Documents received"], ["table", { head: ["Document", "Kind", "File"], rows: docs.map((d) => [d.label, d.required ? "Needed to send" : "Needed for filing", d.file || "MISSING"]), w: [0.4, 0.2, 0.4] }]);
  out.push(["h2", "Decisions so far"], ...(decisions.length ? decisions : ["No decision yet."]).map((d): Line => ["li", d]));
  if (r.filing_package) out.push(["h2", "Draft filing package"], ...String(r.filing_package).split("\n").map((l): Line => ["pre", l]));
  out.push(["small", "The rules used are DEMO values, not checked by a real advocate, and this is not legal advice. The agents prepare and flag. People decide and file."]);
  return out;
}
