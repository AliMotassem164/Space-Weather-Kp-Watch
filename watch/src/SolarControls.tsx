import { Sun } from "lucide-react";
import "./solar.css";

export function initialSolar() {
  const state = { enabled: true, intensity: 80, flare: 0, cme: 0, reset: 0 };
  try {
    const saved = JSON.parse(localStorage.getItem("kp-watch.solar") || "{}");
    if (typeof saved.enabled === "boolean") state.enabled = saved.enabled;
    if (Number.isFinite(saved.intensity))
      state.intensity = Math.max(0, Math.min(100, saved.intensity));
  } catch { /* Use defaults if storage is unavailable. */ }
  return state;
}

export type SolarState = ReturnType<typeof initialSolar>;

export function SolarControls({ value, set, paused }: {
  value: SolarState;
  set: React.Dispatch<React.SetStateAction<SolarState>>;
  paused: boolean;
}) {
  const inactive = !value.enabled || !value.intensity || paused;
  return (
    <section className="solar" aria-label="Solar Activity">
      <label className="row">
        <Sun /> Solar Activity
        <input type="checkbox" role="switch" checked={value.enabled}
          aria-label="Enable Solar Activity"
          onChange={() => set(v => ({ ...v, enabled: !v.enabled }))} />
      </label>
      <label className="row" title="Kp adjusts the illustration. It does not measure solar flares.">
        Intensity
        <input type="range" aria-label="Solar Activity Intensity" min="0" max="100"
          value={value.intensity} disabled={!value.enabled}
          onChange={e => set({ ...value, intensity: +e.target.value })} />
        <span>{value.intensity}%</span>
      </label>
      <div className="row" title={paused ? "Resume to trigger solar events" : undefined}>
        <button disabled={inactive} onClick={() => set(v => ({ ...v, flare: v.flare + 1 }))}>
          Trigger Solar Flare
        </button>
        <button disabled={inactive} onClick={() => set(v => ({ ...v, cme: v.cme + 1 }))}>
          Trigger CME
        </button>
      </div>
      <small>Illustrative solar activity visualization — not a physical prediction model.</small>
    </section>
  );
}
