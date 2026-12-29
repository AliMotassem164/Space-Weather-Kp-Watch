# Test 5 | Production Spark checkpoint restart · PASS

Expected both queries to keep their IDs, start from the last committed Kafka position, process only the backlog and remain idle on a second clean restart without new data. NiFi kept polling throughout this Spark restart test.

Both invocations of `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_spark.ps1 -Once` exited 0. The existing input and window checkpoints advanced from 276 to 284, with new run IDs and unchanged query IDs. Each independent query read the same six retained historical messages at 276–279 and 281–282. The other two positions were transaction metadata. On the second invocation both started and ended at 284 with zero input rows.

The first assertion incorrectly expected a watermark counter of six. Inspection of the saved rows found five distinct window and Kp groups, including two Kp 4 rows in one window. All five window ends preceded the recovered watermark of 22 December 2026 11:53 UTC. Spark reported five state-store drops, zero updated rows and zero window outputs. The corrected check verified all six input offsets, computed the groups independently and passed against both original logs. No checkpoint was reset or removed.

The observation supports recovery after clean exits. It does not prove exactly-once delivery. If a crash occurs between console output and a successful checkpoint commit, output can repeat. NiFi's separate timestamp cache has a 24-hour age-off.

[First log](../logs/university/test5/resume.log) · [Second log](../logs/university/test5/second.log) · [Before](../logs/university/test5/before.json) · [After](../logs/university/test5/after.json) · [Second checkpoint](../logs/university/test5/second.json) · [Metrics](../logs/university/test5/progress.json) · [Console excerpt](../logs/university/test5/console.png) · [Recovery screenshot](../logs/university/test5/recovery.png) · [RAM](../logs/university/memory.txt)

Run `python tests/test_restart.py` to recheck the saved run without advancing the checkpoint again.
