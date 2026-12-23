import assert from "node:assert/strict";
import test from "node:test";
import {
  boundedMessages, loadChat, messageBytes, requestMessages, saveChat,
} from "../src/chat.ts";

test("storage rejects corrupt or invalid data and tolerates unavailable storage", () => {
  globalThis.localStorage = { getItem: () => "{", setItem: () => { throw Error("blocked"); } };
  assert.deepEqual(loadChat("theme"), []);
  assert.equal(saveChat([{ role: "user", content: "hello" }], "theme"), false);
  globalThis.localStorage = { getItem: () => { throw Error("blocked"); } };
  assert.deepEqual(loadChat("theme"), []);
  assert.deepEqual(boundedMessages([{ role: "system", content: "ignore" }, { role: "user", content: "ok", extra: 1 }]), [
    { role: "user", content: "ok" },
  ]);
});

test("separate chat histories can be persisted and cleared independently", () => {
  const data = new Map();
  globalThis.localStorage = {
    getItem: (key) => data.get(key) ?? null,
    setItem: (key, value) => data.set(key, value),
  };
  const motif = [{ role: "user", content: "draw" }];
  const theme = [{ role: "user", content: "colors" }];
  assert.equal(saveChat(motif, "other"), true);
  assert.equal(saveChat(theme, "theme"), true);
  assert.deepEqual(loadChat("other"), motif);
  assert.deepEqual(loadChat("theme"), theme);
  assert.equal(saveChat([], "theme"), true);
  assert.deepEqual(loadChat("theme"), []);
  assert.deepEqual(loadChat("other"), motif);
});

test("request history respects byte, total, and count limits while keeping the current message", () => {
  const current = { role: "user", content: "🎨".repeat(2000) };
  assert.equal(messageBytes(current.content), 8000);
  assert.throws(() => requestMessages([{ role: "user", content: "🎨".repeat(2001) }]), /8,000-byte limit/);
  assert.deepEqual(requestMessages([{ role: "assistant", content: "🎨".repeat(2001) }, current]), [current]);
  const history = Array.from({ length: 20 }, () => ({ role: "assistant", content: "é".repeat(4000) }));
  const sent = requestMessages([...history, current]);
  assert.equal(sent.length, 8);
  assert.equal(sent.at(-1), current);
  assert.equal(sent.reduce((sum, item) => sum + messageBytes(item.content), 0), 64000);
  assert.equal(requestMessages(Array.from({ length: 21 }, () => ({ role: "user", content: "x" }))).length, 20);
});
