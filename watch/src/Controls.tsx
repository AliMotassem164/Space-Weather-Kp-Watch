import { Play, Pause, RotateCcw, Plus, SlidersHorizontal } from "lucide-react";
import { bands, presets, type Config, type Sim } from "./engine";
export function Controls({
  children,
  c,
  set,
  s,
  run,
  pause,
  reset,
}: {
  children?: React.ReactNode;
  c: Config;
  set: (c: Config) => void;
  s: Sim;
  run: (one: boolean) => void;
  pause: () => void;
  reset: () => void;
}) {
  const busy = !!s.queue.length;
  function kp(x: number) {
    const kp = Math.max(0, Math.min(9, Math.round(x)));
    set({
      ...c,
      kp,
      scenario:
        Object.keys(presets)
          .slice(0, 4)
          .find((k) => presets[k] === kp) || "Custom",
    });
  }
  return (
    <section className="glass controls">
      <div className="row eyebrow">
        <SlidersHorizontal />
        Simulation controls
      </div>
      <label className="kp">
        Kp Index
        <input
          aria-label="Kp Index"
          disabled={busy}
          type="number"
          min="0"
          max="9"
          value={c.kp}
          onChange={(e) => kp(+e.target.value)}
        />
      </label>
      <input
        aria-label="Kp slider"
        type="range"
        disabled={busy}
        min={0}
        max={9}
        value={c.kp}
        onChange={(e) => kp(+e.target.value)}
      />
      <div className="ticks">
        {bands.map((_, i) => (
          <span key={i}>{i}</span>
        ))}
      </div>
      <div
        className="level"
        style={{
          color: c.kp >= 8 ? "#ff7878" : c.kp >= 4 ? "#ffb55c" : "#59eabd",
        }}
      >
        Demo · {bands[c.kp]}
      </div>
      <label>
        Scenario
        <select
          disabled={busy}
          value={c.scenario}
          onChange={(e) =>
            set({
              ...c,
              scenario: e.target.value,
              kp: presets[e.target.value] ?? c.kp,
            })
          }
        >
          {[...Object.keys(presets), "Custom"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </label>
      {c.scenario === "Invalid observation" && (
        <small>Injects Kp 12 to test validation</small>
      )}
      <div className="row">
        {(["count", "interval", "speed"] as const).map((key, i) => (
          <label key={key}>
            {i === 0 && c.scenario === "Late arrival"
              ? "Pairs"
              : ["Readings", "Interval", "Speed"][i]}
            <select
              aria-label={["Readings", "Interval", "Speed"][i]}
              disabled={
                (key !== "speed" && busy) ||
                (key === "count" && c.scenario === "Duplicate observation")
              }
              value={
                key === "count" && c.scenario === "Duplicate observation"
                  ? 2
                  : c[key]
              }
              onChange={(e) => set({ ...c, [key]: +e.target.value })}
            >
              {[
                [1, 2, 5, 10, 25, 50],
                [15, 30, 60, 120, 300],
                [0.5, 1, 2, 4, 8],
              ][i].map((x) => (
                <option key={x} value={x}>
                  {x}
                  {["", "s", "×"][i]}
                </option>
              ))}
            </select>
          </label>
        ))}
      </div>
      <div className="row">
        <button
          className="primary"
          onClick={() => (busy ? pause() : run(false))}
        >
          {s.status === "Running" ? <Pause /> : <Play />}
          {busy
            ? s.status === "Running"
              ? "Pause"
              : "Resume"
            : "Run simulation"}
        </button>
        <button
          title="Reset"
          aria-label="Reset"
          className="square"
          onClick={reset}
        >
          <RotateCcw />
        </button>
      </div>
      <button className="generate" disabled={busy} onClick={() => run(true)}>
        <Plus />
        {["Duplicate observation", "Late arrival"].includes(c.scenario)
          ? "Generate pair"
          : "Generate observation"}
      </button>
      {children}
    </section>
  );
}
