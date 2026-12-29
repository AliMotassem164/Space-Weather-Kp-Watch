# Live Mode verification | 29 December 2026 UTC

**Verdict: partially verified end to end.** Live acquisition and the quiet route are working. One authorized production run resumed both Spark queries, reached Kafka with zero lag and ended normally. No new active observation appeared. A newly published NOAA record reaching a new GUI aggregate remains unverified. Spark is currently stopped by design after that bounded run.

## Evidence

| Component | Status | Evidence |
|---|---|---|
| Docker | PASS | Desktop 4.99.0, Engine 29.9.3 Linux, kafka and nifi running, installed Spark 4.3.0 image 3dedc5c8665a. Both services joined space-weather-net. NiFi resolved kafka to 172.18.0.2 and opened TCP 19092. |
| NOAA API | PASS | Direct HTTPS GET and retained NiFi content both returned HTTP 200. The 17:38:40.499 receipt held 358 records. Latest event 17:34:00, Kp 3, estimate 2.67, matched the direct response and the GUI API. Observation age at receipt was 4 min 40 s. |
| NiFi | PASS | Space Weather Kp Watch - Phase 3, group 8592723a-01a2-1000-4314-ec76557e740f. Cache server and client enabled and valid. All 21 connections empty at audit, zero validation or relationship errors. |
| NiFi processors | PASS | 18 valid, 13 running and five intentionally stopped. See snapshot below. Six consecutive processor 01 RECEIVEs from 17:26:36.691 to 17:31:38.210 show approximately 60.3 s between polls. |
| Kafka broker | PASS | Broker metadata and read-committed direct assignment succeeded. No subscription, producer, offset store or commit was used. |
| Kafka topic | PASS | space-kp, one partition, one replica, leader and ISR 1. Partition 0 earliest 0, exclusive end 456. Last 100 offsets contained 99 distinct committed records, all kp-v2 with valid three-field JSON, timestamps 07:21–08:59. |
| New Kafka messages | FAIL to observe | End remained 456 from 17:31:33 through the post-run checks. This is expected filtering. No eligible record was available in the inspected NOAA snapshot. Publisher failure was not established. |
| Spark service | PASS during approved run | kp2-spark-20261229-193512 started both queries, reusing their persistent IDs. The runner returned 0 and Docker recorded exit 0 at 17:37:56.098. Stopped afterward. |
| Spark processing | PARTIAL | At 17:37:30 both KafkaV2 subscriptions reported partition 0 start, end and latest 456, zero lag and zero input rows. This verifies a working connection, not a new nonempty batch. |
| Window aggregation | PARTIAL | No updates in the approved run. Independent arithmetic on the retained Kafka tail matched 19 fully covered groups in the earlier production log. The separate saved-fixture browser check matched all three stored rows. |
| Live GUI | PASS for observed states | Chromium matched NOAA fields, all 18 processors, Kafka payload, log identity and row count. Three polling rounds during the run and two after it confirmed the transitions from current runner to historical console. |
| Data provenance | PASS for sampled links | RECEIVE 1455254 and FORK 1455255 shared a FlowFile UUID and showed 358 rows and 358 children. RECEIVE 1467822, direct NOAA, observer and processor 08 event 1469560 matched 17:34, Kp 3, estimate 2.67. The route was unmatched (quiet). A separate historical SEND 1160555 carried NOAA URL and HTTP 200 attributes matching the newest retained payload at offset 454. |
| Simulation isolation | PASS | No API requests during automated simulation. Three Live round trips used GET-only observer reads, one WebGL context, preserved paused state and no residual polling timers. NiFi stayed running and broker end did not move. |

All timestamps are UTC. The project uses the local workstation time for log filenames. Processor 01 polls [NOAA SWPC](https://services.swpc.noaa.gov/json/planetary_k_index_1m.json). The observer reads NiFi provenance. Direct GETs were one-off verification probes. No separate collector was installed. The initial 17:31:38 receipt had a 17:26 reading while an independent later GET had 17:28. The 17:38:40 receipt matched the later direct check exactly. Polling, indexing and observation time are separate.

## NiFi audit

The existing scripts/flow.py audit entry point ran through Python runpy with its api.save function redirected to an in-memory summary for this invocation. Default saves would overwrite a modified results/logs/audit.json and nifi/controller-services/services.json. Both SHA-256 checksums were verified unchanged. Status counts below cover one five-minute snapshot. They are not lifetime totals.

| Processor | State | In | Out |
|---|---|---:|---:|
| 01 NOAA live | Running | 0 | 5 |
| 02 Manual fallback | Stopped | 0 | 0 |
| 03 Split observations | Running | 5 | 1790 |
| 04 Extract fields | Running | 1790 | 1790 |
| 05 Validate | Running | 1790 | 1790 |
| 06 Normalize UTC | Running | 1790 | 1790 |
| 07 Deduplicate | Running | 1790 | 1790 |
| 08 Route Kp ≥ 4 | Running | 4 | 4 |
| 09 Build JSON | Running | 0 | 0 |
| 10 Publish | Running | 0 | 0 |
| Count duplicate | Running | 1786 | 0 |
| Count invalid | Running | 0 | 0 |
| Count quiet | Running | 4 | 0 |
| Count published | Running | 0 | 0 |
| Inspect Kafka failures | Stopped | 0 | 0 |
| Inspect processing failures | Stopped | 0 | 0 |
| Legacy GenerateFlowFile | Stopped | 0 | 0 |
| Legacy EvaluateJsonPath | Stopped | 0 | 0 |

The 17:38 receipt covered 11:37–17:34. None of its 358 readings reached 4. No outage was induced against NOAA or NiFi. The browser outage test blocked the NOAA observer request only inside Playwright and used stored real Spark evidence. It did not substitute a generated NOAA response.

## Production execution and results

Before execution, no active Spark job was present, both checkpoints pointed to the broker end and both metadata IDs matched the prior log. The user authorized one 90-second run. The existing runner used the default topic, window, slide and watermark. Startup and shutdown were additional to the 90 seconds. The [run log](../results/logs/kp2-spark-20261229-193512.log) shows both query IDs, new run IDs and progress. The driver reported no data available, followed by cancellation warnings for inactive job groups on shutdown. No Spark errors or printed rejects were found.

| Query | Persistent ID | Last committed batch | Progress batch | Next offset |
|---|---|---:|---:|---:|
| Input | 54f97f4f-3067-4e22-b2b0-6d07e17f300f | 4 | 5 | 456 |
| Windows | d89fb592-cfd4-4ecc-9719-e18d41b9ed25 | 6 | 7 | 456 |

The fixed UTC layout uses 5-minute windows, 5-minute slide, 10-minute watermark and 30-second triggers. The last committed watermark was 08:49 UTC. The checkpoint commits and offsets did not advance. The initial offset 273 does not override restored state. The previously stopped [13:59 local run](../results/logs/kp2-spark-20261229-135924.log) also showed no new rows. In the [13:55 local run](../results/logs/kp2-spark-20261229-135545.log), which later exited 130, 31 aggregate updates were printed. The fully covered 08:55–09:00 Kp 4 group had five readings at offsets 450–454, all estimates 4.0, equal to the logged mean 4.000. Earlier topic history includes test records. Matching fields do not establish universal per-record lineage.

## Live fixes and limitations

- Initial history now establishes a baseline. A new pulse requires a later observation time or an increased committed offset. The initial load originally animated two apparent deliveries without a new arrival.
- Live shows observation age at sampling separately from fetch status, labels retained Kafka history and uses the maximum printed offset rather than relying on row order. It distinguishes historical results from the matching active container. The last committed watermark is independent of printed events. A separate query's final input no longer highlights a minute on a Live result.
- The server bound to port 8765 was already running before this audit. Its access logger emitted Windows OSError 22 on stdout with HTTP 200 responses. The installed server.py already disables access logging. The running process also omitted the optional member count, which the UI reports as unknown. A direct read using the on-disk observer returned zero assigned group members. Spark's direct readers can exist without visible group membership. The process was left undisturbed. A normal observer restart loads the installed settings.
- The remaining verification requires a naturally arriving Kp ≥ 4 record during an authorized production run and a matching SEND, offset, parsed record and window update. No test messages were injected. No production flow or broker setting was changed. Existing checkpoints, logs and uncommitted work were preserved.

## Test ledger

66 passed, 0 failed in the final automated runs, counting individual Node tests and Python check groups. This total includes the same seven browser checks in two service states. The production build also passed with the existing bundle-size warning. The initial diagnostic console print hit a Windows encoding exception and was repeated with escaped output. It was not an application failure.

| Suite | Passed |
|---|---:|
| npm.cmd test | 31 |
| tests/gui_audit.py | 8 |
| tests/browser.py with TEST_LIVE=1 | 2 |
| tests/live.py including invalid endpoint and failure redaction | 1 |
| tests/observer_audit.py | 4 |
| ../tests/verify_phase4.py | 3 |
| ../tests/test_end_to_end.py | 3 |
| tests/live_trace.py with EXPECT_SPARK=1 | 7 |
| tests/live_trace.py after shutdown | 7 |

Legacy production-changing and evidence-overwriting tests were excluded. No new production run is needed to repeat the stopped-state check. With the observer already serving the [app](http://127.0.0.1:8765/), use the following from the project root.

```powershell
Set-Location watch
python tests/live_trace.py
.\.venv\Scripts\python.exe tests/live.py
python tests/observer_audit.py
```

The live trace is read-only. EXPECT_SPARK=1 only asserts the presence of an independently running job. It never starts one.
