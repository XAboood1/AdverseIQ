const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const ts = require("typescript");
const fixtures = JSON.parse(
  fs.readFileSync(
    path.join(__dirname, "../src/data/illustrations.json"),
    "utf8",
  ),
);
const fixture = fixtures.warfarin.rapid;

// Run the actual TypeScript client with mocked fetch, using the existing compiler.
function client(fetch) {
  const exports = {};
  const source = ts.transpileModule(
    fs.readFileSync(path.join(__dirname, "../src/services/api.ts"), "utf8"),
    {
      compilerOptions: {
        module: ts.ModuleKind.CommonJS,
        target: ts.ScriptTarget.ES2022,
      },
    },
  ).outputText;
  vm.runInNewContext(source, {
    exports,
    require: (name) =>
      name === "./demoData"
        ? { illustrations: { warfarin: fixture }, illustrationModes: fixtures }
        : require(name),
    fetch,
    TextDecoder,
    AbortController,
    DOMException,
    process: { env: {} },
    URL,
    setTimeout,
    document: {},
  });
  return exports;
}
function streamed(text, chunkSize = 7) {
  const bytes = new TextEncoder().encode(text);
  return new Response(
    new ReadableStream({
      start(controller) {
        for (let i = 0; i < bytes.length; i += chunkSize)
          controller.enqueue(bytes.slice(i, i + chunkSize));
        controller.close();
      },
    }),
    { headers: { "Content-Type": "text/event-stream" } },
  );
}
function handlers() {
  const seen = { results: [], stages: [], safety: [] };
  return {
    seen,
    callbacks: {
      result: (r) => seen.results.push(r),
      stage: (s) => seen.stages.push(s),
      safety: (s) => seen.safety.push(s),
    },
  };
}

test("fragmented CRLF and UTF-8 frames produce exactly one validated final result", async () => {
  const input =
    ': heartbeat\r\n\r\nevent: stage\r\ndata: {"stage":"retrieving","message":"Evidence café"}\r\n\r\nevent: safety\r\ndata: ' +
    JSON.stringify(fixture.safety) +
    "\r\n\r\nevent: result\r\ndata: " +
    JSON.stringify(fixture) +
    "\r\n\r\n";
  const api = client(async () => streamed(input, 1));
  const { seen, callbacks } = handlers();
  await api.streamAnalyzeCase(
    fixture.request,
    callbacks,
    new AbortController().signal,
  );
  assert.equal(seen.results.length, 1);
  assert.equal(seen.stages[0].message, "Evidence café");
  assert.equal(seen.safety.length, 1);
});
test("premature EOF and provider errors never create a result", async () => {
  for (const text of [
    'event: stage\ndata: {"stage":"retrieving","message":"Retrieving"}\n\n',
    'event: error\ndata: {"message":"failed"}\n\n',
  ]) {
    const api = client(async () => streamed(text));
    const { seen, callbacks } = handlers();
    await assert.rejects(
      api.streamAnalyzeCase(
        fixture.request,
        callbacks,
        new AbortController().signal,
      ),
    );
    assert.equal(seen.results.length, 0);
  }
});

test("timestamped workflow statuses reach the live activity panel", async () => {
  const event = { stage: "checking_pairs", message: "Checked 3 pairs", status: "complete", timestamp: "2026-11-09T11:00:00+00:00" };
  const api = client(async () => streamed(`event: stage\ndata: ${JSON.stringify(event)}\n\nevent: result\ndata: ${JSON.stringify(fixture)}\n\n`));
  const { seen, callbacks } = handlers();
  await api.streamAnalyzeCase(fixture.request, callbacks, new AbortController().signal);
  assert.equal(seen.stages[0].status, "complete");
  assert.equal(seen.stages[0].timestamp, event.timestamp);
  assert.equal(seen.results.length, 1);
});
test("duplicate final result and legacy response contracts are rejected", async () => {
  const frame = "event: result\ndata: " + JSON.stringify(fixture) + "\n\n";
  const api = client(async () => streamed(frame + frame));
  const { seen, callbacks } = handlers();
  await assert.rejects(
    api.streamAnalyzeCase(
      fixture.request,
      callbacks,
      new AbortController().signal,
    ),
    /Duplicate/,
  );
  assert.equal(seen.results.length, 1);
  assert.throws(() => api.parseResult({ overall_confidence: 95 }));
});
test("failed live request does not fall back to an illustration", async () => {
  const api = client(async () => new Response("{}", { status: 503 }));
  await assert.rejects(api.analyzeCase(fixture.request), /failed/);
});
test("explicit illustration action loads a labelled fixture without a network request", async () => {
  let requests = 0;
  const api = client(async () => {
    requests += 1;
    throw new Error("offline");
  });
  const result = await api.loadDemoCase("warfarin");
  assert.equal(result.provenance.execution, "illustration");
  assert.equal(result.provenance.provider_attempts, 0);
  assert.equal(requests, 0);
});

test("cancelled illustration loading does not produce a result", async () => {
  const api = client(async () => {
    assert.fail("Preloaded illustrations must not make network requests");
  });
  const abort = new AbortController();
  abort.abort();
  await assert.rejects(api.loadDemoCase("warfarin", abort.signal), {
    name: "AbortError",
  });
});

test("illustrations honor the chosen mode for the same synthetic case", async () => {
  const api = client(async () => assert.fail("No network request expected"));
  for (const mode of ["rapid", "mechanism", "hypothesis"]) {
    const result = await api.loadDemoCase("warfarin", undefined, mode);
    assert.equal(result.strategy, mode);
    assert.equal(result.request.strategy, mode);
    assert.equal(result.mechanism_chains.length > 0, mode === "mechanism");
    assert.equal(result.hypotheses.length > 0, mode === "hypothesis");
    assert.equal(result.tree_nodes.length > 0, mode === "hypothesis");
  }
});

test("mixed mode responses cannot be displayed as the requested workflow", () => {
  const api = client(async () => {});
  const mixed = structuredClone(fixtures.warfarin.mechanism);
  mixed.hypotheses = fixtures.warfarin.hypothesis.hypotheses;
  assert.throws(() => api.parseResult(mixed));
  const mismatch = structuredClone(fixture);
  mismatch.strategy = "hypothesis";
  assert.throws(() => api.parseResult(mismatch));
});
test("abort reaches the fetch signal and cannot substitute a result", async () => {
  const abort = new AbortController();
  let receivedSignal;
  const api = client(async (url, options) => {
    receivedSignal = options.signal;
    throw new DOMException("Aborted", "AbortError");
  });
  abort.abort();
  const { seen, callbacks } = handlers();
  await assert.rejects(
    api.streamAnalyzeCase(fixture.request, callbacks, abort.signal),
  );
  assert.equal(receivedSignal.aborted, true);
  assert.equal(seen.results.length, 0);
});
