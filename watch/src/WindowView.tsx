import type { Bucket } from "./windows";
export default function Windows({
  rows,
  mark = 0,
  late,
  parsed,
  event,
  samples = [],
  parsedRecord,
}: {
  parsedRecord?: import("./engine").Reading | null;
  samples?: import("./engine").Reading[];
  rows: Bucket[];
  mark?: number;
  late?: number;
  parsed?: number;
  event?: string;
}) {
  return (
    <>
      <p>5 min UTC windows · 5 min slide · grouped by Kp</p>
      {parsed !== undefined && (
        <p>
          Parsed {parsed} · Too late {late} · One event per simulated batch
        </p>
      )}
      {event && <pre>Event　{event}</pre>}
      <p>Watermark　{mark ? new Date(mark).toISOString() : "Unavailable"}</p>
      <p>
        {parsed === undefined
          ? "The watermark comes from the latest committed checkpoint. It may differ from the console batch. Rows are printed updates, not a snapshot of every window."
          : "In simulation, the watermark follows the latest event by 10 minutes. An event can still update an older window until its end reaches the watermark. Spark console rows are updates and may change."}
      </p>
      {!rows.length && <p>No window updates</p>}
      {rows.map((r, i) => (
        <section className="bucket" key={i}>
          <b>
            {r.start_utc.slice(0, 10)}　{r.start_utc.slice(11, 16)} –{" "}
            {r.end_utc.slice(11, 16)} UTC
          </b>
          <div className="bar">
            {Array.from({ length: 5 }, (_, j) => {
              const minute = Math.floor(
                (Date.parse(event || "") - Date.parse(r.start_utc)) / 60000,
              );
              return (
                <div
                  key={j}
                  className={
                    minute === j &&
                    (!parsedRecord || parsedRecord.kp_index === r.kp_index)
                      ? "lit"
                      : ""
                  }
                >
                  +{j}m
                </div>
              );
            })}
          </div>
          Kp {r.kp_index} · {r.readings} readings · Mean{" "}
          {r.avg_estimated_kp.toFixed(3)}
          {parsed !== undefined && <Mean row={r} samples={samples} />}
          {mark > 0 && (
            <p>
              {Date.parse(r.end_utc) <= mark
                ? "Closed · behind watermark"
                : "Open · ahead of watermark"}
            </p>
          )}
        </section>
      ))}
    </>
  );
}
function Mean({
  row,
  samples,
}: {
  row: Bucket;
  samples: import("./engine").Reading[];
}) {
  const numbers = samples
    .filter(
      (x) =>
        x.kp_index === row.kp_index &&
        Date.parse(x.time_tag) >= Date.parse(row.start_utc) &&
        Date.parse(x.time_tag) < Date.parse(row.end_utc),
    )
    .reverse()
    .map((x) => x.estimated_kp);
  return numbers.length === row.readings ? (
    <pre>
      ({numbers.join(" + ")}) ÷ {numbers.length} ={" "}
      {row.avg_estimated_kp.toFixed(3)}
    </pre>
  ) : null;
}
