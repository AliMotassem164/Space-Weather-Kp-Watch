# Simulation Mode audit | 29 December 2026

**95% verified demonstration readiness.** This score counts 19 fully verified items out of the 20 scoped checks below. Physical workstation performance remains partial. Live production streaming is reported separately. This is a test coverage assessment, not a guarantee of scientific accuracy or indefinite uptime.

## Demonstration

On the configured workstation the compiled app is served at [127.0.0.1:8765](http://127.0.0.1:8765). Open it directly if the server is already running. The default scene starts in Simulation. No Docker service is required for a simulation. For a stopped server use PowerShell from the existing project.

```powershell
Set-Location -LiteralPath 'E:\SpaceWeatherKpWatch\SpaceWeatherKpWatch v2.0\watch'
.\.venv\Scripts\python.exe backend/server.py
```

To run the frontend alone with Vite, use **npm.cmd run dev** from that directory and open the printed local address. For a fresh installation or build, see [installation and walkthrough](README.md). Ctrl+C stops a server running in your terminal.

Set Active conditions, 10 readings, 60 s and 8×. Select Run simulation. Open Results. The first group has five readings with mean 5.132 and the next has five with mean 5.198. The newest group appears first. No interval is closed yet. Select five readings and 300 s and start another run. Two intervals should close. Try the other scenarios in the [scenario table](README.md#simulation-contract). Use the circular Reset button to clear generated data and playback.

## Verification score

| # | Check | Status | Evidence |
|---|---|---|---|
| 1 | Earth and Sun animation | PASS | Changing WebGL matrices |
| 2 | Kp-responsive wind, field and aurora | PASS | Draw counts and shader inputs for 0–9, field toggle and rendered changes |
| 3 | Drag, zoom and camera reset | PASS | Paused canvas images, restored labels |
| 4 | Layout | PASS | Six widths from 360 to 1360 px with scene, control and footer bounds checked |
| 5 | Slider, number, bands and presets | PASS | All ten positions and eight selector choices |
| 6 | Run, Generate, speed, pause, resume | PASS | Browser and timer probes |
| 7 | Counts, intervals, event times and estimates | PASS | Ten per Kp level, 25 ordered records and five intervals |
| 8 | Strict validation and UTC normalization | PASS | Invalid fields, calendar dates, UTC aliases, JSON |
| 9 | Deduplication and quiet filter | PASS | Unique, duplicate and quiet routes |
| 10 | In-memory publication and consumption | PASS | Fields, key, order, corruption rejected |
| 11 | Window arithmetic | PASS | Count, averages, exclusive boundary and Kp grouping |
| 12 | Watermark and closure | PASS | Late and delayed inputs, distinct closed intervals |
| 13 | Results and logs | PASS | Browser reconciled counters and means, inspected execution log |
| 14 | Reset during active processing | PASS | No pending playback timer, default inputs, zero counters |
| 15 | Repeated runs | PASS | 100 engine iterations, six sequential UI scenarios |
| 16 | Mode separation | PASS | No API requests from simulation, three Live round trips, one renderer |
| 17 | Finite stability test | PASS | 100 browser run/reset cycles with bounded heap and stable listener counts |
| 18 | Real Spark cross-check | PASS | Network-isolated Spark streaming and saved production evidence |
| 19 | Observer regression | PASS | NOAA response, NiFi state, Kafka tail and actual console comparison |
| 20 | Sustained rendering on presentation hardware | PARTIAL | Headless Chromium with software rendering measured, physical projector/GPU untested |

Fullscreen control is **NOT IMPLEMENTED** and was optional. Browser fullscreen is available through F11. The checks above do not score the absence of a native button.

## Audit findings and fixes

The original engine already had a working Kp ≥ 4 filter, local queue, timestamp cache, three-field projection, five-minute grouping and playback controls. The initial 12 tests passed. Additional probes exposed failures the original tests missed.

- The earlier activity labels did not match the requested four classroom ranges. Simulation now uses project bands only. Live retains the original labels. Strong storm selects 7, severe selects 9 and 8 remains selectable. The scene is illustrative. It does not derive physical solar wind speeds or measured aurora from Kp.
- Bare years and February 31 passed the old date parser. A null timestamp threw. Validation now checks the UTC representation, calendar and ranges before normalization. Equivalent dates deduplicate.
- At 60-second spacing, 25 late pairs previously produced nine unintended duplicates. Delaying the second member by 961 seconds avoids all regular 15-second multiples. All 50 pairs at each interval now produce 50 late records without collisions.
- Full runs previously accumulated earlier observations and windows. Run starts fresh, Generate appends, Reset cancels. The scene keeps a single WebGL context and separate camera angles. A paused scene no longer redraws continuously. Rounded zoom steps restore 1× labels.
- Previously aggregation consumed the current source object directly. The local consumer now serializes and parses the published message and rejects invalid schema. Simulated counts are computed at each transition. Logs include UTC, ordinal and Kp. Failed routes stop at their actual stages.
- Previously all group updates appeared as windows without closure counts. Results now separates distinct closed time intervals, per-Kp groups, valid events, duplicates, rejected events, quiet/active routes, published/consumed messages, parse failures, processed, late and included readings. The mean rounds once after summation. A finished run does not force the watermark forward.

## Integration boundaries

**NiFi — PASS for read-only Live observation.** The 18 deployed processors were visible, processor 01 was running, 02 was stopped and the threshold was 4. NOAA returned a retained HTTP 200 response. In simulation a queue item represents a FlowFile. No NiFi FlowFile is created.

**Kafka — PASS for read-only Live sampling.** The observer confirmed space-kp, partition zero, one partition and one replica, kp-v2 records and ordered committed offsets. The audit sample had 99 messages in the last 100 offsets. Simulation uses local offsets, the same key and public JSON shape. No producer, topic or broker connection is required by the engine. No live write test was attempted.

**Spark — PASS for isolated verification, PARTIAL for live end-to-end.** The existing image ran with no network and read-only source mounts. The test imports the existing spark/schemas.py parser and checks equivalent grouping expressions over a temporary file stream. It verifies overlapping 10/5 windows, 5/5 tumbling windows, rejects, a 10-minute watermark and temporary checkpoint recovery. The test never connects to Kafka. The legacy evidence checks verify historical Kafka offsets, rejects, query IDs and commits. Production Spark was stopped. The latest matching log kp2-spark-20261229-135924.log contained no parsed inputs or windows. The API returned zero, correctly. A separate browser test intercepted requests on its own page and verified three actual saved Spark rows during a simulated NOAA outage. No fixture is installed in Live Mode. The simulation UI always uses local logic. It has no overlapping-window setting or persistent checkpoint.

**Live regression — PASS for available services.** The browser issued GET requests only to the observer, preserved paused state and removed polling on return. Post-simulation tests found NOAA recent, NiFi running and Kafka connected. One sample took NOAA 339 ms, NiFi 137 ms, Kafka 1001 ms and Spark 560 ms. Independent requests can use a 12-second cache. These are samples, not latency guarantees.

## Test ledger

**60 named checks passed, zero final failures.** Node counts individual tests. Python and Spark count printed PASS groups, with one check for the live script and one for the performance script. These include overlapping coverage. Build verification is separate.

| Suite under watch unless noted | Passed | Failed |
|---|---:|---:|
| npm.cmd test, 12 original + 19 new | 31 | 0 |
| tests/browser.py with TEST_LIVE=1 | 2 | 0 |
| tests/gui_audit.py | 8 | 0 |
| tests/live.py | 1 | 0 |
| tests/observer_audit.py | 4 | 0 |
| tests/spark_audit.ps1 | 5 | 0 |
| ../tests/verify_phase4.py | 3 | 0 |
| ../tests/test_end_to_end.py | 3 | 0 |
| tests/stability.py | 2 | 0 |
| tests/performance.py | 1 | 0 |

The TypeScript and Vite production build passed. Vite warned about the approximately 747 kB main JavaScript bundle (206 kB gzip). The exact test commands are in [the README](README.md#checks-and-troubleshooting). Historical tests that reconfigure processors, replay records, restart services or overwrite saved evidence were excluded. Earlier browser attempts caught zoom drift and test assumptions about camera orientation, hover state and lazy-loaded results. The final suite waits for the inspector and compares identical pointer positions. A listener test initially failed until instrumentation showed Playwright added 13 listeners on first locator use. Initializing that locator before measuring fixed the test without relaxing its threshold.

## Performance and remaining limits

Headless Chromium, SwiftShader, 1360 × 800, four-second samples. CPU is browser-process-tree CPU seconds per elapsed second. RSS sums working sets and may double count shared pages.

| Mode | Baseline FPS | Updated FPS | Updated CPU cores | Updated ending RSS |
|---|---:|---:|---:|---:|
| Normal | 17.71 | 17.68 | 5.42 | 487 MiB |
| Lower GPU load | 25.44 | 22.28 | 5.47 | 457 MiB |
| Paused | 26.78 | 0 | 0.05 | 463 MiB |

Paused baseline consumed 6.21 cores. In a separate 100-cycle run, post-GC JavaScript heap went from 5.79 MiB at cycle 10 to 6.09 MiB at cycle 100. DOM nodes stayed at 431, listeners at 200. These short checks cannot exclude a slow leak. Single-event additions intentionally retain unique times and groups until Run or Reset. Only the latest 100 messages and 200 log entries are retained. Use lower GPU load if needed during presentation. A hardware rehearsal is advisable.

## Changes and safety

Modified watch/src/Controls.tsx, Pipeline.tsx, Space.tsx, WindowView.tsx, engine.ts, main.tsx, scene.ts, watch.css and windows.ts. Updated watch/tests/browser.py to inspect a PNG in memory without replacing the historical screenshot. Updated watch/README.md. Added this report and watch/tests/audit.test.ts, gui_audit.py, observer_audit.py, performance.py, stability.py, spark_audit.py and spark_audit.ps1. Rebuilt ignored watch/dist. No backend, acquisition, production configuration, topic or existing checkpoint changes were made by this audit. Existing results/logs/audit.json changes and the two December 29 Spark logs were preserved. Work remains uncommitted on immersive-watch.
