# Selected Topics | Cover sheet checklist

Use the course's official form if required. This page collects verified project details. No official blank form or student identity information was supplied in the project brief.

| Field | Entry |
|---|---|
| Course | Selected Topics |
| Project number | 17 |
| Project title | Space Weather Kp Watch |
| Version | 2.0 |
| Project category | Real-time data pipeline |
| Data source | NOAA Space Weather Prediction Center, one-minute estimated planetary Kp |
| Ingestion | Apache NiFi 1.28.1, live HTTP and manual local fallback |
| Messaging | Apache Kafka 3.9.2, topic space-kp |
| Analytics | Apache Spark 4.3.0, PySpark Structured Streaming, Scala 2.13.18, Java 21 |
| Output | UTC window, integer Kp level, count, average estimated Kp |
| Environment | Windows 11, Docker Desktop, WSL 2 |
| Evidence date | 22 December 2026 |
| Verification | Six [recorded tests](testing.md) with [scope notes](../results/test_reports/final_audit.md) |

## Administrative information to complete before hand-in

- [ ] University, faculty and department
- [ ] Course code, academic year, semester and section
- [ ] Instructor and teaching assistant names
- [ ] Student or team names, IDs and individual contributions
- [ ] Submission date, signatures and required declarations
- [ ] Required portal filename, file-size allowance and submission receipt

## Files to include

- [x] [README](../README.md), installation and operations guides
- [x] [NiFi flow](../nifi/flow/kp2.json) and controller settings
- [x] [Kafka helper](../kafka/scripts/topic.ps1) and [streaming application](../spark/spark_streaming.py)
- [x] [Local sample](../data/fallback/sample_kp_data.json), test scripts, reports, screenshots and logs
- [x] [Presentation notes](presentation_guide.md)

Keep credentials, machine-specific login data and caches out of the hand-in. Preserve local checkpoint state for the demonstration. The project archive is prepared for local review and has not been sent to the university.
