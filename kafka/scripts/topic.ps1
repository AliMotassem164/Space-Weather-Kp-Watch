param([ValidateSet('create','list','describe','offsets','consume','produce')][string]$Action='describe',[long]$Offset=0,[int]$Count=1)
$broker = @('--bootstrap-server','kafka:19092')
$topic = @('--topic','space-kp')
$bin = '/opt/kafka/bin/kafka-'
switch ($Action) {
 create {docker exec kafka "${bin}topics.sh" @broker @topic --create --if-not-exists --partitions 1 --replication-factor 1}
 list {docker exec kafka "${bin}topics.sh" @broker --list}
 describe {docker exec kafka "${bin}topics.sh" @broker @topic --describe}
 offsets {docker exec kafka "${bin}get-offsets.sh" @broker @topic}
 consume {docker exec kafka "${bin}console-consumer.sh" @broker @topic --partition 0 --offset $Offset --max-messages $Count --timeout-ms 15000}
 produce {'{"time_tag":"2001-01-01T00:00:00","kp_index":5,"estimated_kp":5.33}' | docker exec -i kafka "${bin}console-producer.sh" @broker @topic}
}
if ($LASTEXITCODE) {throw 'Kafka command failed'}
