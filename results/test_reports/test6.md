# Test 6 | Backpressure · PASS

Expected GetFile to stop fetching a second file when its output reached the temporary one-object limit. Expected both records to reach the quiet route after SplitJson resumed. Only the GetFile connection was changed. The live source remained enabled.

| UTC on 22 December 2026 | Observation |
|---|---|
| 15:43:41 | Empty queue, original limits 10,000 FlowFiles and 100 MB |
| 15:43:54 | SplitJson stopped, GetFile running, one queued file, 100% occupied, second file waiting |
| 15:44:04–15:44:17 | Four samples confirmed the second file still waiting and the queue still full |
| 15:44:18 and 15:44:28 | Both unique fixture timestamps logged on the quiet route after resumption |
| 15:44:29 | Zero queued, no waiting file |
| 15:44:30 | Original limit restored, GetFile stopped and SplitJson running |

The full interval spanned at least 22.78 seconds, more than two ten-second GetFile periods. A live NOAA RECEIVE at 15:44:03 confirms polling continued even while the downstream split was paused. The original and restored connection objects matched exactly. All 18 processors matched the initial states, settings and validation status. All 21 queues were empty at the final check. Neither quiet fixture qualified for Kafka.

Executed `python tests/test_backpressure.py`. The two dated rows are subject to the 24-hour cache. Use the saved evidence for review rather than submitting the same timestamps again.

[Full queue screenshot](../logs/university/test6/full.png) · [Restored queue](../logs/university/test6/restored.png) · [Timeline screenshot](../logs/university/test6/timeline.png) · [Samples](../logs/university/test6/timeline.json) · [Routes](../logs/university/test6/routes.json) · [Original settings](../logs/university/test6/original.json) · [Restored settings](../logs/university/test6/restored.json) · [NOAA polling](../logs/university/polling.json) · [Final audit](../logs/university/final.json)

The five-test run collected 41 Docker memory samples. The highest combined observation for NiFi, Kafka and Spark was 3.424 GiB on a 7.697 GiB Docker host. Shorter peaks between samples are possible. [Samples](../logs/university/memory.txt) · [Summary](../logs/university/memory-summary.json)
