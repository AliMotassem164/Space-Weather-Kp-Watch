import test from "node:test";
import assert from "node:assert/strict";
import { start, initial, empty, tick, toggle, valid } from "../src/engine.ts";
import { aggregate, windows } from "../src/windows.ts";

function finish(kp: number, scenario = "Custom", count = 1) {
  let state = start(empty(), { ...initial, kp, scenario, count });
  for (let i = 0; state.queue.length && i < 100; i++) state = tick(state);
  assert.equal(state.status, "Complete");
  return state;
}
for (const k of [0, 2, 3, 4, 5, 8, 9])
  test("route Kp " + k, () => {
    const s = finish(k);
    assert.equal(s.published, Number(k >= 4));
    assert.equal(s.quiet, Number(k < 4));
    assert.equal(s.spark.rows.length, s.published);
  });
test("invalid", () => {
  const s = finish(5, "Invalid observation");
  assert.equal(s.invalid, 1);
  assert.equal(s.published, 0);
  assert(!valid({ time_tag: "bad", kp_index: 4, estimated_kp: 4 }));
});
test("duplicate", () => {
  const s = finish(5, "Duplicate observation");
  assert.equal(s.duplicates, 1);
  assert.equal(s.published, 1);
});
test("format and grouped mean", () => {
  const s = finish(4, "Custom", 2);
  assert.deepEqual(s.messages[0], {
    offset: 1,
    key: "kp-v2",
    payload: { time_tag: s.current!.time_tag, kp_index: 4, estimated_kp: 4.33 },
  });
  assert.equal(s.spark.rows[0].avg_estimated_kp, 4.165);
});
test("UTC end exclusive, late and distinct Kp", () => {
  let s = windows();
  for (const [minute, kp] of [
    [4, 4],
    [4, 5],
    [5, 4],
    [21, 5],
    [3, 4],
  ]) {
    s = aggregate(s, {
      time_tag: new Date(minute * 60000 + 86400000).toISOString(),
      kp_index: kp,
      estimated_kp: kp,
    });
  }
  assert.equal(s.rows.length, 4);
  assert.equal(s.late, 1);
});
test("pause resume reset", () => {
  const s = toggle(start(empty(), initial));
  assert.equal(tick(s), s);
  assert.equal(tick(toggle(s)).step, 3);
  const clean = empty();
  assert.equal(
    clean.queue.length +
      clean.published +
      clean.seen.size +
      clean.spark.rows.length,
    0,
  );
});
