"""Write one offline HTML demo of the whole PreFile flow: five agents, one readiness checklist, Check 1 split view.

Usage: py tools/make_demo.py [output.html]   (default: demo/prefile_demo.html)
No API key, no network. Intake runs through the real verification on real PDF text with a recorded reply.
Eligibility, Consistency, Limitation and Report are NOT built yet: the page runs small illustrative demo logic.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import make_viewer  # noqa: E402

PAGE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>PreFile: demo</title><style>
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,sans-serif;color:#1d2433;background:#f5f6f8}
.top{padding:12px 24px;background:#fff;border-bottom:1px solid #dde1e8;display:flex;justify-content:space-between;align-items:baseline}
h1{font-size:20px;margin:0}.note{color:#667;font-size:12px}
.banner{background:#fff4d6;color:#6b4a00;padding:6px 24px;font-size:13px;border-bottom:1px solid #ecd9a0}
.wrap{display:grid;grid-template-columns:270px minmax(0,1fr);gap:16px;padding:16px 24px}
@media(max-width:900px){.wrap,.split{grid-template-columns:minmax(0,1fr)}.row{grid-template-columns:100px 80px minmax(0,1fr)!important}.row span:last-child{grid-column:2/4}}
.card{background:#fff;border:1px solid #dde1e8;border-radius:8px;padding:14px}
label{display:block;font-size:12px;color:#556;margin:8px 0 2px}select,input{font:inherit;padding:5px;width:100%}
button.run{margin-top:12px;width:100%;padding:9px;font:inherit;font-weight:600;background:#1d2433;color:#fff;border:0;border-radius:6px;cursor:pointer}
button.run:disabled{opacity:.5;cursor:wait}
.step{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid #eef0f4}.step:last-child{border:0}
.chip{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;font-weight:600}
.READY{background:#dff3e4;color:#17692f}.WARNING{background:#fff0c9;color:#8a5a00}.BLOCKER{background:#fbdada;color:#a21b1b}
.pend{background:#eee;color:#667}.run_{background:#dbe7ff;color:#1b4aa2}.conf{background:#e5e0fb;color:#4b2fb0}.crit{background:#1d2433;color:#fff}.nul{background:#eee}
.tag{font-size:11px;color:#889;margin-left:6px}
.tabs{display:flex;gap:4px;margin-bottom:10px}.tabs button{border:1px solid #ccd;background:#fff;border-radius:6px;padding:6px 12px;cursor:pointer;font:inherit}.tabs button.on{background:#1d2433;color:#fff}
.overall{padding:14px;border-radius:8px;font-size:18px;font-weight:700;margin-bottom:12px}
.overall.READY{background:#dff3e4;color:#17692f}.overall.WARNING{background:#fff0c9;color:#8a5a00}.overall.BLOCKER{background:#fbdada;color:#a21b1b}
.row{display:grid;grid-template-columns:110px 80px minmax(0,1fr) 100px;gap:10px;padding:10px 0;border-bottom:1px solid #eef0f4;align-items:start}
.row a{color:#1b4aa2;cursor:pointer;font-size:12px}
.humans{display:flex;gap:8px;margin-top:14px}.humans div{flex:1;border:1px dashed #b9c0cf;border-radius:6px;padding:8px;font-size:12px;color:#556}
.split{display:grid;grid-template-columns:1fr 1.1fr;gap:16px}.pane{max-height:66vh;overflow:auto}
.dtabs button{border:1px solid #ccd;background:#fff;border-radius:6px 6px 0 0;padding:4px 10px;cursor:pointer}.dtabs button.on{background:#1d2433;color:#fff}
.doc{white-space:pre-wrap;font-family:Georgia,serif;font-size:13.5px;margin-top:8px}mark{background:#ffe066;padding:0 2px}mark.bad{background:#ffb3b3}
.pg{color:#889;font-size:12px;margin-top:10px}.fact{padding:8px;border-radius:6px;cursor:pointer;border:1px solid transparent}.fact:hover{background:#f3f5f9}.fact.sel{border-color:#1d2433;background:#f3f5f9}
.hide{display:none}
</style></head><body>
<div class="top"><h1>PreFile <span class="note">pre-filing check for a Section 7 case</span></h1><div class="note">Results: synthetic test set, not real bank files.</div></div>
<div class="banner">Demo, not the product. Intake: recorded model reply, not a live model run, checked by the real intake code on real PDF text. Eligibility, Consistency, Limitation and Report are not built yet: their results here come from illustrative demo logic, not legal advice.</div>
<div class="wrap">
 <div class="card">
  <label>Case file</label><select id="case"></select>
  <label>Check as of</label><input type="date" id="asof">
  <button class="run" id="run">Run pre-filing check</button>
  <div style="margin-top:14px" id="steps"></div>
 </div>
 <div>
  <div class="tabs"><button id="t1" class="on">Readiness checklist</button><button id="t2">Check 1: Fact sheet</button></div>
  <div class="card" id="v1"><span class="note">Pick a case and run the check.</span></div>
  <div class="card hide" id="v2"><div class="split"><div class="pane"><div class="dtabs" id="dtabs"></div><div class="doc" id="doc"></div></div><div class="pane" id="facts"></div></div></div>
 </div>
</div>
<script>
const DATA=__DATA__;
const $=id=>document.getElementById(id),esc=s=>String(s).replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
const CRIT=new Set(["default_date","claim_amount","loan_account_number","nesl_record_date","npa_date"]);
const AGENTS=["Intake","Eligibility","Consistency","Limitation","Report"];
const BUILT={Intake:true};
const RANK={READY:0,WARNING:1,BLOCKER:2};
const unk=f=>f.status==="UNKNOWN";
let cur,sel,doc,results=null;
$("asof").value=new Date().toISOString().slice(0,10);
$("case").innerHTML=Object.keys(DATA).map(k=>"<option>"+k+"</option>").join("");

function idx(f,pred){return f.map((x,i)=>pred(x)?i:-1).filter(i=>i>=0);}
function good(f,field){return f.filter(x=>x.field===field&&x.value!==null&&x.confidence==="high"&&!unk(x));}
function conflicts(f){const m={};f.forEach(x=>{if(x.value!==null)(m[x.field]=m[x.field]||new Set()).add(x.value);});return Object.keys(m).filter(k=>m[k].size>1);}

function intake(f){const u=[...new Set(f.filter(unk).map(x=>x.field))];
 if(u.length)return{r:"BLOCKER",why:"Missing or unverified critical field: "+u.join(", ")+".",ev:idx(f,x=>unk(x))};
 const low=idx(f,x=>x.confidence==="low"&&x.value!==null);
 if(low.length)return{r:"WARNING",why:low.length+" fact(s) need the officer to confirm in Check 1.",ev:low};
 return{r:"READY",why:"All five critical fields have a verified source quote.",ev:[]};}
function eligibility(f){const need=["lender_name","borrower_name","nesl_form_c_present"];
 const miss=need.filter(n=>!good(f,n).length);
 if(miss.length)return{r:"BLOCKER",why:"Not found or not verified: "+miss.join(", ")+".",ev:[]};
 if(!good(f,"affidavit_present").length)return{r:"WARNING",why:"No draft affidavit found in the file. Officer to confirm it exists.",ev:idx(f,x=>need.includes(x.field))};
 return{r:"READY",why:"Applicant, debtor, draft affidavit and NeSL Form C are present.",ev:idx(f,x=>need.includes(x.field)||x.field==="affidavit_present")};}
function consistency(f){const c=conflicts(f),cc=c.filter(k=>CRIT.has(k)),nc=c.filter(k=>!CRIT.has(k));
 const ev=idx(f,x=>c.includes(x.field));
 if(cc.length)return{r:"BLOCKER",why:"Critical field has conflicting values across documents: "+cc.join(", ")+".",ev};
 if(nc.length)return{r:"WARNING",why:"Conflicting values: "+nc.join(", ")+".",ev};
 const cl=good(f,"claim_amount")[0],sa=good(f,"sanctioned_amount")[0];
 if(cl&&sa&&Number(cl.value)>Number(sa.value))return{r:"WARNING",why:"Claim amount is larger than the sanctioned amount. Officer to confirm.",ev:idx(f,x=>x===cl||x===sa)};
 return{r:"READY",why:"No conflicts found between documents.",ev:[]};}
function limitation(f,asof){const c=conflicts(f);
 if(c.includes("default_date"))return{r:"BLOCKER",why:"Default date has conflicting values. Cannot count from it.",ev:idx(f,x=>x.field==="default_date")};
 const d=good(f,"default_date")[0];
 if(!d)return{r:"BLOCKER",why:"No verified default date, so no limitation date can be worked out.",ev:idx(f,x=>x.field==="default_date")};
 const e=new Date(d.value+"T00:00:00Z");e.setUTCFullYear(e.getUTCFullYear()+3);
 const days=Math.round((e-new Date(asof+"T00:00:00Z"))/864e5),ex=e.toISOString().slice(0,10);
 const note=" Illustrative 3-year rule from the NeSL default date. Acknowledgments are not applied yet. The sourced rules sheet is pending.";
 if(days<0)return{r:"BLOCKER",why:"Period would have ended on "+ex+" ("+(-days)+" days ago)."+note,ev:idx(f,x=>x===d)};
 return{r:"READY",why:"Period ends "+ex+" ("+days+" days left)."+note,ev:idx(f,x=>x===d)};}
function report(rs){let w="READY";Object.values(rs).forEach(x=>{if(RANK[x.r]>RANK[w])w=x.r;});return w;}

function compute(){const f=cur.facts,a=$("asof").value;
 const rs={Intake:intake(f),Eligibility:eligibility(f),Consistency:consistency(f),Limitation:limitation(f,a)};
 rs.Report={r:report(rs),why:"Collected the four results. Adds no facts.",ev:[]};return rs;}

function steps(state){$("steps").innerHTML=AGENTS.map(a=>{const s=state[a]||"pend";
 const chip=s==="pend"?'<span class="chip pend">waiting</span>':s==="run"?'<span class="chip run_">running</span>':'<span class="chip '+results[a].r+'">'+results[a].r+"</span>";
 return '<div class="step"><span>'+a+(BUILT[a]?"":'<span class="tag">demo logic</span>')+"</span>"+chip+"</div>";}).join("");}

function showChecklist(){const rs=results,o=rs.Report.r;
 const label=o==="READY"?"READY FOR OFFICER REVIEW":o;
 $("v1").innerHTML='<div class="overall '+o+'">'+label+'</div><div class="note" style="margin-bottom:6px">This is not a decision to file. People decide and file.</div>'+
  AGENTS.slice(0,4).map(a=>'<div class="row"><b>'+a+'</b><span><span class="chip '+rs[a].r+'">'+rs[a].r+"</span></span><span>"+esc(rs[a].why)+'</span><span>'+(rs[a].ev.length?'<a data-ev="'+a+'">See evidence</a>':"")+"</span></div>").join("")+
  '<div class="humans"><div><b>Check 1</b><br>Stressed-asset officer confirms the critical fields</div><div><b>Check 2</b><br>Legal officer approves or overrides</div><div><b>Check 3</b><br>Authorised signatory files</div></div>';}

function chips(f,all){const n=conflicts(all).includes(f.field)?1:0;
 return(CRIT.has(f.field)?'<span class="chip crit">critical</span> ':'')+(unk(f)?'<span class="chip BLOCKER">UNKNOWN (blocker)</span>':f.value===null?'<span class="chip nul">not stated</span>':f.confidence==="low"?'<span class="chip WARNING">low confidence</span>':n?'<span class="chip conf">values conflict</span>':'<span class="chip READY">verified</span>');}
function drawFacts(){const d=cur,f=d.facts;
 $("dtabs").innerHTML=Object.keys(d.pages).map(k=>'<button class="'+(k===doc?"on":"")+'" data-d="'+k+'">'+k+"</button>").join("");
 const quotes=f.filter(x=>x.document===doc&&x.quote);
 $("doc").innerHTML=d.pages[doc].map((t,i)=>{let h=esc(t);quotes.filter(q=>q.page===i+1).forEach(q=>{const re=new RegExp(esc(q.quote).trim().split(/\s+/).map(w=>w.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")).join("\\s+"));
   h=h.replace(re,m=>'<mark class="'+(q.confidence==="low"?"bad":"")+'">'+m+"</mark>");});
   return '<div class="pg">Page '+(i+1)+"</div>"+h;}).join("");
 $("facts").innerHTML=f.map((x,i)=>'<div class="fact '+(x===sel?"sel":"")+'" data-i="'+i+'"><b>'+x.field+"</b> "+chips(x,f)+"<br>"+(x.value===null?'<i style="color:#999">empty</i>':esc(x.value))+"</div>").join("");}
function tab(n){$("v1").classList.toggle("hide",n!==1);$("v2").classList.toggle("hide",n!==2);$("t1").classList.toggle("on",n===1);$("t2").classList.toggle("on",n===2);}
function load(){cur=DATA[$("case").value];sel=cur.facts.find(f=>f.document)||cur.facts[0];doc=sel.document||Object.keys(cur.pages)[0];results=null;
 $("steps").innerHTML=AGENTS.map(a=>'<div class="step"><span>'+a+(BUILT[a]?"":'<span class="tag">demo logic</span>')+'</span><span class="chip pend">waiting</span></div>').join("");
 $("v1").innerHTML='<span class="note">Pick a case and run the check.</span>';tab(1);drawFacts();}

$("run").onclick=()=>{results=compute();const st={};$("run").disabled=true;$("v1").innerHTML='<span class="note">Running the five agents...</span>';tab(1);
 let i=0;const go=()=>{if(i>0)st[AGENTS[i-1]]="done";if(i<AGENTS.length){st[AGENTS[i]]="run";steps(st);i++;setTimeout(go,450);}else{steps(st);showChecklist();$("run").disabled=false;}};go();};
$("case").onchange=load;$("t1").onclick=()=>tab(1);$("t2").onclick=()=>{tab(2);drawFacts();};
$("dtabs").onclick=e=>{if(e.target.dataset.d){doc=e.target.dataset.d;drawFacts();}};
$("facts").onclick=e=>{const el=e.target.closest(".fact");if(el){sel=cur.facts[+el.dataset.i];doc=sel.document||doc;drawFacts();}};
$("v1").onclick=e=>{const a=e.target.dataset.ev;if(a&&results){const i=results[a].ev[0];sel=cur.facts[i];doc=sel.document||doc;tab(2);drawFacts();}};
load();
</script></body></html>"""


def main(out: Path) -> None:
    cases = sorted(p for p in (ROOT / "intake agent" / "cases").iterdir() if p.is_dir())
    data = {c.name: make_viewer.build(c) for c in cases}
    data = {"meridian": data.pop("meridian"), **data}
    data[make_viewer.SLIP] = make_viewer.build(ROOT / "intake agent" / "cases" / "meridian", slip=True)
    blob = json.dumps(data).replace("</", "<\\/")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PAGE.replace("__DATA__", blob), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "demo" / "prefile_demo.html")
