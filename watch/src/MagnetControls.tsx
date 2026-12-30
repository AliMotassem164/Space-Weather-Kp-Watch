import { useState, type Dispatch, type SetStateAction } from "react";
import { ChevronDown, Shield } from "lucide-react";
import "./magnetosphere.css";

const defaults = { enabled: true, boundary: true, lines: true, shock: true, tail: true };
export type MagnetOptions = typeof defaults;

export function initialMagnet() {
  const options = { ...defaults };
  try {
    const saved = JSON.parse(localStorage.getItem("kp-watch.magnet") || "{}");
    for (const key of Object.keys(options) as (keyof MagnetOptions)[]) {
      if (typeof saved?.[key] === "boolean") options[key] = saved[key];
    }
  } catch { /* Storage is optional. */ }
  return options;
}

export function MagnetControls({ value, set }: {
  value: MagnetOptions;
  set: Dispatch<SetStateAction<MagnetOptions>>;
}) {
  const [expanded, expand] = useState(false);
  return (
    <section className="magnet" aria-label="Magnetosphere controls" data-expanded={expanded}>
      <div className="row">
        <Shield />
        <span>Magnetosphere</span>
        <button aria-expanded={expanded} aria-controls="magnet-layers"
          onClick={e => {
            const panel = e.currentTarget.closest("section")!;
            expand(!expanded);
            if (!expanded) requestAnimationFrame(() => panel.scrollIntoView({ block: "nearest" }));
          }}>Magnetosphere <ChevronDown /></button>
        <input type="checkbox" role="switch" aria-label="Enable Magnetosphere"
          checked={value.enabled} onChange={() => set(v => ({ ...v, enabled: !v.enabled }))} />
      </div>
      <div id="magnet-layers">
        {([["boundary", "Magnetopause"], ["lines", "Field Lines"],
          ["shock", "Bow Shock"], ["tail", "Magnetotail"]] as const).map(([key, title]) => (
          <label key={key}>
            <input type="checkbox" disabled={!value.enabled} checked={value[key]}
              onChange={() => set(v => ({ ...v, [key]: !v[key] }))} />
            {title}
          </label>
        ))}
        <small>Illustrative magnetosphere visualization. Geometry and deformation are schematic and are not a real-time physical prediction.</small>
      </div>
    </section>
  );
}
