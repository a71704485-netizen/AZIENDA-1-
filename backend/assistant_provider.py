import json
import os
from typing import Any, AsyncIterator, Dict, List
import httpx


class AssistantProviderError(Exception):
    def __init__(self, detail: str, status_code: int = 502):
        super().__init__(detail)
        self.status_code = status_code


def _provider_config():
    url = os.getenv("CLOUDFLARE_AI_GATEWAY_URL", "").strip()
    secret = os.getenv("CLOUDFLARE_AI_GATEWAY_SECRET", "").strip()
    zero_cost_confirmed = os.getenv("CLOUDFLARE_AI_ZERO_COST_CONFIRMED", "").lower() == "true"
    if not url or not secret or not zero_cost_confirmed:
        raise AssistantProviderError("The Cloudflare AI gateway is not configured in verified zero-cost mode.", 503)
    if not url.startswith("https://"):
        raise AssistantProviderError("The Cloudflare AI gateway URL must use HTTPS.", 503)
    return url, secret


def ensure_assistant_provider_configured():
    _provider_config()


def _sse_payload(data: str):
    if not data or data == "[DONE]":
        return None
    try:
        return json.loads(data)
    except json.JSONDecodeError as error:
        raise AssistantProviderError("Cloudflare returned an invalid streaming response.") from error


def _provider_error(response: httpx.Response):
    if response.status_code in {402, 429}:
        return AssistantProviderError(
            "Cloudflare Workers AI free quota or rate limit was reached. Try again later; no paid fallback was used.",
            429,
        )
    return AssistantProviderError(
        f"Cloudflare AI gateway failed with status {response.status_code}; no fallback provider was used.",
        502,
    )


async def stream_assistant_completion(
    messages: List[Dict[str, Any]],
    tools: List[Dict[str, Any]],
) -> AsyncIterator[Dict[str, Any]]:
    url, secret = _provider_config()
    payload = {
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto",
        "stream": True,
        "max_completion_tokens": 512,
        "temperature": 0.1,
        "parallel_tool_calls": False,
    }
    timeout = httpx.Timeout(connect=5, read=90, write=15, pool=5)
    tool_calls = {}
    full_content = []
    received_event = False

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream(
                "POST", url,
                headers={
                    "Authorization": f"Bearer {secret}",
                    "User-Agent": "superiqfoam-erp-assistant/1.0",
                },
                json=payload,
            ) as response:
                if response.status_code >= 400:
                    await response.aread()
                    raise _provider_error(response)
                data_lines = []

                async def consume_event(data):
                    nonlocal received_event
                    result = _sse_payload(data)
                    if result is None:
                        return
                    received_event = True
                    if result.get("error"):
                        raise AssistantProviderError("Cloudflare Workers AI could not complete the request.", 502)
                    choices = result.get("choices") or []
                    if not choices:
                        return
                    choice = choices[0]
                    delta = choice.get("delta") or choice.get("message") or {}
                    content = delta.get("content")
                    if isinstance(content, str) and content:
                        full_content.append(content)
                        yield {"type": "delta", "content": content}
                    for partial in delta.get("tool_calls") or []:
                        index = partial.get("index", 0)
                        call = tool_calls.setdefault(index, {
                            "id": "",
                            "type": "function",
                            "function": {"name": "", "arguments": ""},
                        })
                        if partial.get("id"):
                            call["id"] = partial["id"]
                        function = partial.get("function") or {}
                        if function.get("name"):
                            call["function"]["name"] += function["name"]
                        arguments = function.get("arguments")
                        if isinstance(arguments, str):
                            call["function"]["arguments"] += arguments
                        elif arguments is not None:
                            call["function"]["arguments"] += json.dumps(arguments)

                async for line in response.aiter_lines():
                    if line == "":
                        if data_lines:
                            async for event in consume_event("\n".join(data_lines)):
                                yield event
                            data_lines = []
                    elif line.startswith("data:"):
                        data_lines.append(line[5:].lstrip())
                if data_lines:
                    async for event in consume_event("\n".join(data_lines)):
                        yield event
    except AssistantProviderError:
        raise
    except httpx.TimeoutException as error:
        raise AssistantProviderError("Cloudflare AI request timed out. Please try again.") from error
    except httpx.RequestError as error:
        raise AssistantProviderError("Cloudflare AI gateway is unavailable. Please try again.") from error

    if not received_event:
        raise AssistantProviderError("Cloudflare returned an empty streaming response.")
    normalized_calls = []
    for index, call in sorted(tool_calls.items()):
        function = call["function"]
        if not function["name"]:
            raise AssistantProviderError("Cloudflare returned a tool call without a name.")
        if not call["id"]:
            call["id"] = f"cloudflare_call_{index}"
        try:
            function["arguments"] = json.loads(function["arguments"] or "{}")
        except json.JSONDecodeError as error:
            raise AssistantProviderError("Cloudflare returned invalid tool arguments.") from error
        normalized_calls.append(call)
    yield {
        "type": "complete",
        "content": "".join(full_content),
        "tool_calls": normalized_calls,
    }
