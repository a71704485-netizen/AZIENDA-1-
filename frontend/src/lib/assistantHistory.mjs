export function assistantHistoryKey(userId, companyId) {
  if (!userId || !companyId) return null;
  return `erp-assistant-history:v1:${encodeURIComponent(userId)}:${encodeURIComponent(companyId)}`;
}
export function loadAssistantHistory(storage,key){
  if(!key)return[];
  const raw=storage.getItem(key); if(!raw)return[];
  let sessions; try{sessions=JSON.parse(raw)}catch{throw new Error("Saved assistant history is invalid.");}
  if(!Array.isArray(sessions))throw new Error("Saved assistant history has an unsupported format.");
  return sessions.filter(s=>s&&typeof s.id==="string"&&typeof s.title==="string"&&Array.isArray(s.messages)).slice(0,30).map(s=>({...s,messages:s.messages.filter(m=>m&&["user","assistant"].includes(m.role)&&typeof m.content==="string").slice(-60)}));
}
export function saveAssistantHistory(storage,key,sessions){
  if(!key)return;
  storage.setItem(key,JSON.stringify(sessions.slice(0,30).map(s=>({...s,messages:s.messages.slice(-60)}))));
}
