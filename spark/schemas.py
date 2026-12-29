"""NOAA contract after NiFi projects the three public fields."""
from pyspark.sql import functions as F, types as T

KP_SCHEMA = T.StructType([
    T.StructField("time_tag", T.StringType()),
    T.StructField("kp_index", T.IntegerType()),
    T.StructField("estimated_kp", T.DoubleType()),
    T.StructField("_corrupt_record", T.StringType()),
])


def parse(messages):
    rows = messages.select(
        "topic", "partition", "offset", F.col("key").cast("string").alias("source_key"),
        F.col("value").cast("string").alias("raw"),
    ).withColumn("payload", F.from_json("raw", KP_SCHEMA, {
        "mode": "PERMISSIVE", "allowNonNumericNumbers": "false",
        "allowSingleQuotes": "false", "allowComments": "false",
    })).select("*", "payload.*").drop("payload")
    rows = rows.withColumn("time_tag", F.trim("time_tag")).withColumn(
        "event_time", F.try_to_timestamp("time_tag", F.lit("yyyy-MM-dd'T'HH:mm:ss[.SSSSSSSSS][XXX]")))
    return rows.withColumn("reason",
        F.when(F.col("_corrupt_record").isNotNull() | F.col("raw").isNull(), "malformed JSON or type")
         .when(F.col("event_time").isNull(), "missing or invalid timestamp")
         .when(F.col("kp_index").isNull() | ~F.col("kp_index").between(0, 9), "invalid kp_index")
         .when(F.col("estimated_kp").isNull() | F.isnan("estimated_kp")
               | ~F.col("estimated_kp").between(0, 9), "invalid estimated_kp")
    ).drop("_corrupt_record")
