# Implementation record

All paths below are relative to watch except the architecture report. Original files remained unchanged. Baseline 8d076fb and branch immersive-watch protect the local source. Generated artifacts, caches, environments and runtime state are excluded.

| Phase | New work and files | Checks and outcome | Remaining work or constraint |
|---|---|---|---|
| 1 | ../docs/immersive-architecture.md | Inspected flow, scripts, Compose, tests, logs, checkpoint layout and Docker listing | No running Spark container |
| 2 | package files, index.html, tsconfig.json, .gitignore, src/main.tsx, style.css, public textures | Production build passed | Add WebGL scene |
| 3 | src/Space.tsx, scene.ts, field.ts | Type check passed. Browser later exposed first-frame timing and zero width, corrected in scene.ts | Schematic effects only |
| 4 | src/engine.ts, Controls.tsx | Five Kp 5 readings produced five memory messages | Animate stage changes |
| 5 | src/Pipeline.tsx, watch.css, updated main.tsx | Type check passed | Add aggregation |
| 6 | src/windows.ts, WindowView.tsx, tests/browser.py, updated engine and shell | Five readings averaged 5.132. Fixed Windows import collision and font path. Chromium passed rendering, pause, resume and result inspection | Integrate real services |
| 7 | backend/sources.py, spark_logs.py, server.py, requirements.txt and vite.config.ts | Read NiFi, NOAA response, committed Kafka sample and last default Spark log | Retention and mixed historical data |
| 8 | src/live.ts, LiveDetail.tsx, updated shell, styles and pipeline | Build passed. Observed provenance lag | Check freshness against bounded query |
| 9 | tests/live.py, simulation.test.ts, expanded browser.py, updated sources.py | 12 tests passed. Bounded provenance search returned recent HTTP 200. Verified 18 processors, broker, topic and committed payload. Spark stopped, last log had four inputs and zero windows. Saved Spark fixture verified mean 4.165. Failure redaction and invalid path tests passed | Running Spark untested by design |
| 10 | README.md, VERIFICATION.md, refined scene, controls, pipeline, engine, window arithmetic, styles, tests and observer | Production build, 12 tests, read-only integration and Chromium simulation/live checks passed again. Simulation made no API calls. Checked narrow viewport width and inspected desktop screenshot | Main JS about 205 kB compressed. Hardware performance varies |

The last Kafka group inspection returned zero assigned members. The API process used for browser tests predates that optional count and the access-log setting. The updated reader passed a direct check. Automatic approval blocked restarting the observer. Restart normally after the current session to load the updated backend. No existing services were restarted. No Spark job, offline replay, flow edit, topic mutation or checkpoint write was initiated by this work.
