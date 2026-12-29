# Architecture and data contract

[Overview](../README.md) · [NiFi reference](nifi.md) · [Operations](operations.md)

## From observation to result

1. InvokeHTTP requests the [NOAA SWPC one-minute planetary K-index array](https://services.swpc.noaa.gov/json/planetary_k_index_1m.json) every 60 seconds without credentials. Successive responses overlap. [Test 1](../results/test_reports/test1.md) captured 358 observations in one response. The count can change.
2. GetFile can supply a local JSON array instead. Both sources feed the same SplitJson connection path. One record becomes one FlowFile. A FlowFile carries content plus metadata used in routing.
3. NiFi extracts three scalar fields, checks their format, normalizes UTC, and tests the timestamp against a persistent cache. The first valid observation for a timestamp wins during cache retention. Revisions with the same timestamp can therefore be suppressed.
4. Only integer Kp values of at least 4 reach the JSON formatter under the normal setting. An estimate of 3.67 with integer Kp 3 stays quiet. Filtering changes the population being summarized. A window with no qualifying events produces no row.
5. Kafka decouples polling from consumption. Spark reads committed records, validates event times and values, and reports changing window aggregates. Broker retention limits how long a stopped query can catch up.

## Kafka

| Endpoint or identifier | Role |
|---|---|
| `space-weather-net` | Existing Docker bridge shared by NiFi, Kafka and the temporary Spark service |
| `kafka:19092` | Advertised PLAINTEXT endpoint inside Docker |
| `localhost:9092` | Advertised Windows host endpoint. Inside a container localhost refers to that container |
| `kafka:29093` | KRaft controller endpoint for node 1 |
| `space-kp` | Shared application topic, partition 0, replication factor 1 |
| `kp2-test-phase4-20261222` | Separate Spark validation and late-event fixtures |
| `kp-v2` | Constant NiFi message key. It identifies neither a unique event nor the source mode |

[Topic evidence](../results/logs/university/test3/topic.txt) · [Kafka commands](operations.md)

One Kafka value is one UTF-8 JSON object. The following value is from [offset 278](../results/logs/phase6-276/consumer.txt).

```json
{"time_tag":"2024-05-11T00:03:00Z","kp_index":5,"estimated_kp":5.0}
```

The original NOAA `kp` string is omitted. The publisher uses transactions and `acks=all`. On this single broker that acknowledgment comes from one in-sync replica. A committed consumer skips aborted data and transaction markers. Subtracting offsets alone can overcount messages. Use the number of JSON values actually consumed.

| Recorded offsets in partition 0 | Origin |
|---|---|
| 272 | Synthetic smoke test, excluded from the initial v2 Spark run |
| 273–274 | Actual NOAA observations during temporary Kp ≥ 0 verification |
| 276–279 | Historical offline fixture from 11 May 2024 |
| 281–282 | Controlled filter test from 13 May 2024 |
| 284 | Historical Kp 4 fixture from the [combined restart](../results/test_reports/combined_restart.md), dated 17 May 2024 |

These positions refer to this broker's recorded history. Spark subscribes to the topic without applying a key filter or a second Kp ≥ 4 filter. Other producers and fallback data can appear in its input. Preserve the origin of results using offsets, timestamps and NiFi provenance.

## Parsing and rejection

[schemas.py](../spark/schemas.py) casts Kafka binary data to strings and uses `from_json` in permissive mode. Topic, partition, offset, source key and raw value remain available for investigation.

| Field | Spark type | Processing |
|---|---|---|
| `time_tag` | String → timestamp | Trim and parse ISO date and time with optional fractional seconds and zone offset. The session uses UTC for unzoned values |
| `kp_index` | Integer | Required, 0–9 inclusive. This is the grouping level |
| `estimated_kp` | Double | Required, finite and 0–9 inclusive. This contributes to the average |
| `_corrupt_record` | String | Internal parser diagnostic for malformed JSON or type errors |

The first failed check assigns a reason. Invalid calendar dates become null via `try_to_timestamp`. The input query prints up to 50 valid rows and 20 rejected rows per batch. It writes all rejects to `/state/<topic>/rejected/<batch_id>` as JSON, replacing that batch directory on retry. Invalid records never enter the aggregation. [Four rejection cases](../results/screenshots/kp2-spark-20261222-172537.png) were tested on the isolated topic.

## Streaming, windows and state

[The application](../spark/spark_streaming.py) creates two independent queries from the Kafka source. The `input` query uses `foreachBatch` for diagnostics. The `windows_…` query persists aggregation state. They each consume the same data, so adding their input counts would double-count observations. In AvailableNow mode they run sequentially and may see different end offsets if new data arrives between starts. Continuous mode schedules both every 30 seconds.

The group key is the event-time window plus `kp_index`. Each row reports count and arithmetic mean of `estimated_kp` rounded to three decimal places. The default five-minute duration and slide create adjacent intervals [start, end). A ten-minute duration and five-minute slide place an observation in two overlapping windows. Never sum overlapping counts as if they were distinct events.

**Update mode** prints only changed groups, up to 100 per batch. A later eligible event can revise a printed mean. The default ten-minute watermark follows the largest observed event time with a delay. It advances with data and micro-batches, independently of the wall clock. Spark can remove state for windows whose end has passed the watermark. Very late data can appear in diagnostics without updating any aggregate. [Test 5](../results/test_reports/test5.md) illustrates that distinction.

## Recovery boundary

The Windows bind mount `runtime/spark` becomes `/state`. Each topic has a `checkpoints/input` directory and a second directory whose name includes duration, slide and watermark. Source offsets, batch commits, query metadata and window state survive container exit. A restart with the same paths recovers the query IDs and resumes at the saved exclusive end. Each execution gets a new run ID. Kafka consumer group offsets are not the authority for these queries.

The initial partition-0 offset is used only without an existing checkpoint. A new window layout starts a separate aggregation checkpoint and can replay history while the diagnostic checkpoint continues. The offline runner uses `runtime/offline/<starting-offset>` instead. A new layout or historical run must not share incompatible state. With `failOnDataLoss=true`, expired offsets require investigation.

NiFi caches before publishing. An exhausted publish failure can leave a timestamp cached even though Kafka did not accept it. Inspect the retained failure FlowFile before attempting replay. A failure after console printing and before checkpoint commit can repeat output. Neither the cache nor Kafka transactions establish end-to-end exactly-once delivery.
