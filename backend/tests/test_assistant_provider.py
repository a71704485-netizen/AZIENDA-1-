import asyncio

import assistant_provider


class FakeResponse:
    status_code = 200

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def aiter_lines(self):
        yield 'data: {"choices":[{"delta":{"content":"Hello"}}]}'
        yield ""
        yield "data: [DONE]"


class FakeClient:
    def __init__(self, **_kwargs):
        self.headers = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    def stream(self, _method, _url, *, headers, json):
        self.headers = headers
        return FakeResponse()


def test_stream_request_identifies_the_backend_client(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(assistant_provider, "_provider_config", lambda: ("https://gateway.test", "secret"))
    monkeypatch.setattr(assistant_provider.httpx, "AsyncClient", lambda **kwargs: client)

    async def collect():
        return [
            event async for event in assistant_provider.stream_assistant_completion(
                [{"role": "user", "content": "Hi"}],
                [],
            )
        ]

    events = asyncio.run(collect())

    assert client.headers["User-Agent"] == "superiqfoam-erp-assistant/1.0"
    assert events[-1]["content"] == "Hello"
