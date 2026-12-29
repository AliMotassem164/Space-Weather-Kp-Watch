# Phase 6 | Offline fallback and university Test 4

**GREEN · PASS · 22 December 2026**  
The six-row [local fixture](../../data/fallback/sample_kp_data.json) traversed GetFile, the shared NiFi processing chain, space-kp and Spark. This is an offline demonstration using NOAA-style sample data. The timestamps are historical and do not establish fresh NOAA ingestion.

## Isolation and restoration

The test blocked NOAA specifically and kept the local Docker network available. From 15:32:30 to 15:33:57 UTC the live InvokeHTTP source was disabled and its URL pointed at loopback. Spark resolved services.swpc.noaa.gov to 127.0.0.1 and kafka to 172.18.0.2. All 11 connector artifacts were already cached. Network access elsewhere on Windows was left alone.

[Blocked source](../logs/phase6-276/blocked.json) · [Docker DNS evidence](../logs/phase6-276/network.json) · [Offline end](../logs/phase6-276/offline-end.json) · [Restored flow](../logs/phase6-276/restored.json)

The original minute poll resumed at 15:34:02 UTC. GetFile stopped. The threshold remained Kp ≥ 4. All processor properties matched the initial configuration, and all queues were empty at the offline check. Spark exited 0. No Kafka messages or production checkpoints were removed.

## Procedure and results

GetFile was already configured for the filename noaa_planetary_k_index_1m_latest.json under the NiFi state directory space-weather-phase3/fallback. The [staging helper](../../scripts/fallback.py) places a temporary copy in the inbox under that name and leaves the v2 source intact. Both sources feed SplitJson, EvaluateJsonPath, range validation, UTC normalization, DetectDuplicate and RouteOnAttribute. Active values pass through ReplaceText and PublishKafka_2_6. The 24-hour timestamp cache remained enabled.

| Check | Expected | Observed | Verdict |
|---|---:|---:|---|
| First file split | 6 | 6 | PASS |
| Quiet Kp 3 and 2 | 2 | 2 | PASS |
| Published Kp 4 and 5 | 4 | 4 | PASS |
| Replayed timestamps suppressed | 6 | 6 | PASS |
| Invalid control Kp 10 rejected | 1 | 1 | PASS |
| Further messages from controls | 0 | 0 | PASS |
| Committed JSON records consumed by Spark | 4 | 4 | PASS |
| Window and level groups | 3 | 3 | PASS |

GetFile provenance events 612021 and 612072 identify the first and control files. The control file contained the same six timestamps and a seventh invalid record. NiFi SEND events 612060–612063 match the four successful publish FlowFile IDs. Only the first file produced messages. Kafka partition 0 returned one three-field object per message at offsets 276–279, keyed kp-v2. The exclusive end offset was 281, including a transaction control offset. The offline test added four retained fixture messages to the shared topic as requested. Future consumers should distinguish them from live readings by offset and timestamp. NiFi UI counters cover the previous five minutes and can include older live traffic. The routes and provenance files isolate this test.

[Control file](../logs/phase6-276/control.json) · [Per-record routes](../logs/phase6-276/routes.json) · [Provenance](../logs/phase6-276/provenance.json) · [Kafka output](../logs/phase6-276/consumer.txt)

## Spark comparison

The existing application ran with AvailableNow, the same schema, update mode, UTC, five-minute windows, five-minute slide and a ten-minute watermark. Windows exclude their end time. The 00:05 reading therefore starts a new window. The final watermark was 2024-05-10 23:55 UTC.

| Window UTC on 11 May 2024 | Kp | Expected count / mean | Observed count / mean |
|---|---:|---:|---:|
| 00:00–00:05 | 4 | 2 / 4.165 | 2 / 4.165 |
| 00:00–00:05 | 5 | 1 / 5.0 | 1 / 5.0 |
| 00:05–00:10 | 5 | 1 / 5.33 | 1 / 5.33 |

The production watermark was already in December 2026. To allow the historical windows, [Compose](../../docker-compose.offline.yml) mapped a separate [checkpoint directory](../../runtime/offline/276/space-kp/checkpoints/) to /state. Both queries committed to 281. The live checkpoint remained at 276 with identical SHA-256 digests [before](../logs/phase6-276/plan.json) and [after](../logs/phase6-276/end.json). On a subsequent production run, the diagnostic query can display the old fixtures while the stateful windows should exclude them as late.

[Spark log](../logs/phase6-276/spark.log) · [Exit status](../logs/phase6-276/exit.txt) · [Independent verification](../logs/phase6-276/verification.txt)

## Screenshots

[NiFi GetFile and disabled HTTP](../logs/phase6-276/nifi-02.png) · [Threshold routing](../logs/phase6-276/nifi-08.png) · [NiFi publisher](../logs/phase6-276/nifi-10.png) · [Kafka consumer](../screenshots/phase6-consumer.png) · [Spark output](../screenshots/phase6-276-spark.png)

NiFi images show the running UI. Kafka and Spark images display saved console output excerpts in a browser. The underlying logs are linked above.

## Reproduction from v2 in PowerShell

Verify this evidence locally without adding any messages.

~~~powershell
python tests/test_end_to_end.py
~~~

The executed command was `python scripts/offline_demo.py`. It needs both existing containers running, the local NiFi login, cached Ivy dependencies, Playwright Chromium and no concurrent Spark run. Repeating the exact sample inside 24 hours triggers deduplication. After the demonstration, an optional date override was added to support a fresh copy without clearing the cache. Its help and window checker were tested. No second dated batch was published. For another demonstration, use an unused 2024 date. This adds four fixture messages to space-kp.

~~~powershell
python scripts/offline_demo.py --sample-date 2024-05-12
~~~

The runner saves new snapshots, NiFi screenshots and console logs in an offset-specific folder. It compares the window rows to the sample and restores live mode in a finally block. If forcibly interrupted while the live URL is blocked, restore the original source with `python scripts/offline_demo.py --restore`. Never clear the production checkpoint or duplicate cache to rerun the demo.
