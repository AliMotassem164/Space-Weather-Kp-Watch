# Space Weather Kp Watch

**Selected Topics · Project 17 · Version 2.0**  
Windows 11 · Docker Desktop · Apache NiFi 1.28.1 · Apache Kafka 3.9.2 · Apache Spark 4.3.0

A one-minute NOAA feed estimates planetary geomagnetic activity. This pipeline asks **how often each active Kp level occurs and what its average estimate is within each UTC window**. NiFi selects new observations with integer Kp ≥ 4. Spark reports counts and means in the terminal. The threshold is a project setting, not an official storm classification.

```text
NOAA SWPC ── InvokeHTTP ──┐
                          ├─ NiFi ── space-kp ── Spark ── UTC windows in the console
Local JSON ── GetFile ────┘    │                     │
                               └─ route logs         └─ rejects and checkpoint state
```

**Start here** · [Windows installation](docs/installation.md) · [Run and stop](docs/operations.md) · [Professor demonstration](docs/presentation_guide.md) · [Six tests](docs/testing.md) · [Final audit](results/test_reports/final_audit.md)

## Run on the configured workstation

Open PowerShell in the v2 folder. Docker Desktop must be running in Linux container mode. The two shared services are already configured. Spark alone is managed by [Compose](docker-compose.yml).

```powershell
Set-Location -LiteralPath 'E:\SpaceWeatherKpWatch\SpaceWeatherKpWatch v2.0'
docker start kafka nifi
powershell -NoProfile -ExecutionPolicy Bypass -File .\kafka\scripts\topic.ps1 describe
```

Wait for the broker to show partition 0 with leader 1 and for [NiFi](https://localhost:8443/nifi/) to finish starting. Check the running group **Space Weather Kp Watch - Phase 3**. For a bounded streaming run use the following command.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_spark.ps1 -RunSeconds 45
```

Omit `-RunSeconds 45` for continuous operation. With an up-to-date checkpoint or quiet conditions there may be no new rows. For a **new broker**, follow [installation](docs/installation.md) and start at offset 0. The local default of 273 skips older test data on this particular workstation.

## What the output means

The [offline test](results/test_reports/phase6.md) fed six historical sample records through the complete pipeline. Four met the threshold. Two Kp 4 estimates, 4.00 and 4.33, averaged 4.165. The Kp 5 reading exactly at 00:05 opened a new window.

| 11 May 2024, UTC | Integer Kp | Readings | Mean estimated Kp |
|---|---:|---:|---:|
| 00:00–00:05 | 4 | 2 | 4.165 |
| 00:00–00:05 | 5 | 1 | 5.000 |
| 00:05–00:10 | 5 | 1 | 5.330 |

[Actual Spark output](results/screenshots/phase6-276-spark.png) · [Kafka values](results/logs/phase6-276/consumer.txt) · [NiFi canvas](nifi/screenshots/canvas.png)

Separately, [live delivery](results/test_reports/phase3.md) matched two committed messages to NOAA and NiFi SEND events. Both were Kp 0 during a temporary threshold test. Normal filtering was restored. The historical sample and live records have different origins.

## Project map

| Purpose | Files |
|---|---|
| Data path and design decisions | [Architecture](docs/architecture.md) · [NiFi processor reference](docs/nifi.md) |
| Deployed group | [Importable flow](nifi/flow/kp2.json) · [Service settings](nifi/controller-services/services.json) |
| Broker and stream | [Kafka commands](kafka/scripts/topic.ps1) · [Streaming queries](spark/spark_streaming.py) · [Explicit schema](spark/schemas.py) |
| Offline operation | [Sample](data/fallback/sample_kp_data.json) · [Runner](scripts/offline_demo.py) · [Compose override](docker-compose.offline.yml) |
| Verification | [Reports](results/test_reports/) · [Captured logs](results/logs/) · [Troubleshooting](docs/troubleshooting.md) |
| Submission | [Cover checklist](docs/cover_sheet.md) · [Progress](PROGRESS.md) · [Audit](results/test_reports/final_audit.md) |

The [dedicated restart test](results/test_reports/combined_restart.md) verified NiFi recovery and Spark checkpoint advancement while Kafka stayed online. The broker uses one partition and one replica. Console output can repeat after a failure. Quiet and rejected observations appear in NiFi route logs. Keep the local login private and preserve workstation checkpoints.
