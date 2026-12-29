# Final audit | Space Weather Kp Watch v2.0

**Project 17 · Selected Topics · 22 December 2026**  
**Decision — Technical requirements verified on the configured workstation.** All six tests passed, including the dedicated restart of NiFi and Spark. The presentation and administrative hand-in remain open.

## Requirements review

| Requirement | Finding | Evidence |
|---|---|---|
| Independent v2 workspace, existing services and resources | Verified. Documentation and new checks ran inside v2. Kafka and NiFi remain external to Compose. No implementation edits, topic deletion, checkpoint reset or threshold change during the review | [Setup](../../docs/installation.md) · [Compose](../../docker-compose.yml) |
| Source and schema | Verified. Public minute feed. Test 1 HTTP 200 with 358 objects, all split. Time, integer Kp and estimate projected | [Test 1](test1.md) · [Schema](../../spark/schemas.py) |
| Required NiFi processors and services | Verified. Exported processors, connections and services matched a new download from the running group. All 18 valid, 13 running, five intentionally stopped. Two enabled cache services and 21 empty queues | [Export](../../nifi/flow/kp2.json) · [Live snapshot](../logs/final-audit/nifi.json) · [Processor reference](../../docs/nifi.md) |
| Configurable threshold and timestamp deduplication | Verified at Kp ≥ 4. Two matches, two quiet and two invalid records. The offline control suppressed six repeated timestamps | [Test 2](test2.md) · [Control routes](../logs/phase6-276/routes.json) |
| Failure handling | Configuration inspected. HTTP failures route to inspection and a new GET runs at the next minute. Kafka failure has three retries. Quiet and invalid routes log attributes. No forced remote HTTP outage or broker-failure injection is claimed | [Flow behavior](../../docs/nifi.md) |
| Broker and one JSON object per message | Verified on space-kp, one partition and one replica. NiFi and Spark use kafka:19092. Two synthetic test messages matched SEND IDs. Two separate real NOAA records were verified during the temporary threshold test | [Test 3](test3.md) · [NOAA comparison](phase3.md) |
| Spark connector and runtime | Executed Spark 4.3.0, Scala 2.13.18 and Java 21 with the matching Kafka artifact. Local two-core mode, 1 GiB driver, 2 GiB container limit | [Launcher](../../scripts/run_spark.ps1) · [Spark report](phase4.md) |
| Parsing, validation, event time, counts and means | Verified explicit schema, malformed-record separation, tumbling and overlapping windows, update output, watermark and later checkpoint recovery. The two original NOAA rows averaged 0.0 during the threshold test | [Source](../../spark/spark_streaming.py) · [Recheck](../logs/final-audit/spark-check.txt) |
| Offline fallback and end-to-end proof | Passed with NOAA deliberately blocked, local networking available, the same topic, processing chain and application. Six fixture records, four active, three correct aggregate rows. Isolated historical state protected production | [Test 4](phase6.md) · [Recorded check](../logs/final-audit/offline-check.txt) |
| NiFi and Spark restart | Passed. Same containers, restored flow and cache, Kafka available during shutdown. Spark recovered from 284 to 286 after the earlier 276 to 284 run. No end-to-end exactly-once claim | [Combined test](combined_restart.md) · [Spark-only evidence](test5.md) |
| Backpressure and restoration | Passed. GetFile stopped fetching with a full one-object queue. Both waiting records drained and the original 10,000-object limit was restored. NOAA kept polling | [Test 6](test6.md) · [Polling](../logs/university/polling.json) |
| Resources and safety | 41 samples, highest combined observed usage 3.424 GiB. Existing Kafka data retained. Spark containers exited after bounded runs | [Memory summary](../logs/university/memory-summary.json) · [Rehearsal memory](../logs/final-audit/memory.txt) |
| Screenshots, code and submission guides | Present. Includes the NiFi canvas, controller services, source, route and publisher views, console excerpts, raw logs, six test reports, installation, operations, troubleshooting, presentation and cover checklist | [README](../../README.md) · [Evidence index](../../docs/testing.md) · [Cover checklist](../../docs/cover_sheet.md) |

## Demonstration rehearsal

The initial review exercised the existing installation. Both Compose configurations validated. PowerShell parsed all 28 command blocks in the initial README and guides without syntax errors. The later dedicated test exercised NiFi shutdown and recovery. Clean-host provisioning remains a documented procedure.

1. At 15:55:04 UTC NiFi RECEIVE 649827 recorded HTTP 200. The group matched the checked-in flow definition. [Live canvas](../logs/final-audit/live.png) · [Readiness record](../logs/final-audit/readiness.json).
2. The committed Kafka consumer returned exactly two historical fixture objects at 281 and 282. The topic end remained 284. [Consumer output](../logs/final-audit/consumer.txt).
3. The documented `-Once` run reopened both production IDs and exited 0. Both start and end positions were 284. Zero new records was the expected idle outcome. The walkthrough uses saved aggregate output in this case. [Spark execution](../logs/kp2-spark-20261222-175404.log) · [Rehearsal screenshot](../logs/final-audit/rehearsal.png).
4. The Phase 4 and Phase 6 checks passed against the preserved logs and local state. This was a verification of earlier runs. The review did not append another synthetic batch or claim a new storm event.

## Follow-up and submission boundaries

### Dedicated recovery follow-up

The [NiFi and Spark restart report](combined_restart.md) closes the original restart requirement. NiFi completed two graceful stop/start cycles on the same container. After the first start the dual-network HTTPS binding prevented host access. Detaching NiFi from the unused default bridge and starting the same container again restored localhost access. NiFi remains on space-weather-net. The original controller services and 18 processors recovered, the fixture replay was suppressed, and consecutive live polls returned HTTP 200. Kafka was queried successfully while NiFi was stopped. All 147 committed records in the captured range matched before and after recovery. The same Spark job resumed both production queries from 284, processed the historical fixture and committed through 286. The Kp threshold remained 4.

[Verified offsets](../logs/combined-restart/verified.json) · [NiFi and Kafka state](../logs/combined-restart/checked-docker.json) · [NOAA polling](../logs/combined-restart/post-test-polling.json)

- **Cover and hand-in.** The project information is filled in. Student names, IDs, course administration, signatures, submission date and the official university form remain to be supplied. There is no upload or receipt. See [checklist](../../docs/cover_sheet.md).
- **Portability.** Installation on a blank host has not been rehearsed. The installation guide reconstructs the inspected environment. The original helper names start.ps1, stop.ps1 and status.ps1 were examples in the suggested layout. This distribution supplies direct [PowerShell equivalents](../../docs/operations.md) and the existing Spark launcher. Do not expect Compose to own the shared services.
- **Final presentation.** The technical rehearsal passed. The student presentation and any professor sign-off have not occurred. The [seven-minute walkthrough](../../docs/presentation_guide.md) includes a quiet-data alternative.
- **Evidence handling.** The restart report and original logs are included. The submission ZIP excludes live runtime paths, credentials, caches and browser state. Checkpoint and reject snapshots are under recorded-state for inspection. Runtime links in archived historical reports point to those copies. Do not install those snapshots over any live checkpoint.

## Submission decision

Ready for technical review and a classroom demonstration on the configured workstation. The remaining work is to complete the cover fields, present the project and submit it through the required channel.
