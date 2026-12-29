import { ageAtSample, names, type Feed } from "./live";
import { stages } from "./Pipeline";
import WindowView from "./WindowView";
export default function LiveDetail({
  feed,
  p,
}: {
  feed: Partial<Feed>;
  p: string;
}) {
  const i = stages.indexOf(p);
  const snap = feed[names[Math.min(i, 3)]];
  const { noaa, nifi, kafka, spark } = feed;
  const a = noaa?.data,
    n = nifi?.data,
    k = kafka?.data,
    w = spark?.data;
  if (i < 0)
    return (
      <>
        {names.map((x) => (
          <section key={x}>
            <h3>
              {x.toUpperCase()} · {feed[x]?.status || "Connecting"}
            </h3>
            <p>{feed[x]?.error || feed[x]?.at}</p>
          </section>
        ))}
        <p>
          Independent samples every 15 seconds. NOAA uses retained NiFi
          responses. Kafka may include historic test traffic.
        </p>
        {n && (
          <pre>
            {JSON.stringify(n.failures, null, 2)}
            {n.processors
              .filter((x) => x.errors)
              .map((x) => "\n" + x.name + " · " + x.errors + " errors")}
          </pre>
        )}
        {w && (
          <pre>
            {spark?.status === "Container up" ? "Current runner" : "Historical console"} · {w.log || "No matching log"} · {w.errors} errors · {w.rejects} printed rejects
          </pre>
        )}
      </>
    );
  return (
    <>
      <p>
        {snap?.status || "Connecting"} · {snap?.at}
      </p>
      <p>{snap?.error}</p>
      {i === 0 && a && (
        <>
          <p style={{ overflowWrap: "anywhere" }}>{a.endpoint}</p>
          <p>
            Last retained success · {a.received}
            <br />
            HTTP {a.http} · {a.count} observations
            <br/>Latest reading · {ageAtSample(noaa!.at,a.latest.time_tag)}
          </p>
          <pre>{JSON.stringify(a.latest, null, 2)}</pre>
        </>
      )}
      {i === 1 && n && (
        <>
          <p>FlowFiles in / out over five minutes · error bulletins</p>
          {n.processors.map((x) => (
            <section className="bucket" key={x.name}>
              {x.name}
              <br />
              <small>
                {x.state} · {x.validation} · {x.incoming} / {x.outgoing} ·
                errors {x.errors}
              </small>
            </section>
          ))}
          <pre>{JSON.stringify(n.failures, null, 2)}</pre>
        </>
      )}
      {i === 2 && k && (
        <>
          <p>
            {k.topic} · {k.partitions} partition · leader {k.leader} · replicas{" "}
            {k.replicas}
          </p>
          <p>
            Partition 0 · earliest {k.first} · end {k.end} (exclusive)
          </p>
          <p>
            Retained Kafka history · {k.messages.length} committed records in last 100 offsets. Prior
            tests may be present. NiFi published{" "}
            {n?.processors.find((x) => x.name.includes("Kafka published"))
              ?.incoming ?? "unknown"}{" "}
            in five minutes.
          </p>
          <p>
            Highest printed Spark offset in {w?.log || "the sampled log"}{" "}
            {w?.inputs.length ? w.inputs.reduce((max,row)=>Math.max(max,row.offset),-1) : "unknown"} · assigned consumer group
            members {k.members ?? "unknown"}. Direct partition readers are
            outside this count.
          </p>
          {!k.messages.length && (
            <p>
              {k.first === k.end
                ? "Empty partition"
                : "No visible records in sample"}
            </p>
          )}
          {k.messages.map((m) => (
            <pre key={m.offset}>
              #{m.offset} · {m.key}
              {"\n"}
              {m.payload
                ? JSON.stringify(m.payload, null, 2)
                : "Invalid JSON or schema"}
            </pre>
          ))}
        </>
      )}
      {i >= 3 && w && (
        <>
          <p>
            {spark?.status === "Container up"
              ? "Console"
              : "Historical console"}{" "}
            · {w.log || "No matching log"}
            <br />
            {spark?.status==="Container up" ? "Container visible. Check the batch evidence below." : "No current query verified."}
            <br/>
            Window batches {w.batches.join(", ") || "—"} · latest committed checkpoint{" "}
            {w.commit ?? "unknown"}
          </p>
          <WindowView
            rows={w.rows}
            mark={w.watermark}

          />
          {i === 3 && (
            <>
              <h3>Parsed input · independent query</h3>
              {w.inputs.map((x) => (
                <pre key={x.batch + "-" + x.offset}>
                  Batch {x.batch} · offset {x.offset} · {x.event}
                  <br />
                  Kp {x.kp_index} · Estimate {x.estimated_kp}
                </pre>
              ))}
            </>
          )}
        </>
      )}
    </>
  );
}
