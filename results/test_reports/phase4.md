# Phase 4 | Spark Structured Streaming
**GREEN · 22 December 2026** · All four runs exited 0. [Verification checks](../logs/phase4-verification.txt) · [Exit codes](../logs/phase4-exits.txt)

## Production evidence

The spark directory was empty and no existing v2 Spark checkpoint was present. The existing network space-weather-net resolves kafka:19092. Docker Compose starts only Spark with the existing 4.3.0 image, local[2], 1 GB driver heap, 2 GB container limit and two CPUs. The connector org.apache.spark:spark-sql-kafka-0-10_2.13:4.3.0 matched Scala 2.13.18. Ivy found all 11 artifacts locally. No pip packages or new service images were required. [Memory sample](../logs/phase4-live-resources.txt)

The [Kafka inspection](../logs/phase4-offsets.txt) showed a synthetic record at 272. We started at partition 0 offset 273 and read committed values through exclusive offset 276. These are retained NOAA readings from the [Phase 3 threshold test](phase3.md). No new live arrival was observed during Phase 4. The production end offset remained 276 and NiFi stayed at Kp ≥ 4.

| UTC event time | Offset | Key | Kp | Estimate |
|---|---:|---|---:|---:|
| 2026-12-22 12:02 | 273 | kp-v2 | 0 | 0.0 |
| 2026-12-22 12:03 | 274 | kp-v2 | 0 | 0.0 |

Expected and observed for [12:00, 12:05) UTC were two Kp 0 readings, average 0.0. The watermark advanced to 11:53 UTC, ten minutes behind the latest event. Empty batch 1 advanced event-time processing. Update mode displays changed windows immediately and can revise them as readings arrive. The console is for observation and does not provide durable exactly-once output.

[Production log](../logs/kp2-spark-20261222-172417.log) · [Console excerpt](../screenshots/kp2-spark-20261222-172417.png) · [Continuous-mode restart](../logs/kp2-spark-20261222-172733.log)

The two queries independently read Kafka. The input query displays up to 50 valid readings per batch and writes rejects with source offsets and reasons. The other query aggregates valid records by UTC window and level. Both use the same explicit schema and bounds 0 through 9. Zone-free NOAA timestamps are treated as UTC. Explicit offsets are converted to UTC. Averages are rounded to three decimals. Do not sum the queries' input counters.

[Persistent checkpoint directory](../../runtime/spark/space-kp/checkpoints/) contains input and window query IDs, source offsets, commit logs and aggregation state. On restart both production IDs were unchanged with new run IDs. Both queries waited for data and stopped after the 45-second test. Spark logged warnings when cancelling idle job groups. Neither had an active job. All runs completed successfully.

## Isolated validation and recovery

Only kp2-test-phase4-20261222 received test fixtures. With 10-minute windows, 5-minute slides and a 2-minute watermark, the first seven records yielded three valid readings and four [quarantined records](../../runtime/spark/kp2-test-phase4-20261222/rejected/0/). The rejects covered an out-of-range level, impossible date, absent estimate and truncated JSON. Both windows yielded Kp 4 count 2 average 4.17 and Kp 5 count 1 average 5.33.

After appending offsets 7 and 8, the same checkpoint restored prior state. Both queries resumed at 7 and ended at 9. The 10:04 reading raised the Kp 4 count to 3 and average to 4.223. The 09:40 reading was older than the 10:01 watermark. Its two window contributions were dropped. The combined university restart test involving NiFi remains separate.

[Fixture log](../logs/kp2-spark-20261222-172537.log) · [Fixture screenshot](../screenshots/kp2-spark-20261222-172537.png) · [Recovery log](../logs/kp2-spark-20261222-172631.log) · [Recovery screenshot](../screenshots/kp2-spark-20261222-172631.png)

Screenshots show saved Spark console table excerpts opened in a browser. Full logs retain diagnostic and progress messages. The test topic and stopped containers were preserved.

## Run from v2 in PowerShell

~~~powershell
python tests/verify_phase4.py
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_spark.ps1 -Once
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_spark.ps1 -RunSeconds 45
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_spark.ps1
~~~

Choose one Spark command. The last runs continuously with 30-second triggers. To stop it, use docker stop with the Spark container name printed at launch. Existing checkpoints override -Offset. An idle restart may print no new rows. Window, slide and watermark changes select a separate window checkpoint and may replay retained history. The input checkpoint remains shared within each topic. Use a slide no longer than the window. This deployment assumes one partition. If Kafka retention overtakes a checkpoint, Spark fails on data loss. Inspect the retained offsets before choosing a new starting point. Never delete an existing checkpoint to force output.

To reproduce the isolated test with a fresh topic, run these commands in order. The script [run_spark.ps1](../../scripts/run_spark.ps1) invokes [Compose](../../docker-compose.yml), which contains the complete spark-submit --packages command.

~~~powershell
$t = "kp2-test-$(Get-Date -Format yyyyMMddHHmmss)"
docker exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:19092 --create --topic $t --partitions 1 --replication-factor 1
if ($LASTEXITCODE) {throw 'Topic creation failed'}
foreach ($file in 'tests/phase4-fixture.txt','tests/phase4-resume.txt') {
    Get-Content $file | docker exec -i kafka /opt/kafka/bin/kafka-console-producer.sh --bootstrap-server kafka:19092 --topic $t
    if ($LASTEXITCODE) {throw 'Fixture load failed'}
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_spark.ps1 -Once -Topic $t -Window '10 minutes' -Slide '5 minutes' -Watermark '2 minutes'
    if ($LASTEXITCODE) {throw 'Spark run failed'}
}
~~~
