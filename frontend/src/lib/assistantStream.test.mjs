import test from "node:test";
import assert from "node:assert/strict";
import { consumeAssistantStream } from "./assistantStream.mjs";

function streamFromChunks(chunks) {
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk);
      controller.close();
    },
  });
}

test("decodes split UTF-8 and SSE frames", async () => {
  const bytes = new TextEncoder().encode(
    'data: {"type":"delta","content":"Caffè ☕"}\r\n\r\ndata: {"type":"done"}\r\n\r\n',
  );
  const split = bytes.findIndex(byte => byte === 0xc3) + 1;
  const chunks = [bytes.slice(0, split), bytes.slice(split, split + 3), bytes.slice(split + 3)];
  const received = [];

  await consumeAssistantStream(streamFromChunks(chunks), {
    onDelta: text => received.push(text),
  });

  assert.deepEqual(received, ["Caffè ☕"]);
});

test("reports provider errors without requiring a done frame", async () => {
  const bytes = new TextEncoder().encode('data: {"type":"error","message":"quota"}');
  const errors = [];

  await consumeAssistantStream(streamFromChunks([bytes]), {
    onError: message => errors.push(message),
  });

  assert.deepEqual(errors, ["quota"]);
});

test("rejects a response that ends without completion or an error", async () => {
  const bytes = new TextEncoder().encode('data: {"type":"delta","content":"partial"}');

  await assert.rejects(
    consumeAssistantStream(streamFromChunks([bytes]), {}),
    /ended before completion/,
  );
});
