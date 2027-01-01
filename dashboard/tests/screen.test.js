// Draws the parts of the page to text, from a real answer of the backend.
// That answer is the final demo: modules 1 and 6 drift, 4 and 11 are dead,
// calibration was pressed, and module 8 is at 90 °C.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";
import { beamFigure, peak } from "../src/beam.js";
import { moduleActions, moduleViews } from "../src/modules.js";

const demo = JSON.parse(readFileSync(new URL("state.json", import.meta.url)));
const copy = () => structuredClone(demo);

const vite = await createServer({
  root: new URL("..", import.meta.url).pathname,
  server: { middlewareMode: true, ws: false, watch: null },
  appType: "custom",
  logLevel: "error",
});
after(() => vite.close());

async function draw(file, props) {
  const { default: Part } = await vite.ssrLoadModule(`/src/${file}.jsx`);
  return renderToStaticMarkup(createElement(Part, props)).replaceAll("&#x27;", "'");
}

test("the grid shows all four module states with words", async () => {
  const views = moduleViews(demo);
  assert.equal(views.length, 16);
  const looks = Object.groupBy(views, (view) => view.look);
  const ids = (look) => looks[look].map((view) => view.id);
  assert.deepEqual(ids("drift"), [1, 6]);
  assert.deepEqual(ids("dead"), [4, 11]);
  assert.deepEqual(ids("hot"), [8]);
  assert.equal(looks.ok.length, 11);
  assert.deepEqual(
    views.filter((view) => view.corrected).map((view) => view.id),
    [1, 6],
  );

  const html = await draw("ModuleGrid", { state: demo, selected: 4 });
  for (const word of ["ok", "drift", "dead", "off, too hot", "90 °C", "corrected"]) assert.ok(html.includes(word), word);
  assert.equal(html.match(/aria-pressed="true"/g).length, 1);
});

test("a module that is both dead and hot is shown as dead", () => {
  const state = copy();
  state.result.modules[8].status = "dead";
  assert.equal(moduleViews(state)[8].look, "dead");
});

test("the module buttons cause a fault or undo it", async () => {
  const labels = (module) => moduleActions(module).map(({ label }) => label);
  const modules = demo.scene.modules;
  assert.deepEqual(labels(modules[0]), ["Kill module", "Heat module", "Add drift"]);
  assert.deepEqual(labels(modules[4]), ["Revive module", "Heat module", "Add drift"]);
  assert.deepEqual(labels(modules[8]), ["Kill module", "Cool module", "Add drift"]);
  assert.deepEqual(labels(modules[1]), ["Kill module", "Heat module", "Remove drift"]);
  assert.ok(moduleActions(modules[0])[1].changes.temp_c >= 85);

  const html = await draw("ModuleGrid", { state: demo, selected: 8 });
  assert.ok(html.includes("Cool module") && !html.includes("Heat module"));
});

test("the beam plot shows the line from before calibration only when there is one", () => {
  const { data, layout } = beamFigure(demo);
  assert.deepEqual(
    data.map((line) => line.name),
    ["Before calibration", "Now"],
  );
  assert.equal(data[0].y, demo.pattern_before_db);
  assert.equal(data[1].y, demo.result.pattern_db);
  assert.equal(data[1].x.length, 361);
  assert.equal(layout.showlegend, true);
  assert.equal(layout.shapes[0].x0, 30);

  const plain = beamFigure({ ...demo, pattern_before_db: null });
  assert.equal(plain.data.length, 1);
  assert.equal(plain.layout.showlegend, false);

  assert.equal(peak(demo.result.angles_deg, demo.result.pattern_db).angle, 30);
});

test("targets are drawn in the right place", async () => {
  const { place } = await vite.ssrLoadModule("/src/TargetDisplay.jsx");
  const centre = place(0, 0);
  assert.ok(place(5000, 30).x > centre.x, "positive angles are on the right");
  assert.ok(place(5000, -30).x < centre.x);
  assert.ok(place(10000, 0).y < place(5000, 0).y, "farther is higher");

  const html = await draw("TargetDisplay", { state: demo });
  assert.ok(html.includes("<strong>1500 m</strong> at <strong>30°</strong>"));
  assert.ok(html.includes("There is 1 target in"));
});

test("an empty target list says why", async () => {
  const state = copy();
  state.result.targets = [];
  assert.match(await draw("TargetDisplay", { state }), /Nothing found here/);
  state.mode = "tx";
  assert.match(await draw("TargetDisplay", { state }), /not listening/);
});

test("the fake engine is announced, a real one is not", async () => {
  assert.match(await draw("EngineNote", { fake: true }), /Fake engine/);
  assert.equal(await draw("EngineNote", { fake: false }), "");
});

test("the controls show the angle, the mode and whether corrections are used", async () => {
  const aim = { angle_deg: -12.5, mode: "tx" };
  const html = await draw("Controls", { aim, corrected: true });
  assert.equal(html.match(/value="-12.5"/g).length, 2);
  assert.match(html, /checked=""\/>Send \(tx\)/);
  assert.match(html, /Corrections are in use/);
  assert.match(await draw("Controls", { aim, corrected: false }), /No corrections in use/);
});
