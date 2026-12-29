$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
docker run --rm --network none --pull never --cpus 2 --memory 2g --workdir /tmp --env SPARK_LOCAL_IP=127.0.0.1 --env PYTHONDONTWRITEBYTECODE=1 `
    --mount "type=bind,source=$root\spark,target=/project,readonly" `
    --mount "type=bind,source=$PSScriptRoot,target=/checks,readonly" `
    apache/spark:4.3.0-scala2.13-java21-python3-ubuntu `
    /opt/spark/bin/spark-submit --master 'local[2]' --driver-memory 1g /checks/spark_audit.py
if ($LASTEXITCODE) {throw 'Isolated Spark audit failed'}
