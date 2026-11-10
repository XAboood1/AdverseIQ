const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const ts = require("typescript");
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");
const fixtures = require("../src/data/illustrations.json");

const source = ts.transpileModule(fs.readFileSync(path.join(__dirname, "../src/components/analysis/ModeResults.tsx"), "utf8"), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true },
}).outputText;
const exportsObject = {};
vm.runInNewContext(source, {
  exports: exportsObject,
  require: (name) => name === "@/components/tree/ReasoningTree"
    ? { __esModule: true, default: () => React.createElement("div", { "data-testid": "reasoning-tree" }) }
    : require(name),
});
const ModeResults = exportsObject.default;

test("the same case produces three distinct visible outputs", () => {
  const render = (mode) => renderToStaticMarkup(React.createElement(ModeResults, { result: fixtures.warfarin[mode] }));
  const rapid = render("rapid");
  assert.match(rapid, /Interaction summary/);
  assert.match(rapid, /Brief case context/);
  assert.doesNotMatch(rapid, /Rank 1|Step 1|reasoning-tree|Recorded timeline/);
  const mechanism = render("mechanism");
  assert.match(mechanism, /Causal mechanism chains/);
  assert.match(mechanism, /Step 1/);
  assert.match(mechanism, /Step 2/);
  assert.match(mechanism, /Symptom and timeline fit/);
  assert.match(mechanism, /Recorded timeline/);
  assert.doesNotMatch(mechanism, /Rank 1|reasoning-tree/);
  const mystery = render("hypothesis");
  assert.match(mystery, /Ranked hypotheses/);
  assert.match(mystery, /Rank 1/);
  assert.match(mystery, /Rank 2/);
  assert.match(mystery, /reasoning-tree/);
});

test("an empty corpus match discloses uncertainty without a safety claim", () => {
  const report = structuredClone(fixtures.warfarin.rapid);
  report.interactions = [];
  report.interaction_context = null;
  const html = renderToStaticMarkup(React.createElement(ModeResults, { result: report }));
  assert.match(html, /coverage gap and does not establish safety/);
});
