# NiFi 1.28.1 | Deployed processor reference

[Flow export](../nifi/flow/kp2.json) · [Controller services](../nifi/controller-services/services.json) · [Full canvas](../nifi/screenshots/canvas.png) · [Running processors](../nifi/screenshots/running.png)

The group **Space Weather Kp Watch - Phase 3** has 18 processors, 21 connections and two controller services. Its name is used by [flow.py](../scripts/flow.py). Use the deployed group once. Importing a second copy would duplicate ingestion and compete for the cache port.

| Step | Processor | Configuration and route |
|---|---|---|
| 01 | InvokeHTTP | GET every 60 seconds. Connection timeout 15 seconds, read 30 seconds and socket write 15 seconds. Response goes to 03. Original is auto-terminated |
| 02 | GetFile | Manual source every 10 seconds when running. Matches only `noaa_planetary_k_index_1m_latest.json`. Reads up to ten files per batch. Success goes to 03 |
| 03 | SplitJson | `$[*]` produces one FlowFile per array item. The original array terminates after splitting. Individual records go to 04 |
| 04 | EvaluateJsonPath | Scalar paths `$.time_tag`, `$.kp_index` and `$.estimated_kp` become FlowFile attributes. Matched records go to 05 |
| 05 | RouteOnAttribute | The `valid` expression checks timestamp shape, single-digit integer Kp and estimated Kp 0–9. Missing or unusable attributes take the invalid route. Spark later checks actual calendar validity |
| 06 | UpdateAttribute | Replaces a space separator with T, strips Z or +00:00 and appends Z. The accepted source is UTC. This step does not convert arbitrary local time zones |
| 07 | DetectDuplicate | Cache entry and description use `${time_tag}`. Non-duplicates go to 08. Duplicate timestamps go to the duplicate counter |
| 08 | RouteOnAttribute | `active` is `${kp_index:toNumber():ge(4)}`. Matching records go to 09. Unmatched records go to the quiet counter |
| 09 | ReplaceText | Always replaces the entire record with the three public fields. Numeric attributes are emitted as numbers |
| 10 | PublishKafka_2_6 | `kafka:19092`, `space-kp`, key `kp-v2`, PLAINTEXT, transactions enabled, acknowledgments all. Success goes to the published counter |

## Other eight processors

Four running LogAttribute processors identify **quiet**, **invalid**, **duplicate** and **published** observations. They log metadata and auto-terminate success. They provide route evidence, with retention governed by the NiFi logs. Quiet observations do not have a durable second topic or a raw-file archive.

Two stopped LogAttribute processors serve as inspection points. **Processing failures** receives HTTP Retry, No Retry and Failure, split failures, JSON extraction failure or unmatched, cache failure and JSON formatting failure. A fresh HTTP GET runs on the next scheduled poll. The Retry relationship is held for inspection, without a separate automatic HTTP retry loop. **Kafka failures** retains exhausted publisher errors after three failure retries with FlowFile penalization and a maximum one-minute backoff. Stopped destinations keep failures in incoming queues. Full failure queues can apply backpressure.

A stopped GenerateFlowFile and a separate stopped EvaluateJsonPath form the historical synthetic branch into 08. They bypass normal validation and deduplication. Keep both stopped. A group-wide Start would also enable manual and inspection processors. Start only the intended processors.

## Cache and queues

The persistent DistributedMapCacheServer listens on port 4557. It stores up to 10,000 entries with least-recently-used eviction under `/opt/nifi/nifi-current/state/space-weather-phase3/cache`. DistributedMapCacheClientService uses `localhost:4557` inside NiFi with a 30-second communication timeout. DetectDuplicate uses that client with a 24-hour age-off. The fallback inbox is the neighboring `fallback` directory. Both paths use NiFi's existing state volume.

The normal GetFile connection limits are 10,000 FlowFiles and 100 MB. Either limit can inhibit upstream scheduling. During [Test 6](../results/test_reports/test6.md) one queued item prevented the second file from being fetched for more than two polling periods. Both were processed after SplitJson resumed. The original limits were restored.

## Inspect without changing production

1. Sign in at [NiFi](https://localhost:8443/nifi/). Double-click **Space Weather Kp Watch - Phase 3**. Use **Navigate → Fit**.
2. Right-click a processor and choose **View configuration** or **Configure**. Open **Scheduling** and **Properties**. Close without applying edits. For 08 read the dynamic property `active`. The [threshold helper](../scripts/flow.py) accepts integer levels 0–9 and updates the route and quiet label. Leave it at 4.
3. Click blank canvas space. Use the **Operate** panel gear and open **Controller Services**. Check both services are enabled. [Reference screenshot](../nifi/screenshots/services.png).
4. Right-click **01** and select **View data provenance**. Open a RECEIVE event and inspect its URI and `invokehttp.status.code`. Match its FlowFile UUID to the FORK event for 03. Inspect 10 for SEND events. [HTTP evidence](../results/logs/university/test1/http.png).
5. To inspect a failure, right-click its connection and choose **List queue**. Open the FlowFile details. Avoid emptying queues or starting the inspection sinks just to clear the display.
