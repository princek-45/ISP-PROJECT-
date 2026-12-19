"""Write one offline HTML page that shows the Intake Agent's Fact sheet (Check 1, split view).

Usage: py tools/make_viewer.py [output.html]   (default: demo/agent_viewer.html)
No API key, no network. Page text is read from the real case PDFs and passed through the real intake
verification; the "model" is a recorded reply taken from each case's answer key, plus one planted slip.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENT = ROOT / "intake agent"
sys.path.insert(0, str(AGENT))
import intake  # noqa: E402

SLIP = "meridian_model_slip"  # same case, but the recorded reply has a wrong quote and a missing Critical field


def recorded_reply(case: Path, slip: bool):
    key = json.loads((case / "answer_key.json").read_text(encoding="utf-8"))["facts"]
    items = [{k: f[k] for k in ("field", "value", "document", "page", "quote")} for f in key if f["value"] is not None]
    if slip:
        for i in items:
            if i["field"] == "disbursal_date":
                i["quote"] = "The loan was disbursed on 21 June 2019."
        items = [i for i in items if i["field"] != "nesl_record_date"]
    return items


def build(case: Path, slip=False):
    with tempfile.TemporaryDirectory() as tmp:
        sheet = intake.run(case, Path(tmp) / "s.json", propose=lambda pages: recorded_reply(case, slip))
    return {"pages": intake.read_case(case), "facts": sheet["facts"]}


PAGE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>PreFile Intake Agent: offline viewer</title><style>
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,sans-serif;color:#1d2433;background:#f5f6f8}
.top{padding:12px 24px;background:#fff;border-bottom:1px solid #dde1e8}h1{font-size:18px;margin:0 0 4px}
.banner{background:#fff4d6;color:#6b4a00;padding:6px 24px;font-size:13px;border-bottom:1px solid #ecd9a0}
.bar{padding:10px 24px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}select{font:inherit;padding:4px}
.chip{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;font-weight:600}
.ok{background:#dff3e4;color:#17692f}.low{background:#fff0c9;color:#8a5a00}.unk{background:#fbdada;color:#a21b1b}.conf{background:#e5e0fb;color:#4b2fb0}.nul{background:#eee}.crit{background:#1d2433;color:#fff}
.split{display:grid;grid-template-columns:1fr 1.1fr;gap:16px;padding:0 24px 24px}.pane{background:#fff;border:1px solid #dde1e8;border-radius:8px;padding:14px;max-height:72vh;overflow:auto}
.tabs button{border:1px solid #ccd;background:#fff;border-radius:6px 6px 0 0;padding:4px 10px;cursor:pointer}.tabs button.on{background:#1d2433;color:#fff}
.doc{white-space:pre-wrap;font-family:Georgia,serif;font-size:13.5px;margin-top:8px}mark{background:#ffe066;padding:0 2px}mark.bad{background:#ffb3b3}
.pg{color:#889;font-size:12px;margin-top:10px}.fact{padding:8px;border-radius:6px;cursor:pointer;border:1px solid transparent}.fact:hover{background:#f3f5f9}.fact.sel{border-color:#1d2433;background:#f3f5f9}
.note{color:#667;font-size:12px}
</style></head><body>
<div class="top"><h1>Intake Agent: Fact sheet for Check 1</h1><div class="note">Results: synthetic test set, not real bank files.</div></div>
<div class="banner">Demo: every Fact here comes from a recorded model reply, not a live model run. Page text is read from the real PDFs and each quote is checked by the real intake code.</div>
<div class="bar"><label>Case <select id="case"></select></label><span id="sum"></span></div>
<div class="split"><div class="pane"><div class="tabs" id="tabs"></div><div class="doc" id="doc"></div></div><div class="pane" id="facts"></div></div>
<script>
const DATA=__DATA__;
const $=id=>document.getElementById(id),esc=s=>String(s).replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
const CRIT=new Set(["default_date","claim_amount","loan_account_number","nesl_record_date","npa_date"]);
let cur,sel,doc;
const unk=f=>f.status==="UNKNOWN";
function chips(f,all){const n=all.filter(x=>x.field===f.field&&x.value!==null).length;
 return(CRIT.has(f.field)?'<span class="chip crit">critical</span> ':'')+(unk(f)?'<span class="chip unk">UNKNOWN (blocker)</span>':f.value===null?'<span class="chip nul">not stated</span>':f.confidence==="low"?'<span class="chip low">low confidence: Check 1</span>':n>1?'<span class="chip conf">'+n+' values conflict</span>':'<span class="chip ok">verified</span>');}
function load(name){cur=DATA[name];sel=cur.facts.find(f=>f.document)||cur.facts[0];doc=sel.document||Object.keys(cur.pages)[0];draw();}
function draw(){const d=cur,f=d.facts;
 const bl=new Set(f.filter(unk).map(x=>x.field)).size,low=f.filter(x=>x.confidence==="low"&&!unk(x)).length,cf=new Set(f.filter(x=>f.filter(y=>y.field===x.field&&y.value!==null).length>1).map(x=>x.field)).size;
 $("sum").innerHTML="<b>"+bl+" blocker"+(bl==1?"":"s")+"</b> · "+cf+" conflict · "+low+" low confidence";
 $("tabs").innerHTML=Object.keys(d.pages).map(k=>'<button class="'+(k===doc?"on":"")+'" data-d="'+k+'">'+k+"</button>").join("");
 const quotes=f.filter(x=>x.document===doc&&x.quote);
 $("doc").innerHTML=d.pages[doc].map((t,i)=>{let h=esc(t);quotes.filter(q=>q.page===i+1).forEach(q=>{const re=new RegExp(esc(q.quote).trim().split(/\s+/).map(w=>w.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")).join("\\s+"));
   h=h.replace(re,m=>'<mark class="'+(q.confidence==="low"?"bad":"")+'">'+m+"</mark>");});
   return '<div class="pg">Page '+(i+1)+"</div>"+h;}).join("");
 const sq=sel&&sel.quote?'<div class="note" style="margin-bottom:8px">Selected: <b>'+sel.field+"</b> from "+sel.document+" p."+sel.page+"</div>":"";
 $("facts").innerHTML=sq+f.map((x,i)=>'<div class="fact '+(x===sel?"sel":"")+'" data-i="'+i+'"><b>'+x.field+"</b> "+chips(x,f)+"<br>"+(x.value===null?'<i style="color:#999">empty</i>':esc(x.value))+(x.quote&&x.confidence==="low"?'<div class="note">Quote not found word for word, or value not supported by it.</div>':"")+"</div>").join("");}
$("case").innerHTML=Object.keys(DATA).map(k=>"<option>"+k+"</option>").join("");
$("case").onchange=e=>load(e.target.value);
$("tabs").onclick=e=>{if(e.target.dataset.d){doc=e.target.dataset.d;draw();}};
$("facts").onclick=e=>{const el=e.target.closest(".fact");if(el){sel=cur.facts[+el.dataset.i];doc=sel.document||doc;draw();}};
load(Object.keys(DATA)[0]);
</script></body></html>"""


def main(out: Path) -> None:
    cases = sorted(p for p in (AGENT / "cases").iterdir() if p.is_dir())
    data = {c.name: build(c) for c in cases}
    data = {"meridian": data.pop("meridian"), **data}
    data[SLIP] = build(AGENT / "cases" / "meridian", slip=True)
    blob = json.dumps(data).replace("</", "<\\/")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PAGE.replace("__DATA__", blob), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "demo" / "agent_viewer.html")
