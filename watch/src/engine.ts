import { aggregate, windows } from "./windows.ts";
// These presentation bands are intentionally separate from the Live labels.
export const bands = [
  "Quiet",
  "Quiet",
  "Quiet",
  "Quiet",
  "Minor Storm",
  "Minor Storm",
  "Moderate to Strong Storm",
  "Moderate to Strong Storm",
  "Severe Storm",
  "Severe Storm",
];
export const levels = [
  "Quiet",
  "Quiet",
  "Quiet",
  "Unsettled",
  "Active",
  "G1 Minor Storm",
  "G2 Moderate Storm",
  "G3 Strong Storm",
  "G4 Severe Storm",
  "G5 Extreme Storm",
];
export const presets: Record<string, number> = {
  "Quiet conditions": 2,
  "Active conditions": 5,
  "Strong storm": 7,
  "Severe storm": 9,
  "Invalid observation": 5,
  "Duplicate observation": 5,
  "Late arrival": 5,
};
export const initial = {
  kp: 5,
  scenario: "Active conditions",
  count: 5,
  interval: 60,
  speed: 1,
};
export type Config = typeof initial;
export type Reading = {
  time_tag: string;
  kp_index: number;
  estimated_kp: number;
};
export type Message = { offset: number; key: string; payload: Reading };
export const processors = [
  "NOAA live every minute",
  "NOAA fallback (manual)",
  "One FlowFile per observation",
  "Extract three Kp fields",
  "Validate required fields and ranges",
  "Normalize timestamp to UTC",
  "Deduplicate by time_tag",
  "Active Kp threshold routing",
  "Build standard three-field JSON",
  "Publish one JSON to space-kp",
];
export const iso = (t: number) => new Date(t).toISOString().replace(".000", "");
const utc = (tag: string) =>
  tag.replace(" ", "T").replace(/(Z|\+00:00)?$/, "Z");
function timestamp(tag: unknown) {
  if (
    typeof tag !== "string" ||
    !/^\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(?:\.\d{1,3})?(?:Z|\+00:00)?$/.test(tag)
  )
    return false;
  const normalized = utc(tag);
  const millis = Date.parse(normalized);
  return (
    Number.isFinite(millis) &&
    iso(millis).slice(0, 19) === normalized.slice(0, 19)
  );
}
export const valid = (r: Reading) =>
  timestamp(r?.time_tag) &&
  Number.isInteger(r.kp_index) &&
  r.kp_index >= 0 &&
  r.kp_index <= 9 &&
  Number.isFinite(r.estimated_kp) &&
  r.estimated_kp >= 0 &&
  r.estimated_kp <= 9;
// Round-trip the same public JSON fields that cross the real broker.
export function parseMessage(text: string): Reading | null {
  try {
    const data = JSON.parse(text);
    if (
      !valid(data) ||
      Object.keys(data).length !== 3 ||
      !data.time_tag.endsWith("Z")
    )
      return null;
    return data;
  } catch {
    return null;
  }
}
export function empty() {
  return {
    spark: windows(),
    status: "Ready",
    step: 0,
    queue: [] as Reading[],
    seen: new Set<string>(),
    current: null as Reading | null,
    next: 0,
    validated: 0,
    active: 0,
    parseErrors: 0,
    consumed: 0,
    parsedRecord: null as Reading | null,
    lastStep: 0,
    invalid: 0,
    duplicates: 0,
    quiet: 0,
    published: 0,
    total: 0,
    messages: [] as Message[],
    logs: [] as string[],
    label: "Awaiting observation",
  };
}
export type Sim = ReturnType<typeof empty>;
export function start(s: Sim, c: Config, single = false): Sim {
  if (s.queue.length) return s;
  // Run starts a new experiment. Generate appends to the current one.
  if (!single) s = empty();
  let next = s.next || Math.floor(Date.now() / 300000) * 300000;
  const queue: Reading[] = [];
  const duplicate = c.scenario === "Duplicate observation";
  for (let i = 0; i < (single || duplicate ? 1 : c.count); i++) {
    const kp_index = c.scenario === "Invalid observation" ? 12 : c.kp;
    const estimated_kp = Math.min(9, kp_index + ((i + s.total) % 2 ? 0.33 : 0));
    const r = {
      time_tag: iso(next).replace("T", " ").replace("Z", ""),
      kp_index,
      estimated_kp,
    };
    queue.push(r);
    if (duplicate) queue.push({ ...r });
    if (c.scenario === "Late arrival") {
      queue.push({ ...r, time_tag: iso(next - 961000) });
    }
    next += c.interval * 1000;
  }
  return tick({ ...s, next, queue, status: "Running", step: 0 });
}
export function toggle(s: Sim) {
  return s.queue.length
    ? { ...s, status: s.status === "Paused" ? "Running" : "Paused" }
    : s;
}
export function tick(s: Sim): Sim {
  if (s.status !== "Running") return s;
  const n = { ...s },
    r = s.queue[0];
  const step = (n.step = s.step + 1);
  let label = processors[step - 1];
  let done = false;
  if (step === 1) {
    n.current = r;
    n.total++;
    label = "NOAA · Kp " + r.kp_index;
    n.step = 2;
  }
  if (step === 5 && valid(r)) n.validated++;
  if (step === 5 && !valid(r)) {
    n.invalid++;
    label = "Rejected · invalid fields or time";
    done = true;
  }
  if (step === 6)
    n.current = {
      time_tag: iso(Date.parse(utc(r.time_tag))),
      kp_index: r.kp_index,
      estimated_kp: r.estimated_kp,
    };
  if (step === 7) {
    const tag = n.current!.time_tag;
    if (n.seen.has(tag)) {
      n.duplicates++;
      label = "Duplicate · timestamp seen";
      done = true;
    } else n.seen = new Set(n.seen).add(tag);
  }
  if (step === 8 && r.kp_index >= 4) {
    n.active++;
    label = "Active · Kp ≥ 4";
  }
  if (step === 8 && r.kp_index < 4) {
    n.quiet++;
    label = "Quiet · Kp below 4";
    done = true;
  }
  if (step === 11) {
    label = "Kafka · space-kp";
    n.messages = [
      { key: "kp-v2", offset: n.published++, payload: n.current! },
      ...s.messages,
    ].slice(0, 100);
  }
  if (step === 12) {
    n.consumed++;
    n.parsedRecord = parseMessage(JSON.stringify(s.messages[0]?.payload));
    label = "Spark · parse event time";
    if (!n.parsedRecord) {
      n.parseErrors++;
      done = true;
      label = "Rejected · message schema";
    }
  }
  if (step === 13) label = "Aggregate · group by UTC window and Kp";
  if (step === 14) {
    n.spark = aggregate(s.spark, n.parsedRecord!);
    label =
      n.spark.late > s.spark.late
        ? "Too late · window closed"
        : "Window updated · mean " + n.spark.rows[0].avg_estimated_kp;
    done = true;
  }
  n.label = label;
  n.lastStep = step;
  n.logs = [
    String(r.time_tag).slice(0, 19) +
      " UTC · #" +
      n.total +
      " · Kp " +
      r.kp_index +
      " · " +
      label,
    ...s.logs,
  ].slice(0, 200);
  if (done) {
    n.queue = n.queue.slice(1);
    n.step = 0;
    if (!n.queue.length) n.status = "Complete";
  }
  return n;
}
