import { useEffect, useRef, useState } from "react";
import { scene } from "./scene";
import type { SolarState } from "./SolarControls";
import type { MagnetOptions } from "./MagnetControls";
export type View = {
  magnet: MagnetOptions;
  solar: SolarState;
  live: boolean;
  enhanced: boolean;
  kp: number;
  paused: boolean;
  speed: number;
  low: boolean;
  fields: boolean;
  zoom: number;
  home: number;
};
export default function Space(v: View) {
  const host = useRef<HTMLDivElement>(null),
    current = useRef(v);
  current.current = v;
  const [error, set] = useState(false);
  useEffect(() => {
    try {
      return scene(host.current!, () => current.current);
    } catch (e) {
      console.error(e);
      set(true);
    }
  }, []);
  return (
    <div ref={host} style={{ position: "absolute", inset: 0 }}>
      {error && (
        <p>
          WebGL 2 unavailable. Enable hardware acceleration to see the scene.
        </p>
      )}
    </div>
  );
}
