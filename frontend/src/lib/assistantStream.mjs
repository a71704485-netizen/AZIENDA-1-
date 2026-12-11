function dispatchFrame(frame, handlers, state) {
  const data = frame
    .split(/\r\n|\n|\r/)
    .filter(line => line.startsWith("data:"))
    .map(line => line.slice(5).replace(/^ /, ""))
    .join("\n");
  if (!data || data === "[DONE]") return;

  const event = JSON.parse(data);
  if (event.type === "delta" && typeof event.content === "string") {
    handlers.onDelta?.(event.content);
  } else if (event.type === "status" && typeof event.content === "string") {
    handlers.onStatus?.(event.content);
  } else if (event.type === "error" && typeof event.message === "string") {
    state.failed = true;
    handlers.onError?.(event.message);
  } else if (event.type === "done") {
    state.completed = true;
  } else if (event.type !== "session") {
    throw new Error("The assistant returned an invalid streaming event.");
  }
}

export async function consumeAssistantStream(body, handlers = {}) {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  const state = { completed: false, failed: false };
  let buffer = "";

  const consumeFrames = (final = false) => {
    const frames = buffer.split(/\r\n\r\n|\n\n|\r\r/);
    buffer = final ? "" : frames.pop() || "";
    for (const frame of frames) dispatchFrame(frame, handlers, state);
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    consumeFrames();
  }
  buffer += decoder.decode();
  consumeFrames(true);
  if (!state.completed && !state.failed) {
    throw new Error("The assistant response ended before completion.");
  }
}
