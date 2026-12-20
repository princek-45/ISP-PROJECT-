// The five agents in the cloud (no npm imports, so it runs under plain Node for the tests): the same code as the local Python version (agents.ts, reader.ts, reports.ts), with the AI reader (Gemini)
// reading inside the documents and code verifying every quote. Intake only counts the files. No OCR: scanned files are reported as unreadable.
import { type Case, type Defect, runAgents } from "./agents.ts";
import { explainWith, FIELDS, makeReader, MODEL, proposeWith, type Verified } from "./reader.ts";
import { plain } from "./reports.ts";
export const slots = [
 ["loan","Loan agreement"],["sanction","Sanction letter"],["statement","Account statement"],
 ["recall","Recall notice"],["nesl","NeSL record (Form D)"],["consent","Form 2 consent (resolution professional)"],
 ["fee","Fee receipt (Rs 25,000)"],["authority","Authority letter for the signatory"]
];
// slot -> the document name the agents use
const KEY: Record<string,string> = {loan:"loan-agreement",sanction:"sanction-letter",statement:"account-statement",recall:"recall-notice",nesl:"iu-record",consent:"rp-consent",fee:"fee-receipt",authority:"authority-letter"};
const NAME: Record<string,string> = {"ibc-route":"Routing (Eligibility)","ibc-consistency":"Consistency","ibc-limitation":"Limitation","ibc-report":"Report"};
const rank=(b:number,w:number)=>b?"BLOCKER":w?"WARNING":"READY";
const section=(r:any)=>({headline:r.headline,checks:r.checks.map((c:any)=>({name:c.name,status:c.status,found:c.found,rule:c.rule}))});

export async function analyzePages(pages:Record<string,string[]>, docs:any[], unreadable:string[], key:string|undefined, today=new Date().toISOString().slice(0,10), request?:typeof fetch){
 if(!key?.trim())throw new Error("The AI reader is not set up: GEMINI_API_KEY is missing from the Supabase secrets.");
 const byName=(a:string,b:string)=>a<b?-1:a>b?1:0;
 // same document order as the local version (by file name), which decides which document is "the others" when two disagree one against one
 docs=[...docs].sort((a,b)=>byName(a.file_name,b.file_name));pages=Object.fromEntries(Object.entries(pages).sort(([a],[b])=>byName(a,b)));
 const keyOf=(file:string)=>KEY[docs.find(d=>d.file_name===file)?.doc_type]||file;
 const c:Case={docs:Object.fromEntries(docs.map(d=>[KEY[d.doc_type],{}]))};
 const facts:Verified[]=[],log:Record<string,{kept:number,dropped:number}>={};
 const label=Object.fromEntries(slots);
 const extra:Defect[]=unreadable.map(f=>({level:"BLOCKER",rule:"unreadable",key:"unreadable:"+f,agent:"ibc-report",fix_by:"intake",source:f,defect:`Text could not be read from ${f}.`,fix:`Upload a PDF with selectable text instead of ${f}.`}));
 const res=await runAgents(c,today,makeReader(pages,proposeWith(key.trim(),request),keyOf,facts,log),explainWith(key.trim(),request),extra);
 const rep=res.report,items=rep.merged as Defect[];
 const present=new Set(docs.map(d=>d.doc_type)),missing=slots.slice(0,5).filter(([k])=>!present.has(k)),optional=slots.slice(5).filter(([k])=>!present.has(k));
 // same wording as the local staff portal: the verdict, then the AI's plain summary (Report) or the problems in plain words
 const reasonOf=(r:any)=>{if(r.verdict==="NOT CHECKED")return r.headline;const text=((r.merged||r.defects) as Defect[]).filter(d=>d.level==="BLOCKER").map(d=>plain(d.defect)).join("; ")||r.headline;return `${r.verdict}. ${r.explanation||text}`;};
 const basis="built agent (rules R1 to R9, DEMO values); code decides; AI reader (Gemini) inside each agent, checked by code";
 const reader=`Gemini ${MODEL} reads inside each agent's documents; code checks every quote. Kept/dropped: `+Object.entries(log).map(([a,x])=>`${a} ${x.kept}/${x.dropped}`).join(", ")+(unreadable.length?". No OCR in the cloud.":".");
 const agents=[
  {agent:"Intake",result:missing.length?"BLOCKER":optional.length?"WARNING":"READY",reason:missing.length?"Missing required documents: "+missing.map(x=>x[1]).join(", ")+".":optional.length?"Documents still needed for filing: "+optional.map(x=>x[1]).join(", ")+".":"Every document is there.",status:"File presence only; nothing is read inside the files"},
  {agent:"Routing (Eligibility)",result:res.route.verdict==="PASSED"?"READY":"BLOCKER",reason:reasonOf(res.route),status:basis},
  {agent:"Consistency",result:res.consistency.verdict==="NOT CHECKED"?"NOT RUN":rank(res.consistency.blockers+(/UNKNOWN/.test(res.consistency.verdict)?1:0),res.consistency.warnings),reason:reasonOf(res.consistency),status:basis},
  {agent:"Limitation",result:res.limitation.verdict==="NOT CHECKED"?"NOT RUN":rank(res.limitation.blockers+(/UNKNOWN|EXPIRED/.test(res.limitation.verdict)?1:0),res.limitation.warnings),reason:reasonOf(res.limitation),status:basis},
 ];
 const overall=rank(rep.blockers,rep.warnings);
 agents.push({agent:"Report",result:overall,reason:reasonOf(rep),status:basis});
 const facts2:any[]=[...facts,...Object.keys(Object.assign({},...Object.values(FIELDS))).filter(f=>!facts.some(x=>x.field===f)).map(f=>({field:f,value:null,source_doc:null,page:null,quote:null,status:"UNKNOWN"}))];
 return {
  results:{overall,path:rep.verdict,verdict:rep.verdict,headline:rep.headline,explanation:rep.explanation,agents,reader,checked_on:today,synthetic:true,
   items:items.map(e=>({level:e.level,what:plain(e.defect),defect:e.defect,fix:e.fix,fix_by:e.fix_by,key:e.key,source:e.source,agents:e.agents})),
   sections:{route:section(res.route),consistency:section(res.consistency),limitation:section(res.limitation)},annexures:rep.annexures,filing_package:rep.filing_package},
  facts:facts2.map(f=>f.status?f:{...f,status:"verified"}),
  problems:items.map(e=>({agent:NAME[e.agents![0]]||"Report",severity:e.level,field:e.key,what:plain(e.defect),evidence:e.source,who_fixes:e.fix_by==="advocate"?"legal":"officer"})),
 };
}

