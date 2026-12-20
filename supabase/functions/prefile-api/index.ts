import { createClient } from "npm:@supabase/supabase-js@2.95.0";
import { PDFDocument, StandardFonts, rgb } from "npm:pdf-lib@1.17.1";
import { analyze, slots } from "./analyze.ts";
const URL0 = Deno.env.get("SUPABASE_URL")!;
const keySet=(name:string)=>{try{return JSON.parse(Deno.env.get(name)||"{}").default}catch{return null}};
const PUBLIC=keySet("SUPABASE_PUBLISHABLE_KEYS")||Deno.env.get("SUPABASE_ANON_KEY")!;
const SECRET=keySet("SUPABASE_SECRET_KEYS")||Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const admin=createClient(URL0,SECRET,{auth:{persistSession:false,autoRefreshToken:false}});
const anon=()=>createClient(URL0,PUBLIC,{auth:{persistSession:false,autoRefreshToken:false}});
const MAX=20*1024*1024;
const labels=Object.fromEntries(slots), byLabel=Object.fromEntries(slots.map(([k,l])=>[l,k]));
const roleStaff=(u:any)=>["officer","legal","signatory","admin"].includes(u.role);
const epoch=(x:any)=>x?Date.parse(x)/1000:null;
const fmtCase=(c:any)=>"PF-"+String(c.case_no).padStart(5,"0");
const allowedOrigin=(o:string|null)=>!o||o==="https://prefile-isp-project.vercel.app"||o==="https://prefile-isp-project-isp-6d85.vercel.app"||o==="https://prefile-isp-project-git-main-isp-6d85.vercel.app"||/^https:\/\/prefile-isp-project-[a-z0-9-]+-isp-6d85\.vercel\.app$/.test(o);
class HttpError extends Error{status:number;constructor(status:number,msg:string){super(msg);this.status=status;}}
const fail=(status:number,msg:string):never=>{throw new HttpError(status,msg)};
function ok<T>(r:{data:T,error:any}):T{if(r.error){if(r.error.code==="P0001")fail(400,r.error.message);console.error("Database operation failed",r.error.code||"unknown");fail(500,"Database operation failed.");}return r.data;}
async function body(req:Request){const n=Number(req.headers.get("content-length")||0);if(n>100000)fail(413,"Request too large.");const t=await req.text();if(t.length>100000)fail(413,"Request too large.");let v;try{v=JSON.parse(t||"{}");}catch{fail(400,"Invalid JSON.");}if(!v||Array.isArray(v)||typeof v!=="object")fail(400,"Invalid request.");return v;}
function publicProfile(u:any){return {username:u.username,name:u.name,email:u.email,role:u.role,created_on:u.created_on};}
async function profile(user:any){
 let u=ok(await admin.from("users").select("*").eq("user_id",user.id).maybeSingle());
 if(u)return u;
 const name=String(user.user_metadata?.name||"Customer").trim().slice(0,120)||"Customer";
 const requested=String(user.user_metadata?.username||"").trim().toLowerCase();
 const fallback="user-"+user.id.replaceAll("-","").slice(0,24);
 const username=/^[a-z0-9][a-z0-9_-]{2,29}$/.test(requested)?requested:fallback;
 const base={user_id:user.id,email:user.email,username,name,role:"customer"};
 let r=await admin.from("users").insert(base).select().single();
 if(r.error?.code==="23505"){
   u=ok(await admin.from("users").select("*").eq("user_id",user.id).maybeSingle());
   if(u)return u;
   r=await admin.from("users").insert({...base,username:fallback}).select().single();
 }
 return ok(r);
}
async function caller(req:Request){
 const token=(req.headers.get("Authorization")||"").match(/^Bearer (.+)$/i)?.[1];
 if(!token)fail(401,"Please sign in.");
 const r=await anon().auth.getUser(token);
 if(r.error||!r.data.user||!r.data.user.email||!r.data.user.email_confirmed_at)fail(401,"Sign in with a verified email.");
 return {u:await profile(r.data.user),token};
}
async function ownerFor(username:string){const u=ok(await admin.from("users").select("user_id,username,name,role").eq("username",username).maybeSingle());if(!u)fail(404,"Case not found.");return u;}
async function loadCase(owner:any){
 const c=ok(await admin.from("cases").select("*").eq("user_id",owner.user_id).maybeSingle());
 if(!c)return {c:null,st:{},files:[],run:null,activity:[],problems:[]};
 const [state,files,activity]=await Promise.all([
   admin.from("case_state").select("data").eq("case_id",c.case_id).maybeSingle(),
   admin.from("case_files").select("*").eq("case_id",c.case_id).order("doc_type"),
   admin.from("activity").select("at,who,text").eq("case_id",c.case_id).order("at",{ascending:false}).limit(50)
 ]);
 const st=ok(state)?.data||{};
 const [run,problems]=st.run_id?await Promise.all([admin.from("agent_runs").select("*").eq("case_id",c.case_id).eq("run_id",st.run_id).maybeSingle(),admin.from("problems").select("agent,severity,what,field").eq("case_id",c.case_id).eq("run_id",st.run_id)]):[{data:null,error:null},{data:[],error:null}];
 return {c,st,files:ok(files)||[],run:ok(run),activity:(ok(activity)||[]).map((a:any)=>({...a,at:epoch(a.at)})),problems:ok(problems)||[]};
}
function slotsFor(files:any[]){return slots.map(([k,label])=>({label,file:files.find(d=>d.doc_type===k)?.file_name||null}));}
function denial(st:any){return st.denied?{by:st.denied.by,at:st.denied.at,reason:st.denied.reason,check:st.denied.check,reupload:(st.denied.reupload||[]).map((x:string)=>labels[x]||x)}:null;}
function staffSummary(owner:any,ctx:any){
 const {c,st,files,run}=ctx,d=denial(st), result=run?.results, stage=c.stage;
 const stands=result?.overall==="BLOCKER"&&st.c2?.mode!=="overridden";
 const overall=stage==="upload"?"Documents "+(files.filter((f:any)=>slots.slice(0,5).some(([k])=>k===f.doc_type)).length===5?"ready to send":"incomplete"):stage==="denied"?"Stopped at Check "+d.check:stage==="check1"?"Waiting for officer":stage==="done"?"Handed to the filing team":result?.overall||"Awaiting review";
 return {username:owner.username,case_no:fmtCase(c),customer:owner.name,stage,status:c.status,check1:st.c1?"READY":d?.check===1?"BLOCKER":null,check2:st.c2?(st.c2.mode==="overridden"?"OVERRIDDEN":"READY"):result?.overall||null,overall,updated:epoch(c.updated_on),stopped:stage==="denied"||stands};
}
function staffDetail(owner:any,ctx:any){
 const {c,st,files,run,activity}=ctx;if(!c)fail(404,"No such case.");
 const docs=slotsFor(files),result=run?.results,summary=staffSummary(owner,ctx);
 return {...summary,overall:result?.overall||null,path:result?.path||null,agents:result?.agents||[],c1:st.c1||null,c2:st.c2||null,handoff:st.handoff||null,denied:denial(st),blocker_stands:result?.overall==="BLOCKER"&&st.c2?.mode!=="overridden",docs:docs.slice(0,5),extras:docs.slice(5),report:run?owner.username+" staff report.pdf":null,activity};
}
function customerView(owner:any,ctx:any){
 const {c,st,files,run,problems}=ctx;const stage=c?.stage||"upload",docs=slotsFor(files),d=denial(st);
 const rep=d?{state:"stopped",reason:d.reason,problems:d.check===2?problems.filter((p:any)=>p.severity==="BLOCKER"):[],files:[],reupload:d.reupload}:st.c2?{state:"ready",files:files.map((f:any)=>f.file_name),problems:[],reason:"Officer review completed. Demo only."}:run?{state:"waiting"}:null;
 let banner=null;if(stage==="check1")banner={tone:"amber",title:"Your documents are with the bank officer",text:"The officer checks the documents before the agents run."};
 else if(stage==="check2")banner={tone:"amber",title:"Your case is with the legal officer",text:"Awaiting review."};
 else if(st.c2)banner={tone:"green",title:"Officer review completed",text:"Demo only. The bank makes the final decision."};
 return {case_no:c?fmtCase(c):null,stage,updated:epoch(c?.updated_on),docs:docs.slice(0,5),extras:docs.slice(5),report:rep,banner,denied_at:d?.check||null,reupload:d?.reupload||[],outputs:st.c2||d?.check===2?[owner.username+" report.pdf"]:[]};
}
async function pdfFor(owner:any,ctx:any,staff:boolean){
 const pdf=await PDFDocument.create(),font=await pdf.embedFont(StandardFonts.Helvetica);let page:any,y=0;
 const line=(v:any)=>{const s=String(v??"").replace(/[^\x20-\x7E]/g," ").trim();for(let i=0;i<Math.max(1,s.length);i+=88){if(y<60){page=pdf.addPage([595,842]);y=790;}page.drawText(s.slice(i,i+88)||" ",{x:44,y,font,size:11,color:rgb(0.13,0.19,0.27)});y-=16;}};
 line("PreFile | Synthetic demonstration report");line("Not legal advice; people decide and file.");line("Case: "+fmtCase(ctx.c));line("Customer: "+owner.name);line("Stage: "+ctx.c.stage);line("");
 if(staff){for(const a of ctx.run?.results?.agents||[]){line(a.agent+": "+a.result);line(a.reason);line("");}line(ctx.run?.reader||"");}
 else{const view=customerView(owner,ctx);line(view.report?.state==="stopped"?"Case stopped":"Officer review completed");if(view.report?.reason)line(view.report.reason);for(const p of view.report?.problems||[])line(p.what);}
 if(ctx.st.c2){line("Legal officer decision: "+ctx.st.c2.mode);line("Recorded by "+ctx.st.c2.by);if(ctx.st.c2.reason)line(ctx.st.c2.reason);}
 line("");line("PreFile does not file cases.");return await pdf.save();
}
function checkSlot(name:string){
 const s=name.toLowerCase();const entry=slots.find(([k])=>s.includes(k));if(!entry)fail(400,"Unknown document slot.");return entry[0];
}
function verifyHeader(bytes:Uint8Array,name:string){
 if(!bytes.length||bytes.length>MAX)fail(413,"Choose a nonempty file up to 20 MB.");
 const low=name.toLowerCase();
 if(low.endsWith(".pdf")&&new TextDecoder().decode(bytes.slice(0,5))==="%PDF-")return "application/pdf";
 if(low.endsWith(".png")&&[137,80,78,71,13,10,26,10].every((x,i)=>bytes[i]===x))return "image/png";
 if(/\.(jpg|jpeg)$/.test(low)&&bytes[0]===255&&bytes[1]===216&&bytes[2]===255)return "image/jpeg";
 fail(400,"The uploaded file is not a supported PDF, PNG or JPEG.");
}

Deno.serve(async(req:Request)=>{
 const origin=req.headers.get("origin");
 const cors:Record<string,string>={"Access-Control-Allow-Origin":origin&&allowedOrigin(origin)?origin:"https://prefile-isp-project.vercel.app","Vary":"Origin","Access-Control-Allow-Headers":"authorization,apikey,content-type,x-filename,x-client-info","Access-Control-Allow-Methods":"GET,POST,OPTIONS","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"};
 const json=(data:any,status=200)=>new Response(JSON.stringify(data),{status,headers:{...cors,"Content-Type":"application/json"}});
 try{
  if(!allowedOrigin(origin))fail(403,"Origin not allowed.");
  if(req.method==="OPTIONS")return new Response(null,{status:204,headers:cors});
  const url=new URL(req.url);let path=url.pathname.replace(/^\/(?:functions\/v1\/)?prefile-api/,"");
  path=path.replace(/^\/api/,"")||"/";
  if(req.method==="GET"&&(path==="/health"||path==="/")){const probe=await admin.from("categories").select("category_id").limit(1);if(probe.error)return json({ok:false,service:"PreFile",database:"unavailable"},503);return json({ok:true,service:"PreFile",version:"1.0-cloud-demo",database:"connected",synthetic_only:true});}
  if(req.method==="POST"&&path==="/signup"){
   const d=await body(req);const email=String(d.email||"").trim().toLowerCase(),name=String(d.name||"").trim(),username=String(d.username||"").trim().toLowerCase(),password=String(d.password||"");
   if(!/^[a-z0-9][a-z0-9_-]{2,29}$/.test(username)||!name||name.length>120||!email||email.length>254||password.length<8||password.length>200)fail(400,"Invalid account details.");
   const r=await anon().auth.signUp({email,password,options:{data:{name,username},emailRedirectTo:"https://prefile-isp-project.vercel.app/login.html"}});
   if(r.error)fail(400,"Could not create the account. Check the details or try again later.");
   if(r.data.session&&r.data.user?.email_confirmed_at){const u=await profile(r.data.user);return json({ok:true,role:u.role,session:r.data.session});}
   return json({ok:true,confirmation_required:true,message:"Check your email to confirm the account, then sign in."});
  }
  if(req.method==="POST"&&path==="/login"){
   const d=await body(req);let email=String(d.id||"").trim().toLowerCase(),password=String(d.password||"");
   if(!email.includes("@")){const p=ok(await admin.from("users").select("email").eq("username",email).maybeSingle());if(!p)fail(401,"Invalid login or unverified email.");email=p.email;}
   const r=await anon().auth.signInWithPassword({email,password});
   if(r.error||!r.data.user?.email_confirmed_at||!r.data.session)fail(401,"Invalid login or unverified email.");
   const u=await profile(r.data.user);
   if((d.portal==="staff"&&!roleStaff(u))||(d.portal==="customer"&&u.role!=="customer"&&u.role!=="admin"))fail(403,"Use the correct portal.");
   return json({ok:true,role:u.role,session:r.data.session});
  }
  if(req.method==="POST"&&path==="/refresh"){
    const d=await body(req),r=await anon().auth.refreshSession({refresh_token:String(d.refresh_token||"")});
    if(r.error||!r.data.session)fail(401,"Session expired. Sign in again.");return json({session:r.data.session});
  }
  // Everything after here requires a freshly validated Supabase Auth user.
  const {u,token}=await caller(req);
  if(req.method==="POST"&&path==="/logout"){
   await admin.auth.admin.signOut(token,"local");
   return json({ok:true});
  }
  if(req.method==="GET"&&path==="/me")return json(publicProfile(u));
  const staff=path.startsWith("/staff/");
  if(staff&&!roleStaff(u))fail(403,"Staff access required.");
  const customer=u.role==="customer"||u.role==="admin";
  if(req.method==="GET"&&path==="/case"){if(!customer)fail(403,"Customer access required.");return json(customerView(u,await loadCase(u)));}
  if(req.method==="GET"&&path==="/files"){const c=await loadCase(u);return json({uploads:c.files.map((f:any)=>f.file_name),outputs:customerView(u,c).outputs});}
  if(req.method==="POST"&&path==="/upload"){
   if(!customer)fail(403,"Customer access required.");
   let name:string;try{name=decodeURIComponent(req.headers.get("x-filename")||"");}catch{fail(400,"Invalid filename.");}
   if(!name||name.length>120||/[\/\\\x00-\x1f]/.test(name))fail(400,"Invalid filename.");
   if(Number(req.headers.get("content-length")||0)>MAX)fail(413,"Maximum upload is 20 MB.");
   const docType=checkSlot(name),bytes=new Uint8Array(await req.arrayBuffer()),mime=verifyHeader(bytes,name);
   const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),b=>b.toString(16).padStart(2,"0")).join("");
   const path0=u.user_id+"/"+crypto.randomUUID()+"/"+name;
   ok(await admin.storage.from("prefile-documents").upload(path0,bytes,{contentType:mime,upsert:false}));
   const r=await admin.rpc("prefile_record_upload",{p_actor:u.user_id,p_type:docType,p_name:name,p_path:path0,p_mime:mime,p_size:bytes.length,p_hash:digest});
   if(r.error){await admin.storage.from("prefile-documents").remove([path0]);ok(r);}
   if(r.data?.old_path)await admin.storage.from("prefile-documents").remove([r.data.old_path]);return json({ok:true,name});
  }
  if(req.method==="POST"&&path==="/run"){if(!customer)fail(403,"Customer access required.");return json(ok(await admin.rpc("prefile_action",{p_actor:u.user_id,p_owner:u.user_id,p_action:"submit"})));}
  if(req.method==="GET"&&path==="/staff/customers"){const users=ok(await admin.from("users").select("username,name,created_on").eq("role","customer").order("name"));return json({customers:users});}
  if(req.method==="GET"&&path==="/staff/cases"){
   const cases=ok(await admin.from("cases").select("user_id").order("updated_on",{ascending:false}).limit(250));
   const all=await Promise.all(cases.map(async(x:any)=>{const who=ok(await admin.from("users").select("user_id,name,username").eq("user_id",x.user_id).single());return staffSummary(who,await loadCase(who));}));
   return json({cases:all,total:all.length,wait1:all.filter(x=>x.stage==="check1").length,wait2:all.filter(x=>x.stage==="check2").length,stopped:all.filter(x=>x.stopped).length});
  }
  if(req.method==="GET"&&path==="/staff/case"){const who=await ownerFor(url.searchParams.get("u")||"");return json(staffDetail(who,await loadCase(who)));}
  if(req.method==="POST"&&["/staff/check1","/staff/check2","/staff/check3"].includes(path)){
   const d=await body(req),who=await ownerFor(String(d.u||"")),check=path.slice(-1),role=({1:"officer",2:"legal",3:"signatory"} as any)[check];
   if(u.role!==role&&u.role!=="admin")fail(403,"Your role cannot perform this check.");
   const action=check==="3"?"handoff":"check"+check+"_"+String(d.action||"");
   const allowed=["check1_approve","check1_reject","check2_approve","check2_override","check2_deny","handoff"];
   if(!allowed.includes(action))fail(400,"Unknown action.");
   const reason=String(d.reason||"").trim().slice(0,500),files=Array.isArray(d.files)?d.files.map((x:any)=>byLabel[String(x)]).filter(Boolean):[];
   const args:any={p_actor:u.user_id,p_owner:who.user_id,p_action:action,p_reason:reason,p_files:files};
   if(action==="check1_approve"){const ctx=await loadCase(who);if(ctx.c?.stage!=="check1")fail(409,"Case is not at Check 1.");const a=await analyze(admin,ctx.files);args.p_results=a.results;args.p_facts=a.facts;args.p_problems=a.problems;}
   return json(ok(await admin.rpc("prefile_action",args)));
  }
  if(req.method==="GET"&&path==="/file"){
   const userParam=url.searchParams.get("u"),who=userParam&&roleStaff(u)?await ownerFor(userParam):u;
   const ctx=await loadCase(who),kind=url.searchParams.get("kind"),name=url.searchParams.get("name");
   if(kind==="uploads"){const f=ctx.files.find((x:any)=>x.file_name===name);if(!f)fail(404,"File not found.");const data=ok(await admin.storage.from("prefile-documents").createSignedUrl(f.path,60));return json({url:data.signedUrl});}
   if(kind==="outputs"){
    const isStaff=name===who.username+" staff report.pdf";
    const isCustomer=name===who.username+" report.pdf";
    if(!ctx.c||isStaff&&(!roleStaff(u)||!ctx.run)||isCustomer&&!(ctx.st.c2||ctx.st.denied?.check===2)||!isCustomer&&!isStaff)fail(404,"Report not found.");
    return new Response(await pdfFor(who,ctx,isStaff),{headers:{...cors,"Content-Type":"application/pdf","Content-Disposition":"inline; filename=\"prefile-report.pdf\""}});
   }
   fail(404,"File not found.");
  }
  return json({error:"Not found."},404);
 }catch(e){if(e instanceof HttpError)return json({error:e.message},e.status);console.error("Unhandled backend error",e instanceof Error?e.name:"unknown");return json({error:"Something went wrong on the server."},500);}
});
