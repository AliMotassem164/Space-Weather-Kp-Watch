# Test 1 | NOAA source · PASS
Expected a successful one-minute InvokeHTTP request, a nonempty array, one split child per observation and a draining queue.

At 15:39:03 UTC on 22 December 2026, RECEIVE 621075 recorded HTTP 200 and 27.27 KB from NOAA. FORK 621076 shared its parent UUID. All 358 objects contained the required fields and produced 358 distinct child UUIDs. The five-minute source connection counters showed five in, five out and zero waiting. This is a fresh NiFi response retrieved through provenance.

Run `python tests/test_source.py` while polling is active. [Response](../logs/university/test1/response.json) · [HTTP and queue counts](../logs/university/test1/source.json) · [Split IDs](../logs/university/test1/split.json) · [NiFi canvas](../logs/university/test1/source.png) · [HTTP evidence screenshot](../logs/university/test1/http.png) · [RAM samples](../logs/university/memory.txt)
