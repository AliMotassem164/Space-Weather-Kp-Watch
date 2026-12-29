"""Space Weather Kp Watch | UTC streaming aggregation and input diagnostics."""
import json
import os
from pathlib import Path
from pyspark.sql import SparkSession, functions as F
from schemas import parse

topic = os.getenv("KP_TOPIC", "space-kp")
window = os.getenv("KP_WINDOW", "5 minutes")
slide = os.getenv("KP_SLIDE", "5 minutes")
delay = os.getenv("KP_WATERMARK", "10 minutes")
start = int(os.getenv("KP_OFFSET", "273"))
once = os.getenv("KP_ONCE") == "1"
root = Path("/state") / topic
# Each state layout has its own checkpoint. Never replace an existing offset log.
layout = (window + "_" + slide + "_" + delay).replace(" ", "-")
spark = (SparkSession.builder.appName("Space Weather Kp Watch")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.sql.shuffle.partitions", "2")
         .config("spark.sql.adaptive.enabled", "false")
         .config("spark.ui.enabled", "false").getOrCreate())
spark.sparkContext.setLogLevel("WARN")
print(f"Spark {spark.version} | kafka:19092 | {topic} | UTC | window={window}, slide={slide}, watermark={delay}", flush=True)
messages = (spark.readStream.format("kafka")
            .option("kafka.bootstrap.servers", "kafka:19092")
            .option("subscribe", topic)
            .option("startingOffsets", json.dumps({topic: {"0": start}}))
            .option("kafka.isolation.level", "read_committed")
            .option("failOnDataLoss", "true").load())
rows = parse(messages)
valid = rows.where("reason IS NULL")
aggregates = (valid.withWatermark("event_time", delay)
              .groupBy(F.window("event_time", window, slide), "kp_index")
              .agg(F.count("*").alias("readings"),
                   F.round(F.avg("estimated_kp"), 3).alias("avg_estimated_kp"))
              .selectExpr("window.start AS start_utc", "window.end AS end_utc",
                          "kp_index", "readings", "avg_estimated_kp"))


def inspect_batch(batch, batch_id):
    batch.persist()
    try:
        print(f"\nParsed Kafka readings | batch {batch_id} | UTC", flush=True)
        batch.where("reason IS NULL").select("partition", "offset", "source_key", "event_time",
                                             "kp_index", "estimated_kp").show(50, truncate=False)
        rejected = batch.where("reason IS NOT NULL")
        if not rejected.isEmpty():
            print("Rejected records | excluded from windows", flush=True)
            rejected.select("offset", "reason", "raw").show(20, truncate=100)
            rejected.write.mode("overwrite").json(str(root / "rejected" / str(batch_id)))
    finally:
        batch.unpersist()


def launch(writer, name):
    writer = writer.queryName(name).option("checkpointLocation", str(root / "checkpoints" / name))
    writer = writer.trigger(availableNow=True) if once else writer.trigger(processingTime="30 seconds")
    query = writer.start()
    print(f"Started {name} | id={query.id} run={query.runId}", flush=True)
    if once:
        query.awaitTermination()
        print(f"Committed query {name} | id={query.id} run={query.runId}", flush=True)
        for progress in query.recentProgress:
            print("PROGRESS " + progress.json, flush=True)
    return query


try:
    launch(rows.writeStream.foreachBatch(inspect_batch), "input")
    print("Window updates | UTC | end exclusive", flush=True)
    launch(aggregates.writeStream.format("console").outputMode("update")
           .option("truncate", "false").option("numRows", 100), "windows_" + layout)
    if not once:
        seconds = int(os.getenv("KP_RUN_SECONDS", "0"))
        spark.streams.awaitAnyTermination(seconds or None)
        for active in spark.streams.active:
            print(f"Status {active.name}: {active.status}", flush=True)
            if active.lastProgress:
                print("PROGRESS " + active.lastProgress.json, flush=True)
finally:
    for query in spark.streams.active:
        query.stop()
    spark.stop()
