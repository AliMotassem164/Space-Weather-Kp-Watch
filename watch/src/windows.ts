import type { Reading } from "./engine.ts";
export type Bucket = {
  start_utc: string;
  end_utc: string;
  kp_index: number;
  readings: number;
  avg_estimated_kp: number;
};
export const windows = () => ({
  rows: [] as Bucket[],
  sums: {} as Record<string, number>,
  watermark: 0,
  late: 0,
  parsed: 0,
});
export function aggregate(prev: ReturnType<typeof windows>, r: Reading) {
  const event = Date.parse(r.time_tag);
  const start = Math.floor(event / 300000) * 300000;
  const end = start + 300000;
  const next = { ...prev, parsed: prev.parsed + 1 };
  // One simulated event per batch. Test against the previous watermark.
  if (end <= prev.watermark) return { ...next, late: prev.late + 1 };
  const start_utc = new Date(start).toISOString(),
    key = start_utc + "/" + r.kp_index;
  const old = prev.rows.find(
    (x) => x.start_utc === start_utc && x.kp_index === r.kp_index,
  );
  const readings = (old?.readings ?? 0) + 1;
  const sum = (prev.sums[key] || 0) + r.estimated_kp;
  const row = {
    start_utc,
    end_utc: new Date(end).toISOString(),
    kp_index: r.kp_index,
    readings,
    avg_estimated_kp: Math.round((sum / readings + 1e-12) * 1000) / 1000,
  };
  return {
    ...next,
    watermark: Math.max(prev.watermark, event - 600000),
    rows: [row, ...prev.rows.filter((x) => x !== old)],
    sums: { ...prev.sums, [key]: sum },
  };
}
export function closedWindows(s: ReturnType<typeof windows>) {
  return new Set(
    s.rows
      .filter((r) => Date.parse(r.end_utc) <= s.watermark)
      .map((r) => r.start_utc),
  ).size;
}
