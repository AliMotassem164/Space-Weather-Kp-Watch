# Professor demonstration | Seven minutes

[Project overview](../README.md) · [Evidence index](testing.md) · [Recovery help](troubleshooting.md)

## Prepare before sharing the screen

Open PowerShell in **SpaceWeatherKpWatch v2.0**. Run [startup](operations.md) if needed. Sign in to [NiFi](https://localhost:8443/nifi/) privately. Open the existing group. Keep the six reports, [full canvas](../nifi/screenshots/canvas.png), [live result](../results/screenshots/kp2-spark-20261222-172417.png) and [offline result](../results/screenshots/phase6-276-spark.png) available. A quiet day is normal. Do not lower the threshold to force output.

## 0:00–1:00 · State the question

“We sample NOAA every minute. How many new observations meet our project threshold at each Kp level, and what is their mean estimate within a five-minute window?”

Explain that a half-open window assigns an event exactly at 00:05 to the next interval. The timestamp of observation matters more than when the computer receives a replay.

## 1:00–2:30 · Trace a real response

1. Enter **Space Weather Kp Watch - Phase 3**. Choose **Navigate → Fit**. Zoom to processors 01–04. Point out the stopped GetFile source sharing the splitter.
2. Right-click **01 → View data provenance**. Open the latest RECEIVE. Show the URL and HTTP status. For the archived example open [the HTTP capture](../results/logs/university/test1/http.png) and explain why one array created 358 children.
3. Zoom to 07 and 08. Show the duplicate and quiet routes and the Kp ≥ 4 property. A repeated timestamp is suppressed before the threshold comparison. Click blank space, **Operate → Configure → Controller Services** for the server and client.
4. Show 10 and its published counter. The stopped inspection destinations keep failures available for investigation.

## 2:30–3:30 · Inspect Kafka

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\kafka\scripts\topic.ps1 describe
docker exec kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:19092 --topic space-kp --partition 0 --offset 281 --max-messages 2 --timeout-ms 15000 --isolation-level read_committed --property print.offset=true --property print.key=true
```

Confirm offsets 281 and 282 before identifying the fixture. They are the boundary and above-threshold cases from Test 2. Compare with [the two live NOAA messages](../results/logs/consumer.txt) from the earlier temporary Kp ≥ 0 test. If retention has moved, use [Test 3 evidence](../results/logs/university/test3/consumer.png). One value is one JSON object.

## 3:30–5:00 · Run Spark and explain recovery

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_spark.ps1 -Once
```

This processes available data and can advance normal checkpoints. Wait for both committed query lines. Explain why a caught-up run prints no previously committed rows. Open the [combined restart screenshot](../results/logs/combined-restart/spark-recovery.png) and [controller services](../results/logs/combined-restart/services-ui.png). Both production queries recovered from 284 to 286. The query ID persists and the run ID changes. The two queries observe the same messages independently. A repeated console side effect remains possible if a run fails before commit.

## 5:00–6:15 · Show deterministic offline results

```powershell
python tests/test_end_to_end.py
Start-Process -FilePath .\results\screenshots\phase6-276-spark.png
```

Identify this command as verification of recorded evidence. Point to the six [input objects](../data/fallback/sample_kp_data.json). Four qualify. Explain the Kp 4 mean as (4.00 + 4.33) / 2 = 4.165. The replay added no messages. The historical dates required a separate checkpoint because the live watermark had advanced into 2026.

For a professor who requests a **fresh full offline run**, allow several additional minutes. Follow [offline operations](operations.md) with an unused 2024 fixture date and no other Spark job running. It writes four sample messages to the shared topic. Show the local GetFile route, the query output and the restored live processor. Do not run it during the standard read-only evidence walkthrough.

## 6:15–7:00 · Show backpressure and limits

Open [the full queue](../results/logs/university/test6/full.png) then [the restored queue](../results/logs/university/test6/restored.png). Explain why the second file stayed on disk and why the upstream scheduler resumed after the first drained. Show [RAM measurements](../results/logs/university/memory-summary.json). Conclude with the limitations of a single broker, time-limited deduplication and console output.

## Questions to expect

- **Why NiFi and Spark validation?** NiFi protects publication. Spark validates the Kafka boundary, including records from other producers and impossible dates.
- **Why use Kafka?** The broker retains records when the query stops. Checkpointed offsets identify where to resume, subject to retention.
- **Why use update mode?** An unfinished window can report changes without waiting for its final watermark. Older rows may be revised.
- **Why can a poll succeed with no Kafka messages?** The array overlaps previous polls. New unique readings can also be below 4.
- **Can we verify the demo without internet?** Use the recorded evidence on this workstation or the cached GetFile run. Fresh installation requires dependencies before disconnection.

Leave 01 running, 02 stopped and the threshold at 4. Close only the Spark job started for the demonstration.
