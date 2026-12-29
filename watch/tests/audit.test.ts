import test from "node:test";
import assert from "node:assert/strict";
import {
  start,
  empty,
  tick,
  initial,
  bands,
  presets,
  valid,
  parseMessage,
  toggle,
  type Sim,
} from "../src/engine.ts";
import { aggregate, windows, closedWindows } from "../src/windows.ts";

function finish(s: Sim) {
  for (let i = 0; i < 1600 && s.queue.length; i++) s = tick(s);
  assert.equal(s.status, "Complete");
  assert.equal(s.total, s.invalid + s.validated);
  assert.equal(s.validated, s.active + s.quiet + s.duplicates);
  assert.equal(s.active, s.published);
  assert.equal(s.published, s.consumed);
  assert.equal(s.consumed, s.parseErrors + s.spark.parsed);
  assert.equal(
    s.spark.parsed,
    s.spark.rows.reduce((a, b) => a + b.readings, 0) + s.spark.late,
  );
  return s;
}
for (let kp = 0; kp <= 9; kp++)
  test("Demo band and 10 readings at " + kp, () => {
    assert.equal(
      bands[kp],
      kp < 4
        ? "Quiet"
        : kp <= 5
          ? "Minor Storm"
          : kp <= 7
            ? "Moderate to Strong Storm"
            : "Severe Storm",
    );
    const s = finish(start(empty(), { ...initial, kp, count: 10 }));
    assert.equal(s.total, 10);
    assert.equal(s.duplicates, 0);
    assert.equal(s.quiet, kp < 4 ? 10 : 0);
    assert.equal(s.spark.rows.length, kp < 4 ? 0 : 2);
    if (kp >= 4) {
      const expected = kp === 9 ? [9, 9] : [kp + 0.198, kp + 0.132];
      for (const [i, row] of s.spark.rows.entries()) {
        assert.equal(row.readings, 5);
        assert(Math.abs(row.avg_estimated_kp - expected[i]) < 1e-8);
      }
    }
  });
test("Seven presets select the expected baseline Kp", () => {
  assert.deepEqual(presets, {
    "Quiet conditions": 2,
    "Active conditions": 5,
    "Strong storm": 7,
    "Severe storm": 9,
    "Invalid observation": 5,
    "Duplicate observation": 5,
    "Late arrival": 5,
  });
});
test("50 consecutive pairs with no unintended duplicate across every interval", () => {
  for (const interval of [15, 30, 60, 120, 300]) {
    const s = finish(
      start(empty(), {
        ...initial,
        interval,
        count: 50,
        scenario: "Late arrival",
      }),
    );
    assert.equal(s.total, 100);
    assert.equal(s.duplicates, 0);
    assert.equal(s.spark.late, 50);
  }
});
test("Normalization, time increments, order, unique offsets and message contract", () => {
  const s = finish(start(empty(), { ...initial, count: 25, interval: 30 }));
  const rows = [...s.messages].reverse();
  for (const [i, m] of rows.entries()) {
    assert.equal(m.key, "kp-v2");
    assert.equal(m.offset, i);
    assert.deepEqual(Object.keys(m.payload), [
      "time_tag",
      "kp_index",
      "estimated_kp",
    ]);
    assert.equal(m.payload.time_tag.at(-1), "Z");
    assert.equal(
      Date.parse(m.payload.time_tag) - Date.parse(rows[0].payload.time_tag),
      i * 30000,
    );
    assert.deepEqual(parseMessage(JSON.stringify(m.payload)), m.payload);
  }
});
const good = {
  time_tag: "2024-02-29T00:00:00Z",
  kp_index: 4,
  estimated_kp: 4.33,
};
test("Strict UTC and range validation", () => {
  assert(valid(good));
  for (const time_tag of [
    null,
    undefined,
    "2000",
    "2026-02-31T00:00:00Z",
    "2026-01-01T24:00:00",
    "2025-12-31T01:02:03-04:00",
  ])
    assert(!valid({ ...good, time_tag }));
  for (const kp_index of [-1, 4.1, 10, "5", NaN])
    assert(!valid({ ...good, kp_index }));
  for (const estimated_kp of [-1, 10, "4", Infinity, NaN])
    assert(!valid({ ...good, estimated_kp }));
  for (const text of [
    "{}",
    "null",
    "bad",
    JSON.stringify({ ...good, extra: 1 }),
  ])
    assert.equal(parseMessage(text), null);
});
test("UTC aliases deduplicate only after normalization", () => {
  const s = start(empty(), { ...initial, count: 2 });
  s.queue[1].time_tag = s.queue[0].time_tag.replace(" ", "T") + "+00:00";
  const result = finish(s);
  assert.equal(result.duplicates, 1);
  assert.equal(result.active, 1);
});
test("Corrupt local message cannot enter a window", () => {
  let s = start(empty(), initial, true);
  while (!s.messages.length) s = tick(s);
  s.messages[0].payload = { ...good, kp_index: 14 };
  s = finish(s);
  assert.equal(s.parseErrors, 1);
  assert.equal(s.spark.rows.length, 0);
});
test("Distinct closed intervals versus Kp groups and late but accepted inputs", () => {
  let x = windows();
  for (const [minute, kp] of [
    [0, 4],
    [1, 5],
    [15, 7],
    [2, 4],
    [8, 5],
  ]) {
    x = aggregate(x, {
      ...good,
      kp_index: kp,
      time_tag: new Date(Date.UTC(2025, 0, 1, 0, minute)).toISOString(),
    });
  }
  assert.equal(closedWindows(x), 1);
  assert.equal(x.rows.length, 4);
  assert.equal(x.late, 1);
});
test("Only round after averaging", () => {
  let w = windows();
  for (const estimate of [4.0004, 4.0005])
    w = aggregate(w, { ...good, estimated_kp: estimate });
  assert.equal(w.rows[0].avg_estimated_kp, 4);
});
test("Repeated runs isolated, Generate appends, pause inert, reset empty", () => {
  let s = empty();
  for (let i = 0; i < 100; i++) {
    s = finish(start(s, initial));
    assert.equal(s.total, 5);
    assert.equal(s.spark.rows.length, 1);
    s = finish(start(s, initial, true));
    assert.equal(s.total, 6);
    assert.equal(s.spark.rows.length, 2);
  }
  const paused = toggle(start(s, initial));
  assert.equal(tick(paused), paused);
  const clean = empty();
  assert.deepEqual(tick(clean), empty());
});
