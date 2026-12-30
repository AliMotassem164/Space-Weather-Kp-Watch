import { createRoot } from "react-dom/client";
import { useState, useEffect, lazy, Suspense } from "react";
import {
  Orbit,
  Radio,
  Box,
  Settings,
  Activity,
  X,
  Plus,
  Minus,
  Scan,
  Layers,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import "./watch.css";
import Space from "./Space";
import { Controls } from "./Controls";
import { SolarControls, initialSolar } from "./SolarControls";
import { MagnetControls, initialMagnet } from "./MagnetControls";
import { Pipeline, SimulationDetail } from "./Pipeline";
import { names, useFeed, useAdvance, ageAtSample } from "./live";
const LiveDetail = lazy(() => import("./LiveDetail"));
import { bands, levels, empty, initial, start, toggle, tick } from "./engine";

const Windows = lazy(() => import("./WindowView"));
function Shell() {
  const [panel, show] = useState("");
  const [solar, setSolar] = useState(initialSolar);
  const [magnet, setMagnet] = useState(initialMagnet);
  useEffect(() => {
    try { localStorage.setItem("kp-watch.magnet", JSON.stringify(magnet)); }
    catch { /* Keep the session preference when storage is unavailable. */ }
  }, [magnet]);
  useEffect(() => {
    try {
      localStorage.setItem("kp-watch.solar", JSON.stringify({
        enabled: solar.enabled, intensity: solar.intensity,
      }));
    } catch { /* Keep the session preference if storage is unavailable. */ }
  }, [solar.enabled, solar.intensity]);
  const [live, mode] = useState(false);
  const [s, update] = useState(empty),
    [c, set] = useState(initial);
  const [enhanced, setEnhanced] = useState(() => {
    try { return localStorage.getItem("kp-watch.experience") !== "original"; }
    catch { return true; }
  });
  const [low, quality] = useState(false),
    [legacyFields, setLegacyFields] = useState(true),
    [zoom, scale] = useState(1),
    [home, center] = useState(0);
  const useMagnet = enhanced && !live;
  const fields = useMagnet ? magnet.lines : legacyFields;
  function lines(visible: boolean) {
    if (useMagnet) setMagnet(v => ({ ...v, lines: visible }));
    else setLegacyFields(visible);
  }
  const feed = useFeed(live),
    latest = feed.noaa?.data?.latest;
  const newestOffset=feed.kafka?.data?.messages[0]?.offset;
  const newKafka=useAdvance(live?newestOffset:undefined);
  const newObservation=useAdvance(live&&latest?Date.parse(latest.time_tag):undefined);
  const states = names.map((n) => feed[n]?.status || "Connecting");
  const health = states.includes("Connecting")
    ? "Connecting"
    : states.some((x) =>
          [
            "Timeout",
            "Unavailable",
            "Check flow",
            "Check age",
            "Partial",
            "Stopped",
            "Unknown",
          ].includes(x),
        )
      ? "Check services"
      : "Service status";
  function reset() {
    setSolar((v) => ({ ...v, flare: 0, cme: 0, reset: v.reset + 1 }));
    update(empty());
    set(initial);
    scale(1);
    lines(true);
    center((x) => x + 1);
  }
  useEffect(() => {
    if (live || s.status !== "Running") return;
    const timer = setTimeout(
      () => update(tick),
      ([2, 10, 11, 13].includes(s.step) ? 740 : 385) / c.speed,
    );
    return () => clearTimeout(timer);
  }, [s, c.speed, live]);
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.key === "Escape") show("");
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  return (
    <>
      <header>
        <strong>
          <Orbit />
          Space Weather Kp Watch <small>v2.0</small>
        </strong>
        <nav>
          <button
            className={!live ? "on" : ""}
            onClick={() => {
              show("");
              mode(false);
            }}
          >
            <Box />
            Simulation
          </button>
          <button
            className={live ? "on" : ""}
            onClick={() => {
              show("");
              mode(true);
            }}
          >
            <Radio />
            Live
          </button>
        </nav>
        <div className="row">
          <button onClick={() => show("System health")}>
            <Activity />
            {live ? health : "Local simulation"}
          </button>
          <button aria-label="Settings" onClick={() => show("Settings")}>
            <Settings />
          </button>
        </div>
      </header>
      <main
        style={{ "--travel": 0.74 / c.speed + "s" } as React.CSSProperties}
        className={!live && s.status === "Paused" ? "paused" : ""}
      >
        <div className="sky">
          <Space
            {...{
              live,
              enhanced,
              magnet,
              solar,
              kp: live ? (latest?.kp_index ?? 0) : c.kp,
              paused: live ? !latest : s.status === "Paused",
              speed: live ? 1 : c.speed,
              low,
              fields,
              zoom,
              home,
            }}
          />
          <div className="tag eyebrow">
            {live ? "Live mode" : "Simulated data"}　 ·　
            {live ? states[0] : s.status}
          </div>
          <div className="tools glass">
            {[Plus, Minus, Scan, Layers].map((I, i) => (
              <button
                key={i}
                disabled={i === 3 && useMagnet && !magnet.enabled}
                aria-pressed={i === 3 ? fields : undefined}
                title={
                  ["Zoom in", "Zoom out", "Reset view", "Magnetic field"][i]
                }
                onClick={() => {
                  if (i === 0) scale(Math.min(1.6, Math.round(zoom * 100 + 15) / 100));
                  if (i === 1) scale(Math.max(0.55, Math.round(zoom * 100 - 15) / 100));
                  if (i === 2) {
                    scale(1);
                    center(home + 1);
                  }
                  if (i === 3) lines(!fields);
                }}
              >
                <I />
              </button>
            ))}
          </div>
          {zoom === 1 && (
            <>
              <span className="caption sol">Sun</span>
              <span className="caption terra">Earth</span>
            </>
          )}
          <small className="note">
            Illustrative model · Drag Earth to rotate
          </small>
        </div>
        {!live && (
          <Controls
            {...{
              s,
              c,
              set,
              run: (one) => update(start(s, c, one)),
              pause: () => update(toggle),
              reset,
            }}
          >
            {enhanced && (
              <SolarControls value={solar} set={setSolar} paused={s.status === "Paused"} />
            )}
            {enhanced && <MagnetControls value={magnet} set={setMagnet} />}
          </Controls>
        )}
        {live && (
          <section className="glass controls">
            <div className="eyebrow">NOAA · NiFi provenance</div>
            <h2 style={{ marginTop: 20 }}>
              Kp {latest?.kp_index ?? "—"}　{latest && levels[latest.kp_index]}
            </h2>
            <p>
              {latest?.time_tag || "No observation available"}
              <br />
              Estimated Kp　{latest?.estimated_kp ?? "—"}
            </p>
            <p>
              {feed.noaa?.at && latest && <>{ageAtSample(feed.noaa.at, latest.time_tag)}<br/></>}
              Fetch · {feed.noaa?.error || feed.noaa?.status} · HTTP{" "}
              {feed.noaa?.data?.http ?? "—"}
            </p>
            <button className="square" onClick={() => show("NOAA API")}>
              Inspect response
            </button>
            <p>Simulation comparison</p>
            <b>SIMULATED DATA · Kp {c.kp}</b>
            <p>
              {bands[c.kp]} · {c.scenario}
              {c.scenario === "Invalid observation" ? " (injects 12)" : ""}
            </p>
          </section>
        )}
        <Pipeline
          s={s}
          show={show}
          live={
            live
              ? [
                  ...states,
                  feed.spark?.data
                    ? feed.spark.data.rows.length + (feed.spark.status==="Container up" ? " log rows" : " archived rows")
                    : "Unavailable",
                ]
              : undefined
          }
          arrival={latest?.time_tag}
          newObservation={newObservation}
          offset={newKafka ? newestOffset : undefined}
        />
      </main>
      {panel && (
        <aside role="dialog" aria-label={panel}>
          <button
            style={{ float: "right" }}
            aria-label="Close"
            onClick={() => show("")}
          >
            <X />
          </button>
          <h2>{panel}</h2>
          {panel === "Settings" && (
            <>
              <label>
                Visual experience
                <select
                  value={enhanced ? "enhanced" : "original"}
                  onChange={(e) => {
                    setEnhanced(e.target.value === "enhanced");
                    try { localStorage.setItem("kp-watch.experience", e.target.value); }
                    catch { /* Storage may be blocked. Keep the session preference. */ }
                  }}
                >
                  <option value="original">Original Experience</option>
                  <option value="enhanced">Enhanced Experience</option>
                </select>
              </label>
              <small>{enhanced ? "Dynamic aurora · Solar activity in Simulation" : "Original polar lighting"}</small>
              {enhanced && (
                <label>
                  <input type="checkbox" checked={magnet.enabled}
                    onChange={() => setMagnet(v => ({ ...v, enabled: !v.enabled }))} />{" "}
                  Magnetosphere in Simulation
                </label>
              )}
              <label>
                <input
                  type="checkbox"
                  checked={low}
                  onChange={() => quality(!low)}
                />{" "}
                Lower GPU load
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={fields}
                  disabled={useMagnet && !magnet.enabled}
                  onChange={() => lines(!fields)}
                />{" "}
                Magnetic field lines
              </label>
              {enhanced && <p>Kp indicates geomagnetic activity. The illustration uses it to vary the shape of the magnetosphere. It does not measure solar wind pressure.</p>}
              <p>
                Solar wind, field compression and polar light are artistic
                responses to Kp. The four demo bands are project categories,
                separate from Live activity labels. Sizes, distances and speeds
                are illustrative.
              </p>
            </>
          )}
          {panel === "System health" && !live && (
            <p>Local simulation · No infrastructure connections required.</p>
          )}
          {live && panel !== "Settings" && (
            <Suspense>
              <LiveDetail feed={feed} p={panel} />
            </Suspense>
          )}
          {!live && <SimulationDetail s={s} p={panel} />}
          {!live && ["Apache Spark", "Results"].includes(panel) && (
            <Suspense>
              <Windows
                samples={s.messages.map((m) => m.payload)}
                {...s.spark}
                parsedRecord={s.parsedRecord}
                mark={s.spark.watermark}
                event={s.parsedRecord?.time_tag}
              />
            </Suspense>
          )}
        </aside>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<Shell />);
