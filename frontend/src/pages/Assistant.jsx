import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { API_BASE_URL } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { useAuth } from "@/context/AuthContext";
import { Card, Btn, PageHeader } from "@/components/common";
import { Sparkles, Send, Plus, Trash2, MessageSquare, Square } from "lucide-react";
import { assistantHistoryKey, loadAssistantHistory, saveAssistantHistory } from "@/lib/assistantHistory.mjs";

const SUGGESTIONS=["Which invoices are overdue?","Show low-stock products.","Find the latest orders.","Summarise this month's expenses."];
function Bubble({m,i}){const mine=m.role==="user";return <div className={`flex ${mine?"justify-end":"justify-start"}`} data-testid={`chat-message-${i}`}><div className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap leading-relaxed ${mine?"bg-primary text-white rounded-br-sm":"bg-white border border-border text-slate-700 rounded-bl-sm"}`}>{m.content||<span className="text-slate-400">Thinking…</span>}</div></div>}
function SessionList({sessions,active,onPick,onNew,onDelete}){return <Card className="p-3 h-full flex flex-col"><Btn onClick={onNew} className="w-full mb-3" data-testid="new-chat-btn"><Plus size={16}/>New chat</Btn><div className="space-y-1 overflow-y-auto flex-1">{sessions.length===0&&<p className="px-2 text-xs text-slate-400">No conversations saved in this browser.</p>}{sessions.map(s=><div key={s.id} className={`group flex items-center gap-2 rounded-lg px-2 py-2 cursor-pointer text-sm ${active===s.id?"bg-blue-50 text-primary":"hover:bg-slate-50 text-slate-600"}`} onClick={()=>onPick(s.id)}><MessageSquare size={14}/><div className="flex-1 min-w-0"><p className="truncate font-semibold">{s.title}</p><p className="text-[10px] text-slate-400">{fmtDateTime(s.updated_at)}</p></div><button type="button" onClick={e=>{e.stopPropagation();onDelete(s.id)}} className="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-red-600" aria-label={`Delete ${s.title}`}><Trash2 size={13}/></button></div>)}</div></Card>}
function createSessionId(){return globalThis.crypto?.randomUUID?.()||`chat-${Date.now()}-${Math.random().toString(36).slice(2)}`}

export default function Assistant(){
  const {user}=useAuth();
  const historyKey=assistantHistoryKey(user?.id,user?.company_id);
  const [sessions,setSessions]=useState([]);
  const [loadedKey,setLoadedKey]=useState(null);
  const [sid,setSid]=useState(null);
  const [input,setInput]=useState("");
  const [busy,setBusy]=useState(false);
  const [status,setStatus]=useState("");
  const endRef=useRef(null);
  const controllerRef=useRef(null);
  const messages=sessions.find(s=>s.id===sid)?.messages||[];
  useEffect(()=>{
    controllerRef.current?.abort();setBusy(false);setStatus("");setSid(null);
    if(!historyKey){setSessions([]);setLoadedKey(null);return}
    try{setSessions(loadAssistantHistory(window.localStorage,historyKey));setLoadedKey(historyKey)}catch(e){setSessions([]);setLoadedKey(null);toast.error(e.message)}
  },[historyKey]);
  useEffect(()=>{
    if(!historyKey||loadedKey!==historyKey)return;
    const timer=setTimeout(()=>{try{saveAssistantHistory(window.localStorage,historyKey,sessions)}catch{toast.error("Assistant history could not be saved.")}},350);
    return()=>clearTimeout(timer);
  },[historyKey,loadedKey,sessions]);
  useEffect(()=>{endRef.current?.scrollIntoView({behavior:"smooth"})},[messages]);
  useEffect(()=>()=>controllerRef.current?.abort(),[]);

  const updateSession=(id,updater)=>setSessions(current=>current.map(s=>s.id===id?updater(s):s));
  const append=(id,text)=>updateSession(id,s=>{const updated=[...s.messages];const i=updated.length-1;if(i<0||updated[i].role!=="assistant")return s;updated[i]={...updated[i],content:updated[i].content+text};return {...s,messages:updated,updated_at:new Date().toISOString()}});
  const startNew=()=>{controllerRef.current?.abort();setBusy(false);setStatus("");setSid(null)};
  const remove=id=>{if(!window.confirm("Remove this conversation from this browser?"))return;setSessions(c=>c.filter(s=>s.id!==id));if(sid===id)setSid(null)};
  const send=async text=>{
    const message=(text??input).trim();if(!message||busy)return;
    const existing=sessions.find(s=>s.id===sid);const sessionId=sid||createSessionId();const previous=existing?.messages||[];
    const next=[...previous,{role:"user",content:message},{role:"assistant",content:""}];
    setSessions(c=>[{id:sessionId,title:existing?.title||message.slice(0,60),created_at:existing?.created_at||new Date().toISOString(),updated_at:new Date().toISOString(),messages:next},...c.filter(s=>s.id!==sessionId)].slice(0,30));
    setSid(sessionId);setInput("");setBusy(true);setStatus("Connecting to the read-only ERP assistant...");
    const controller=new AbortController();controllerRef.current=controller;
    try{
      const response=await fetch(`${API_BASE_URL}/assistant/chat`,{method:"POST",credentials:"include",signal:controller.signal,headers:{"Content-Type":"application/json",Authorization:`Bearer ${localStorage.getItem("token")||""}`},body:JSON.stringify({message,session_id:sessionId,history:previous.filter(m=>["user","assistant"].includes(m.role)&&m.content).slice(-12)})});
      if(!response.ok){const d=await response.json().catch(()=>({}));throw new Error(d.detail||`Assistant request failed (${response.status}).`)}
      if(!response.body)throw new Error("The assistant returned no response stream.");
      const reader=response.body.getReader(),decoder=new TextDecoder();let buffer="";
      while(true){const{value,done}=await reader.read();if(done)break;buffer+=decoder.decode(value,{stream:true});const chunks=buffer.split(/\r?\n\r?\n/);buffer=chunks.pop()||"";for(const chunk of chunks){if(!chunk.startsWith("data: "))continue;const ev=JSON.parse(chunk.slice(6));if(ev.type==="delta"){append(sessionId,ev.content);setStatus("")}else if(ev.type==="status"){setStatus(ev.content)}else if(ev.type==="error"){append(sessionId,`\n\n⚠ ${ev.message}`);setStatus("");toast.error(ev.message)}}}
    }catch(e){if(e.name==="AbortError"){setStatus("Response stopped.")}else{append(sessionId,`⚠ ${e.message}`);toast.error(e.message);setStatus("")}}finally{if(controllerRef.current===controller)controllerRef.current=null;setBusy(false)}
  };
  return <div><PageHeader title="AI ERP Assistant" subtitle="Read-only ERP searches · history stays in this browser and company"/><div className="grid grid-cols-1 lg:grid-cols-4 gap-4 h-[calc(100vh-13rem)] min-h-[480px]"><div className="hidden lg:block"><SessionList sessions={sessions} active={sid} onPick={id=>{if(!busy)setSid(id)}} onNew={startNew} onDelete={remove}/></div><Card className="lg:col-span-3 flex flex-col overflow-hidden bg-slate-50/60"><div className="flex-1 overflow-y-auto p-5 space-y-4" data-testid="chat-messages">{messages.length===0?<div className="h-full flex flex-col items-center justify-center text-center"><div className="h-14 w-14 rounded-2xl bg-primary/10 text-primary flex items-center justify-center mb-4"><Sparkles size={26}/></div><p className="font-bold text-slate-800">Ask about your active company.</p><p className="text-xs text-slate-400 mt-1 mb-5">Only records your account is allowed to read are searched. This assistant cannot change ERP data.</p><div className="grid sm:grid-cols-2 gap-2 max-w-xl w-full">{SUGGESTIONS.map((s,i)=><button key={s} type="button" onClick={()=>send(s)} className="text-left text-sm rounded-xl border border-border bg-white px-4 py-3 hover:border-primary">{s}</button>)}</div></div>:messages.map((m,i)=><Bubble key={i} m={m} i={i}/>)}{status&&<p className="text-xs text-slate-400" role="status">{status}</p>}<div ref={endRef}/></div><form onSubmit={e=>{e.preventDefault();send()}} className="border-t border-border bg-white p-3 flex gap-2"><input value={input} onChange={e=>setInput(e.target.value)} placeholder="Ask about invoices, customers, payments, stock..." disabled={busy} className="flex-1 rounded-lg border border-input px-3 py-2.5 text-sm outline-none"/>{busy?<Btn type="button" variant="outline" onClick={()=>controllerRef.current?.abort()}><Square size={15}/>Stop</Btn>:<Btn type="submit" disabled={!input.trim()}><Send size={16}/>Send</Btn>}</form></Card></div></div>
}
