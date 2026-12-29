# Live stabilization and isolated Kafka / Spark test

29 December 2026, UTC. The test topic is kp2-test-stability-20261229175216. Test event dates are 2 January 2003. No synthetic input went through production.

| Component | Result | Evidence |
|---|---|---|
| Observer logging | PASS | Old PID 23996 shut down through Ctrl+C. Launcher 23372 started one listener, PID 27784 on 127.0.0.1:8765. Installed access_log=False. Fresh [startup log](../../../watch/observer-20261229-1950.log) contained four startup lines and no logging exceptions after repeated HTTP and browser checks. Request logs are intentionally disabled. |
| NOAA | PASS | HTTP 200. Processor 01 event 1501919 at 17:57:46.717 had 358 records identical to a direct fetch. Latest time 17:53, Kp 3, estimate 2.67. [Source comparison](noaa-proof.json). |
| NiFi | PASS for production health | All 18 processors valid. Both controller services valid and enabled. A five-minute snapshot showed 1,786 duplicate observations, four quiet, no invalid observations, no publications and no queued files. |
| Kafka production | PASS | Partition 0, retained beginning 0 and exclusive end 456 before, between and after tests. Newest committed sample offset 454, key kp-v2. No producer in the observer. |
| Kafka test topic | PASS | One partition, one replica, leader and ISR 1. Verified offsets 0–13 and kp-v2 keys directly against [the test payloads](post-eviction/kafka.json). |
| Spark test processing | PASS | Two actual Spark 4.3.0 AvailableNow runs with the installed Kafka connector. Both processes exited 0. Complete replay read 14 records in each independent query. |
| Window aggregation | PASS | Six final groups containing eleven readings. Group counts and rounded means verified programmatically. |
| Watermark | PASS | Three batches with 0, 0, 1 rows dropped by watermark. Verified the late and still-open cases separately. |
| GUI | PASS | Browser matched NOAA fields, NiFi states and counts, Kafka payload, historical console and logs. All four observer routes returned HTTP 200. Production Spark stayed stopped while the isolated job ran. [Final API snapshot](observer-final.json). |
| Production isolation | PASS | The 88 production checkpoint files had identical relative-path/content digests across all snapshots. Production offsets did not move. No test topic ID or test timestamp occurred in the final Live snapshots. Simulation browser checks made no API calls. |

## Scope and limitations

Neither deployed Kafka publisher in NiFi had an isolated destination. The root canvas and the Phase 3 process group both publish to space-kp. Isolated NiFi-to-Kafka validation, deduplication, filtering and publishing were therefore **not executed**. Production NiFi stayed unchanged. Kafka received the test fixture directly using a dedicated producer. The Spark parser rejected bad records independently of NiFi. This test does not demonstrate a new NOAA storm record passing through production.

The observer reports the retained response at acquisition time. Event 1500124 captured an estimate of 2.67 at 17:51. A subsequent direct NOAA fetch showed 3.0 for the same minute. The earlier GUI value matched the original retained NOAA response exactly. The next response matched the direct 358-row snapshot. The application does not rewrite earlier observations to match later revisions.

## Execution evidence

- [First broker read](kafka.json), [command](command.json), [Spark log](spark.log), [before](before.json), [after](after.json).
- [Extended broker read](post-eviction/kafka.json), [command](post-eviction/command.json), [Spark log](post-eviction/spark.log), [before](post-eviction/before.json), [after](post-eviction/after.json).
- One new topic was created. The very first metadata request preceded leader readiness. The first read also needed an explicit partition offset. The test helper now waits for leadership and assigns offset zero. The initial ten records were read back without republishing. Four additional records extended the same topic. The second run read all 14 using new state. Do not add 10 and 14 as independent deliveries.
- The existing spark_streaming.py and schemas.py were copied to the isolated runtime. Only the subscription, query identifiers and a six-offset limit per trigger were specialized. The parser, validation, window, watermark and averaging expressions were unchanged. Docker mounted the test app and cached dependencies read-only and a new test-only state path. Production state was not mounted. Both disposable Spark containers exited. The isolated topic and test checkpoints are retained.
- Runtime state is under runtime/isolated/kp2-test-stability-20261229175216, with the second run under post-eviction. Query names start with the topic plus an underscore, then input or windows_5-minutes_5-minutes_10-minutes. Replay names add replay_ before the suffix.

## Results

Replay partition 0 had exclusive end 14. The two queries consumed batches of 6, 6 and 2. Of the 14 input records, 12 parsed successfully. Offset 8 had malformed JSON. Offset 9 had Kp 12. The window query included eleven readings and dropped offset 12 after eviction. Each row below is the last emitted update for that group.

| UTC start–end | Kp | Readings | Mean estimated Kp |
|---|---:|---:|---:|
| 00:00–00:05 | 4 | 3 | 4.330 |
| 00:00–00:05 | 5 | 1 | 5.000 |
| 00:05–00:10 | 5 | 1 | 5.330 |
| 00:10–00:15 | 6 | 3 | 6.330 |
| 00:15–00:20 | 8 | 2 | 8.165 |
| 00:20–00:25 | 7 | 1 | 7.000 |

The initial expectation that the first delayed observation would be dropped was incorrect. Batch 0 saw 00:23 and established a 00:13 watermark. Batch 1 updated Kp 4 with offset 6 at 00:02 before removing three state rows. In batch 2, offset 12 at 00:03 failed to reopen that same group. Offset 13 at 00:11 still updated the window ending at 00:15. The verifier checks both observations and the actual Spark state metrics.

Production checkpoint digest across both runs was d9f221b52f91446778fd56a40eab5ed7519c803c01bf9f6630e7263b21216957. The latest production runner log stayed kp2-spark-20261229-193512.log with no new rows. The isolated logs are outside the observer's production log pattern.

To verify saved results without creating a topic or starting any services, run from the project root:

```powershell
python watch/tests/verify_isolated.py kp2-test-stability-20261229175216
```

The separate isolated_pipeline.py harness deliberately creates a fresh test topic and runs Spark when explicitly invoked. It is not needed to review these results.
