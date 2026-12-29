# Test 5 supplement | NiFi container and Spark restart

**PASS · 22 December 2026 · UTC**  
NiFi recovered the existing flow, services and deduplication state. Kafka served committed data during the outage. Both Spark queries resumed from their original production checkpoints, consumed the one pending record and committed through exclusive offset 286. A Docker networking issue required a second graceful start of the same NiFi container.

## Expected and observed

| Check | Expected | Observed |
|---|---|---|
| Persistence gate | Writable configuration and repositories, saved group, persistent cache, no queued data | Passed. Automatic resumption enabled, disk group found, zero queued and no active processor threads at shutdown |
| Identity | Same containers and mounts | IDs and mounts preserved for NiFi, Kafka and Spark. Kafka start time remained 11:50:33 UTC |
| Flow recovery | Same definitions, services and execution states | All 18 project processors valid, 13 running, 5 stopped. Both cache services enabled. All 21 queues empty at final check |
| Threshold | Integer Kp ≥ 4 | Unchanged. No threshold edit or flow import |
| Kafka availability | Broker answers during NiFi shutdown | Leader 1 in sync, committed fixture read at 284 while NiFi was exited. End 286 |
| Cache | Replayed timestamp goes to duplicate route | Duplicate logged at 16:14:13. No additional publish |
| Source | Fresh live observations after startup | HTTP 200 at 16:13:33, 16:14:33 and 16:15:34 after the final start |
| Spark | Original IDs resume at 284, process pending data | Both queries read one committed value and advanced to 286. Spark exited 0 |
| Delivery history | No existing committed records lost | The same 147 committed console rows below 286, including the fixture, yielded identical SHA-256 digests |

## 1. Persistence and control record

The [initial inventory](../logs/combined-restart/initial-docker.json) shows separate Docker volumes for NiFi conf, state, FlowFile, content, database, provenance and logs. Kafka's KRaft log directory was mounted on space-weather-kafka-data. The existing Spark container `kp2-spark-20261222-175404` mounts `runtime/spark` at `/state`. Its production queries use `space-kp/checkpoints/input` and `space-kp/checkpoints/windows_5-minutes_5-minutes_10-minutes`.

Both checkpoints and Kafka initially ended at 284. To demonstrate real offset movement, the test staged [one historical fixture](../logs/combined-restart/fixture.json) through GetFile. This controlled row is distinct from live NOAA evidence. It met the original threshold and produced NiFi SEND 665982. The committed value at offset 284 has Kp 4 and estimate 4.33. Transaction metadata accounts for the next position. The fixture remains in space-kp. GetFile was stopped again before shutdown.

[Initial persistence](../logs/combined-restart/initial-persistence.json) · [SEND provenance](../logs/combined-restart/prior-send.json) · [Pre-stop flow](../logs/combined-restart/before.png) · [Pre-stop checkpoint and cache](../logs/combined-restart/before-persistence.json)

## 2. Shutdown, broker check and network recovery

The first stop used `docker stop --time -1 nifi` to wait for the container's graceful shutdown handler without forced termination. Docker now calls that option `--timeout`. NiFi exited 0. At 16:05:05 the console consumer read the fixture from Kafka with `read_committed` while NiFi was stopped. Only NiFi received a stop command. Spark had already exited successfully before the test.

After `docker start nifi` the first API readiness wait expired. NiFi finished loading, synchronized the flow and produced an HTTP 200 event at 16:10:12. Its internal UI became available, but the host TLS handshake failed. NiFi was on two Docker networks. The default route used bridge at 172.17.0.2 while HTTPS answered on 172.18.0.3 on space-weather-net. The local API returned 401 without credentials at that address, demonstrating that the TLS endpoint was reachable.

The default bridge had no other attached containers. After inspecting both interfaces, the operator ran `docker network disconnect bridge nifi`. This left the service on space-weather-net and preserved both Docker networks. The stale host forwarding persisted. After verifying the internal UI, unchanged flow file and Spark state, empty fallback inbox and zero records in the FlowFile repository checkpoint, the operator ran `docker stop --timeout -1 nifi` followed by `docker start nifi`. The same NiFi container exited 0 and started at 16:13:00. The local UI returned HTTP 200 and authenticated API access resumed. The **single remaining network attachment** is the intentional infrastructure change. Published ports, volume mounts, Kafka listener settings and flow configuration remained intact.

[Shutdown](../logs/combined-restart/lifecycle.txt) · [Kafka while stopped](../logs/combined-restart/during.json) · [Consumer screenshot](../logs/combined-restart/broker-while-down.png) · [First startup](../logs/combined-restart/recovery-startup.txt) · [Interface probes](../logs/combined-restart/https-before.txt) · [Networks before](../logs/combined-restart/networks-before.json) · [Networks after](../logs/combined-restart/networks-after.json) · [Second preflight](../logs/combined-restart/second-preflight.txt) · [Second startup](../logs/combined-restart/second-lifecycle.txt)

## 3. Flow, live polling and cache

The group ID stayed `8592723a-01a2-1000-4314-ec76557e740f`. The persisted file hash changed during reserialization. The comparison used processor and connection identifiers, configurations and service definitions. The cache client advertised the same two API interfaces in a different order. Sorting those interfaces by type before comparing showed the contents matched. The service IDs, settings, states and processor states also matched the originals. The startup log counts 24 processors across the instance, including six outside this 18-processor group.

The first RECEIVE after the second restart was 671378. Two further live responses followed at approximately 60-second intervals. The cache replay took the duplicate route. The original and recovered production checkpoint hashes matched before Spark was started. Comparing committed consumer output from 0 through 285 inclusive produced the same digest before and after NiFi recovery. This checks the visible space-kp history in that range, not every internal Kafka log segment.

[Recovered flow](../logs/combined-restart/resumed.png) · [Controller services](../logs/combined-restart/services-ui.png) · [Poll provenance](../logs/combined-restart/post-test-polling.json) · [Duplicate route](../logs/combined-restart/replay-route.json) · [Recovered persistence](../logs/combined-restart/recovered-persistence.json) · [History before](../logs/combined-restart/before-history.json) · [History after](../logs/combined-restart/recovered-history.json)

## 4. Spark production recovery

The operator ran `docker start --attach kp2-spark-20261222-175404` against the existing, stopped AvailableNow job. No new container or checkpoint path was created for this procedure.

| Query | Previous batch | Recovered batch | Input offsets | Result |
|---|---:|---:|---|---|
| input | 1 | 2 | [284, 286) | One parsed fixture printed |
| windows | 2 | 3 | [284, 286) | One late window group excluded |

These independent queries read the same record. Its event time, 17 May 2024, predates the recovered 22 December 2026 11:53 UTC watermark. An empty window output was expected. State recovery and clean checkpoint advancement do not establish exactly-once output under arbitrary failures.

[Spark log](../logs/combined-restart/spark.log) · [Console screenshot](../logs/combined-restart/spark-console.png) · [Offset and query IDs](../logs/combined-restart/verified.json) · [Recovery screenshot](../logs/combined-restart/spark-recovery.png) · [Spark metrics](../logs/combined-restart/progress.json) · [Resource sample](../logs/combined-restart/spark-stats.txt)

## Final state

Kafka and NiFi remained running, the UI was accessible, 01 was polling, 02 was stopped and the Spark job had exited successfully. The test used [workstation-specific collection helpers](../../tests/combined_restart.py) and manual checks during recovery. The original offsets and container name are specific to this run. Do not replay the shutdown sequence for a normal presentation.

[Final containers](../logs/combined-restart/checked-docker.json) · [Final group](../logs/combined-restart/post-test.json) · [Earlier Spark-only test](test5.md) · [Final audit](final_audit.md)
