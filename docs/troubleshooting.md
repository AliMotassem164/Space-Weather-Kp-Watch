# Troubleshooting by symptom

Start with the [operator checks](operations.md). Identify the last stage with confirmed evidence before changing anything.

| Symptom | Check and recovery |
|---|---|
| Docker cannot connect or bind the E drive | Start Docker Desktop in Linux mode. Check `wsl --list --verbose`, `docker info` and `docker compose config --quiet` from the v2 root. Confirm drive access and writable runtime directories |
| Kafka starts but NiFi cannot publish | Confirm both containers are on space-weather-net, run `docker exec nifi getent hosts kafka` and check partition 0 has a leader. Use kafka:19092 from containers. Confirm the single-broker transaction state replication and minimum ISR are both 1 |
| NiFi shows unauthorized | Wait for HTTPS startup. A browser login does not create the helper credential. Use the sign-in command in [installation](installation.md) as the current Windows user. Do not share the XML |
| Port 8443 fails after NiFi starts | Check the startup log, published port and network attachments. [The restart report](../results/test_reports/combined_restart.md) documents a dual-interface binding failure. This workstation now uses space-weather-net alone for NiFi. Verify the UI and API before attempting any network changes |
| NiFi has no new observations | Check processor 01, 60-second schedule, URL and last RECEIVE event. Inspect processing failures. If the offline runner was interrupted, use its restore command. A new GET runs on the next schedule |
| Quiet stream despite HTTP 200 | Check 03, 07, 08 and the quiet counter. Polls overlap. Most timestamps may be duplicates and a new reading below 4 is filtered. Keep the threshold unchanged |
| Invalid processor or disabled cache | Check the local state directories, port 4557 and server before client. Ensure the group has not been imported twice. Use the two service entries in [NiFi reference](nifi.md) |
| GetFile appears idle | Confirm the exact filename, read/write permission, source state and ten-second schedule. GetFile consumes its staged copy. A duplicate timestamp may remain in the 24-hour cache. Check the duplicate route before staging more files |
| A connection is red or holding FlowFiles | Inspect its queue and downstream processor. A stopped Inspect sink retains failures by design. Record the error and FlowFile identifiers. Fix the cause before replay. Avoid emptying queues or clearing the cache |
| Console consumer times out | Compare earliest and latest offsets. Use read_committed. A transaction marker can consume an offset without yielding a row. Use the saved console screenshot if the desired range expired |
| Spark cannot load kafka | Verify the 4.3.0 connector for Scala 2.13, the writable /ivy mount and both Spark Kafka JARs. Warm dependencies online first. A Scala 2.12 connector is incompatible |
| Spark starts but prints no rows | Check that its last committed offset is behind the broker. Look for an idle progress entry. Old timestamps can parse successfully yet fall behind the watermark. Use the isolated offline procedure for historical data |
| Offset out of range or missing Kafka data | Preserve logs and checkpoints. Check topic identity and retained range. Changing -Offset cannot override saved state. Investigate retention before planning a separately isolated recovery |
| Another Spark job is active | Check the project service labels using the stop procedure. Wait for the active job to commit and exit. Exited containers use no running CPU. Do not run two jobs on the same checkpoint |
| Offline demo cannot launch Chromium | Activate the same Python environment used for setup. Restore the same PLAYWRIGHT_BROWSERS_PATH and install Chromium before going offline |
| Docker is short of memory | Check Docker statistics, close unrelated workloads under your control and run only one Spark service. Compose limits Spark to 2 GiB, with a 1 GiB driver and two CPUs |

## Read-only diagnostics

```powershell
docker ps -a --format '{{.Names}} {{.Status}}'
docker stats --no-stream
docker network inspect space-weather-net
docker exec nifi ls -la /opt/nifi/nifi-current/state/space-weather-phase3/fallback
docker exec kafka /opt/kafka/bin/kafka-get-offsets.sh --bootstrap-server kafka:19092 --topic space-kp
Get-ChildItem runtime\ivy\jars -Filter '*kafka*'
Get-ChildItem runtime\spark\space-kp\checkpoints -Directory
Get-ChildItem results\logs -Filter 'kp2-spark-*.log' | Sort-Object LastWriteTime -Descending | Select-Object -First 3
```

When sharing diagnostics, omit credentials, authorization tokens, the runtime login and unrelated container details. Preserve saved logs and state. A stale or idle checkpoint is not a reason to delete it.
