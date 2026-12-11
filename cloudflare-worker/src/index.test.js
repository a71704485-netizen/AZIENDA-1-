import test from "node:test";
import assert from "node:assert/strict";
import worker from "./index.js";

const secret="test-secret";
const env=(overrides={})=>({ZERO_COST_MODE:"enabled",ERP_AI_GATEWAY_SECRET:secret,AI:{run:async()=>({choices:[{message:{content:"ok"}}]})},...overrides});
const request=(body={messages:[{role:"user",content:"hello"}]},authorization=`Bearer ${secret}`)=>new Request("https://gateway.test/v1/chat/completions",{method:"POST",headers:{Authorization:authorization,"Content-Type":"application/json"},body:JSON.stringify(body)});

test("fails closed until zero cost is enabled",async()=>{
  let called=false;
  const response=await worker.fetch(request(),env({ZERO_COST_MODE:"disabled",AI:{run:async()=>{called=true}}}));
  assert.equal(response.status,503);assert.equal(called,false);
});
test("requires gateway secret",async()=>{
  const response=await worker.fetch(request(undefined,"Bearer wrong"),env());
  assert.equal(response.status,401);
});
test("uses fixed model and rejects write tools",async()=>{
  let model;let input;
  const response=await worker.fetch(request({messages:[{role:"user",content:"find"}],tools:[{type:"function",function:{name:"search_invoices",parameters:{type:"object"}}}]}),env({AI:{run:async(m,i)=>{model=m;input=i;return{choices:[{message:{content:"ok"}}]}}}}));
  assert.equal(response.status,200);assert.equal(model,"@cf/zai-org/glm-4.7-flash");assert.equal(input.tools[0].function.name,"search_invoices");
  const rejected=await worker.fetch(request({messages:[{role:"user",content:"create"}],tools:[{type:"function",function:{name:"create_invoice",parameters:{type:"object"}}}]}),env());
  assert.equal(rejected.status,400);
});
test("forwards greetings to the model instead of returning a fixed response",async()=>{
  let input;
  const response=await worker.fetch(request({messages:[{role:"user",content:"Hi"}]}),env({AI:{run:async(_model,body)=>{input=body;return{choices:[{message:{content:"Hello from the model"}}]}}}}));
  assert.equal(response.status,200);
  assert.equal(input.messages[0].content,"Hi");
  assert.equal((await response.json()).choices[0].message.content,"Hello from the model");
});
test("preserves the model's streaming response",async()=>{
  const stream=new ReadableStream({start(controller){controller.enqueue(new TextEncoder().encode('data: {"choices":[{"delta":{"content":"Hello"}}]}\n\n'));controller.close()}});
  const response=await worker.fetch(request({messages:[{role:"user",content:"Hi"}],stream:true}),env({AI:{run:async()=>stream}}));
  assert.equal(response.status,200);
  assert.match(response.headers.get("Content-Type"),/text\/event-stream/);
  assert.match(await response.text(),/"content":"Hello"/);
});
test("returns quota error without fallback",async()=>{
  const response=await worker.fetch(request(),env({AI:{run:async()=>{throw new Error("neuron quota exceeded")}}}));
  assert.equal(response.status,429);assert.match((await response.json()).error,/No paid fallback/);
});
