# Windows 11 installation

[Overview](../README.md) · [Operating instructions](operations.md)

The workstation ran Docker Engine 29.9.3 in Docker Desktop, Compose 5.7.0, WSL 2, Ubuntu, eight CPUs, 7.7 GiB of Docker memory, Windows PowerShell and Python 3.14.2. Java, Scala and PySpark are inside the Spark image.

## Prepare the PC

On a clean PC enable virtualization. If necessary run `wsl --install -d Ubuntu` in administrator PowerShell, restart and finish Ubuntu setup. Install Docker Desktop for Windows, select Linux containers and enable the WSL 2 engine under **Settings → General**. Enable Ubuntu in **Resources → WSL Integration** if using that shell. Install 64-bit Python on PATH. Extract the project to a writable directory accessible to Docker Desktop. On the original PC use the existing folder without overwriting it.

```powershell
Set-Location -LiteralPath 'E:\SpaceWeatherKpWatch\SpaceWeatherKpWatch v2.0'
wsl --list --verbose
docker version
docker compose version
docker info --format '{{.OSType}} {{.NCPU}} {{.MemTotal}}'
docker ps -a
docker image ls
docker network ls
docker volume ls
python --version
docker compose config --quiet
```

**Configured PC** — expect containers `nifi` and `kafka` and the network `space-weather-net`. Go directly to [operations](operations.md). If resources are partially present, inspect them before proceeding. Never recreate the shared pair or import a second group on this workstation.

## Local Python tools on a new machine

Use the tested packages. The environment is optional on the configured workstation. Repeat the PATH and browser assignments in new shells if using this environment.

```powershell
New-Item -ItemType Directory -Force runtime,runtime\ivy,runtime\spark,results\logs | Out-Null
python -m venv runtime\venv
$env:Path = (Resolve-Path runtime\venv\Scripts).Path + ';' + $env:Path
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path (Get-Location) 'runtime\browsers'
python -m pip install requests==2.33.1 playwright==1.64.1
python -m playwright install chromium
```

Requests supports local NiFi operations. Playwright captures the UI during offline testing. Before disconnecting, cache all images, Python packages, Chromium and the Spark connector. [PySpark](../spark/requirements.txt) requires no host installation.

## Clean Docker host only

These reconstruction instructions use the inspected configuration. They were not executed on the working workstation. Use a new machine with free ports 8443 and 9092, unused container names and new volumes. Kafka uses one combined KRaft broker and controller. Compose manages Spark alone.

```powershell
$images = @('apache/kafka:3.9.2','apache/nifi:1.28.1','apache/spark:4.3.0-scala2.13-java21-python3-ubuntu')
foreach ($image in $images) {
    docker image inspect $image *> $null
    if ($LASTEXITCODE -ne 0) { docker pull $image }
    if ($LASTEXITCODE -ne 0) { throw "Missing image $image" }
}
docker network create space-weather-net
docker volume create space-weather-kafka-data
docker volume create kp2-nifi-state
$cluster = docker run --pull never --entrypoint /opt/kafka/bin/kafka-storage.sh apache/kafka:3.9.2 random-uuid
if ($LASTEXITCODE -ne 0) { throw 'Kafka UUID generation failed' }
$broker = @(
    'run','-d','--pull','never','--name','kafka','--network','space-weather-net',
    '-p','127.0.0.1:9092:9092','-v','space-weather-kafka-data:/tmp/kraft-combined-logs',
    '-e',"CLUSTER_ID=$cluster",'-e','KAFKA_NODE_ID=1',
    '-e','KAFKA_PROCESS_ROLES=broker,controller',
    '-e','KAFKA_CONTROLLER_QUORUM_VOTERS=1@kafka:29093',
    '-e','KAFKA_CONTROLLER_LISTENER_NAMES=CONTROLLER',
    '-e','KAFKA_LISTENERS=CONTROLLER://:29093,PLAINTEXT_HOST://:9092,PLAINTEXT://:19092',
    '-e','KAFKA_ADVERTISED_LISTENERS=PLAINTEXT_HOST://localhost:9092,PLAINTEXT://kafka:19092',
    '-e','KAFKA_LISTENER_SECURITY_PROTOCOL_MAP=CONTROLLER:PLAINTEXT,PLAINTEXT_HOST:PLAINTEXT,PLAINTEXT:PLAINTEXT',
    '-e','KAFKA_INTER_BROKER_LISTENER_NAME=PLAINTEXT',
    '-e','KAFKA_LOG_DIRS=/tmp/kraft-combined-logs','-e','KAFKA_NUM_PARTITIONS=1',
    '-e','KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR=1',
    '-e','KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR=1',
    '-e','KAFKA_TRANSACTION_STATE_LOG_MIN_ISR=1','-e','KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS=0',
    'apache/kafka:3.9.2'
)
docker @broker
if ($LASTEXITCODE -ne 0) { throw 'Broker creation failed' }
docker run -d --pull never --name nifi --network space-weather-net -p 127.0.0.1:8443:8443 -v kp2-nifi-state:/opt/nifi/nifi-current/state -e NIFI_JVM_HEAP_INIT=512m -e NIFI_JVM_HEAP_MAX=1g apache/nifi:1.28.1
docker exec nifi mkdir -p /opt/nifi/nifi-current/state/space-weather-phase3/cache /opt/nifi/nifi-current/state/space-weather-phase3/fallback
```

Wait for broker startup and the NiFi login page. On a new instance privately retrieve the generated login from Docker Desktop **Containers → nifi → Logs**. Keep those lines out of reports and screen sharing.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\kafka\scripts\topic.ps1 create
powershell -NoProfile -ExecutionPolicy Bypass -File .\kafka\scripts\topic.ps1 describe
docker exec nifi getent hosts kafka
```

## Import once on an empty NiFi canvas

1. Sign in to [NiFi](https://localhost:8443/nifi/). Verify the local certificate before accepting a self-signed warning. Search for **Space Weather Kp Watch - Phase 3** and skip import if it exists.
2. Drag **Process Group** onto the root canvas. Select the upload control in the creation dialog, choose [kp2.json](../nifi/flow/kp2.json) and confirm. Keep the exact group name. Other snapshots are historical evidence.
3. Double-click the group. Click empty space, then **Operate → Configure → Controller Services**. Enable **Kp Dedup Cache Server**, then **Kp Dedup Cache Client**. Verify port 4557 and the cache path.
4. Start the four **Count** processors individually. Start numbered processors **10 through 03** in descending order, then **01**. Keep 02, both Inspect sinks and the two unnumbered synthetic processors stopped. Avoid group-wide Start.
5. Compare with the [NiFi reference](nifi.md). Expect 13 running and five stopped, all valid inside the group.

## Authentication and first run

The local sign-in helper prompts for the username and password and writes a Windows-user-bound credential to `runtime/nifi.xml`. Keep this file private. The helper disables TLS verification for its self-signed localhost endpoint. Use it only on the trusted local installation.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\sign_in.ps1
python scripts/api.py
docker stats --no-stream nifi kafka
```

On a **fresh broker and fresh checkpoint**, start at zero. Use zero for new layouts as well. Do not copy this workstation's state into another cluster.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_spark.ps1 -Once -Offset 0
Get-ChildItem runtime\ivy\jars -Filter '*spark-sql-kafka*'
```

Verify Ivy resolved all dependencies while online before attempting offline fallback. For an established deployment follow [normal startup](operations.md).
