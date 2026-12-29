# Test 3 | Kafka delivery · PASS
Expected one committed three-field JSON value per qualifying NiFi FlowFile, two values total. At partition 0 offsets 281 and 282 the Kafka console consumer returned Kp 4 / 4.0 and Kp 6 / 6.33. Both keys were kp-v2. Both timestamps and all values matched the historical Test 2 fixture. The NiFi FlowFile UUIDs matched SEND events 622903 and 622904 for kafka:19092/space-kp. The topic had one partition, leader 1 and in-sync replica 1. The end offset 284 includes transaction metadata.

`python tests/test_kafka.py` used a read_committed console consumer and a bounded observation interval, without producing or removing data. It depends on recent Test 2 provenance. The verification script reads live provenance from the last ten minutes.

[Topic description](../logs/university/test3/topic.txt) · [Console output](../logs/university/test3/consumer.txt) · [SEND events](../logs/university/test3/send.json) · [Consumer and provenance screenshot](../logs/university/test3/consumer.png) · [Publisher](../logs/university/test3/publisher.png) · [RAM](../logs/university/memory.txt)
