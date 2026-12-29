import {
  Satellite,
  Workflow,
  Network,
  Flame,
  Layers,
  Terminal,
} from "lucide-react";
import { processors, type Sim } from "./engine";
export const stages = [
  "NOAA API",
  "Apache NiFi",
  "Apache Kafka",
  "Apache Spark",
  "Results",
];
const colors = ["#5bbaff", "#4ae5da", "#ba96ff", "#ff9859", "#66e6a9"];
export function Pipeline({
  s,
  show,
  live,
  arrival,
  offset,
}: {
  arrival?: string;
  offset?: number;
  s: Sim;
  show: (p: string) => void;
  live?: string[];
}) {
  const step = s.step || (s.label.startsWith("Window") ? 14 : s.total ? 8 : 0);
  const tone = s.label.startsWith("Quiet")
    ? "#59eabd"
    : /Rejected|Duplicate|Too late/.test(s.label)
      ? "#ff9273"
      : s.step >= 8
        ? "#ffbc6a"
        : undefined;
  const active =
    step === 0 ? -1 : step < 3 ? 0 : step <= 10 ? 1 : Math.min(step - 9, 4);
  return (
    <footer className="glass">
      <div className="row">
        <b className="eyebrow">Data pipeline</b>
        <span
          key={live ? "live" : s.logs.length + s.label}
          className="progress"
          style={{ color: live ? undefined : tone }}
        >
          {live ? "Independent samples · " + (arrival || "waiting") : s.label}
        </span>
        {!live && s.current && (
          <small className="sample">
            {s.current.time_tag.slice(11, 19)} UTC · Kp {s.current.kp_index} ·
            Est. {s.current.estimated_kp}
          </small>
        )}
        <button onClick={() => show("Execution logs")}>
          <Terminal />
          Execution logs
        </button>
      </div>
      <div className="track">
        {[Satellite, Workflow, Network, Flame, Layers].map((Icon, i) => (
          <div
            key={i}
            style={{ color: !live && i === 1 && tone ? tone : colors[i] }}
          >
            {i > 0 && (
              <i className={!live && active >= i ? "passed" : ""}>
                {live &&
                  ((i === 1 && arrival) || (i === 2 && offset != null)) && (
                    <em
                      key={i === 1 ? arrival : offset}
                      style={{ animation: "travel 1.4s linear forwards" }}
                    />
                  )}
                {!live && s.step === [0, 2, 10, 11, 13][i] && (
                  <em
                    style={{
                      animationPlayState:
                        s.status === "Paused" ? "paused" : "running",
                    }}
                  />
                )}
              </i>
            )}
            <button
              className={!live && active === i ? "current" : ""}
              onClick={() => show(stages[i])}
            >
              <Icon />
              <span>
                {stages[i]}
                <small>
                  {live
                    ? live[i]
                    : [
                        s.total + " received",
                        s.quiet +
                          " quiet · " +
                          (s.invalid + s.duplicates) +
                          " excluded",
                        s.published + " published",
                        s.spark.parsed + " parsed",
                        s.spark.rows.length + " windows",
                      ][i]}
                </small>
              </span>
            </button>
          </div>
        ))}
      </div>
    </footer>
  );
}
export function SimulationDetail({ s, p }: { s: Sim; p: string }) {
  const i = stages.indexOf(p);
  return (
    <>
      <b className="eyebrow">Simulated data</b>
      {i === 0 && (
        <>
          <p>Generated in memory · {s.total} received</p>
          <pre>{JSON.stringify(s.current, null, 2)}</pre>
        </>
      )}
      {i === 1 && (
        <>
          <p>{s.label}</p>
          {processors.map((x, j) => (
            <div
              className={
                "processor " +
                ((s.step === 2 ? 1 : s.step) === j + 1 ? "lit" : "")
              }
              key={x}
            >
              {String(j + 1).padStart(2, "0")}　{x}
            </div>
          ))}
          <p>
            Invalid {s.invalid} · Duplicates {s.duplicates} · Quiet {s.quiet} ·
            Published {s.published}
          </p>
          Only valid, unique readings with Kp ≥ 4 reach Kafka.
        </>
      )}
      {i === 2 && (
        <>
          <p>space-kp · partition 0 · local offsets</p>
          {!s.messages.length
            ? "No messages"
            : s.messages.map((m) => (
                <pre key={m.offset}>{JSON.stringify(m, null, 2)}</pre>
              ))}
        </>
      )}
      {p === "Execution logs" && (
        <pre>{s.logs.join("\n") || "No events yet"}</pre>
      )}
    </>
  );
}
