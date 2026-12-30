<h1 align="center">SPACE WEATHER KP WATCH v2.0</h1>

<p align="center"><strong>Real-time data engineering · Stream processing · Interactive 3D visualization</strong><br>
Follow a NOAA observation from its timestamp to a five-minute Spark window, then explore how geomagnetic activity changes the view of Earth.</p>

<p align="center">
  <a href="watch/screenshots/demo/Space_Weather_Kp_Watch_Demo.mp4"><img src="watch/screenshots/demo/final.png" width="100%" alt="Play the 15-second demo. A simulated solar eruption approaches Earth's bow shock, with auroras at both poles."></a>
</p>

<p align="center">
  <a href="watch/screenshots/demo/Space_Weather_Kp_Watch_Demo.mp4"><img alt="Watch the 15-second MP4" src="https://img.shields.io/badge/Watch_demo-15s_MP4-ff943d?style=for-the-badge&amp;labelColor=0b1b32"></a>
  <a href="#windows-setup"><img alt="Windows quick start" src="https://img.shields.io/badge/Windows-Quick_start-64e2ff?style=for-the-badge&amp;labelColor=0b1b32"></a>
  <a href="#verification"><img alt="Review test evidence" src="https://img.shields.io/badge/Review-Test_evidence-61e5b5?style=for-the-badge&amp;labelColor=0b1b32"></a>
</p>

<p align="center">
  <img alt="NOAA SWPC" src="https://img.shields.io/badge/NOAA-SWPC-238aff?labelColor=0b1b32">
  <img alt="Apache NiFi 1.28.1" src="https://img.shields.io/badge/Apache_NiFi-1.28.1-41dac8?labelColor=0b1b32">
  <img alt="Apache Kafka 3.9.2" src="https://img.shields.io/badge/Apache_Kafka-3.9.2-b69aff?labelColor=0b1b32">
  <img alt="Apache Spark 4.3.0" src="https://img.shields.io/badge/Apache_Spark-4.3.0-ff943d?labelColor=0b1b32">
  <img alt="Python" src="https://img.shields.io/badge/Python-3776ab?logo=python&amp;logoColor=white">
  <img alt="React and TypeScript" src="https://img.shields.io/badge/React-TypeScript-3178c6?logo=react&amp;labelColor=0b1b32">
  <img alt="Three.js and WebGL 2" src="https://img.shields.io/badge/Three.js-WebGL_2-64e2ff?labelColor=0b1b32">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-1769ca?logo=docker&amp;logoColor=white">
</p>

<p align="center"><a href="#overview">Overview</a> · <a href="#dashboard">Dashboard</a> · <a href="#visual-atlas">Visual atlas</a> · <a href="#architecture">Architecture</a> · <a href="#technology">Technology</a> · <a href="#windows-setup">Windows setup</a> · <a href="#verification">Verification</a> · <a href="#repository-map">Repository map</a> · <a href="#limits">Limits</a></p>

## Overview

**How many distinct readings reached each active Kp level in five minutes, and what was their mean estimated Kp?** The answer depends on which timestamps survived validation, which records the broker committed and how far Spark advanced its event-time watermark.

Space weather describes changing conditions in space driven by solar activity. The [planetary Kp index](https://www.swpc.noaa.gov/products/planetary-k-index) summarizes magnetic disturbances measured on Earth on a scale from 0 to 9. Strong [geomagnetic storms](https://www.swpc.noaa.gov/phenomena/geomagnetic-storms) can increase satellite drag, disrupt radio communications, degrade navigation accuracy and induce currents in power grids.

NOAA updates its estimate as observations arrive. Successive responses overlap, so counting every row in every response would inflate the result. Kp Watch tracks timestamps through NiFi, Kafka and Spark and lets you inspect each stage alongside a rotating 3D Earth.

**[Watch the 15-second demo](watch/screenshots/demo/Space_Weather_Kp_Watch_Demo.mp4)** · [Execution log](watch/screenshots/demo/offline-execution.txt) · [Reproduce the recording](watch/screenshots/demo/README.md)

The demo follows the **20 May 2024 offline fixture** through an isolated NiFi flow, a dedicated Kafka topic and Spark. The closing Kp 9 scene is a separate simulation. The [results table](#isolated-demo) shows the actual window updates.

## Dashboard

[![Enhanced dashboard with simulation controls, a solar eruption, polar auroras, the magnetic boundary and the five pipeline inspectors](watch/screenshots/magnetosphere/interaction.png)](watch/screenshots/magnetosphere/interaction.png)

| Choose | Data source | What you can inspect |
|---|---|---|
| **Simulation** | Browser-generated observations | Step through validation, filtering, publishing and aggregation locally. No Docker services or broker writes are required. |
| **Live** | Independent snapshots from the local observer | Inspect a retained NOAA response, NiFi status, committed Kafka records and the selected Spark console log. |
| **Isolated demo** | Dated JSON files processed by real services | Compare NiFi counters, offsets and Spark output in the [saved evidence](watch/screenshots/demo/offline-execution.txt). This is a separate script, outside the mode selector. |

### Try a simulation

1. Select **Active conditions**, **10 readings**, **60s** and **8×**. Start the run. The interval advances observation time. Speed changes playback.
2. Open the stages along the bottom. Compare the input timestamp with the normalized message, then inspect **Results**. The [recorded walkthrough](watch/SIMULATION_AUDIT.md) shows two groups of five readings with means **5.132** and **5.198**.
3. Try **Duplicate observation**, **Invalid observation** and **Late arrival**. Use **Execution logs** to see where each record stops. A late reading can reach the simulated broker yet miss the aggregation.
4. Move the Kp slider from **0 to 9**, or choose Quiet, Active, Strong storm or Severe storm. Drag Earth, zoom and toggle field lines. **Pause** freezes playback and rendering. **Reset** clears the local experiment.

### Read a Live snapshot

The browser polls four [FastAPI endpoints](watch/backend/server.py) every 15 seconds. Open the matching inspector to check each signal independently.

| Endpoint under `/api/watch/` | What establishes freshness or progress |
|---|---|
| `noaa` | The observer looks back 15 minutes for a NiFi RECEIVE event and reads the retained response. **Recent** requires HTTP 200 and a receipt less than 150 seconds old. Check the observation's own `time_tag` and age separately. |
| `nifi` | Processor state, validation status, recent flow counts, errors and failure queues. A successful poll may contain only duplicates or quiet readings. |
| `kafka` | Partition bounds, committed keys and payloads. The end offset is exclusive. Transaction markers can leave gaps, and older records can include tests. |
| `spark` | Container status, log name, parsed offsets, batches and window updates. **Historical console** identifies saved output when no matching runner is active. |

The samples can refer to different times. To trace one reading, match its timestamp and payload, Kafka offset and Spark input batch. A green service indicator alone cannot establish that connection. See the [observer sources](watch/backend/sources.py) and [Spark log selection](watch/backend/spark_logs.py).

---

## Visual atlas

**Settings → Visual experience** switches between [Original Experience](watch/screenshots/magnetosphere/original.png) and **Enhanced Experience**. Enhanced Simulation adds independent solar and magnetosphere controls. The browser saves these preferences. Select any image for the full-resolution capture.

### 01 · Dynamic aurora

[Polar curtains](watch/src/aurora.ts) follow Earth's rotation in both hemispheres. Increasing Kp broadens the ovals, raises their brightness and changes the motion of the green, cyan, purple and blue layers.

<table>
<tr><td width="33%" align="center"><a href="watch/screenshots/aurora/kp-2.png"><img width="100%" alt="Kp 2 · Polar glow" src="watch/screenshots/aurora/kp-2.png"></a><br><strong>Kp 2 · Polar glow</strong></td>
<td width="33%" align="center"><a href="watch/screenshots/aurora/kp-5.png"><img width="100%" alt="Kp 5 · Curtains" src="watch/screenshots/aurora/kp-5.png"></a><br><strong>Kp 5 · Curtains</strong></td>
<td width="33%" align="center"><a href="watch/screenshots/aurora/kp-9.png"><img width="100%" alt="Kp 9 · Expanded ovals" src="watch/screenshots/aurora/kp-9.png"></a><br><strong>Kp 9 · Expanded ovals</strong></td></tr>
</table>

### 02 · Solar activity

[Curved wind streams and particles](watch/src/solar.ts) move away from the Sun. Adjust **Intensity**, then use **Trigger Solar Flare** for a localized plasma arc or **Trigger CME** for an expanding coronal mass ejection. Kp changes the rendering intensity. Only a manual trigger launches these events.

<table>
<tr><td width="33%" align="center"><a href="watch/screenshots/solar/wind.png"><img width="100%" alt="Solar wind" src="watch/screenshots/solar/wind.png"></a><br><strong>Solar wind</strong></td>
<td width="33%" align="center"><a href="watch/screenshots/solar/flare.png"><img width="100%" alt="Solar flare" src="watch/screenshots/solar/flare.png"></a><br><strong>Solar flare</strong></td>
<td width="33%" align="center"><a href="watch/screenshots/solar/cme.png"><img width="100%" alt="CME" src="watch/screenshots/solar/cme.png"></a><br><strong>CME</strong></td></tr>
</table>

[Watch the solar sequence](watch/screenshots/solar/cme.webm)

### 03 · Magnetosphere

The [magnetosphere renderer](watch/src/magnetosphere.ts) derives its axis from the Sun and Earth positions. As activity rises, the sunward magnetopause compresses and the nightside tail extends. The bow shock sits upstream. Field-line anchors follow the tilted poles while the tail stays aligned away from the Sun.

<table>
<tr><td width="33%" align="center"><a href="watch/screenshots/magnetosphere/kp-2.png"><img width="100%" alt="Kp 2 · Broad boundary" src="watch/screenshots/magnetosphere/kp-2.png"></a><br><strong>Kp 2 · Broad boundary</strong></td>
<td width="33%" align="center"><a href="watch/screenshots/magnetosphere/kp-5.png"><img width="100%" alt="Kp 5 · Compression" src="watch/screenshots/magnetosphere/kp-5.png"></a><br><strong>Kp 5 · Compression</strong></td>
<td width="33%" align="center"><a href="watch/screenshots/magnetosphere/kp-9.png"><img width="100%" alt="Kp 9 · Strong compression" src="watch/screenshots/magnetosphere/kp-9.png"></a><br><strong>Kp 9 · Strong compression</strong></td></tr>
</table>

<table>
<tr><td width="33%" align="center"><a href="watch/screenshots/magnetosphere/interaction.png"><img width="100%" alt="CME contact" src="watch/screenshots/magnetosphere/interaction.png"></a><br><strong>CME contact</strong></td>
<td width="33%" align="center"><a href="watch/screenshots/magnetosphere/tail.png"><img width="100%" alt="Magnetotail" src="watch/screenshots/magnetosphere/tail.png"></a><br><strong>Magnetotail</strong></td>
<td width="33%" align="center"><a href="watch/screenshots/magnetosphere/shock-lines.png"><img width="100%" alt="Bow shock and field lines" src="watch/screenshots/magnetosphere/shock-lines.png"></a><br><strong>Bow shock and field lines</strong></td></tr>
</table>

Toggle the boundary, field lines, bow shock and tail independently. During a simulated CME, the approaching shell briefly brightens and deforms the boundary before it recovers. [Watch the transition from Kp 2 to Kp 9](watch/screenshots/magnetosphere/transition.webm).

<details>
<summary><strong>All three systems together · expand the Kp 9 capture</strong></summary>

![Aurora, flare and CME with the compressed dayside magnetosphere and elongated tail](watch/screenshots/magnetosphere/combined.png)

The [scene](watch/src/scene.ts) shares one Three.js renderer and animation loop. **Lower GPU load** reduces rendering resolution and the number of layers, particles and field lines.

</details>

## Architecture

### Main data pipeline

The live path and isolated demo use separate NiFi instances, topics and state directories. They apply the same routing rules. Only the production log path feeds Live Mode.

```mermaid
flowchart TD
    A["NOAA SWPC · InvokeHTTP"] --> B["NiFi · split and extract"]
    C["Offline JSON · isolated GetFile"] --> B
    B --> D["Validate fields and ranges"]
    D --> E["Normalize UTC timestamps"]
    E --> F["Deduplicate by time_tag"]
    F --> G{"Integer Kp ≥ 4?"}
    G -->|Yes| H["Format JSON and publish to Kafka"]
    G -->|No| I["Quiet counter"]
    D -->|Invalid| J["Invalid counter"]
    F -->|Seen| K["Duplicate counter"]
    H --> L["Spark Structured Streaming"]
    L --> M["Five-minute UTC windows by Kp"]
    M --> N["Console updates"]
    N -->|Production log| O["Observer → Live Results"]
    N -->|Test log| P["Offline verification"]
    classDef ocean fill:#0b1b32,stroke:#61dcff,color:#e6f7ff
    classDef gold fill:#301e16,stroke:#ff9c54,color:#ffe4c9
    classDef mint fill:#082b2b,stroke:#54e0be,color:#ddfff6
    class A,B,C,D,E,F,G,H ocean
    class I,J,K,L,M gold
    class N,O,P mint
```

| Stage | Responsibility |
|---|---|
| **Acquire** | NiFi processor 01 polls the [NOAA SWPC one-minute JSON feed](https://services.swpc.noaa.gov/json/planetary_k_index_1m.json) every 60 seconds. Processor 02 reads a fallback file when explicitly enabled. |
| **Validate** | SplitJson creates one FlowFile per observation. EvaluateJsonPath extracts three fields. RouteOnAttribute checks the timestamp shape and numeric ranges. |
| **Normalize and deduplicate** | UpdateAttribute canonicalizes UTC timestamps. DetectDuplicate keeps the first valid timestamp while cached. The persistent cache has a 24-hour age-off and a 10,000-entry limit. A later correction can be suppressed. |
| **Select and publish** | Processor 08 filters on integer `kp_index`. ReplaceText builds three-field JSON. PublishKafka uses transactions, key `kp-v2` and acknowledgments from all in-sync replicas. The shared topic is `space-kp`. |
| **Parse and aggregate** | Spark reads committed messages. The [schema](spark/schemas.py) checks JSON types, timestamp validity and ranges again. One query reports input and rejects. A separate query groups valid events and prints updated counts and means. |

[Processor reference](docs/nifi.md) · [Flow export](nifi/flow/kp2.json) · [Cache services](nifi/controller-services/services.json) · [Kafka commands](kafka/scripts/topic.ps1) · [Streaming implementation](spark/spark_streaming.py)

### Application architecture

```mermaid
flowchart TD
    A["React + TypeScript"] -->|Simulation| B["Local scenario engine"]
    B --> C["In-memory windows and stage inspectors"]
    A -->|Live requests| D["FastAPI observer on loopback"]
    E["NiFi status and NOAA provenance"] --> D
    F["Kafka committed records"] --> D
    G["Docker status and Spark logs"] --> D
    D --> H["Live snapshots and inspectors"]
    C --> I["Results view"]
    H --> I
    B -->|Selected Kp| J["Three.js · WebGL 2"]
    H -->|Observed Kp| J
    classDef ui fill:#0b1b32,stroke:#61dcff,color:#e6f7ff
    classDef local fill:#241d40,stroke:#b497ff,color:#f4eaff
    classDef svc fill:#082b2b,stroke:#54e0be,color:#ddfff6
    class A,I,J ui
    class B,C local
    class D,E,F,G,H svc
```

[Simulation logic](watch/src/engine.ts) stays in the browser. The [Live client](watch/src/live.ts) reads the observer. Opening Live does not start Spark, publish a message or change a NiFi processor. The [results component](watch/src/WindowView.tsx) distinguishes simulated windows from printed Spark updates.

### One observation through the system

This example follows the [isolated run](watch/screenshots/demo/offline-execution.txt). The integer selects the group. The estimate supplies the value being averaged.

```mermaid
flowchart TD
    A["00:02 UTC · Kp 4 · estimate 4.33"] --> B["Valid and unseen · passes Kp filter"]
    B --> C["UTC JSON · key kp-v2"]
    C --> D["Kafka partition 0 · offset 2"]
    D --> E["Spark · 00:00 to 00:05 · Kp 4"]
    F["00:01 UTC · Kp 4 · estimate 4.00"] -->|Earlier input to same group| E
    E --> G["2 readings · mean 4.165"]
    classDef sky fill:#0b1b32,stroke:#61dcff,color:#e6f7ff
    classDef stream fill:#241d40,stroke:#b497ff,color:#f4eaff
    classDef result fill:#082b2b,stroke:#54e0be,color:#ddfff6
    class A,B,F sky
    class C,D,E stream
    class G result
```

- **Event time** determines the window. The default length and slide are five minutes. Start times are inclusive and end times exclusive, so a reading at exactly 00:05 enters the next window.
- **Late arrivals** can revise an open group. The ten-minute watermark follows the greatest event time seen by Spark. Once Spark evicts the state, a late event cannot reopen that group. [The eviction test](results/logs/kp2-test-stability-20261229175216/REPORT.md) shows why batch order matters.
- **Recovery** uses separate input and window checkpoints under `runtime/spark/<topic>/checkpoints/`. Existing state governs resumption. A changed window layout gets a distinct window checkpoint. Console output can repeat after failure.

## Technology

| Technology | Role in this repository |
|---|---|
| NOAA SWPC | One-minute planetary K-index estimates over HTTPS |
| Apache NiFi 1.28.1 | Acquisition, validation, routing, deduplication and provenance |
| Apache Kafka 3.9.2 | Single KRaft broker with transactional publishing and committed reads |
| Apache Spark 4.3.0 | PySpark Structured Streaming, event-time state and checkpoint recovery |
| Python 3.14.2 · FastAPI · Uvicorn | Recorded workstation Python version, local observer and automation. See [dependencies](watch/requirements.txt). |
| React 19.3.1 · TypeScript 5.9.3 · Vite 7.3.8 | UI, scenario state, inspectors and build tooling in the [lockfile](watch/package-lock.json) |
| Three.js 0.180.0 · WebGL 2 | GPU shaders, geometry, textures and interactive camera controls |
| Docker Engine 29.9.3 · Compose 5.7.0 | Recorded Windows workstation setup. [Compose](docker-compose.yml) launches Spark on the external Docker network. |
| PowerShell · Node.js 26 · Playwright | Windows service helpers, Node test runner and Chromium integration checks |

---

## Windows setup

Run PowerShell from the repository root. Use the first path for a self-contained simulation. Add the second path for real telemetry.

### 1. Launch the simulation

Install **Git**, **Node.js 26**, **Python 3.14** and a WebGL 2 browser. A new checkout starts with the following commands. Skip cloning if you already have the working tree.

```powershell
git clone --branch visual-enhancements https://github.com/AliMotassem164/Space-Weather-Kp-Watch.git
Set-Location Space-Weather-Kp-Watch
python --version
node --version
npm.cmd --prefix watch ci
npm.cmd --prefix watch run build
python -m venv watch\.venv
.\watch\.venv\Scripts\python.exe -m pip install -r watch\requirements.txt
.\watch\.venv\Scripts\python.exe watch\backend\server.py
```

Open **[127.0.0.1:8765](http://127.0.0.1:8765)**. The loopback server serves the compiled UI and observer together. Simulation works without Docker. For frontend development only, run `npm.cmd --prefix watch run dev` and open the URL Vite prints.

### 2. Connect Live Mode

Install Docker Desktop, enable the WSL 2 engine and select Linux containers. Use a second PowerShell window at the repository root.

```powershell
wsl --list --verbose
docker version
docker compose version
docker compose config --quiet
docker ps -a
docker network ls
```

**New machine:** follow the [clean Docker host instructions](docs/installation.md#clean-docker-host-only) to pull the pinned images, create `space-weather-net`, provision the KRaft broker and NiFi with persistent volumes, and create `space-kp`. Then [import the group once](docs/installation.md#import-once-on-an-empty-nifi-canvas). These reconstruction instructions are separate from the audited workstation run.

**Already configured:** reuse the containers and network. Skip any start command for a service already running. Wait for Kafka to elect a leader before starting NiFi.

```powershell
docker start kafka
powershell -NoProfile -ExecutionPolicy Bypass -File .\kafka\scripts\topic.ps1 describe
docker start nifi
docker exec nifi getent hosts kafka
docker stats --no-stream kafka nifi
```

Verify partition 0 has a leader and an in-sync replica. Kafka advertises `localhost:9092` to Windows and `kafka:19092` inside Docker. Open [NiFi](https://localhost:8443/nifi/) and check **Space Weather Kp Watch - Phase 3**. Enable the cache server before the client. The normal layout runs the four counters, processors 10 through 03 and then 01. Leave 02, both inspection sinks and the two legacy synthetic processors stopped. Avoid group-wide Start.

On a trusted workstation, use the private sign-in prompt when credentials have not been configured. Keep the local credential file out of Git. The helper uses a self-signed localhost connection with TLS verification disabled.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\sign_in.ps1
.\watch\.venv\Scripts\python.exe scripts\api.py
Invoke-RestMethod http://127.0.0.1:8765/api/watch/nifi
```

### 3. Start Spark

Choose **one** [runner](scripts/run_spark.ps1) invocation at a time. Run the initial dependency resolution online so the connector jars are available in `runtime/ivy`.

```powershell
# Fresh broker and fresh checkpoints only
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_spark.ps1 -Once -Offset 0
```

```powershell
# Established workstation with its existing checkpoints
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_spark.ps1 -RunSeconds 45
```

Omit `-RunSeconds 45` for continuous processing. The shared topic's default starting offset **273** belongs to the original workstation. Choose a retained starting offset for a new deployment. Never clear an existing checkpoint to force output.

Select **Live**. Compare the NOAA timestamp, NiFi counters, Kafka end offset and Spark log identity. A quiet period or an up-to-date checkpoint can produce zero new rows.

### 4. Stop safely

Press **Ctrl+C** in the observer terminal. Let bounded Spark runs finish. For a continuous run, use the [operator guide](docs/operations.md) to identify and stop only the project Spark container after the batch commits.

<details>
<summary>Full shutdown of a dedicated workstation</summary>

Only stop shared services when no other user needs them. Pause acquisition first.

```powershell
.\watch\.venv\Scripts\python.exe scripts\flow.py pause
```

Wait for the NiFi queues to drain and Spark to commit pending work. Stop Spark before the shared services, then run the following commands.

```powershell
docker stop --time 120 nifi
docker stop --time 60 kafka
```

Keep the containers, volumes and checkpoints. After the next startup, resume a deliberately paused source with `.\watch\.venv\Scripts\python.exe scripts\flow.py live`.

</details>

---

## Verification

### Production observations

These are dated test results. They do not establish current service health.

| Evidence | Observed result |
|---|---|
| [Live audit · 29 December 2026](watch/LIVE_AUDIT.md) | A retained HTTP 200 response contained 358 readings. The 17:34 UTC observation was Kp 3, estimate 2.67. NiFi routed it to quiet. All 18 processors were valid, with 13 running. |
| [Kafka and Spark audit](watch/LIVE_AUDIT.md) | The last 100 offsets contained 99 committed records. Both Spark queries reached exclusive offset 456 with zero lag and zero new inputs during the bounded run. A fresh NOAA-to-GUI aggregate was **not verified** in that run. |
| [Live delivery test](results/test_reports/phase3.md) | Two Kp 0 observations matched NiFi SEND events and committed Kafka messages during a temporary threshold test. The normal filter was restored. |
| [Combined restart](results/test_reports/combined_restart.md) | With Kafka online, NiFi recovered its cache and flow. Both Spark queries resumed, processed one pending record and committed through exclusive offset 286. |

### Isolated demo

The [recording workflow](watch/screenshots/demo/README.md) imported a copy of the flow into a temporary NiFi container. It used the [six-row sample](data/fallback/sample_kp_data.json) dated **20 May 2024**, then replayed those timestamps with one additional Kp 10 record.

| Received | Valid | Invalid | Duplicates | Unique valid | Below 4 | Published | Spark inputs |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 13 | 12 | 1 | 6 | 6 | 2 | 4 | 4 |

**Two windows, three groups.** At 00:05 the next window begins, even though the Kp value remains 5.

| UTC window | Integer Kp | Readings | Mean estimated Kp |
|---|---:|---:|---:|
| 00:00–00:05 | 4 | 2 | **4.165** |
| 00:00–00:05 | 5 | 1 | **5.000** |
| 00:05–00:10 | 5 | 1 | **5.330** |

These are Spark update rows from [the recorded test topic](watch/screenshots/demo/offline-execution.txt). The original [11 May fallback test](results/test_reports/phase6.md) is a separate run with its own [Kafka sample](results/logs/phase6-276/consumer.txt) and [console capture](results/screenshots/phase6-276-spark.png).

### Isolated watermark test

The [14-record replay](results/logs/kp2-test-stability-20261229175216/REPORT.md) used a dedicated topic and separate checkpoints. Spark parsed 12 records. Malformed JSON and Kp 12 were rejected. Eleven readings contributed to windows. A delayed 00:02 event updated an existing group before eviction, while the later 00:03 event at offset 12 could no longer reopen it. [Inspect the Spark log](results/logs/kp2-test-stability-20261229175216/post-eviction/spark.log).

### Simulation and rendering tests

The [simulation audit](watch/SIMULATION_AUDIT.md) covers local routing, window behavior, camera interaction, pause and reset. The browser tests separately check [aurora placement](watch/tests/aurora.py), [solar events](watch/tests/solar.py), [magnetosphere geometry](watch/tests/magnetosphere.py) and [100 run/reset cycles](watch/tests/stability.py).

<details>
<summary><strong>Run local checks or reproduce the isolated demo</strong></summary>

From the repository root, run the unit tests and verify the saved video and log. These commands do not publish messages.

```powershell
npm.cmd --prefix watch test
$py = '.\watch\.venv\Scripts\python.exe'
& $py -m pip install playwright pillow psutil imageio-ffmpeg
& $py -m playwright install chromium
& $py watch\screenshots\demo\verify.py
```

With the local observer serving the build, run the browser checks. Some checks also open Live to verify the mode switch and observer requests.

```powershell
$env:WATCH_URL = 'http://127.0.0.1:8765'
& $py watch\tests\aurora.py
& $py watch\tests\solar.py
& $py watch\tests\magnetosphere.py
& $py watch\tests\stability.py
```

**To process a fresh isolated fixture**, first check the [demo prerequisites](watch/screenshots/demo/README.md). The following command starts a temporary NiFi instance on loopback port 18087, creates a new test topic and runs Spark with separate state. It retains the topic, evidence and checkpoints.

```powershell
& $py watch\screenshots\demo\offline.py --sample-date 2024-05-20
```

The older [operator fallback](scripts/offline_demo.py) switches the deployed NiFi source and uses the shared topic. Keep that workflow separate from isolated testing.

</details>

## Repository map

```text
Space-Weather-Kp-Watch/
├── data/fallback/       Sample observation arrays
├── nifi/                Flow exports, cache settings and canvas captures
├── kafka/               Topic inspection and administration
├── spark/               Schema, streaming queries and aggregation
├── scripts/             Windows launchers, NiFi helpers and evidence capture
├── watch/
│   ├── backend/         FastAPI observer and Spark log parser
│   ├── src/             React UI, simulation engine and Three.js shaders
│   ├── public/          Earth, cloud, night and Sun textures
│   ├── tests/           Unit, browser and isolated integration checks
│   └── screenshots/     Visual comparisons, recordings and demo automation
├── tests/               Pipeline integration, restart and backpressure tests
├── results/             Recorded logs, reports and screenshots
├── docs/                Architecture, installation and operating guides
└── submission/          Project 17 archive, checksum and verification record
```

| For | Further reading |
|---|---|
| Developers | [Data contract](docs/architecture.md) · [Application guide and texture credits](watch/README.md) · [Implementation record](watch/VERIFICATION.md) |
| Operators | [Windows installation](docs/installation.md) · [Operations](docs/operations.md) · [Troubleshooting](docs/troubleshooting.md) · [NiFi canvas](nifi/screenshots/canvas.png) |
| Evaluators | [Presentation guide](docs/presentation_guide.md) · [Six pipeline tests](docs/testing.md) · [Final pipeline audit](results/test_reports/final_audit.md) · [Cover checklist](docs/cover_sheet.md) · [Progress](PROGRESS.md) |

## Limits

- **Scientific interpretation.** The conventional planetary Kp index describes three-hour intervals. The one-minute feed supplies updated estimates. Five-minute windows are project analytics. The configurable Kp ≥ 4 filter selects a subset of observations and does not define an official storm category.
- **Visual interpretation.** The 3D effects are schematic. Kp alone cannot establish that a flare or CME occurred or measure solar-wind pressure. The scene has no validated forecasting capability. Simulation scenario names are teaching labels.
- **Operational scope.** New Live aggregates require qualifying records and a running Spark query. Retention can remove older evidence. The broker has one partition and one replica. This setup provides no broker redundancy.
- **Performance.** Browser, resolution and GPU affect frame rate. Software WebGL measurements apply only to the tested setup. Use the [performance harness](watch/tests/performance.py) to measure another machine.

<p align="center"><a href="#overview">Back to overview</a> · <a href="watch/screenshots/demo/Space_Weather_Kp_Watch_Demo.mp4">Watch the demo</a></p>
