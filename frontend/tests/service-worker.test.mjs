import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import vm from "node:vm";

test("forwards requests without reading or writing the HTTP cache", async () => {
  const handlers = new Map();
  const response = { status: 200 };
  let forwardedRequest;
  let cacheMode;
  const context = {
    self: { addEventListener: (type, handler) => handlers.set(type, handler) },
    fetch: (request, options) => {
      forwardedRequest = request;
      cacheMode = options.cache;
      return Promise.resolve(response);
    },
  };
  vm.runInNewContext(await readFile(new URL("../public/service-worker.js", import.meta.url), "utf8"), context);

  const request = { url: "https://example.test/api/v1/status" };
  let result;
  handlers.get("fetch")({ request, respondWith: (promise) => { result = promise; } });

  assert.equal(forwardedRequest, request);
  assert.equal(cacheMode, "no-store");
  assert.equal(await result, response);
});
