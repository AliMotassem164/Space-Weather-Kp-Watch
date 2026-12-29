param(
    [switch]$Once,
    [ValidateRange(0,86400)][int]$RunSeconds=0,
    [ValidatePattern('^(space-kp|kp2-test-[a-zA-Z0-9-]+)$')][string]$Topic='space-kp',
    [long]$Offset=-1,
    [ValidatePattern('^[1-9][0-9]* (seconds|minutes|hours)$')][string]$Window='5 minutes',
    [ValidatePattern('^[1-9][0-9]* (seconds|minutes|hours)$')][string]$Slide='5 minutes',
    [ValidatePattern('^[1-9][0-9]* (seconds|minutes|hours)$')][string]$Watermark='10 minutes'
)
$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    if ($Once -and $RunSeconds) {throw 'Choose either -Once or -RunSeconds'}
    $active=docker ps --filter 'label=com.docker.compose.project=kpwatch-v2' --filter 'label=com.docker.compose.service=spark' --format '{{.Names}}'
    if ($LASTEXITCODE) {throw 'Docker unavailable'}
    if ($active) {throw "A Spark run is active ($active). Wait for it to release its checkpoints."}
    if ($Offset -lt 0) { $Offset = if ($Topic -eq 'space-kp') {273} else {0} }
    New-Item -Force -ItemType Directory runtime/spark,results/logs | Out-Null
    $stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
    $name="kp2-spark-$stamp"
    $log="results/logs/$name.log"
    $options=@('compose','run','--no-deps','-T','--name',$name,
        '-e',"KP_RUN_SECONDS=$RunSeconds",'-e',"KP_TOPIC=$Topic",'-e',"KP_OFFSET=$Offset",'-e',"KP_WINDOW=$Window",
        '-e',"KP_SLIDE=$Slide",'-e',"KP_WATERMARK=$Watermark",'-e',"KP_ONCE=$([int]$Once.IsPresent)",'spark')
    Write-Host "Container $name | log $log"
    $ErrorActionPreference='Continue'
    docker @options 2>&1 | ForEach-Object { $_.ToString() } | Tee-Object -FilePath $log
    if ($LASTEXITCODE -ne 0) {throw "Spark exited with $LASTEXITCODE. See $log"}
} finally { Pop-Location }
