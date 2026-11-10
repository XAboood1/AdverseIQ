const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const ts = require("typescript");
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");

const source = ts.transpileModule(fs.readFileSync(path.join(__dirname, "../src/components/analysis/AgentActivity.tsx"), "utf8"), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX },
}).outputText;
const moduleExports = {};
vm.runInNewContext(source, { exports: moduleExports, require });
const { activitySteps, default: AgentActivity } = moduleExports;
const events = [
  { stage: "normalizing", message: "Names checked", status: "complete", timestamp: "2026-11-09T11:00:00Z" },
  { stage: "analyzing", message: "Comparing explanations", status: "running", timestamp: "2026-11-09T11:00:01Z" },
];

test("live activity marks only explicitly finished work as complete", () => {
  const steps = activitySteps(events, "running", "hypothesis");
  assert.equal(steps.find((step) => step.id === "normalizing").state, "complete");
  assert.equal(steps.find((step) => step.id === "analyzing").state, "running");
  assert.equal(steps.find((step) => step.id === "verifying").state, "waiting");
  assert.equal(steps.find((step) => step.id === "analyzing").label, "Mystery Solver");
});

test("cancellation and connection failures preserve finished work without inventing completion", () => {
  for (const [terminal, expected] of [["cancelled", "cancelled"], ["error", "error"], ["unavailable", "error"]]) {
    const steps = activitySteps(events, terminal, "mechanism");
    assert.equal(steps.find((step) => step.id === "normalizing").state, "complete");
    assert.equal(steps.find((step) => step.id === "analyzing").state, expected);
    assert.equal(steps.find((step) => step.id === "verifying").state, "waiting");
    assert.equal(steps.find((step) => step.id === "analyzing").label, "Mechanism Trace");
  }
});

test("preloaded illustrations show no fabricated live activity", () => {
  const html = renderToStaticMarkup(React.createElement(AgentActivity, { events: [], status: "illustration", strategy: "rapid", onCancel() {} }));
  assert.match(html, /No live analysis ran/);
  assert.match(html, /Rapid Check/);
  assert.doesNotMatch(html, /Working|Comparing explanations|Cancel analysis/);
});

test("activity log displays received messages safely and exposes cancellation while running", () => {
  const html = renderToStaticMarkup(React.createElement(AgentActivity, { events: [...events, { stage: "retrieving", status: "running", message: "<script>unsafe</script>" }], status: "running", strategy: "hypothesis", onCancel() {} }));
  assert.match(html, /role="log"/);
  assert.match(html, /Names checked/);
  assert.match(html, /Cancel analysis/);
  assert.match(html, /&lt;script&gt;unsafe&lt;\/script&gt;/);
  assert.doesNotMatch(html, /<script>/);
});
