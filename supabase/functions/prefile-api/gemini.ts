// Gemini assists with prioritising human review; deterministic checks remain authoritative.
// No documents, filenames, evidence quotes, identifiers, amounts, or dates are sent to Gemini.
export const MODEL = "gemini-3.5-flash-lite";
const ACTIONS = {
  required: "Collect missing required documents before proceeding.",
  annexures: "Complete missing supporting document slots.",
  verify_files: "Verify the supplied documents are complete and correctly classified.",
  route: "Confirm the filer and debt categories from source documents.",
  route_review: "Have the officer verify the demo routing result against the evidence.",
  wait_route: "Resolve the routing blocker before running this check.",
  identity: "Reconcile debtor identity across the source documents.",
  amount: "Reconcile the default amount across the source documents.",
  default_date: "Reconcile the first missed payment and default dates from the source documents.",
  bench: "Confirm the registered office and filing bench against the source documents.",
  consistency: "Review the cross-document evidence for consistency.",
  limitation: "Have the legal officer verify the limitation calculation and supporting acknowledgements.",
  unreadable: "Request a readable copy of unsupported or unreadable documents.",
  blockers: "Resolve outstanding blockers or follow the documented officer review process.",
  rules: "Have the legal officer verify the illustrative demo rules before any real use.",
  report: "Review the report and supporting evidence; a human makes the final decision.",
} as const;
type Action = keyof typeof ACTIONS;
type Agent = { agent: string; result: string; reason: string; status: string };
type Problem = { agent: string; field: string; severity: string };
type Analysis = { results: { agents: Agent[]; reader: string; synthetic: boolean }; problems: Problem[] };
const AGENTS = {Intake:"intake", "Routing (Eligibility)":"routing", Consistency:"consistency", Limitation:"limitation", Report:"report"} as const;
type AgentKey = typeof AGENTS[keyof typeof AGENTS];
const keys:AgentKey[] = ["intake","routing","consistency","limitation","report"];
const safeFields = new Set(["R1","R2","R5","R8","R9","debtor_name","amount_owed","date_of_default","first_missed_instalment","unreadable","required","annexures","DEMO","rules-stale"]);
function rowActions(id: AgentKey, result: string, flags: string[]): Action[] {
  if (result === "NOT RUN") return ["wait_route"];
  const has = (...values:string[])=>values.some(v=>flags.includes(v));
  switch(id) {
    case "intake": return result === "BLOCKER" ? ["required","verify_files"] : result === "WARNING" ? ["annexures","verify_files"] : ["verify_files"];
    case "routing": return result === "BLOCKER" ? ["route"] : ["route_review","route"];
    case "consistency": {
      const options:Action[]=[];
      if(has("debtor_name")) options.push("identity");
      if(has("amount_owed","R1")) options.push("amount");
      if(has("R8","date_of_default","first_missed_instalment")) options.push("default_date");
      if(has("R5")) options.push("bench");
      return options.length?options:["consistency"];
    }
    case "limitation": return ["limitation","default_date"];
    case "report": {
      const options:Action[]=[];
      if(has("required"))options.push("required");
      if(has("annexures"))options.push("annexures");
      if(has("unreadable"))options.push("unreadable");
      if(result==="BLOCKER")options.push("blockers");
      if(has("DEMO","rules-stale"))options.push("rules");
      return options.length?options:["report"];
    }
  }
}
export async function addGeminiReview<T extends Analysis>(analysis:T, key:string|undefined, request:typeof fetch=fetch):Promise<T> {
  // Always preserve the existing conclusion, facts and evidence even when the model fails.
  const fallback=(reason:string)=>{analysis.results.reader += " Gemini review unavailable ("+reason+"); deterministic checks retained."; return analysis;};
  if(!key?.trim())return fallback("secret not configured");
  if(analysis.results.synthetic!==true)return analysis;
  try {
    const entries = analysis.results.agents.map(a=>{
      const id=AGENTS[a.agent as keyof typeof AGENTS];
      if(!id||!["READY","WARNING","BLOCKER","NOT RUN"].includes(a.result))throw Error("Unknown agent result");
      const flags=[...new Set(analysis.problems.filter(p=>(id==="report"||p.agent===a.agent)&&safeFields.has(p.field)).map(p=>p.field))].sort();
      return {id,result:a.result,flags,options:rowActions(id,a.result,flags)};
    });
    if(entries.length!==5 || new Set(entries.map(a=>a.id)).size!==5) return fallback("agent set invalid");
    const schema={type:"object",properties:Object.fromEntries(entries.map(e=>[e.id,{type:"string",enum:e.options}])),required:keys};
    const input = {agents:entries,action_descriptions:ACTIONS}; // strictly allowlisted categories, never free-form case data
    const response=await request("https://generativelanguage.googleapis.com/v1beta/models/"+MODEL+":generateContent",{
      method:"POST",headers:{"Content-Type":"application/json","x-goog-api-key":key},signal:AbortSignal.timeout(10000),redirect:"error",
      body:JSON.stringify({systemInstruction:{parts:[{text:"You are a review assistant for a synthetic training demo. For each of the five agents, select exactly one available action code that is most relevant to its existing rule result and flagged issue categories. Never change a decision or fact. Return only the requested JSON object."}]},contents:[{parts:[{text:JSON.stringify(input)}]}],generationConfig:{responseMimeType:"application/json",responseJsonSchema:schema,maxOutputTokens:1024}}),
    });
    if(!response.ok)return fallback("provider HTTP "+response.status);
    const data=await response.json();
    const candidate=data?.candidates?.[0];
    if(candidate?.finishReason!=="STOP")return fallback("incomplete response");
    const raw=candidate?.content?.parts?.filter((p:any)=>!p.thought&&typeof p.text==="string").map((p:any)=>p.text).join("");
    if(typeof raw!=="string"||raw.length>2000)return fallback("invalid response");
    const selection=JSON.parse(raw);
    if(!selection||typeof selection!=="object"||Array.isArray(selection)||Object.keys(selection).length!==5||entries.some(e=>!e.options.includes(selection[e.id])))return fallback("invalid review choices");
    // The model can choose only prewritten, allowed actions. It cannot insert arbitrary HTML or legal claims.
    for(const agent of analysis.results.agents){
      const id=AGENTS[agent.agent as keyof typeof AGENTS];
      agent.reason += " Gemini review suggestion: "+ACTIONS[selection[id] as Action];
      agent.status += " | Gemini-assisted next-step suggestion (not a decision).";
    }
    analysis.results.reader += " Gemini "+MODEL+" selected advisory next steps; no documents or personal data sent. Deterministic results retained.";
    return analysis;
  } catch {return fallback("request failed or timed out");}
}
