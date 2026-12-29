"""Isolated Structured Streaming checks. No broker, production state or host writes."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, '/project')
from schemas import parse
from pyspark.sql import SparkSession, functions as F

spark = (SparkSession.builder.master("local[2]").appName("Kp offline audit")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.sql.shuffle.partitions", "1")
         .config("spark.ui.enabled", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")


def message(minute, kp, estimate):
    return json.dumps(dict(time_tag=f"2026-01-01T00:{minute:02d}:00Z",
                           kp_index=kp, estimated_kp=estimate))


def decode(frame):
    return parse(frame.selectExpr("'fixture' AS topic", "0 AS partition", "0 AS offset",
                                  "'kp-v2' AS key", "value"))


def groups(rows, width):
    return (rows.where("reason IS NULL").withWatermark("event_time", "10 minutes")
            .groupBy(F.window("event_time", width, "5 minutes"), "kp_index")
            .agg(F.count("*").alias("readings"),
                 F.round(F.avg("estimated_kp"), 3).alias("avg")))


def stream(base, data, results):
    directory = base / "input"
    directory.mkdir(exist_ok=True)
    (directory / f"{len(list(directory.iterdir()))}.txt").write_text("\n".join(data))
    frame = decode(spark.readStream.text(str(directory)))

    def collect(batch, batch_id):
        for r in batch.collect():
            results[r.window.start.minute, r.kp_index] = (r.readings, r.avg)

    query = (groups(frame, "5 minutes").writeStream.outputMode("update")
             .option("checkpointLocation", str(base / "cp"))
             .trigger(availableNow=True).foreachBatch(collect).start())
    assert query.awaitTermination(120)
    return query


try:
    data = [message(0,4,4),message(4,4,4.33),message(4,5,5),message(5,5,5.33)]
    bad = ["{","{}",message(65,4,4),message(0,12,9),message(2,7,-1),message(4,4.5,4)]
    frame = decode(spark.createDataFrame([(x,) for x in data+bad], ["value"]))
    assert frame.filter("reason IS NOT NULL").count() == len(bad)
    print("PASS schema and rejection",flush=True)
    sliding = groups(frame, "10 minutes").collect()
    assert len(sliding)==5 and sum(x.readings for x in sliding)==8
    assert sorted(x.avg for x in sliding if x.kp_index==4)==[4.165,4.165]
    print("PASS overlapping windows",flush=True)
    with TemporaryDirectory() as folder:
        base = Path(folder)
        results = {}
        first = stream(base, data, results)
        assert results == {(0,4):(2,4.165),(0,5):(1,5.0),(5,5):(1,5.33)}, results
        print("PASS tumbling, end exclusive and grouped means",flush=True)
        second = stream(base, [message(3,4,4.66), message(23,7,7)], results)
        assert first.id == second.id and first.runId != second.runId
        assert results[0,4] == (3,4.33)
        print("PASS temporary checkpoint recovery",flush=True)
        third = stream(base, [message(0,4,9), message(14,5,5)], results)
        dropped=sum(s["numRowsDroppedByWatermark"] for p in third.recentProgress for s in p["stateOperators"])
        assert dropped==1 and results[0,4]==(3,4.33) and results[10,5]==(1,5.0)
        print("PASS watermark exclusion and accepted delayed window",flush=True)
finally:
    spark.stop()
