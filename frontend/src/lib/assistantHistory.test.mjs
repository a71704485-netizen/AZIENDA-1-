import test from "node:test";
import assert from "node:assert/strict";
import {assistantHistoryKey,loadAssistantHistory,saveAssistantHistory} from "./assistantHistory.mjs";
test("history is company and user scoped",()=>{assert.notEqual(assistantHistoryKey("u","a"),assistantHistoryKey("u","b"))});
test("history filters tool records",()=>{const map=new Map();const s={getItem:k=>map.get(k)||null,setItem:(k,v)=>map.set(k,v)};const key=assistantHistoryKey("u","a");saveAssistantHistory(s,key,[{id:"1",title:"test",messages:[{role:"user",content:"hi"},{role:"tool",content:"secret"},{role:"assistant",content:"ok"}]}]);assert.deepEqual(loadAssistantHistory(s,key)[0].messages.map(m=>m.role),["user","assistant"])});
