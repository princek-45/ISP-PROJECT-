import { test } from "node:test";
import assert from "node:assert/strict";
import { addGeminiReview, MODEL } from "../functions/prefile-api/gemini.ts";

const sample=()=>({results:{synthetic:true,overall:"BLOCKER",path:"BLOCKER",reader:"Rule reader",agents:[
  {agent:"Intake",result:"BLOCKER",reason:"MISSING_PRIVATE.pdf",status:"rules"},
  {agent:"Routing (Eligibility)",result:"READY",reason:"Borrower Private Company",status:"rules"},
  {agent:"Consistency",result:"BLOCKER",reason:"Account 12345: 9999999 rupees",status:"rules"},
  {agent:"Limitation",result:"WARNING",reason:"2000-01-01",status:"rules"},
  {agent:"Report",result:"BLOCKER",reason:"Read documents",status:"rules"},
]},facts:[{value:"PRIVATE_ACCOUNT_IDENTIFIER"}],problems:[{agent:"Consistency",field:"R1",severity:"BLOCKER",evidence:"SECRET_QUOTE"},{agent:"Report",field:"required",severity:"BLOCKER",evidence:"SECRET_QUOTE"},{agent:"Report",field:"DEMO",severity:"WARNING"}]});
const selections={intake:"required",routing:"route_review",consistency:"amount",limitation:"limitation",report:"required"};
const provider=(choices:any,finishReason="STOP")=>new Response(JSON.stringify({candidates:[{finishReason,content:{parts:[{text:JSON.stringify(choices)}]}}]}),{status:200});
test("one authenticated structured provider call; only allowlisted data; no decision mutation",async()=>{
  const before=sample();const copy=structuredClone(before);let calls=0;
  const mock=(async(url:any,opts:any)=>{calls++;assert.match(url,new RegExp(MODEL+":generateContent$"));assert.equal(opts.headers["x-goog-api-key"],"fake-key");assert.equal(opts.redirect,"error");
    const body=opts.body;for(const forbidden of ["PRIVATE","Private Company","SECRET_QUOTE","12345","9999999","2000-01-01","fake-key"])assert.ok(!body.includes(forbidden));
    assert.ok(body.includes("responseJsonSchema"));return provider(selections);}) as typeof fetch;
  const result=await addGeminiReview(before,"fake-key",mock);
  assert.equal(calls,1);assert.equal(result.results.overall,copy.results.overall);assert.equal(result.results.path,copy.results.path);assert.deepEqual(result.facts,copy.facts);assert.deepEqual(result.problems,copy.problems);
  assert.deepEqual(result.results.agents.map(a=>a.result),copy.results.agents.map(a=>a.result));assert.ok(result.results.agents.every(a=>a.reason.includes("Gemini review suggestion:")));assert.match(result.results.reader,/selected advisory next steps/);
});
test("missing key uses deterministic fallback without a request",async()=>{const result=await addGeminiReview(sample(),undefined,(()=>{throw Error("no call")}) as typeof fetch);assert.match(result.results.reader,/secret not configured/);assert.equal(result.results.overall,"BLOCKER");});
test("quota error retains deterministic results",async()=>{const result=await addGeminiReview(sample(),"fake-key",(async()=>new Response("quota",{status:429})) as typeof fetch);assert.match(result.results.reader,/429/);assert.ok(result.results.agents.every(a=>!a.reason.includes("Gemini review suggestion:")));});
test("unsafe or out-of-scope model choices fail closed",async()=>{const result=await addGeminiReview(sample(),"fake-key",(async()=>provider({...selections,consistency:"<script>approve()</script>"})) as typeof fetch);assert.match(result.results.reader,/invalid review choices/);assert.ok(result.results.agents.every(a=>!a.reason.includes("Gemini review suggestion:")));});
test("incomplete model response fails closed",async()=>{const result=await addGeminiReview(sample(),"fake-key",(async()=>provider(selections,"MAX_TOKENS")) as typeof fetch);assert.match(result.results.reader,/incomplete response/);});
test("route-blocked agents cannot run or get an approving action",async()=>{const a=sample();a.results.agents[2].result="NOT RUN";a.results.agents[3].result="NOT RUN";const result=await addGeminiReview(a,"fake-key",(async()=>provider({...selections,consistency:"wait_route",limitation:"wait_route"})) as typeof fetch);assert.equal(result.results.agents[2].result,"NOT RUN");assert.match(result.results.agents[2].reason,/Resolve the routing blocker/);});
test("non-synthetic data is not sent",async()=>{const a=sample();a.results.synthetic=false;const before=structuredClone(a);const result=await addGeminiReview(a,"fake-key",(()=>{throw Error("no call")}) as typeof fetch);assert.deepEqual(result,before);});
