// Cloud demo rule reader adapted from the repository. No OCR: unknown fields stay unknown.
// Only exact text found in a PDF is used as evidence. The original Python pipeline is retained in GitHub.
import { extractText, getDocumentProxy } from "npm:unpdf@3.1.0";
import { addGeminiReview } from "./gemini.ts";
export const slots = [
 ["loan","Loan agreement"],["sanction","Sanction letter"],["statement","Account statement"],
 ["recall","Recall notice"],["nesl","NeSL record (Form D)"],["consent","Form 2 consent (resolution professional)"],
 ["fee","Fee receipt (Rs 25,000)"],["authority","Authority letter for the signatory"]
];
const months = ["January","February","March","April","May","June","July","August","September","October","November","December"];
const datePattern = "(\\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December) \\d{4})";
function iso(s:string) {
 const [d,m,y]=s.trim().split(/\s+/); const mi=months.findIndex(x=>x.toLowerCase()===m?.toLowerCase());
 const dt=new Date(Date.UTC(+y,mi,+d)); 
 return mi>=0&&dt.getUTCFullYear()===+y&&dt.getUTCMonth()===mi&&dt.getUTCDate()===+d?dt.toISOString().slice(0,10):null;
}
function plusYears(s:string, years:number) {
 const [y,m,d]=s.split("-").map(Number), endMonth=new Date(Date.UTC(y+years,m,0)).getUTCDate();
 return new Date(Date.UTC(y+years,m-1,Math.min(d,endMonth))).toISOString().slice(0,10);
}
const fields=["debtor_name","amount_owed","date_of_default","first_missed_instalment","lender_type","debt_kind","registered_office_city","bench_named","acknowledgement","npa_date","loan_account_number","lender_name"];
type Fact={field:string,value:string|null,source_doc:string|null,page:number|null,quote:string|null,status:string};
type Issue={agent:string,severity:"BLOCKER"|"WARNING",field:string,what:string,evidence:string,who_fixes:string};
export function evaluate(pages:Record<string,string[]>, docs:any[], unreadable:string[], today=new Date().toISOString().slice(0,10)){
 const fs:Fact[]=[]; const issues:Issue[]=[];
 const issue=(agent:string,severity:"BLOCKER"|"WARNING",field:string,what:string,evidence="Not found",who_fixes="officer")=>issues.push({agent,severity,field,what,evidence,who_fixes});
 const add=(field:string,value:string|null,doc:string,page:number,quote:string)=>{if(value&&quote.trim()&&!fs.some(f=>f.field===field&&f.value===value&&f.source_doc===doc&&f.page===page&&f.quote===quote))fs.push({field,value,source_doc:doc,page,quote:quote.trim(),status:"verified"});};
 const rules:[string,RegExp,(s:string)=>string|null][]=[
  ["debtor_name",/^(?:Debtor|Corporate Debtor|Borrower):\s*([^\n]+)$/gim,s=>s.trim()],
  ["lender_name",/^(?:Creditor|Lender|Financial Creditor):\s*([^\n]+)$/gim,s=>s.trim()],
  ["loan_account_number",/^(?:Loan account number|Account):\s*(\S+)/gim,s=>s.trim()],
  ["amount_owed",/Amount in default(?: as on [^\n:]+)?:\s*(?:Rs\.?|INR|₹)\s*([\d,]+)(?![\d,.])/gi,s=>/^[\d,]+$/.test(s)&&Number.isSafeInteger(Number(s.replaceAll(",","")))?s.replaceAll(",",""):null],
  ["date_of_default",new RegExp("Date of default:\\s*"+datePattern,"gi"),iso],
  ["first_missed_instalment",new RegExp("The instalment due on\\s*"+datePattern+"\\s+was not paid","gi"),iso],
  ["first_missed_instalment",new RegExp("You failed to pay the instalment due on\\s*"+datePattern,"gi"),iso],
  ["npa_date",new RegExp("classified as NPA on\\s*"+datePattern,"gi"),iso],
  ["lender_type",/^(?:Lender type|Filer type|Creditor type):\s*(bank|nbfc|arc|supplier|employee|debtor)\b/gim,s=>s.toLowerCase()],
  ["debt_kind",/^(?:Debt kind|Debt type|Kind of debt):\s*(financial|operational)\b/gim,s=>s.toLowerCase()],
  ["registered_office_city",/^(?:Registered office city|Corporate debtor registered office city):\s*([^\n]+)$/gim,s=>s.trim()],
  ["bench_named",/^(?:NCLT bench|Bench named|Filing bench):\s*([^\n]+)$/gim,s=>s.trim()],
  ["acknowledgement",new RegExp("(?:Acknowledgement of debt date|Written acknowledgement date):\\s*"+datePattern,"gi"),iso],
 ];
 for(const [doc,ps] of Object.entries(pages)) ps.forEach((page,i)=>{
   for(const [field,re,convert] of rules){for(const m of page.matchAll(re))add(field,convert(m[1]),doc,i+1,m[0]);}
 });
 const values=(...names:string[])=>[...new Set(fs.filter(x=>names.includes(x.field)&&x.value!==null).map(x=>x.value!))];
 const evidence=(...names:string[])=>fs.filter(x=>names.includes(x.field)).map(x=>x.source_doc+" p."+x.page+": "+x.quote).join("; ");
 const present=new Set(docs.map(x=>x.doc_type)); const missing=slots.slice(0,5).filter(([k])=>!present.has(k)); 
 const optional=slots.slice(5).filter(([k])=>!present.has(k));
 const route="Routing (Eligibility)", cons="Consistency", lim="Limitation", report="Report";
 const who=values("lender_type"), kind=values("debt_kind");
 if(who.length!==1||kind.length!==1) issue(route,"BLOCKER","R9","Filer type or debt kind is missing or conflicting; route is UNKNOWN.",evidence("lender_type","debt_kind"));
 else if(!["bank","nbfc","arc"].includes(who[0])||kind[0]!=="financial")issue(route,"BLOCKER","R9","The explicit filer and debt type do not establish the supported Section 7 demo route.",evidence("lender_type","debt_kind"),"legal");
 const routeOK=!issues.some(i=>i.agent===route);
 if(routeOK){
   for(const [name,label] of [["debtor_name","Debtor name"],["amount_owed","Amount in Default"]]){
     const vals=values(name).map(s=>name==="debtor_name"?s.toLowerCase().replace(/\s+/g," "):s);
     if(new Set(vals).size!==1)issue(cons,"BLOCKER",name,label+" is missing or inconsistent.",evidence(name));
   }
   const amts=values("amount_owed");
   if(!amts.length||amts.some(s=>Number(s)<10000000))issue(cons,"BLOCKER","R1","A verified default amount does not meet the illustrative minimum in all documents.",evidence("amount_owed"),"legal");
   const defaults=values("date_of_default","first_missed_instalment");
   if(defaults.length!==1)issue(cons,"BLOCKER","R8","Date of default is missing or inconsistent.",evidence("date_of_default","first_missed_instalment"));
   const city=values("registered_office_city"),bench=values("bench_named");
   const benches:Record<string,string>={Ahmedabad:"Ahmedabad Bench",Mumbai:"Mumbai Bench",Delhi:"New Delhi Bench"};
   if(city.length!==1||bench.length!==1||benches[city[0]]!==bench[0])issue(cons,"BLOCKER","R5","Registered office and named bench do not establish a matching demo bench.",evidence("registered_office_city","bench_named"),"legal");
   if(defaults.length!==1)issue(lim,"BLOCKER","R2","A unique first non-payment date could not be established.",evidence("date_of_default","first_missed_instalment"));
   else{
     let start=defaults[0],end=plusYears(start,3);
     if(start.endsWith("-02-29"))issue(lim,"WARNING","R2","Leap-day calculation requires officer verification.",evidence("date_of_default","first_missed_instalment"),"legal");
     for(const ack of values("acknowledgement").sort())if(ack>=start&&ack<end){start=ack;end=plusYears(ack,3);}
     const days=(Date.parse(end)-Date.parse(today))/86400000;
     if(days<0)issue(lim,"BLOCKER","R2","Illustrative limitation end date "+end+" has passed; legal review required.",evidence("date_of_default","first_missed_instalment","acknowledgement"),"legal");
     else if(days<=90)issue(lim,"WARNING","R2","Illustrative limitation end date "+end+" is within 90 days.",evidence("date_of_default","first_missed_instalment","acknowledgement"),"legal");
   }
 }
 if(unreadable.length)issue(report,"BLOCKER","unreadable","Text could not be read from: "+unreadable.join(", ")+". OCR is not enabled in the cloud demo.","Unreadable document");
 if(missing.length)issue(report,"BLOCKER","required","Required documents missing: "+missing.map(x=>x[1]).join(", ")+".");
 if(optional.length)issue(report,"BLOCKER","annexures","Additional filing documents missing: "+optional.map(x=>x[1]).join(", ")+".");
 issue(report,"WARNING","DEMO","Rules are illustrative values, not verified legal advice; people decide and file.","Repository rules.py","legal");
 if((Date.parse(today)-Date.parse("2026-12-14"))/86400000>90)issue(report,"BLOCKER","rules-stale","Demo rules require re-verification.","Repository rules.py","legal");
 for(const f of fields)if(!fs.some(x=>x.field===f))fs.push({field:f,value:null,source_doc:null,page:null,quote:null,status:"UNKNOWN"});
 const rank=(list:Issue[])=>list.some(i=>i.severity==="BLOCKER")?"BLOCKER":list.length?"WARNING":"READY";
 const reader="Cloud demo rule-based text PDF reader; no OCR; unknown facts are not guessed.";
 const item=(agent:string,active=true)=>{const is=agent===report?issues:issues.filter(i=>i.agent===agent);return {agent,result:active?rank(is):"NOT RUN",reason:active?(is.map(i=>i.what).join(" ")||"No issues found in the limited demo checks."):"Route could not be established.",status:reader};};
 const agents=[{agent:"Intake",result:missing.length?"BLOCKER":optional.length?"WARNING":"READY",reason:missing.length?"Missing required documents.":"Required document slots present.",status:"File presence only"},item(route),item(cons,routeOK),item(lim,routeOK),item(report)];
 return {results:{overall:rank(issues),path:rank(issues)==="BLOCKER"?"BLOCKER":"READY FOR OFFICER REVIEW",agents,reader,checked_on:today,synthetic:true},facts:fs,problems:issues};
}
export async function analyze(admin:any, docs:any[]){
 const pages:Record<string,string[]>={}, bad:string[]=[];
 // Bound extraction to avoid exhausting the Edge runtime; unsupported content is explicitly blocked.
 let total=0;
 for(const d of docs){
  if(d.mime_type!=="application/pdf"||d.byte_size>4_000_000||(total+=d.byte_size)>12_000_000){bad.push(d.file_name);continue;}
  try {
   const {data,error}=await admin.storage.from("prefile-documents").download(d.path);
   if(error||!data)throw Error("Download failed");
   const pdf=await getDocumentProxy(new Uint8Array(await data.arrayBuffer()),{isEvalSupported:false});
   try{
    if(pdf.numPages>30)throw Error("Too many pages");
    const {text}=await extractText(pdf,{mergePages:false});
    if(!Array.isArray(text)||!text.some(p=>p.trim()))throw Error("No text");
    pages[d.file_name]=text.map(x=>x.replace(/\r\n?/g,"\n").slice(0,100000));
    if(text.some(x=>!x.trim()||x.length>100000))bad.push(d.file_name+" (partially unreadable)");
   }finally{await pdf.destroy();}
  }catch{bad.push(d.file_name);}
 }
 return await addGeminiReview(evaluate(pages,docs,bad),Deno.env.get("GEMINI_API_KEY"));
}

