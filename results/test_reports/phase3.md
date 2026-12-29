# Phase 3 | Live NOAA delivery

**GREEN · 22 December 2026 UTC** — Two live NOAA records were independently verified through NiFi SEND provenance, the Kafka console consumer and a fresh NOAA response. No generated messages or fallback files were used for this live test.

| Observation UTC | Kp | Estimate | NiFi SEND event | space-kp partition 0 offset |
|---|---:|---:|---:|---:|
| 12:02:00 | 0 | 0.0 | 552701 | 273 |
| 12:03:00 | 0 | 0.0 | 552702 | 274 |

The NOAA response received at 12:09:13 UTC returned HTTP 200 and split into 356 observations. The running cache excluded repeated timestamps. With the threshold temporarily at 0, two new observations reached PublishKafka_2_6 at 12:09:17. Each contained one 67-byte three-field JSON object keyed kp-v2. Both timestamps were normalized to UTC. The transaction advanced the end offset to 276. Offset differences include control records, so the count is based on committed consumer output. The original threshold of 4 was restored and verified by reading the processor configuration.

[Consumer output](../logs/consumer.txt) · [Consumer output screenshot](../screenshots/consumer.png) · [Matched NOAA values](../logs/delivery.json) · [Independent NOAA snapshot](../logs/noaa-delivery.json) · [SEND attributes](../logs/send-attributes.json) · [SEND events](../logs/provenance-10.json) · [HTTP events](../logs/provenance-01.json)

## Deployed group

The existing Space Weather Kp Watch - Phase 3 group retains all 18 original processors and both enabled cache services. The client uses localhost port 4557 inside NiFi with persistent server storage and 24-hour age-off. The active route compares integer kp_index. Quiet observations go to LogAttribute. Failure inspection processors are deliberately stopped to retain failed FlowFiles in their queues. Review these queues before any retry. The formatter now sends failures only to the processing-error queue. Kafka uses all acknowledgments, transactions and three retries before retaining failures. The unused synthetic branch is stopped. No processors were created. All 21 queues were empty at the final check. The NiFi header also counts components outside this group.

[Export](../../nifi/flow/kp2.json) · [All processor settings and queues](../logs/final.json) · [Services](../../nifi/controller-services/services.json) · [Test threshold](../logs/test-threshold.json) · [Restoration](../logs/restored.json)

[Full canvas](../../nifi/screenshots/canvas.png) · [Live ingestion](../../nifi/screenshots/ingestion.png) · [Running processors](../../nifi/screenshots/running.png) · [Kafka publishing](../../nifi/screenshots/publishing.png) · [Controller services](../../nifi/screenshots/services.png)

## Separate fallback check

After restoration, GetFile read the saved 355-record comparison snapshot while live polling was paused. All 355 timestamps matched the duplicate logger. The partition end stayed at 276. The 355-record snapshot was fetched later than the original 356-record poll. The test verifies replay suppression. A new-data offline test with Spark remains separate.

[GetFile event](../logs/provenance-02.json) · [Replay offsets](../logs/replay.json) · [Duplicate matches](../logs/replay-duplicates.json)

## Reproduce from the v2 project root in PowerShell

Read the two historical messages while Kafka retains them.

~~~powershell
docker exec kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:19092 --topic space-kp --partition 0 --offset 273 --max-messages 2 --timeout-ms 15000 --isolation-level read_committed --property print.offset=true --property print.key=true
python scripts/flow.py audit
~~~

For a fresh test, archive the current results first because these scripts reuse evidence filenames. The live test temporarily publishes low-Kp readings into the shared topic. It requires new NOAA timestamps, a working network and an authenticated local NiFi session. If interrupted, run the last two recovery commands.

~~~powershell
python scripts/live_test.py
python scripts/capture.py
python scripts/provenance.py
python scripts/flow.py export
python scripts/flow.py threshold 4
python scripts/flow.py live
~~~

For manual fallback, run `python scripts/fallback.py results/logs/noaa-delivery.json` and then `python scripts/flow.py live` after GetFile reads the copy. The snapshot can publish again after cache expiry if the readings qualify. The current flow is already deployed. Importing the export alongside it would duplicate ingestion.
