# Verification record

All six requested tests passed on the configured workstation on 22 December 2026. Times in the data and provenance are UTC. These are recorded observations. Kafka retention, the rolling NOAA response and cache contents change over time.

| Test | Expected | Observed | Primary evidence |
|---|---|---|---|
| [1 · Source](../results/test_reports/test1.md) | Successful HTTP response, one child per array item | HTTP 200, 358 items and 358 distinct children. Five responses entered and drained over five minutes | [Receive and queue data](../results/logs/university/test1/source.json) · [Canvas](../results/logs/university/test1/source.png) |
| [2 · Filter](../results/test_reports/test2.md) | Two matches, two quiet and two invalid | Exact match. Kp 4 and 6 published. Kp 3 and 0 stayed quiet. Kp 10 and estimate −1 rejected | [Routes](../results/logs/university/test2/routes.json) · [Threshold](../results/logs/university/test2/threshold.png) |
| [3 · Kafka](../results/test_reports/test3.md) | Two committed objects matching the two Test 2 FlowFiles | Offsets 281 and 282 matched SEND events 622903 and 622904. Each had the three required fields | [Console](../results/logs/university/test3/consumer.txt) · [Provenance](../results/logs/university/test3/consumer.png) |
| [4 · End-to-end](../results/test_reports/phase6.md) | Six offline inputs, four active, three window groups | Counts 2, 1, 1 and means 4.165, 5.000, 5.330. Replaying the sample suppressed six duplicates and rejected one additional invalid control | [Spark log](../results/logs/phase6-276/spark.log) · [Output](../results/screenshots/phase6-276-spark.png) |
| [5 · Restart](../results/test_reports/test5.md) | Resume at 276 and avoid replay after a clean second restart | Both production Spark IDs persisted. Six messages read and committed through exclusive offset 284. Next run read zero. Five late window groups caused zero state updates | [Checkpoint comparison](../results/logs/university/test5/recovery.json) · [Console](../results/logs/university/test5/console.png) |
| [6 · Backpressure](../results/test_reports/test6.md) | A one-object queue holds back a second local file until SplitJson resumes | Queue full for at least 22.78 seconds. Both quiet records processed. Original 10,000-object and 100 MB settings restored | [Timeline](../results/logs/university/test6/timeline.json) · [Full](../results/logs/university/test6/full.png) · [Restored](../results/logs/university/test6/restored.png) |

## Interpretation

The live proof and fixture tests answer different questions. The [NOAA delivery comparison](../results/logs/delivery.json) links two Kp 0 observations to a temporary inclusive threshold. [Test 2](../tests/test_filter.py) established that the normal threshold is inclusive at 4. The offline control exercised the same timestamp cache. [Spark validation](../results/test_reports/phase4.md) also covered a malformed JSON line, missing estimate, invalid calendar date, out-of-range Kp and a late event on a separate topic.

The original Spark-only test kept NiFi live. Six historical input rows formed five window-level groups because two Kp 4 rows shared a window. A later [combined restart](../results/test_reports/combined_restart.md) verified NiFi recovery, HTTP 200, persisted duplicate state and the same Spark query IDs advancing from 284 to 286. The broker remained available throughout. Clean restarts do not prove exactly-once delivery or arbitrary crash recovery.

Test 6 paused downstream processing while polling stayed enabled. The source [received a response](../results/logs/university/polling.json) during the pause. A [final snapshot](../results/logs/university/final.json) recorded all 21 queues empty. [41 memory samples](../results/logs/university/memory-summary.json) reached a combined observed maximum of 3.424 GiB. Shorter peaks between samples are possible.

## Recheck existing records

On the original workstation run the following commands. They use retained checkpoint or reject files in addition to logs.

```powershell
python tests/verify_phase4.py
python tests/test_end_to_end.py
```

Use the linked reports and screenshots when viewing a copy without local runtime state. The NiFi images show the actual interface. Screenshots of text evidence and console excerpts were displayed with a browser. Follow the linked logs for full context.

## Integration test precautions

These are workstation integration scripts. Running the entire tests directory as an automatic suite can change the active flow or write to Kafka. Preserve submitted evidence before repeating a test, because several filenames are fixed.

| Script | Preconditions and effects |
|---|---|
| [test_source.py](../tests/test_source.py) | Needs a recent live response and provenance content. Saves a fresh source capture |
| [test_filter.py](../tests/test_filter.py) | Stages six dated inputs. Two qualifying rows enter space-kp. Cached timestamps can suppress reruns |
| [test_kafka.py](../tests/test_kafka.py) | Needs recent Test 2 SEND provenance and its saved offsets. Searches a ten-minute interval |
| [test_end_to_end.py](../tests/test_end_to_end.py) | Rechecks the original offline evidence at 276. To create a new demonstration follow [operations](operations.md) |
| [test_restart.py](../tests/test_restart.py) | Rechecks the two saved runs when second.json exists and regenerates extracts. The recorded assertions depend on this broker's offsets |
| [test_backpressure.py](../tests/test_backpressure.py) | Temporarily stops SplitJson, changes one queue and stages quiet records. Requires an empty inbox, stopped GetFile and uncached timestamps. Restores settings in a finally block |

For the professor, prefer [the read-only walkthrough](presentation_guide.md) over rerunning these integration tests.
