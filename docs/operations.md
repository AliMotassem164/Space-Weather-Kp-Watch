# Operator guide

[Installation](installation.md) · [Troubleshooting](troubleshooting.md) · [Presentation](presentation_guide.md)

Run Windows PowerShell from the v2 root. The lines below are grouped by operation. Choose one Spark run at a time. The existing NiFi and Kafka containers are external to Compose.

## Start the existing services

```powershell
Set-Location -LiteralPath 'E:\SpaceWeatherKpWatch\SpaceWeatherKpWatch v2.0'
docker start kafka
powershell -NoProfile -ExecutionPolicy Bypass -File .\kafka\scripts\topic.ps1 describe
docker start nifi
docker exec nifi getent hosts kafka
docker stats --no-stream kafka nifi
```

Repeat the describe command if the broker is still starting. Expect one in-sync replica. Wait for the [NiFi login page](https://localhost:8443/nifi/). Check API access and the group before enabling the source.

```powershell
python scripts/api.py
python -c "import sys; sys.path.insert(0,'scripts'); import flow; g=flow.open_group(); print([(p['component']['name'],p['component']['state'],p['component']['validationStatus']) for p in flow.flow(g)['processors']])"
```

If authentication fails, follow [sign-in instructions](installation.md). Normal operation has 01 running, 02 stopped, active Kp ≥ 4, 03–10 and all four counters running. The two inspection sinks and synthetic branch stay stopped. If a manual session left 01 paused, use the live switch below. It only controls sources. If the offline runner was forcibly interrupted while the URL was blocked, use its restore command instead.

```powershell
python scripts/flow.py live
```

## Inspect Kafka without writing

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\kafka\scripts\topic.ps1 list
powershell -NoProfile -ExecutionPolicy Bypass -File .\kafka\scripts\topic.ps1 describe
powershell -NoProfile -ExecutionPolicy Bypass -File .\kafka\scripts\topic.ps1 offsets
docker exec kafka /opt/kafka/bin/kafka-get-offsets.sh --bootstrap-server kafka:19092 --topic space-kp --time earliest
docker exec kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:19092 --topic space-kp --partition 0 --offset 273 --max-messages 2 --timeout-ms 15000 --isolation-level read_committed --property print.offset=true --property print.key=true
```

Expected on the recorded broker while retained are two NOAA records at 273 and 274. Check the printed offsets themselves. For the offline evidence use offset 276 and four messages. For Test 3 use 281 and two. Count returned JSON lines and check the consumer's total. If retention has removed the range, use saved evidence.

For provisioning only, the exact topic command is below. The script's `produce` action appends a synthetic value to the shared topic. Leave that action unused. An isolated producer example appears in the [Phase 4 report](../results/test_reports/phase4.md).

```powershell
docker exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:19092 --create --if-not-exists --topic space-kp --partitions 1 --replication-factor 1
```

## Choose one Spark mode

| Command option | Behavior |
|---|---|
| No mode argument | Continuous, 30-second triggers until stopped |
| `-Once` | Runs both queries with AvailableNow, exits after available data |
| `-RunSeconds 45` | Timed continuous run, then graceful query shutdown. Allow additional JVM startup time |
| `-Window '10 minutes' -Slide '5 minutes' -Watermark '2 minutes'` | Overlapping windows with a new state directory. All values are positive whole seconds, minutes or hours. Slide must be at most the window |
| `-Topic` and `-Offset` | Default space-kp and 273 on this PC. An isolated topic beginning with kp2-test- defaults to 0. Existing checkpoints take precedence |

Continuous operation in the foreground uses the following launcher.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_spark.ps1
```

For a bounded demonstration use this alternative.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_spark.ps1 -RunSeconds 45
```

The [launcher](../scripts/run_spark.ps1) supplies the mode and topic variables to Compose, checks for another running Spark service and logs to `results/logs/kp2-spark-<timestamp>.log`. The container command is reproduced below for inspection. Its absolute paths exist inside the [Compose service](../docker-compose.yml).

```text
/opt/spark/bin/spark-submit --master local[2] --driver-memory 1g --conf spark.jars.ivy=/ivy --packages org.apache.spark:spark-sql-kafka-0-10_2.13:4.3.0 /app/spark_streaming.py
```

## Offline fallback

**Read-only evidence check on this workstation.** This reads the recorded logs and local checkpoint files. It makes no Kafka writes.

```powershell
python tests/test_end_to_end.py
```

**Full offline run.** Stop the active Spark job first. Confirm live mode is active, GetFile is stopped, all queues are empty and the local browser, Ivy dependencies and login are available. This command appends four historical fixture records to the existing topic. Use an unused 2024 date inside the cache lifetime. The original recorded run used the unmodified [sample](../data/fallback/sample_kp_data.json) dated 11 May. Test 2 and Test 6 also used 13 and 14 May.

```powershell
python scripts/offline_demo.py --sample-date 2024-05-15
```

The runner disables InvokeHTTP and replaces its URL with loopback. The Spark override maps the NOAA hostname to loopback. Kafka remains available over Docker. GetFile consumes an inbox copy, leaving the original intact. The runner checks four committed values, sends a control replay, captures the UI and runs the same Spark file with a separate state mount. It compares actual windows against the sample and restores live mode in a finally block. See [evidence](../results/test_reports/phase6.md). The script targets a live-configured installation and verifies the initial source state. It does not require an actual NOAA response.

**Manual source switch only.** This variant leaves the system in fallback mode until explicitly switched back. It does not launch an isolated Spark query. Production windows can discard the historical timestamps as late.

```powershell
python scripts/fallback.py data/fallback/sample_kp_data.json
```

After confirming GetFile has consumed its copy and its queue has drained, switch back.

```powershell
python scripts/flow.py live
```

For an interrupted automated offline demonstration only, restore the original HTTP URL and polling state.

```powershell
python scripts/offline_demo.py --restore
```

## Stop safely

Prefer letting a bounded job finish. To stop the one running Spark service, open another PowerShell window. The following command targets only the project Spark container. Wait until the current batch commits before stopping when possible.

```powershell
$jobs = @(docker ps --filter 'label=com.docker.compose.project=kpwatch-v2' --filter 'label=com.docker.compose.service=spark' --format '{{.Names}}')
if ($jobs.Count -gt 1) { throw 'Multiple Spark jobs found. Inspect docker ps before stopping.' }
if ($jobs.Count -eq 1) { docker stop --time 60 $jobs[0] }
```

Leave Kafka and NiFi running to continue polling. For a **complete workstation shutdown** when no other user needs the shared containers, pause acquisition first, wait for the processing queues to drain in the UI, then stop NiFi before Kafka. These commands retain the containers, volumes and checkpoints.

```powershell
python scripts/flow.py pause
```

After checking queue counts, run the final commands.

```powershell
docker stop --time 120 nifi
docker stop --time 60 kafka
docker ps -a --filter name=nifi --filter name=kafka
```

On the next start, use `python scripts/flow.py live` to resume the paused source. Avoid Compose teardown of external services and avoid any cleanup of Kafka data or Spark state.
