# Space Weather Kp Watch v2.0 | interactive laboratory

[Simulation audit and test results](SIMULATION_AUDIT.md) · [Inspection and architecture](../docs/immersive-architecture.md) · [Existing operations](../docs/operations.md)

## Start on the configured workstation

From the project root run the following in PowerShell. The observer serves the compiled interface and API on the same loopback port.

```powershell
.\watch\.venv\Scripts\python.exe .\watch\backend\server.py
```

Open [the laboratory](http://127.0.0.1:8765). One terminal is enough. Ctrl+C stops this server. If already running, just open the link. The page defaults to Simulation. No Docker connection is needed for that mode.

## Install or rebuild

Tested with Node 26, Python 3.14, Windows PowerShell and Chromium with WebGL 2. From the existing project directory use these commands for a fresh install.

```powershell
Set-Location watch
npm.cmd ci
npm.cmd run build
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe backend/server.py
```

Rebuild after editing the frontend. For development, npm.cmd run dev starts Vite separately with an API proxy to port 8765. All textures and fonts are local. Keep the sibling scripts, results and runtime folders in place. The observer uses the existing NiFi login helper. Keep the service on loopback, as it is a local, single-user tool without application authentication.

## Five-minute walkthrough

1. Drag Earth, use +/− to zoom and toggle the field lines. Settings has a low GPU option. Kp drives an illustration of magnetic compression, aurora, solar activity and wind. Directions, scale and timing are schematic. The simulation has no physical prediction capability.
2. Choose Quiet conditions, then Generate observation. Inspect NiFi. Kp 2 ends on the quiet branch. Reset clears the in-memory session.
3. Choose Active conditions and two readings, then Run simulation. Inspect Kafka and Spark. At 60 s intervals Kp 5 estimates 5 and 5.33 yield 5.165. Reset, try 5 readings at Kp 4, then generate one more to cross a five-minute boundary. Speed changes playback while interval changes event time.
4. Try Severe storm, Invalid observation (injects 12), Duplicate observation (one identical pair) and Late arrival (each requested pair includes a 16-minute, one-second delay). Open Execution logs to trace a rejection. A late event may be published yet excluded from a window. One simulated record per batch uses the previous watermark. Window updates are grouped by Kp with exclusive ends. Session timestamps start at the current UTC five-minute boundary and advance synthetically. The extra second keeps the late timestamp off the regular observation grid. The demo cache lasts until the next full run or reset. Kafka and logs retain the last 100 and 200 entries respectively.
5. Switch to Live. Simulation playback suspends. Compare the saved scenario with the latest NOAA observation. Return to Simulation to continue. Mode changes never send generated observations. Live indicators show independent samples. Movement marks newly displayed data, without establishing a common provenance across systems.

## Simulation contract

Run simulation starts a fresh experiment. Generate observation appends one event with the next timestamp to the experiment. Generate pair appends two events for the duplicate and late cases. Reset cancels playback and restores default controls, field lines and camera. Lower GPU load remains a viewer preference. The scene animates while ready. Pause freezes a run and its scene. A mode switch suspends the experiment until you return. Select a stage along the bottom to inspect local events.

These are the project's simplified display bands. Live retains its own labels. The Kp ≥ 4 publication rule is independent of the text label. No solar wind speed, aurora brightness or other physical measurement is inferred from Kp.

| Scenario | Kp | Expected result |
|---|---|---|
| Quiet conditions | 2 | Demo Quiet covers 0–3. Count and stop before Kafka |
| Active conditions | 5 | Demo Minor Storm covers 4–5. Publish and aggregate |
| Strong storm | 7 | Demo Moderate to Strong Storm covers 6–7 |
| Severe storm | 9 | Demo Severe Storm covers 8–9. Estimates cap at 9 |
| Invalid observation | 5 preview | Inject 12 in the test record. Reject before deduplication |
| Duplicate observation | 5 | Accept once and drop the second normalized timestamp |
| Late arrival | 5 | Publish both. Count the older event as too late |
| Custom | 0–9 | Enter an integer or move the slider. Preset matches select their label automatically |

The browser generates synthetic UTC observations with local estimates and runs a state machine. It validates the fields, normalizes time, deduplicates by UTC timestamp and filters quiet records. It projects the public fields, serializes and parses a local message, then groups by Kp and five-minute UTC interval. All three service stages are simulations with no producer or network path. Inspect Results for counts and means, or Execution logs for the latest 200 steps. Validated includes duplicates. Active is counted after filtering. Processed includes records later excluded by the watermark. Window groups count Kp and interval pairs. Completed windows count distinct populated intervals whose exclusive end is at or behind the watermark. Completing a run does not artificially advance event time.

Try 10 active readings at 60 s for two open groups. Then choose five at 300 s for two closed windows and three open ones. The Simulation timeline is fixed to the main 5/5/10 minute layout. The separate Spark test covers overlapping windows.

## Existing services

If the existing containers are stopped, open Docker Desktop and use **docker start kafka nifi** from PowerShell. Preserve existing topics, offsets and checkpoints. Avoid starting the entire NiFi group. Use the existing workstation account and runtime/nifi.xml or supply NIFI_USER and NIFI_PASSWORD through the server process environment. The existing API helper disables certificate verification for local NiFi. Do not expose this server to a network.

Spark is optional. The observer never launches it. During a separately authorized production run via [the existing runner](../scripts/run_spark.ps1), the inspector reads the corresponding console output. With Spark stopped it shows historical output explicitly. See [project operations](../docs/operations.md) before running a production query. No offline demo is needed.

## Observer contract

GET /api/watch/{source} accepts only noaa, nifi, kafka or spark. Invalid names return 422. Each response has at (UTC sampling timestamp), status (string), error (safe explanation or null) and data (object or null). See src/live.ts for field types. Polling is every 15 seconds with a 12-second server cache and timeout per source. A failed source does not block rendering others. No simulation routes or production controls exist.

* noaa returns endpoint, received, http, count and latest (time_tag, kp_index and estimated_kp). The latest retained matching processor 01 RECEIVE event in a 15-minute search supplies the response. Recent means a successful HTTP 200 within 150 seconds. The public observation may lag that response. A stale result does not identify the cause of a failed request.
* nifi returns processors (name, state, validation, incoming, outgoing and error bulletin count) and queued failures by sink. Counts span the NiFi status interval of five minutes. Inspect sinks, fallback and legacy processors are normally stopped.
* kafka returns topic, partitions, replicas, leader, first, end, members and messages. The observer assigns partition zero directly, disables auto topic creation, storage and commits, and reads committed records from the last 100 offsets. Transaction markers create gaps. Invalid payloads are null. Assigned consumer group membership excludes direct readers. Mixed historical inputs on the existing topic have no guaranteed NOAA provenance.
* spark returns log, batches, inputs, rows, errors, rejects, commit and watermark in milliseconds where available. It examines up to 20 recent runner logs for the production topic and default layout, reading up to 2 MB from the tail. Console limits apply. Input and window query batch IDs are independent. Checkpoint watermark is the latest committed value and may differ from the selected log. Container state alone cannot prove query health. Empty output remains empty.

## Checks and troubleshooting

From watch run **npm.cmd test** for isolated simulation tests. With the observer running use **.\.venv\Scripts\python.exe tests/live.py** for read-only integration and saved Spark fixture checks. The live test expects populated local services. Browser checks use the workstation Python with Playwright and Chromium installed.

```powershell
$env:WATCH_URL='http://127.0.0.1:8765'
python tests/browser.py
$env:TEST_LIVE='1'
python tests/browser.py
```

Additional audit commands from watch use the workstation Python with Playwright, Chromium and psutil. The isolated Spark check needs the installed image and Docker Desktop. It mounts code read-only and uses disposable state without networking.

```powershell
python tests/gui_audit.py
python tests/performance.py
python tests/stability.py
python tests/observer_audit.py
powershell -NoProfile -ExecutionPolicy Bypass -File tests/spark_audit.ps1
python ../tests/verify_phase4.py
python ../tests/test_end_to_end.py
```

If a card says Unavailable, open System health from the top bar. Check port 8443, local credential access, port 9092 and Docker Desktop. Missing provenance can mean retention, indexing delay or an inactive source. Stopped Spark and quiet data can both produce no updates. Never clear a checkpoint to populate the GUI. If rendering is slow, enable hardware acceleration or lower GPU load. A browser refresh clears the simulation.

## Assets

Day, cloud and city-light maps from [Three.js example textures](https://github.com/mrdoob/three.js/tree/dev/examples/textures/planets) (earth_atmos_2048.jpg, earth_clouds_1024.png and earth_lights_2048.png). Sun map from [Solar System Scope](https://www.solarsystemscope.com/textures/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), colored and animated at runtime. Inter via Fontsource and icons via Lucide.
