# Test 2 | Threshold and validation · PASS
Expected two active, two quiet and two invalid records. The controlled GetFile batch used historical timestamps on 13 May 2024 while minute polling continued. All six shared the same fragment identifier. At 15:39:55 UTC the route logs matched every expected result.

| Input | Expected and observed |
|---|---|
| Kp 3 with estimate 3.67, Kp 0 | Quiet |
| Kp 4 with estimate 4.0, Kp 6 | Published |
| Kp 10, estimate −1 on Kp 5 | Invalid |

The active expression remained `${kp_index:toNumber():ge(4)}`. GetFile returned to stopped. Only the two qualifying test rows were appended to space-kp for Test 3. Running `python tests/test_filter.py` again requires unused fixture timestamps or expiry of the 24-hour deduplication entries.

[Inputs](../logs/university/test2/fixture.json) · [Route logs](../logs/university/test2/routes.json) · [NiFi threshold](../logs/university/test2/threshold.png) · [Route screenshot](../logs/university/test2/routes.png) · [Before](../logs/university/test2/before.json) · [After](../logs/university/test2/after.json) · [RAM](../logs/university/memory.txt)
