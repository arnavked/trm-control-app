import assert from "node:assert/strict";
import test from "node:test";
import { createRadar } from "../src/radar.js";

// A pretend backend. It answers each request only when the test calls answer().
function setup() {
  const sent = [];
  const waiting = [];
  const states = [];
  const errors = [];
  const radar = createRadar({
    onState: (state, more) => states.push({ state, more }),
    onError: (message, more) => errors.push({ message, more }),
    request: (path, options) => {
      sent.push({ path, method: options.method, body: options.body && JSON.parse(options.body) });
      return new Promise((resolve, reject) => waiting.push({ resolve, reject }));
    },
  });
  const settle = () => new Promise((resolve) => setImmediate(resolve));
  async function answer(data, ok = true) {
    await settle();
    waiting.shift().resolve({ ok, json: async () => data });
    await settle();
  }
  async function fail() {
    await settle();
    waiting.shift().reject(new TypeError("no connection"));
    await settle();
  }
  return { radar, sent, states, errors, answer, fail, settle };
}

test("every button calls the right route", async () => {
  const { radar, sent, answer } = setup();
  radar.load();
  await answer({});
  radar.steer({ angle_deg: 30, mode: "rx" });
  await answer({});
  radar.changeModule(4, { dead: true });
  await answer({});
  radar.calibrate();
  await answer({});
  radar.reset();
  await answer({});
  assert.deepEqual(sent, [
    { path: "/api/state", method: undefined, body: undefined },
    { path: "/api/steer", method: "POST", body: { angle_deg: 30, mode: "rx" } },
    { path: "/api/modules/4", method: "POST", body: { dead: true } },
    { path: "/api/calibrate", method: "POST", body: undefined },
    { path: "/api/reset", method: "POST", body: undefined },
  ]);
});

test("requests go one after another", async () => {
  const { radar, sent, answer, settle } = setup();
  radar.changeModule(1, { dead: true });
  radar.changeModule(2, { dead: true });
  await settle();
  assert.equal(sent.length, 1);
  await answer({});
  assert.equal(sent.length, 2);
});

test("a moving slider skips to the newest angle", async () => {
  const { radar, sent, states, answer, settle } = setup();
  radar.steer({ angle_deg: 1, mode: "rx" });
  await settle();
  for (const angle_deg of [2, 3, 4, 5]) radar.steer({ angle_deg, mode: "rx" });
  await answer("first");
  await answer("second");
  assert.deepEqual(
    sent.map(({ body }) => body.angle_deg),
    [1, 5],
  );
  // After the first answer a newer angle was still waiting, so the slider must not jump back.
  assert.deepEqual(states, [
    { state: "first", more: true },
    { state: "second", more: false },
  ]);
});

test("the backend's own error message is shown, and the next request still works", async () => {
  const { radar, states, errors, answer } = setup();
  radar.steer({ angle_deg: 75, mode: "rx" });
  await answer({ detail: "angle_deg must be at most 60, got 75" }, false);
  assert.deepEqual(errors, [{ message: "angle_deg must be at most 60, got 75", more: false }]);
  radar.reset();
  await answer("fine");
  assert.equal(states.length, 1);
});

test("a missing backend gives a helpful message", async () => {
  const { radar, errors, fail } = setup();
  radar.load();
  await fail();
  assert.match(errors[0].message, /Is uvicorn running/);
});
