const MODEL_ID = "@cf/zai-org/glm-4.7-flash";
const ALLOWED_TOOLS = new Set(["search_invoices","search_customers","search_payments","search_orders","search_expenses","search_stock","search_production"]);

function jsonResponse(body, status = 200) {
  return Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
}

function secretsMatch(candidate, expected) {
  if (!candidate || !expected) return false;
  const left = new TextEncoder().encode(candidate);
  const right = new TextEncoder().encode(expected);
  let difference = left.length ^ right.length;
  for (let i = 0; i < Math.max(left.length, right.length); i++) {
    difference |= (left[i] || 0) ^ (right[i] || 0);
  }
  return difference === 0;
}

function validRequest(body) {
  if (!Array.isArray(body.messages) || body.messages.length < 1 || body.messages.length > 30) return false;
  if (!body.messages.every((m) => m && ["system","user","assistant","tool"].includes(m.role) && typeof m.content === "string" && m.content.length <= 16000)) return false;
  if (body.tools !== undefined && (!Array.isArray(body.tools) || body.tools.length > ALLOWED_TOOLS.size || !body.tools.every((t) => t?.type === "function" && ALLOWED_TOOLS.has(t.function?.name) && typeof t.function?.parameters === "object"))) return false;
  return true;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname !== "/v1/chat/completions") return jsonResponse({error:"Not found."},404);
    if (request.method !== "POST") return jsonResponse({error:"Method not allowed."},405);
    if (env.ZERO_COST_MODE !== "enabled") return jsonResponse({error:"AI gateway is disabled until zero-cost mode is explicitly enabled."},503);
    if (!env.ERP_AI_GATEWAY_SECRET || !env.AI) return jsonResponse({error:"AI gateway is not configured."},503);
    if (!secretsMatch(request.headers.get("Authorization")?.replace(/^Bearer\s+/i,""), env.ERP_AI_GATEWAY_SECRET)) return jsonResponse({error:"Unauthorized."},401);
    let raw = await request.text();
    if (new TextEncoder().encode(raw).length > 64*1024) return jsonResponse({error:"Request is too large."},413);
    let body;
    try { body = JSON.parse(raw); } catch { return jsonResponse({error:"Invalid JSON request."},400); }
    if (!validRequest(body)) return jsonResponse({error:"Invalid AI request or unsupported tool."},400);
    const input = {
      messages: body.messages,
      max_completion_tokens: 512,
      temperature: 0.1,
      stream: body.stream === true,
      chat_template_kwargs: { enable_thinking: false },
    };
    if (body.tools?.length) {
      input.tools = body.tools;
      input.tool_choice = "auto";
      input.parallel_tool_calls = false;
    }
    try {
      const result = await env.AI.run(MODEL_ID, input);
      if (body.stream === true) {
        return new Response(result, { headers: {"Content-Type":"text/event-stream; charset=utf-8","Cache-Control":"no-store, no-transform","X-Accel-Buffering":"no"} });
      }
      return new Response(JSON.stringify(result), { headers: {"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store"} });
    } catch (error) {
      const message = String(error?.message || "");
      if (/(402|429|quota|rate.?limit|daily.?limit|neurons)/i.test(message)) {
        return jsonResponse({error:"Cloudflare Workers AI free quota or rate limit was reached. No paid fallback was used."},429);
      }
      return jsonResponse({error:"Cloudflare Workers AI request failed. No fallback provider was contacted."},502);
    }
  }
};
