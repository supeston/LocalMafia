import test from "node:test";
import assert from "node:assert/strict";

test("Ночные клики тихие, общие события и дневные клики слышны", async () => {
  const handlers = {};
  const element = {append() {}, setAttribute() {}};
  globalThis.document = {
    body: {dataset: {}},
    getElementById: () => element,
    createElementNS: () => ({...element}),
    querySelectorAll: () => [],
    addEventListener: (name, fn) => handlers[name] = fn
  };
  globalThis.localStorage = {getItem: () => null, setItem() {}};
  let starts = 0;
  const param = {setValueAtTime() {}, exponentialRampToValueAtTime() {}};
  globalThis.window = {AudioContext: class {
    state = "running";
    currentTime = 0;
    createGain() { return {gain: param, connect() {}}; }
    createOscillator() {
      return {frequency: param, connect() {}, start() { starts++; }, stop() {}};
    }
  }};
  const {sound} = await import("../frontend/js/common.js");
  const click = seat => handlers.click({target: {
    closest: selector => selector === "button" || (seat && selector === "#seats")
  }});
  for (const phase of ["intro", "night"]) {
    document.body.dataset.phase = phase;
    click(false);
    click(true);
    element.onclick();
    element.onclick();
    assert.equal(starts, 0);
  }
  sound("shot");
  sound("save");
  assert.equal(starts, 2);
  document.body.dataset.phase = "day";
  click(false);
  sound("day");
  assert.equal(starts, 4);
});
